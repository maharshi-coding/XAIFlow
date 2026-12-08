"""End-to-end networking workflow execution against the shared node contract."""

import pandas as pd

from app.net.pipeline.context import NetExecutionContext
from app.net.pipeline.engine import execute_net_pipeline
from app.net.pipeline.validator import validate_net_pipeline


def _definition():
    nodes = [
        {"id": "src", "type": "synthetic_capture", "parameters": {"scenario": "congested", "packets": 120, "seed": 7}},
        {"id": "an", "type": "protocol_analyzer", "parameters": {}},
        {"id": "flows", "type": "flow_extraction", "parameters": {"expiration": 120.0}},
        {"id": "exp", "type": "flow_feature_export", "parameters": {"dataset_name": "Congested flows", "label": "", "persist": True}},
        {"id": "perf", "type": "performance_analysis", "parameters": {"buckets": 10}},
        {"id": "rep", "type": "net_report", "parameters": {"title": "Congestion report"}},
    ]
    edges = [
        {"source": "src", "target": "an"},
        {"source": "an", "target": "flows"},
        {"source": "flows", "target": "exp"},
        {"source": "an", "target": "perf"},
        {"source": "perf", "target": "rep"},
    ]
    return {"nodes": nodes, "edges": edges}


def test_validation_requires_source_and_sink():
    assert validate_net_pipeline({"nodes": [], "edges": []})["errors"][0]["code"] == "EMPTY_PIPELINE"
    only_filter = {"nodes": [{"id": "f", "type": "protocol_filter", "parameters": {"protocol": "TCP"}}], "edges": []}
    codes = {e["code"] for e in validate_net_pipeline(only_filter)["errors"]}
    assert "MISSING_INPUT_SOURCE" in codes and "MISSING_INPUT" in codes


def test_incompatible_ports_rejected():
    definition = {
        "nodes": [
            {"id": "src", "type": "synthetic_capture", "parameters": {"scenario": "normal", "packets": 40, "seed": 1}},
            {"id": "exp", "type": "flow_feature_export", "parameters": {"dataset_name": "x", "label": "", "persist": True}},
        ],
        "edges": [{"source": "src", "target": "exp"}],
    }
    codes = {e["code"] for e in validate_net_pipeline(definition)["errors"]}
    assert "INCOMPATIBLE_INPUT" in codes  # packets cannot feed a flows input


def test_full_net_pipeline_runs(tmp_path):
    statuses: dict[str, str] = {}
    created: list[dict] = []

    def on_node(node_id, status, detail):
        statuses[node_id] = status

    def dataset_sink(name, frame: pd.DataFrame, target):
        created.append({"id": "ds-1", "name": name, "rows": len(frame), "target": target})
        return {"id": "ds-1", "name": name}

    context = NetExecutionContext(
        artifact_dir=tmp_path, on_log=lambda *a, **k: None, dataset_sink=dataset_sink
    )
    result = execute_net_pipeline(_definition(), context, on_node, lambda *a, **k: None)
    assert statuses == {k: "completed" for k in ["src", "an", "flows", "exp", "perf", "rep"]}
    assert result["datasets"] and result["datasets"][0]["id"] == "ds-1"
    assert "metrics" in result["report"]["payload"]
    # Performance metrics present and provenance-tagged.
    metrics = result["report"]["payload"]["metrics"]
    assert metrics["udp_packet_loss"]["provenance"] == "unavailable"
    assert any(a["kind"] == "capture" for a in result["artifacts"])
