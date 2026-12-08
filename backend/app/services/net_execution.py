"""Run persistence for networking workflows, reusing the ML run lifecycle."""

from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import select

from app.artifacts.storage import storage
from app.core.errors import api_error
from app.db.session import SessionLocal
from app.models.entities import Alert, Artifact, NodeRun, PipelineRun
from app.net.pipeline.context import NetExecutionContext
from app.net.pipeline.engine import execute_net_pipeline
from app.net.pipeline.validator import validate_net_pipeline
from app.services.datasets import create_dataset_from_frame
from app.services.execution import environment_snapshot, node_duration_seconds
from app.services.net import load_capture_packets

net_worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="xaiflow-net-run")


def validate_net_definition(definition) -> dict:
    return validate_net_pipeline(definition)


def create_net_run(session, pipeline):
    validation = validate_net_pipeline(pipeline.definition)
    if not validation["valid"]:
        raise api_error(422, "INVALID_PIPELINE", "Fix networking workflow errors before execution.", validation["errors"])
    run = PipelineRun(
        project_id=pipeline.project_id,
        pipeline_id=pipeline.id,
        pipeline_name=pipeline.name,
        pipeline_version=pipeline.version,
        workspace="net",
        definition=pipeline.definition,
        environment=environment_snapshot(),
    )
    session.add(run)
    session.flush()
    for node in pipeline.definition["nodes"]:
        session.add(
            NodeRun(run_id=run.id, node_id=node["id"], node_type=node["type"], label=node.get("label", node["type"]))
        )
    session.commit()
    net_worker.submit(execute_net_run, run.id)
    return run


def execute_net_run(run_id):
    with SessionLocal() as session:
        run = session.get(PipelineRun, run_id)
        if run is None:
            return
        start = time.perf_counter()
        run.status = "running"
        run.started_at = datetime.now(timezone.utc)
        session.commit()
        output_dir = storage.resolve(f"projects/{run.project_id}/runs/{run.id}")
        output_dir.mkdir(parents=True, exist_ok=True)

        def on_node(node_id, status, detail):
            node = session.scalar(select(NodeRun).where(NodeRun.run_id == run_id, NodeRun.node_id == node_id))
            if node is None:
                return
            node.status = status
            now = datetime.now(timezone.utc)
            if status == "running":
                node.started_at = now
            if status in {"completed", "failed", "skipped"}:
                node.finished_at = now
                if node.started_at:
                    node.duration = node_duration_seconds(node.started_at, now)
            node.error = detail.get("error")
            node.metrics = {k: v for k, v in detail.items() if k not in {"error", "duration"}}
            session.commit()

        def on_log(level, message, node_id=None):
            entry = {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "level": level,
                "message": str(message),
                "node_id": node_id,
            }
            run.logs = list(run.logs) + [entry]
            session.commit()

        def capture_resolver(capture_id):
            return load_capture_packets(session, capture_id)

        def dataset_sink(name, frame, target):
            dataset = create_dataset_from_frame(session, run.project_id, name, frame, target)
            return {"id": dataset.id, "name": dataset.name}

        context = NetExecutionContext(
            artifact_dir=output_dir, on_log=on_log, capture_resolver=capture_resolver, dataset_sink=dataset_sink
        )
        try:
            result = execute_net_pipeline(run.definition, context, on_node, on_log)
            run.result = result.get("report", {})
            run.metrics = {
                key: value.get("value")
                for key, value in result.get("report", {}).get("payload", {}).get("metrics", {}).items()
                if isinstance(value, dict)
            }
            run.status = "completed"
            for item in result.get("artifacts", []):
                path = Path(item["path"])
                key = storage.key(path) if path.is_absolute() else str(path)
                file = storage.resolve(key)
                if not file.is_file():
                    continue
                session.add(
                    Artifact(
                        project_id=run.project_id,
                        run_id=run.id,
                        kind=item.get("kind", "output"),
                        name=item.get("name", file.name),
                        path=key,
                        checksum=storage.checksum(key),
                        size_bytes=file.stat().st_size,
                    )
                )
            run.finished_at = datetime.now(timezone.utc)
            run.duration = time.perf_counter() - start
            session.commit()
        except Exception as exc:
            session.rollback()
            run = session.get(PipelineRun, run_id)
            if run is None:
                return
            run.status = "failed"
            run.error = f"{type(exc).__name__}: {exc}"
            run.logs = list(run.logs) + [
                {"timestamp": datetime.now(timezone.utc).isoformat(), "level": "error", "message": run.error, "node_id": None}
            ]
            for node in session.scalars(
                select(NodeRun).where(NodeRun.run_id == run_id, NodeRun.status.in_(["queued", "running"]))
            ):
                node.status = "failed" if node.status == "running" else "skipped"
                node.error = run.error if node.status == "failed" else None
                node.finished_at = datetime.now(timezone.utc)
            session.add(
                Alert(
                    project_id=run.project_id,
                    run_id=run.id,
                    severity="critical",
                    kind="pipeline_failure",
                    title=f"Network workflow failed: {run.pipeline_name}",
                    message=run.error,
                    details={"source": f"run:{run.id}", "metric": "execution_failures", "threshold": 1, "observed_value": 1},
                )
            )
            run.finished_at = datetime.now(timezone.utc)
            run.duration = time.perf_counter() - start
            session.commit()
