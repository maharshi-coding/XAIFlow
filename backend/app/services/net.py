"""Service layer for XAIFlow Net: captures, topologies and experiments."""

from __future__ import annotations

from uuid import uuid4

from sqlalchemy.orm import Session

from app.artifacts.storage import storage
from app.core.errors import api_error
from app.models.entities import NetworkCapture, NetworkExperiment, NetworkTopology, Project
from app.net.datasets import SCENARIOS, write_scenario
from app.net.emulation import ExperimentConfig, available_providers, detect_capabilities
from app.net.experiments import build_condition_dataset, compare_trials, run_trials
from app.net.flows import extract_flows
from app.net.metrics import capture_metrics
from app.net.parse import CaptureFormatError, read_capture
from app.net.topology import (
    analyze_ipv4,
    analyze_ipv6,
    connectivity_matrix,
    link_failure_analysis,
    shortest_path,
    validate_topology,
    vlsm_allocate,
)
from app.services.common import get_record, serialize
from app.services.datasets import create_dataset_from_frame

_MAX_PACKETS = 200_000


# --------------------------------------------------------------------- captures
def _decode_capture(path, checksum) -> dict:
    verified = storage.verified(path, checksum)
    try:
        return read_capture(verified, max_frames=_MAX_PACKETS)
    except CaptureFormatError as exc:
        raise api_error(422, "INVALID_CAPTURE", str(exc)) from exc


def load_capture_packets(session: Session, capture_id: str) -> dict:
    capture = get_record(session, NetworkCapture, capture_id)
    return _decode_capture(capture.path, capture.checksum)


def import_capture(session: Session, project_id: str, filename: str, content: bytes) -> dict:
    get_record(session, Project, project_id)
    capture_id = str(uuid4())
    key = f"projects/{project_id}/captures/{capture_id}.pcap"
    storage.put(key, content)
    checksum = storage.checksum(key)
    try:
        decoded = read_capture(storage.resolve(key), max_frames=_MAX_PACKETS)
    except CaptureFormatError as exc:
        raise api_error(422, "INVALID_CAPTURE", str(exc)) from exc
    capture = NetworkCapture(
        id=capture_id,
        project_id=project_id,
        name=(filename or "capture.pcap")[:255],
        path=key,
        checksum=checksum,
        size_bytes=len(content),
        format=decoded["summary"].get("format", "pcap"),
        source="upload",
        packet_count=decoded["summary"]["packet_count"],
        summary=decoded["summary"],
    )
    session.add(capture)
    session.commit()
    return serialize(capture, exclude=("path",))


def generate_synthetic_capture(session, project_id, name, scenario, packets, seed) -> dict:
    get_record(session, Project, project_id)
    if scenario not in SCENARIOS:
        raise api_error(422, "UNKNOWN_SCENARIO", f"Scenario must be one of: {', '.join(SCENARIOS)}.")
    capture_id = str(uuid4())
    key = f"projects/{project_id}/captures/{capture_id}.pcap"
    path = storage.resolve(key)
    path.parent.mkdir(parents=True, exist_ok=True)
    label = write_scenario(path, scenario, int(packets), int(seed))
    checksum = storage.checksum(key)
    decoded = read_capture(path, max_frames=_MAX_PACKETS)
    capture = NetworkCapture(
        id=capture_id,
        project_id=project_id,
        name=(name or f"Synthetic {scenario}")[:255],
        path=key,
        checksum=checksum,
        size_bytes=path.stat().st_size,
        format="pcap",
        source="synthetic",
        label=label,
        packet_count=decoded["summary"]["packet_count"],
        summary={**decoded["summary"], "synthetic": True, "scenario": scenario, "seed": int(seed)},
    )
    session.add(capture)
    session.commit()
    return serialize(capture, exclude=("path",))


def capture_detail(session, capture_id) -> dict:
    capture = get_record(session, NetworkCapture, capture_id)
    return serialize(capture, exclude=("path",))


def capture_packets(session, capture_id, offset=0, limit=100) -> dict:
    capture = get_record(session, NetworkCapture, capture_id)
    decoded = _decode_capture(capture.path, capture.checksum)
    packets = decoded["packets"]
    offset = max(0, int(offset))
    limit = max(1, min(int(limit), 500))
    return {
        "total": len(packets),
        "offset": offset,
        "limit": limit,
        "summary": decoded["summary"],
        "packets": packets[offset : offset + limit],
    }


