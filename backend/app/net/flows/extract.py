"""Deterministic bidirectional flow extraction and feature computation."""

from __future__ import annotations

import math
from typing import Any

from app.net.provenance import DERIVED, UNAVAILABLE, Evidence, unavailable
from .features import FEATURE_BY_ID, FEATURE_IDS


def _canonical_key(packet: dict[str, Any]) -> tuple | None:
    src, dst = packet.get("source"), packet.get("destination")
    transport = packet.get("transport")
    if not src or not dst or transport not in {"tcp", "udp", "icmp", "icmpv6"}:
        return None
    sport = packet.get("src_port") or 0
    dport = packet.get("dst_port") or 0
    forward = (src, sport)
    backward = (dst, dport)
    if forward <= backward:
        return (src, sport, dst, dport, transport)
    return (dst, dport, src, sport, transport)


def _pstdev(values: list[float]) -> float:
    if len(values) < 2:
        return 0.0
    mean = sum(values) / len(values)
    return math.sqrt(sum((value - mean) ** 2 for value in values) / len(values))


def extract_flows(packets: list[dict[str, Any]], expiration: float = 120.0) -> list[dict[str, Any]]:
    """Group packets into bidirectional flows and compute per-flow features.

    ``expiration`` bounds idle time within a flow: a gap longer than this starts
    a new flow instance for the same five-tuple, matching conventional flow
    timeout behaviour.
    """
    buckets: dict[tuple, list[dict[str, Any]]] = {}
    order: list[tuple] = []
    for packet in sorted(packets, key=lambda item: (item["timestamp"], item["number"])):
        key = _canonical_key(packet)
        if key is None:
            continue
        existing = buckets.get(key)
        if existing and packet["timestamp"] - existing[-1]["timestamp"] > expiration:
            # idle timeout -> treat as a fresh flow instance under a tagged key
            key = (*key, existing[-1]["timestamp"])
            existing = buckets.get(key)
        if existing is None:
            buckets[key] = [packet]
            order.append(key)
        else:
            existing.append(packet)
    return [_build_flow(index, key, packets) for index, key in enumerate(order) for packets in [buckets[key]]]


