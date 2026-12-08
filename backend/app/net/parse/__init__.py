"""Public packet-analysis API: read a capture into decoded packets + summary."""

from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Any

from .decode import decode_frame
from .pcap import CaptureFormatError, detect_format, read_frames

__all__ = ["CaptureFormatError", "detect_format", "read_capture", "summarize_packets"]


def read_capture(path: str | Path, max_frames: int = 200_000) -> dict[str, Any]:
    """Parse a pcap/pcapng file into decoded packets plus an analysis summary."""
    fmt = detect_format(path)
    packets: list[dict[str, Any]] = []
    base_time: float | None = None
    for index, frame in enumerate(read_frames(path, max_frames), start=1):
        if base_time is None:
            base_time = frame.timestamp
        packets.append(decode_frame(frame, index, base_time))
    summary = summarize_packets(packets)
    summary["format"] = fmt
    return {"packets": packets, "summary": summary}


def summarize_packets(packets: list[dict[str, Any]]) -> dict[str, Any]:
    """Derive deterministic protocol statistics from decoded packets."""
    if not packets:
        return {
            "packet_count": 0,
            "protocol_distribution": {},
            "transport_distribution": {},
            "total_bytes": 0,
            "capture_duration": 0.0,
            "endpoints": [],
            "conversations": 0,
        }
    protocols = Counter(packet["protocol"] for packet in packets)
    transports = Counter(packet["transport"] for packet in packets if packet.get("transport"))
    endpoints = Counter()
    pairs = set()
    total_bytes = 0
    timestamps = []
    for packet in packets:
        total_bytes += packet["length"]
        if packet["timestamp"]:
            timestamps.append(packet["timestamp"])
        src, dst = packet.get("source"), packet.get("destination")
        if src:
            endpoints[src] += 1
        if dst:
            endpoints[dst] += 1
        if src and dst:
            pairs.add(frozenset((src, dst)))
    duration = (max(timestamps) - min(timestamps)) if len(timestamps) > 1 else 0.0
    top_endpoints = [{"address": address, "packets": count} for address, count in endpoints.most_common(15)]
    return {
        "packet_count": len(packets),
        "protocol_distribution": dict(protocols.most_common()),
        "transport_distribution": dict(transports.most_common()),
        "total_bytes": total_bytes,
        "capture_duration": round(duration, 6),
        "average_packet_size": round(total_bytes / len(packets), 2),
        "endpoints": top_endpoints,
        "conversations": len(pairs),
        "time_start": min(timestamps) if timestamps else None,
        "time_end": max(timestamps) if timestamps else None,
    }