def capture_flows(session, capture_id) -> dict:
    capture = get_record(session, NetworkCapture, capture_id)
    decoded = _decode_capture(capture.path, capture.checksum)
    flows = extract_flows(decoded["packets"])
    return {"capture_id": capture_id, "flow_count": len(flows), "flows": flows}


def capture_performance(session, capture_id, buckets=30) -> dict:
    capture = get_record(session, NetworkCapture, capture_id)
    decoded = _decode_capture(capture.path, capture.checksum)
    flows = extract_flows(decoded["packets"])
    return capture_metrics(decoded["packets"], flows, buckets=int(buckets))


def delete_capture(session, capture_id) -> None:
    capture = get_record(session, NetworkCapture, capture_id)
    session.delete(capture)
    session.commit()


# ------------------------------------------------------------- live capture (WSL)
_CAPTURE_FILTERS = {
    "all": "",
    "tcp": "tcp",
    "udp": "udp",
    "icmp": "icmp",
    "dns": "udp port 53 or tcp port 53",
    "web": "tcp port 80 or tcp port 443",
}


def live_capture_status() -> dict:
    """Report whether authorized live capture via WSL tshark is available."""
    import shutil
    import subprocess

    wsl = shutil.which("wsl") or shutil.which("wsl.exe")
    tshark = False
    if wsl:
        try:
            out = subprocess.run([wsl, "--", "bash", "-lc", "command -v tshark"], capture_output=True, text=True, timeout=12, errors="ignore")
            tshark = out.returncode == 0 and bool(out.stdout.strip())
        except (OSError, subprocess.SubprocessError):
            tshark = False
    return {
        "available": bool(wsl) and tshark,
        "method": "WSL2 tshark",
        "note": "Captures the WSL2 virtual interface (authorized local capture). Capturing Windows-host NICs needs Npcap on Windows.",
        "filters": list(_CAPTURE_FILTERS),
    }


def run_live_capture(session, project_id, duration=5, preset="all", interface=None, probe=True, name=None) -> dict:
    import os
    import re
    import subprocess
    import tempfile
    from uuid import uuid4

    from app.net.emulation.linux import _to_wsl_path, _wsl

    get_record(session, Project, project_id)
    if not live_capture_status()["available"]:
        raise api_error(409, "LIVE_CAPTURE_UNAVAILABLE", "Live capture needs WSL2 + tshark. Offline PCAP analysis is unaffected.")
    if preset not in _CAPTURE_FILTERS:
        raise api_error(422, "INVALID_FILTER", f"Filter must be one of: {', '.join(_CAPTURE_FILTERS)}.")
    duration = max(1, min(int(duration), 30))
    if interface and not re.fullmatch(r"[A-Za-z0-9_.-]{1,20}", interface):
        raise api_error(422, "INVALID_INTERFACE", "Interface name is invalid.")
    capture_id = str(uuid4())
    key = f"projects/{project_id}/captures/{capture_id}.pcap"
    path = storage.resolve(key)
    path.parent.mkdir(parents=True, exist_ok=True)
    bpf = _CAPTURE_FILTERS[preset]
    filter_flag = f'-f "{bpf}"' if bpf else ""
    iface_line = f'IFACE="{interface}"' if interface else "IFACE=$(ip route get 8.8.8.8 2>/dev/null | grep -oP 'dev \\K\\S+' | head -1)"
    probe_block = (
        "( sleep 1; ping -c 3 8.8.8.8 >/dev/null 2>&1; "
        "python3 -c \"import socket,struct;q=struct.pack('!HHHHHH',1,256,1,0,0,0)+b'\\x07example\\x03com\\x00'+struct.pack('!HH',1,1);"
        "s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM);s.settimeout(2);s.sendto(q,('8.8.8.8',53))\" >/dev/null 2>&1; "
        "curl -s --max-time 4 http://example.com -o /dev/null 2>/dev/null ) &"
        if probe else ""
    )
    script = f"""#!/usr/bin/env bash
{iface_line}
{probe_block}
sudo timeout {duration + 5} tshark -i "$IFACE" -w "{_to_wsl_path(str(path))}" -a duration:{duration} {filter_flag} >/dev/null 2>&1 || true
sudo chmod 644 "{_to_wsl_path(str(path))}" 2>/dev/null || true
echo "IFACE=$IFACE"
"""
    try:
        with tempfile.NamedTemporaryFile("w", suffix=".sh", delete=False, newline="\n") as handle:
            handle.write(script)
            script_path = handle.name
        subprocess.run([_wsl(), "--", "bash", _to_wsl_path(script_path)], capture_output=True, text=True, timeout=duration + 30, errors="ignore")
        os.unlink(script_path)
    except (OSError, subprocess.SubprocessError) as exc:
        raise api_error(500, "CAPTURE_FAILED", f"Live capture failed: {exc}") from exc
    if not path.is_file() or path.stat().st_size < 24:
        raise api_error(409, "CAPTURE_EMPTY", "No packets were captured on the interface in the capture window.")
    decoded = read_capture(path, max_frames=_MAX_PACKETS)
    capture = NetworkCapture(
        id=capture_id,
        project_id=project_id,
        name=(name or f"Live capture ({preset})")[:255],
        path=key,
        checksum=storage.checksum(key),
        size_bytes=path.stat().st_size,
        format="pcap",
        source="live",
        packet_count=decoded["summary"]["packet_count"],
        summary={**decoded["summary"], "live": True, "filter": preset},
    )
    session.add(capture)
    session.commit()
    return serialize(capture, exclude=("path",))


