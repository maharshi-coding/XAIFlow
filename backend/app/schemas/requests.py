from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.core.config import settings


class Request(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class ProjectCreate(Request):
    name: str = Field(min_length=1, max_length=160)
    description: str = Field(default="", max_length=10000)


class ProjectUpdate(Request):
    name: str | None = Field(default=None, min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=10000)
    status: Literal["active", "archived"] | None = None


class DatasetUpdate(Request):
    target_column: str = Field(min_length=1, max_length=255)


class PipelineNode(Request):
    id: str = Field(min_length=1, max_length=100)
    type: str = Field(min_length=1, max_length=80)
    label: str = Field(default="", max_length=160)
    parameters: dict[str, Any] = Field(default_factory=dict)
    position: dict[str, float] = Field(default_factory=lambda: {"x": 0, "y": 0})


class PipelineEdge(Request):
    id: str = Field(min_length=1, max_length=100)
    source: str = Field(min_length=1, max_length=100)
    target: str = Field(min_length=1, max_length=100)


class PipelineDefinition(Request):
    nodes: list[PipelineNode] = Field(max_length=100)
    edges: list[PipelineEdge] = Field(max_length=300)


class PipelineCreate(Request):
    project_id: str
    name: str = Field(min_length=1, max_length=160)
    description: str = Field(default="", max_length=10000)
    definition: PipelineDefinition


class PipelineUpdate(Request):
    name: str | None = Field(default=None, min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=10000)
    definition: PipelineDefinition | None = None


class RegisterRequest(Request):
    name: str = Field(min_length=1, max_length=160)


class ModelUpdate(Request):
    status: Literal["candidate", "approved", "production", "archived"]


class DeploymentCreate(Request):
    model_id: str
    name: str = Field(min_length=1, max_length=160)
    explanation_method: Literal["shap", "lime"] | None = None
    drift_threshold: float = Field(default=settings.drift_threshold, gt=0, le=5)
    degradation_threshold: float = Field(default=0.1, gt=0, le=1)


class DeploymentUpdate(Request):
    status: Literal["active", "inactive", "archived"] | None = None
    drift_threshold: float | None = Field(default=None, gt=0, le=5)
    degradation_threshold: float | None = Field(default=None, gt=0, le=1)


class PredictionRequest(Request):
    rows: list[dict[str, Any]] = Field(min_length=1, max_length=1000)
    explain: Literal["shap", "lime"] | None = None
    labels: list[Any] | None = Field(default=None, max_length=1000)


class SimulateRequest(Request):
    shift: float = Field(default=2.5, ge=0, le=20)


class AlertUpdate(Request):
    status: Literal["open", "acknowledged", "resolved"]


class BackupCreate(Request):
    project_id: str


# --------------------------------------------------------------- XAIFlow Net
class NetPipelineCreate(Request):
    project_id: str
    name: str = Field(min_length=1, max_length=160)
    description: str = Field(default="", max_length=10000)
    definition: PipelineDefinition


class SyntheticCaptureRequest(Request):
    project_id: str
    name: str = Field(default="", max_length=255)
    scenario: Literal["normal", "high_latency", "packet_loss", "congested", "mixed"] = "mixed"
    packets: int = Field(default=200, ge=10, le=20000)
    seed: int = Field(default=42, ge=0, lt=2**32)


class LiveCaptureRequest(Request):
    project_id: str
    duration: int = Field(default=5, ge=1, le=30)
    preset: Literal["all", "tcp", "udp", "icmp", "dns", "web"] = "all"
    interface: str | None = Field(default=None, max_length=20)
    probe: bool = True
    name: str | None = Field(default=None, max_length=255)


class TopologyCreate(Request):
    project_id: str
    name: str = Field(min_length=1, max_length=160)
    description: str = Field(default="", max_length=10000)
    definition: dict[str, Any] = Field(default_factory=dict)


class TopologyUpdate(Request):
    name: str | None = Field(default=None, min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=10000)
    definition: dict[str, Any] | None = None


class RouteRequest(Request):
    source: str = Field(min_length=1, max_length=100)
    target: str = Field(min_length=1, max_length=100)
    weight: Literal["delay", "hops"] = "delay"


class LinkFailureRequest(Request):
    source: str = Field(min_length=1, max_length=100)
    target: str = Field(min_length=1, max_length=100)
    link_id: str = Field(min_length=1, max_length=100)


class RoutingExperimentRequest(Request):
    project_id: str
    topology_id: str
    source: str = Field(min_length=1, max_length=100)
    target: str = Field(min_length=1, max_length=100)
    link_id: str = Field(min_length=1, max_length=100)
    name: str | None = Field(default=None, max_length=160)


class SubnetRequest(Request):
    cidr: str = Field(min_length=1, max_length=64)


class VlsmRequest(Request):
    base_cidr: str = Field(min_length=1, max_length=64)
    requirements: list[dict[str, Any]] = Field(min_length=1, max_length=64)


class ExperimentConfigModel(Request):
    protocol: Literal["tcp", "udp"] = "tcp"
    bandwidth_mbps: float = Field(default=50.0, gt=0, le=10000)
    delay_ms: float = Field(default=10.0, ge=0, le=2000)
    loss_pct: float = Field(default=0.0, ge=0, le=90)
    jitter_ms: float = Field(default=0.0, ge=0, le=1000)
    duration_s: float = Field(default=2.0, gt=0, le=20)
    packet_size: int = Field(default=1200, ge=64, le=65000)
    offered_rate_mbps: float = Field(default=20.0, gt=0, le=10000)
    parallel: int = Field(default=1, ge=1, le=8)
    seed: int = Field(default=42, ge=0, lt=2**32)
    congestion_control: str | None = Field(default=None, max_length=20, pattern=r"^[A-Za-z0-9]+$")


class ExperimentRequest(Request):
    project_id: str
    name: str = Field(default="", max_length=160)
    provider: Literal["software", "linux"] = "software"
    trials: int = Field(default=3, ge=1, le=20)
    config: ExperimentConfigModel = Field(default_factory=ExperimentConfigModel)


class ExperimentCompareRequest(Request):
    experiment_ids: list[str] = Field(min_length=2, max_length=10)


class ExperimentSuiteRequest(Request):
    project_id: str
    name: Literal["tcp_vs_udp", "propagation_delay", "packet_loss", "bandwidth_congestion", "congestion_control"]
    provider: Literal["software", "linux"] = "software"
    trials: int = Field(default=3, ge=1, le=10)


class ConditionModel(Request):
    label: str = Field(min_length=1, max_length=60)
    config: ExperimentConfigModel = Field(default_factory=ExperimentConfigModel)


class ConditionDatasetRequest(Request):
    project_id: str
    name: str = Field(default="Network conditions", max_length=160)
    provider: Literal["software", "linux"] = "software"
    trials: int = Field(default=5, ge=2, le=20)
    conditions: list[ConditionModel] = Field(min_length=2, max_length=8)


# --------------------------------------------------- Data Communications Laboratory
class ShannonRequest(Request):
    bandwidth_hz: float = Field(gt=0, le=1e12)
    snr_db: float | None = Field(default=None, ge=-50, le=200)
    snr_ratio: float | None = Field(default=None, ge=0, le=1e20)


class NyquistRequest(Request):
    bandwidth_hz: float = Field(gt=0, le=1e12)
    levels: int = Field(ge=2, le=65536)


class DelayRequest(Request):
    packet_bits: float = Field(default=1000, ge=0, le=1e12)
    rate_bps: float = Field(default=1_000_000, gt=0, le=1e13)
    distance_m: float = Field(default=1000, ge=0, le=4e7)
    speed_mps: float = Field(default=2e8, gt=0, le=3e8)
    rtt_s: float = Field(default=0.02, ge=0, le=100)


class ErrorDetectRequest(Request):
    operation: Literal["parity", "checksum", "crc"]
    bits: str | None = Field(default=None, max_length=4096, pattern=r"^[01]*$")
    data_hex: str | None = Field(default=None, max_length=8192, pattern=r"^[0-9a-fA-F]*$")
    generator: str | None = Field(default=None, max_length=64, pattern=r"^[01]*$")
    parity_kind: Literal["even", "odd"] = "even"


class ArqRequest(Request):
    protocol: Literal["stop_and_wait", "go_back_n", "selective_repeat"]
    packets: int = Field(ge=1, le=200)
    window: int = Field(default=4, ge=1, le=64)
    t_frame: float = Field(default=1.0, gt=0, le=1000)
    t_prop: float = Field(default=2.0, ge=0, le=1000)
    timeout: float = Field(default=10.0, gt=0, le=100000)
    drop_data: list[int] = Field(default_factory=list, max_length=200)
    drop_ack: list[int] = Field(default_factory=list, max_length=200)


class CongestionRequest(Request):
    algorithm: Literal["tahoe", "reno", "cubic", "compare"]
    rounds: int = Field(default=20, ge=1, le=500)
    initial_ssthresh: float = Field(default=16, ge=1, le=100000)
    loss_events: dict[str, Literal["triple_dup", "timeout"]] = Field(default_factory=dict)


class NetTrainRequest(Request):
    dataset_id: str
    model_type: Literal["random_forest", "logistic_regression", "decision_tree", "isolation_forest"] = "random_forest"
    seed: int = Field(default=42, ge=0, lt=2**32)


class NetReportRequest(Request):
    project_id: str
    title: str | None = Field(default=None, max_length=200)
    capture_ids: list[str] | None = Field(default=None, max_length=20)
    experiment_ids: list[str] | None = Field(default=None, max_length=20)
    dataset_id: str | None = None
    model_type: Literal["random_forest", "logistic_regression", "decision_tree", "isolation_forest"] = "random_forest"
