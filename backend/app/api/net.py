"""XAIFlow Net API: capabilities, captures, topologies, experiments, workflows."""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, Response, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.datasets import read_upload
from app.core.config import settings
from app.core.errors import api_error
from app.db.session import get_db
from app.models.entities import NetworkTopology, Pipeline, PipelineRun, Project
from app.net.pipeline.registry import NET_NODE_CATALOG
from app.schemas.requests import (
    ArqRequest,
    CongestionRequest,
    ConditionDatasetRequest,
    DelayRequest,
    ErrorDetectRequest,
    ExperimentCompareRequest,
    ExperimentRequest,
    ExperimentSuiteRequest,
    LinkFailureRequest,
    LiveCaptureRequest,
    NetPipelineCreate,
    NetReportRequest,
    NetTrainRequest,
    NyquistRequest,
    PipelineUpdate,
    RouteRequest,
    RoutingExperimentRequest,
    ShannonRequest,
    SubnetRequest,
    SyntheticCaptureRequest,
    TopologyCreate,
    TopologyUpdate,
    VlsmRequest,
)
from app.services import net as service
from app.services.common import get_record, list_records, serialize
from app.services.execution import run_detail
from app.services.net_execution import create_net_run, validate_net_definition

router = APIRouter(prefix="/net", tags=["XAIFlow Net"])


# ---------------------------------------------------------------- meta
@router.get("/nodes")
def net_nodes():
    return NET_NODE_CATALOG


@router.get("/capabilities")
def net_capabilities():
    return service.capabilities()


@router.post("/capabilities/verify")
def verify_linux_backend():
    return service.verify_linux()


# ---------------------------------------------------------------- captures
@router.get("/captures")
def list_captures(project_id: str | None = None, db: Session = Depends(get_db)):
    from app.models.entities import NetworkCapture

    return [serialize(item, exclude=("path",)) for item in list_records(db, NetworkCapture, project_id)]


@router.post("/captures", status_code=201)
async def upload_capture(
    file: UploadFile = File(...), project_id: str = Form(...), db: Session = Depends(get_db)
):
    content = await read_upload(file, settings.max_upload_bytes)
    return service.import_capture(db, project_id, file.filename or "capture.pcap", content)


@router.post("/captures/synthetic", status_code=201)
def synthetic_capture(body: SyntheticCaptureRequest, db: Session = Depends(get_db)):
    return service.generate_synthetic_capture(db, body.project_id, body.name, body.scenario, body.packets, body.seed)


@router.get("/capture/status")
def live_capture_status():
    return service.live_capture_status()


@router.post("/capture/live", status_code=201)
def live_capture(body: LiveCaptureRequest, db: Session = Depends(get_db)):
    return service.run_live_capture(db, body.project_id, body.duration, body.preset, body.interface, body.probe, body.name)


@router.get("/captures/{capture_id}")
def capture_detail(capture_id: str, db: Session = Depends(get_db)):
    return service.capture_detail(db, capture_id)