# ------------------------------------------------------------------- topologies
def save_topology(session, project_id, name, description, definition) -> dict:
    get_record(session, Project, project_id)
    validation = validate_topology(definition)
    topology = NetworkTopology(
        project_id=project_id, name=name, description=description or "", definition=definition, validation=validation
    )
    session.add(topology)
    session.commit()
    return serialize(topology)


def update_topology(session, topology_id, updates) -> dict:
    topology = get_record(session, NetworkTopology, topology_id)
    for key, value in updates.items():
        setattr(topology, key, value)
    if "definition" in updates:
        topology.validation = validate_topology(topology.definition)
    session.commit()
    return serialize(topology)


def delete_topology(session, topology_id) -> None:
    topology = get_record(session, NetworkTopology, topology_id)
    session.delete(topology)
    session.commit()


def topology_route(session, topology_id, source, target, weight) -> dict:
    topology = get_record(session, NetworkTopology, topology_id)
    return shortest_path(topology.definition, source, target, weight=weight)


def topology_connectivity(session, topology_id) -> dict:
    topology = get_record(session, NetworkTopology, topology_id)
    return connectivity_matrix(topology.definition)


def topology_link_failure(session, topology_id, source, target, link_id) -> dict:
    topology = get_record(session, NetworkTopology, topology_id)
    return link_failure_analysis(topology.definition, source, target, link_id)


def subnet_analysis(cidr: str) -> dict:
    try:
        return analyze_ipv4(cidr) if ":" not in cidr else analyze_ipv6(cidr)
    except ValueError as exc:
        raise api_error(422, "INVALID_CIDR", str(exc)) from exc


def vlsm(base_cidr: str, requirements: list[dict]) -> dict:
    try:
        return vlsm_allocate(base_cidr, requirements)
    except ValueError as exc:
        raise api_error(422, "INVALID_VLSM", str(exc)) from exc


# ------------------------------------------------------------------ experiments
def run_experiment(session, project_id, name, config_dict, provider, trials) -> dict:
    get_record(session, Project, project_id)
    try:
        config = ExperimentConfig(**config_dict)
        config.validate()
    except (TypeError, ValueError) as exc:
        raise api_error(422, "INVALID_EXPERIMENT", str(exc)) from exc
    outcome = run_trials(config, trials=trials, provider=provider)
    experiment = NetworkExperiment(
        project_id=project_id,
        name=name or f"{config.protocol.upper()} {config.bandwidth_mbps}Mbps/{config.delay_ms}ms/{config.loss_pct}%",
        protocol=config.protocol,
        provider=outcome["provider"],
        config=config.as_dict(),
        trials=outcome["trials"],
        statistics=outcome["statistics"],
        status="completed",
    )
    session.add(experiment)
    session.commit()
    return serialize(experiment)


