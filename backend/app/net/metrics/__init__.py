"""Deterministic capture-level network-performance metrics.

Every figure is accompanied by provenance and an explicit statement of its
measurement window and limitations.  Metrics that cannot be honestly derived
from a single-point capture (for example end-to-end UDP packet loss without
sequence information) are reported as ``unavailable`` rather than invented.
"""

from __future__ import annotations

import math
from typing import Any

from app.net.provenance import DERIVED, Evidence, unavailable


def _median(values: list[float]) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    mid = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[mid]
    return (ordered[mid - 1] + ordered[mid]) / 2


def _pstdev(values: list[float]) -> float:
    if len(values) < 2:
        return 0.0
    mean = sum(values) / len(values)
    return math.sqrt(sum((value - mean) ** 2 for value in values) / len(values))


def capture_metrics(packets: list[dict[str, Any]], flows: list[dict[str, Any]], buckets: int = 30) -> dict[str, Any]:
    """Aggregate capture-wide performance indicators with provenance."""
    timestamps = [packet["timestamp"] for packet in packets if packet["timestamp"]]
    total_bytes = sum(packet["length"] for packet in packets)
    duration = (max(timestamps) - min(timestamps)) if len(timestamps) > 1 else 0.0

    evidence: dict[str, Any] = {}

    def add(key: str, value, unit: str, method: str, note: str = "", provenance: str = DERIVED) -> None:
        evidence[key] = Evidence(value=value, provenance=provenance, unit=unit, method=method, note=note).as_dict()

    if duration > 0:
        add("throughput_bps", round(total_bytes * 8 / duration, 3), "bits/s",
            "total on-wire bits / capture duration", "Aggregate observed throughput at the capture point.")
    else:
        evidence["throughput_bps"] = unavailable("Capture spans no measurable time window.", "bits/s").as_dict()

    rtts = [f["features"]["observed_rtt"] for f in flows if f["features"].get("observed_rtt") is not None]
    if rtts:
        add("mean_rtt", round(sum(rtts) / len(rtts), 9), "seconds",
            "mean of per-flow handshake RTT samples", f"{len(rtts)} TCP handshake sample(s).")
        add("median_rtt", round(_median(rtts), 9), "seconds", "median of handshake RTT samples")
    else:
        evidence["mean_rtt"] = unavailable("No TCP handshake RTT samples in this capture.", "seconds").as_dict()

    # Inter-arrival jitter (RFC 3550 spirit): mean absolute change in IAT per flow.
    jitter_samples: list[float] = []
    for flow in flows:
        iat = flow["features"].get("std_iat")
        if iat is not None:
            jitter_samples.append(iat)
    if jitter_samples:
        add("mean_jitter", round(sum(jitter_samples) / len(jitter_samples), 9), "seconds",
            "mean of per-flow inter-arrival time variation",
            "Inter-arrival jitter observed at the capture point; not end-to-end one-way jitter.")
    else:
        evidence["mean_jitter"] = unavailable("Insufficient multi-packet flows for jitter.", "seconds").as_dict()

    retransmissions = sum(f["features"].get("retransmission_count") or 0 for f in flows)
    tcp_packets = sum(1 for p in packets if p.get("transport") == "tcp")
    if tcp_packets:
        add("tcp_retransmission_rate", round(retransmissions / tcp_packets, 6), "fraction",
            "observed retransmitted TCP segments / TCP packets",
            "Heuristic proxy for loss/congestion, not a direct packet-loss measurement.")
    else:
        evidence["tcp_retransmission_rate"] = unavailable("No TCP packets observed.", "fraction").as_dict()

    # Honest statement of what a single-point capture cannot measure.
    evidence["udp_packet_loss"] = unavailable(
        "End-to-end UDP packet loss cannot be derived from a single-point capture without "
        "application sequence numbers and corresponding sender/receiver measurements.",
        "fraction",
    ).as_dict()

    handshakes = sum(1 for f in flows if f["features"].get("observed_rtt") is not None)
    tcp_flows = sum(1 for f in flows if f["transport"] == "tcp")
    if tcp_flows:
        add("handshake_completion_rate", round(handshakes / tcp_flows, 4), "fraction",
            "flows with an observed complete handshake / TCP flows",
            "Reflects handshakes visible at the capture point.")
    else:
        evidence["handshake_completion_rate"] = unavailable("No TCP flows observed.", "fraction").as_dict()

    timeline = _throughput_timeline(packets, buckets)
    return {
        "packet_count": len(packets),
        "flow_count": len(flows),
        "total_bytes": total_bytes,
        "duration": round(duration, 6),
        "metrics": evidence,
        "throughput_timeline": timeline,
    }


def _throughput_timeline(packets: list[dict[str, Any]], buckets: int) -> list[dict[str, Any]]:
    timestamps = [packet["timestamp"] for packet in packets if packet["timestamp"]]
    if len(timestamps) < 2:
        return []
    start, end = min(timestamps), max(timestamps)
    span = end - start
    if span <= 0:
        return []
    width = span / buckets
    totals = [0] * buckets
    for packet in packets:
        if not packet["timestamp"]:
            continue
        slot = min(buckets - 1, int((packet["timestamp"] - start) / width))
        totals[slot] += packet["length"]
    return [
        {"t": round(index * width, 4), "bytes": totals[index], "bits_per_second": round(totals[index] * 8 / width, 2)}
        for index in range(buckets)
    ]