@router.get("/captures/{capture_id}/packets")
def capture_packets(capture_id: str, offset: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return service.capture_packets(db, capture_id, offset, limit)


@router.get("/captures/{capture_id}/flows")
def capture_flows(capture_id: str, db: Session = Depends(get_db)):
    return service.capture_flows(db, capture_id)


@router.get("/captures/{capture_id}/performance")
def capture_performance(capture_id: str, buckets: int = 30, db: Session = Depends(get_db)):
    return service.capture_performance(db, capture_id, buckets)


@router.delete("/captures/{capture_id}", status_code=204)
def delete_capture(capture_id: str, db: Session = Depends(get_db)):
    service.delete_capture(db, capture_id)
    return Response(status_code=204)


# ---------------------------------------------------------------- topologies
@router.get("/topologies")
def list_topologies(project_id: str | None = None, db: Session = Depends(get_db)):
    return [serialize(item) for item in list_records(db, NetworkTopology, project_id)]


@router.post("/topologies", status_code=201)
def save_topology(body: TopologyCreate, db: Session = Depends(get_db)):
    return service.save_topology(db, body.project_id, body.name, body.description, body.definition)


@router.get("/topologies/{topology_id}")
def topology_detail(topology_id: str, db: Session = Depends(get_db)):
    return serialize(get_record(db, NetworkTopology, topology_id))


@router.patch("/topologies/{topology_id}")
def update_topology(topology_id: str, body: TopologyUpdate, db: Session = Depends(get_db)):
    return service.update_topology(db, topology_id, body.model_dump(exclude_unset=True, exclude_none=True))


@router.delete("/topologies/{topology_id}", status_code=204)
def delete_topology(topology_id: str, db: Session = Depends(get_db)):
    service.delete_topology(db, topology_id)
    return Response(status_code=204)


@router.post("/topologies/{topology_id}/route")
def topology_route(topology_id: str, body: RouteRequest, db: Session = Depends(get_db)):
    return service.topology_route(db, topology_id, body.source, body.target, body.weight)


@router.get("/topologies/{topology_id}/connectivity")
def topology_connectivity(topology_id: str, db: Session = Depends(get_db)):
    return service.topology_connectivity(db, topology_id)


@router.post("/topologies/{topology_id}/link-failure")
def topology_link_failure(topology_id: str, body: LinkFailureRequest, db: Session = Depends(get_db)):
    return service.topology_link_failure(db, topology_id, body.source, body.target, body.link_id)


@router.post("/subnet")
def subnet(body: SubnetRequest):
    return service.subnet_analysis(body.cidr)


@router.post("/vlsm")
def vlsm(body: VlsmRequest):
    return service.vlsm(body.base_cidr, body.requirements)


# ---------------------------------------------------- Data Communications Laboratory
@router.post("/dcn/shannon")
def dcn_shannon(body: ShannonRequest):
    from app.net.dcn import shannon_capacity

    try:
        return shannon_capacity(body.bandwidth_hz, snr_ratio=body.snr_ratio, snr_db=body.snr_db)
    except ValueError as exc:
        raise api_error(422, "INVALID_INPUT", str(exc)) from exc


@router.post("/dcn/nyquist")
def dcn_nyquist(body: NyquistRequest):
    from app.net.dcn import nyquist_bitrate

    return nyquist_bitrate(body.bandwidth_hz, body.levels)


@router.post("/dcn/delays")
def dcn_delays(body: DelayRequest):
    from app.net.dcn import bandwidth_delay_product, propagation_delay, transmission_delay

    return {
        "transmission": transmission_delay(body.packet_bits, body.rate_bps),
        "propagation": propagation_delay(body.distance_m, body.speed_mps),
        "bandwidth_delay_product": bandwidth_delay_product(body.rate_bps, body.rtt_s),
    }


@router.post("/dcn/error-detection")
def dcn_error_detection(body: ErrorDetectRequest):
    from app.net.dcn import crc_remainder, internet_checksum, parity_bit
    from app.net.dcn.errordetect import crc32

    try:
        if body.operation == "parity":
            return parity_bit(body.bits or "", body.parity_kind)
        if body.operation == "checksum":
            data = bytes.fromhex(body.data_hex or "")
            checksum = internet_checksum(data)
            return {"checksum": checksum, "checksum_hex": f"0x{checksum:04x}", "bytes": len(data)}
        generator = body.generator or "1011"
        result = crc_remainder(body.bits or "", generator)
        if body.data_hex:
            result["crc32"] = f"0x{crc32(bytes.fromhex(body.data_hex)):08x}"
        return result
    except ValueError as exc:
        raise api_error(422, "INVALID_INPUT", str(exc)) from exc


@router.post("/dcn/arq")
def dcn_arq(body: ArqRequest):
    from app.net.dcn.arq import go_back_n, selective_repeat, stop_and_wait

    if body.protocol == "stop_and_wait":
        result = stop_and_wait(body.packets, body.t_frame, body.t_prop, body.timeout, body.drop_data, body.drop_ack)
    elif body.protocol == "go_back_n":
        result = go_back_n(body.packets, body.window, body.t_frame, body.t_prop, body.timeout, body.drop_data, body.drop_ack)
    else:
        result = selective_repeat(body.packets, body.window, body.t_frame, body.t_prop, body.timeout, body.drop_data, body.drop_ack)
    return result.as_dict()


@router.post("/dcn/congestion")
def dcn_congestion(body: CongestionRequest):
    from app.net.dcn import compare_algorithms, simulate_congestion

    loss = {int(k): v for k, v in body.loss_events.items()}
    if body.algorithm == "compare":
        return compare_algorithms(body.rounds, loss, body.initial_ssthresh)
    return simulate_congestion(body.algorithm, body.rounds, body.initial_ssthresh, loss)


# ---------------------------------------------------------------- experiments
@router.get("/experiments")
def list_experiments(project_id: str | None = None, db: Session = Depends(get_db)):
    return service.list_experiments(db, project_id)


@router.post("/experiments", status_code=201)
def run_experiment(body: ExperimentRequest, db: Session = Depends(get_db)):
    return service.run_experiment(db, body.project_id, body.name, body.config.model_dump(), body.provider, body.trials)


@router.get("/experiments/{experiment_id}")
def experiment_detail(experiment_id: str, db: Session = Depends(get_db)):
    return service.experiment_detail(db, experiment_id)


@router.post("/experiments/compare")
def compare_experiments(body: ExperimentCompareRequest, db: Session = Depends(get_db)):
    return service.compare_experiments(db, body.experiment_ids)


@router.get("/experiments/suite")
def experiment_suite_catalog():
    from app.net.experiments import EXPERIMENT_SUITE

    return [
        {"name": name, "title": suite["title"], "description": suite["description"],
         "variants": len(suite["variants"]), "requires": suite.get("requires")}
        for name, suite in EXPERIMENT_SUITE.items()
    ]


@router.post("/experiments/suite", status_code=201)
def run_experiment_suite(body: ExperimentSuiteRequest, db: Session = Depends(get_db)):
    return service.run_experiment_suite(db, body.project_id, body.name, body.provider, body.trials)


@router.post("/experiments/routing", status_code=201)
def run_routing_experiment(body: RoutingExperimentRequest, db: Session = Depends(get_db)):
    return service.run_routing_experiment(db, body.project_id, body.topology_id, body.source, body.target, body.link_id, body.name)


@router.post("/experiments/dataset", status_code=201)
def build_dataset(body: ConditionDatasetRequest, db: Session = Depends(get_db)):
    conditions = [{"label": c.label, "config": c.config.model_dump()} for c in body.conditions]
    return service.build_experiment_dataset(db, body.project_id, body.name, conditions, body.trials, body.provider)


# ---------------------------------------------------------- network intelligence (ML + XAI)
@router.post("/intelligence/train")
def train_intelligence(body: NetTrainRequest, db: Session = Depends(get_db)):
    return service.train_network_intelligence(db, body.dataset_id, body.model_type, body.seed)


@router.post("/reports/generate", status_code=201)
def generate_report(body: NetReportRequest, db: Session = Depends(get_db)):
    return service.generate_report(
        db, body.project_id, body.title, body.capture_ids, body.experiment_ids, body.dataset_id, body.model_type
    )


# ---------------------------------------------------------------- net pipelines
@router.get("/pipelines")
def list_net_pipelines(project_id: str | None = None, db: Session = Depends(get_db)):
    query = select(Pipeline).where(Pipeline.workspace == "net")
    if project_id:
        query = query.where(Pipeline.project_id == project_id)
    return [serialize(item) for item in db.scalars(query.order_by(Pipeline.created_at.desc()).limit(200)).all()]


@router.post("/pipelines", status_code=201)
def save_net_pipeline(body: NetPipelineCreate, db: Session = Depends(get_db)):
    get_record(db, Project, body.project_id)
    pipeline = Pipeline(workspace="net", **body.model_dump())
    db.add(pipeline)
    db.commit()
    return serialize(pipeline)


@router.get("/pipelines/{pipeline_id}")
def net_pipeline_detail(pipeline_id: str, db: Session = Depends(get_db)):
    return serialize(_get_net_pipeline(db, pipeline_id))


@router.patch("/pipelines/{pipeline_id}")
def update_net_pipeline(pipeline_id: str, body: PipelineUpdate, db: Session = Depends(get_db)):
    pipeline = _get_net_pipeline(db, pipeline_id)
    updates = body.model_dump(exclude_unset=True, exclude_none=True)
    for key, value in updates.items():
        setattr(pipeline, key, value)
    if "definition" in updates:
        pipeline.version += 1
    db.commit()
    return serialize(pipeline)


@router.delete("/pipelines/{pipeline_id}", status_code=204)
def delete_net_pipeline(pipeline_id: str, db: Session = Depends(get_db)):
    pipeline = _get_net_pipeline(db, pipeline_id)
    if db.scalar(
        select(PipelineRun.id).where(PipelineRun.pipeline_id == pipeline_id, PipelineRun.status.in_(["queued", "running"]))
    ):
        raise api_error(409, "RUN_IN_PROGRESS", "Wait for current runs to finish before deleting their pipeline.")
    db.delete(pipeline)
    db.commit()
    return Response(status_code=204)


@router.post("/pipelines/{pipeline_id}/validate")
def validate_net_pipeline(pipeline_id: str, db: Session = Depends(get_db)):
    return validate_net_definition(_get_net_pipeline(db, pipeline_id).definition)


@router.post("/pipelines/{pipeline_id}/runs", status_code=202)
def start_net_run(pipeline_id: str, db: Session = Depends(get_db)):
    pipeline = _get_net_pipeline(db, pipeline_id)
    return run_detail(db, create_net_run(db, pipeline))


@router.get("/runs")
def list_net_runs(project_id: str | None = None, db: Session = Depends(get_db)):
    query = select(PipelineRun).where(PipelineRun.workspace == "net")
    if project_id:
        query = query.where(PipelineRun.project_id == project_id)
    return [serialize(item) for item in db.scalars(query.order_by(PipelineRun.created_at.desc()).limit(200)).all()]


@router.get("/runs/{run_id}")
def net_run_detail(run_id: str, db: Session = Depends(get_db)):
    run = get_record(db, PipelineRun, run_id)
    return run_detail(db, run)


def _get_net_pipeline(db: Session, pipeline_id: str) -> Pipeline:
    pipeline = get_record(db, Pipeline, pipeline_id)
    if pipeline.workspace != "net":
        raise api_error(404, "NOT_FOUND", "Networking pipeline was not found.")
    return pipeline