def run_experiment_suite(session, project_id, name, provider="software", trials=3) -> dict:
    """Run a predefined research experiment (A–E) as a parameter sweep, persisting each variant."""
    from app.net.experiments import EXPERIMENT_SUITE, compare_trials, run_trials

    get_record(session, Project, project_id)
    suite = EXPERIMENT_SUITE.get(name)
    if not suite:
        raise api_error(422, "UNKNOWN_SUITE", f"Unknown experiment. Choose from: {', '.join(EXPERIMENT_SUITE)}.")
    if suite.get("requires") == "linux":
        from app.net.emulation import available_providers

        if provider != "linux" or not available_providers().get("linux"):
            raise api_error(409, "LINUX_REQUIRED", f"{suite['title']} requires the operational Linux provider.")
    variants = []
    for variant in suite["variants"]:
        try:
            config = ExperimentConfig(**{**ExperimentConfig().as_dict(), **variant["config"]})
            config.validate()
        except (TypeError, ValueError) as exc:
            raise api_error(422, "INVALID_VARIANT", str(exc)) from exc
        outcome = run_trials(config, trials=trials, provider=provider)
        experiment = NetworkExperiment(
            project_id=project_id,
            name=f"{suite['title']} — {variant['label']}",
            protocol=config.protocol,
            provider=outcome["provider"],
            label=variant["label"],
            config=config.as_dict(),
            trials=outcome["trials"],
            statistics=outcome["statistics"],
        )
        session.add(experiment)
        session.flush()
        variants.append(
            {"label": variant["label"], "experiment_id": experiment.id, "config": config.as_dict(), "statistics": outcome["statistics"]}
        )
    session.commit()
    comparison = compare_trials([{"label": v["label"], "config": v["config"], "statistics": v["statistics"]} for v in variants])
    return {"suite": name, "title": suite["title"], "description": suite["description"], "variants": variants, "comparison": comparison}


def run_routing_experiment(session, project_id, topology_id, source, target, link_id, name=None) -> dict:
    """Experiment F — routing/link-failure: baseline path, fail a link, recompute, persist."""
    get_record(session, Project, project_id)
    analysis = topology_link_failure(session, topology_id, source, target, link_id)
    before, after = analysis["before"], analysis["after"]
    statistics = {
        "before_hops": {"mean": before.get("hops")} if before.get("hops") is not None else None,
        "before_delay_ms": {"mean": before.get("total_delay_ms")} if before.get("total_delay_ms") is not None else None,
        "after_hops": {"mean": after.get("hops")} if after.get("hops") is not None else None,
        "after_delay_ms": {"mean": after.get("total_delay_ms")} if after.get("total_delay_ms") is not None else None,
        "path_changed": {"mean": int(analysis["path_changed"])},
        "still_reachable": {"mean": int(analysis["still_reachable"])},
    }
    experiment = NetworkExperiment(
        project_id=project_id,
        name=name or f"Link failure {source}->{target} (drop {link_id})",
        protocol="routing",
        provider="graph_algorithm",
        label="link_failure",
        config={"topology_id": topology_id, "source": source, "target": target, "link_id": link_id},
        trials=[analysis],
        statistics={k: v for k, v in statistics.items() if v is not None},
    )
    session.add(experiment)
    session.commit()
    return {**serialize(experiment), "analysis": analysis}


def list_experiments(session, project_id) -> list[dict]:
    from app.services.common import list_records

    return [serialize(item) for item in list_records(session, NetworkExperiment, project_id)]


def experiment_detail(session, experiment_id) -> dict:
    return serialize(get_record(session, NetworkExperiment, experiment_id))


def compare_experiments(session, experiment_ids) -> dict:
    experiments = []
    for experiment_id in experiment_ids:
        record = get_record(session, NetworkExperiment, experiment_id)
        experiments.append(
            {"label": record.name, "config": record.config, "statistics": record.statistics}
        )
    return compare_trials(experiments)


def train_network_intelligence(session, dataset_id, model_type="random_forest", seed=42) -> dict:
    """Train + explain a network-condition classifier on a stored dataset (reuses ML/XAI)."""
    from app.models.entities import Dataset
    from app.net.ml import train_network_classifier
    from app.services.datasets import read_dataset

    dataset = get_record(session, Dataset, dataset_id)
    if not dataset.target_column:
        raise api_error(422, "NO_TARGET", "Select a target column on the dataset before training.")
    frame = read_dataset(dataset)
    session_column = "session" if "session" in frame.columns else None
    try:
        result = train_network_classifier(
            frame, dataset.target_column, model_type=model_type, session_column=session_column, seed=int(seed)
        )
    except ValueError as exc:
        raise api_error(422, "TRAINING_FAILED", str(exc)) from exc
    result["dataset"] = {"id": dataset.id, "name": dataset.name, "rows": dataset.row_count}
    return result


