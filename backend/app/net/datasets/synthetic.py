"""Deterministic synthetic capture generator for demos and tests.

Captures produced here are **synthetic** and are always surfaced as such.  They
craft genuine, well-formed frame bytes so the real decoder and flow extractor run
against them exactly as they would against a real capture; only the traffic
itself is simulated, under a named, reproducible condition.
"""

from __future__ import annotations

import random

from app.net.parse import synth

SCENARIOS = {
    "normal": {"rtt": 0.005, "jitter": 0.001, "loss": 0.0, "label": "normal"},
    "high_latency": {"rtt": 0.150, "jitter": 0.020, "loss": 0.0, "label": "high_latency"},
    "packet_loss": {"rtt": 0.030, "jitter": 0.010, "loss": 0.15, "label": "packet_loss"},
    "congested": {"rtt": 0.080, "jitter": 0.040, "loss": 0.08, "label": "congested"},
    "mixed": {"rtt": 0.020, "jitter": 0.010, "loss": 0.03, "label": "mixed"},
}


def _client_frame(client, server, segment):
    return synth.ethernet("02:00:00:00:00:02", "02:00:00:00:00:01", 0x0800, synth.ipv4(client, server, 6, segment))


def _server_frame(client, server, segment):
    return synth.ethernet("02:00:00:00:00:01", "02:00:00:00:00:02", 0x0800, synth.ipv4(server, client, 6, segment))


def generate_scenario_frames(scenario: str, packet_budget: int, seed: int) -> tuple[list[tuple[float, bytes]], str]:
    """Return (frames, label) for a named scenario, reproducible from the seed."""
    config = SCENARIOS.get(scenario, SCENARIOS["mixed"])
    rng = random.Random(seed)
    frames: list[tuple[float, bytes]] = []
    now = 1_700_000_000.0
    flow_count = max(1, packet_budget // 20)
    for flow_index in range(flow_count):
        client = f"10.0.{flow_index // 254}.{10 + flow_index % 240}"
        server = "10.0.255.1"
        sport = 49152 + rng.randint(0, 16000)
        seq = rng.randint(1000, 90000)
        rtt = max(0.0005, rng.gauss(config["rtt"], config["jitter"]))
        t = now + flow_index * 0.5
        frames.append((t, _client_frame(client, server, synth.tcp(sport, 80, seq, 0, 0x02))))  # SYN
        frames.append((t + rtt, _server_frame(client, server, synth.tcp(80, sport, seq + 5000, seq + 1, 0x12))))
        frames.append((t + rtt * 1.5, _client_frame(client, server, synth.tcp(sport, 80, seq + 1, seq + 5001, 0x10))))
        payload = b"GET /index.html HTTP/1.1\r\nHost: demo\r\n\r\n"
        data_packets = max(2, (packet_budget // flow_count) - 3)
        cursor = t + rtt * 2
        for packet_index in range(data_packets):
            seg = synth.tcp(sport, 80, seq + 1 + packet_index * len(payload), seq + 5001, 0x18, payload=payload)
            gap = max(0.0005, rng.gauss(config["rtt"] / 2, config["jitter"]))
            cursor += gap
            frames.append((cursor, _client_frame(client, server, seg)))
            # Simulated loss manifests as an observed retransmission of the same segment.
            if rng.random() < config["loss"]:
                cursor += max(0.001, rng.gauss(config["rtt"], config["jitter"]))
                frames.append((cursor, _client_frame(client, server, seg)))
    frames.sort(key=lambda item: item[0])
    return frames[: packet_budget * 2], config["label"]


def write_scenario(path, scenario: str, packet_budget: int, seed: int) -> str:
    frames, label = generate_scenario_frames(scenario, packet_budget, seed)
    synth.write_pcap(path, frames)
    return label
