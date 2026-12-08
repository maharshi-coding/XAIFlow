"""Typed artifacts and execution context passed between networking nodes."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class PacketContext:
    """A decoded packet collection flowing between network nodes."""

    source_id: str
    packets: list[dict[str, Any]]
    summary: dict[str, Any] = field(default_factory=dict)
    label: str | None = None


@dataclass
class FlowContext:
    """Extracted bidirectional flows with per-flow features and provenance."""

    source_id: str
    flows: list[dict[str, Any]]
    label: str | None = None


@dataclass
class ReportContext:
    """A structured, provenance-tagged report payload."""

    title: str
    sections: list[dict[str, Any]] = field(default_factory=list)
    payload: dict[str, Any] = field(default_factory=dict)


@dataclass
class DatasetContext:
    """Reference to a persisted flow-feature dataset created for the ML workspace."""

    dataset_id: str
    name: str
    rows: int
    columns: list[str]


@dataclass
class NetExecutionContext:
    """Shared services available to every networking node during a run."""

    artifact_dir: Path
    on_log: object
    capture_resolver: object = None  # (capture_id) -> {"packets": [...], "summary": {...}}
    dataset_sink: object = None  # (name, frame, target) -> dataset_id
    artifacts: list[dict] = field(default_factory=list)
    datasets: list[dict] = field(default_factory=list)

    def artifact(self, path, kind, name=None):
        item = {"path": str(path), "kind": kind, "name": name or Path(path).name}
        self.artifacts.append(item)
        return item