def build_experiment_dataset(session, project_id, name, conditions, trials, provider) -> dict:
    get_record(session, Project, project_id)
    if len(conditions) < 2:
        raise api_error(422, "INSUFFICIENT_CONDITIONS", "Provide at least two labelled conditions for classification.")
    frame = build_condition_dataset(conditions, trials=trials, provider=provider)
    if frame.empty or frame["condition"].nunique() < 2:
        raise api_error(422, "DATASET_BUILD_FAILED", "The experiments did not yield at least two usable classes.")
    dataset = create_dataset_from_frame(session, project_id, name or "Network conditions", frame, "condition")
    return {**serialize(dataset, exclude=("path",)), "classes": sorted(frame["condition"].unique().tolist())}


# --------------------------------------------------------------------- reports
def generate_report(session, project_id, title=None, capture_ids=None, experiment_ids=None, dataset_id=None, model_type="random_forest") -> dict:
    """Assemble a reproducible PDF research report from saved networking artifacts."""
    from datetime import datetime, timezone
    from uuid import uuid4

    from app.models.entities import Artifact, NetworkCapture, NetworkExperiment
    from app.net.reports import build_report_pdf
    from app.services.common import list_records
    from app.services.execution import environment_snapshot

    project = get_record(session, Project, project_id)
    capture_records = (
        [get_record(session, NetworkCapture, cid) for cid in capture_ids]
        if capture_ids else list_records(session, NetworkCapture, project_id, 5)
    )
    captures = []
    for capture in capture_records:
        performance = capture_performance(session, capture.id)
        captures.append({
            "name": capture.name,
            "summary": capture.summary,
            "flow_count": performance.get("flow_count"),
            "metrics": performance.get("metrics", {}),
        })
    experiment_records = (
        [get_record(session, NetworkExperiment, eid) for eid in experiment_ids]
        if experiment_ids else list_records(session, NetworkExperiment, project_id, 10)
    )
    experiments = [serialize(exp) for exp in experiment_records]
    intelligence = train_network_intelligence(session, dataset_id, model_type) if dataset_id else None

    report = {
        "title": title or f"XAIFlow Net — {project.name} Research Report",
        "project": project.name,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "environment": {**environment_snapshot().get("packages", {}), "python": environment_snapshot().get("python")},
        "captures": captures,
        "experiments": experiments,
        "intelligence": intelligence,
        "limitations": [
            "Windows-host live capture requires Npcap and is unavailable here; offline analysis is unaffected.",
            "Software-emulator figures are application-level; kernel-level figures come from the Linux (netem) provider.",
        ],
    }
    report_id = str(uuid4())
    key = f"projects/{project_id}/reports/{report_id}.pdf"
    path = storage.resolve(key)
    path.parent.mkdir(parents=True, exist_ok=True)
    build_report_pdf(str(path), report)
    artifact = Artifact(
        project_id=project_id, run_id=None, kind="report",
        name=f"{project.name}-net-report.pdf", path=key,
        checksum=storage.checksum(key), size_bytes=path.stat().st_size,
    )
    session.add(artifact)
    session.commit()
    return {
        "artifact_id": artifact.id,
        "name": artifact.name,
        "download_url": f"/api/v1/artifacts/{artifact.id}/download",
        "size_bytes": artifact.size_bytes,
        "included": {"captures": len(captures), "experiments": len(experiments), "intelligence": bool(intelligence)},
    }


# ----------------------------------------------------------------- capabilities
def capabilities() -> dict:
    from app.net.emulation.linux import _CAPABILITY_CACHE, _iperf3_present

    linux = {
        "wsl": bool(__import__("shutil").which("wsl") or __import__("shutil").which("wsl.exe")),
        "iperf3_installed": _iperf3_present(),
        "operationally_verified": (_CAPABILITY_CACHE or {}).get("operational"),
        "verification_detail": (_CAPABILITY_CACHE or {}).get("detail"),
        "cc_algorithms": (_CAPABILITY_CACHE or {}).get("cc_algorithms", []),
    }
    return {"capabilities": detect_capabilities(), "providers": available_providers(), "linux": linux}


def verify_linux() -> dict:
    """Run a real netem+iperf3 probe in an isolated namespace to prove operational capability."""
    from app.net.emulation.linux import probe_operational

    return probe_operational()