def _build_flow(index: int, key: tuple, packets: list[dict[str, Any]]) -> dict[str, Any]:
    src_ip, src_port, dst_ip, dst_port, transport = key[0], key[1], key[2], key[3], key[4]
    first = packets[0]
    forward_endpoint = (first["source"], first.get("src_port") or 0)
    sizes = [packet["length"] for packet in packets]
    timestamps = [packet["timestamp"] for packet in packets]
    fwd_packets = [p for p in packets if (p["source"], p.get("src_port") or 0) == forward_endpoint]
    bwd_packets = [p for p in packets if (p["source"], p.get("src_port") or 0) != forward_endpoint]
    duration = max(timestamps) - min(timestamps)
    iats = [timestamps[i] - timestamps[i - 1] for i in range(1, len(timestamps))]

    values: dict[str, Any] = {}
    evidence: dict[str, Evidence] = {}

    def record(fid: str, value, provenance=None, note="") -> None:
        meta = FEATURE_BY_ID[fid]
        values[fid] = value
        evidence[fid] = Evidence(
            value=value,
            provenance=(provenance or meta["provenance"]) if value is not None else UNAVAILABLE,
            unit=meta["unit"],
            method=meta["method"],
            note=note or (meta["limitations"] if value is not None else meta["missing_policy"]),
        )

    record("flow_duration", round(duration, 9))
    record("fwd_packets", len(fwd_packets))
    record("bwd_packets", len(bwd_packets))
    record("total_bytes", sum(sizes))
    record("fwd_bytes", sum(p["length"] for p in fwd_packets))
    record("bwd_bytes", sum(p["length"] for p in bwd_packets))
    record("avg_packet_size", round(sum(sizes) / len(sizes), 4))
    record("min_packet_size", min(sizes))
    record("max_packet_size", max(sizes))
    record("std_packet_size", round(_pstdev(sizes), 6))

    if duration > 0:
        record("packets_per_second", round(len(packets) / duration, 6))
        record("bytes_per_second", round(sum(sizes) / duration, 6))
    else:
        values["packets_per_second"] = None
        values["bytes_per_second"] = None
        evidence["packets_per_second"] = unavailable("Zero-duration flow; rate undefined.", "packets/s")
        evidence["bytes_per_second"] = unavailable("Zero-duration flow; rate undefined.", "bytes/s")

    if iats:
        record("mean_iat", round(sum(iats) / len(iats), 9))
    else:
        values["mean_iat"] = None
        evidence["mean_iat"] = unavailable("Single-packet flow; no inter-arrival interval.", "seconds")
    if len(iats) >= 2:
        record("std_iat", round(_pstdev(iats), 9))
    else:
        values["std_iat"] = None
        evidence["std_iat"] = unavailable("Fewer than three packets; variation undefined.", "seconds")

    syn = ack = fin = rst = 0
    seen_segments: set[tuple] = set()
    retransmissions = 0
    for packet in packets:
        flags = packet.get("tcp_flags") or {}
        syn += int(bool(flags.get("SYN")))
        ack += int(bool(flags.get("ACK")))
        fin += int(bool(flags.get("FIN")))
        rst += int(bool(flags.get("RST")))
        payload_len = packet.get("payload_length") or 0
        if transport == "tcp" and payload_len > 0:
            direction = (packet["source"], packet.get("src_port") or 0) == forward_endpoint
            signature = (direction, packet.get("tcp_seq"), payload_len)
            if signature in seen_segments:
                retransmissions += 1
            else:
                seen_segments.add(signature)
    record("tcp_syn_count", syn)
    record("tcp_ack_count", ack)
    record("tcp_fin_count", fin)
    record("tcp_rst_count", rst)
    record("retransmission_count", retransmissions)

    fwd_bytes, bwd_bytes = values["fwd_bytes"], values["bwd_bytes"]
    if bwd_bytes > 0:
        record("fwd_bwd_ratio", round(fwd_bytes / bwd_bytes, 6))
    else:
        values["fwd_bwd_ratio"] = None
        evidence["fwd_bwd_ratio"] = unavailable("No backward bytes observed.", "ratio")

    rtt, establish = _handshake_timing(packets, forward_endpoint, transport)
    if rtt is not None:
        record("observed_rtt", round(rtt, 9), DERIVED, "Handshake SYN->SYN-ACK, single sample.")
    else:
        values["observed_rtt"] = None
        evidence["observed_rtt"] = unavailable("No complete TCP handshake observed.", "seconds")
    if establish is not None:
        record("connection_establishment", round(establish, 9), DERIVED, "SYN to handshake ACK.")
    else:
        values["connection_establishment"] = None
        evidence["connection_establishment"] = unavailable("No complete TCP handshake observed.", "seconds")

    protocol = max(((p["protocol"], 1) for p in packets), key=lambda item: item[1])[0]
    return {
        "index": index,
        "src_ip": src_ip,
        "src_port": src_port,
        "dst_ip": dst_ip,
        "dst_port": dst_port,
        "transport": transport,
        "protocol": protocol,
        "packet_count": len(packets),
        "start_time": min(timestamps),
        "end_time": max(timestamps),
        "features": {fid: values.get(fid) for fid in FEATURE_IDS},
        "evidence": {fid: evidence[fid].as_dict() for fid in FEATURE_IDS},
    }


def _handshake_timing(packets, forward_endpoint, transport):
    if transport != "tcp":
        return None, None
    syn_time = synack_time = None
    for packet in packets:
        flags = packet.get("tcp_flags") or {}
        direction_forward = (packet["source"], packet.get("src_port") or 0) == forward_endpoint
        if flags.get("SYN") and not flags.get("ACK") and direction_forward and syn_time is None:
            syn_time = packet["timestamp"]
        elif flags.get("SYN") and flags.get("ACK") and not direction_forward and synack_time is None:
            synack_time = packet["timestamp"]
        elif flags.get("ACK") and direction_forward and syn_time is not None and synack_time is not None:
            return synack_time - syn_time, packet["timestamp"] - syn_time
    if syn_time is not None and synack_time is not None:
        return synack_time - syn_time, None
    return None, None
