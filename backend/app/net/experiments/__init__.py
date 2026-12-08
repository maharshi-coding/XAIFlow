"""Experiment orchestration: repeated trials, statistics and labelled datasets."""

from __future__ import annotations

import math
from statistics import median
from typing import Any

from app.net.emulation import ExperimentConfig, run_single


def _variant(label, **overrides):
    base = {"duration_s": 1.0, "offered_rate_mbps": 20, "packet_size": 1200, "bandwidth_mbps": 50, "delay_ms": 10}
    return {"label": label, "config": {**base, **overrides}}


# Reproducible research suite (CLAUDE.md Phase 5). Experiment F (link failure) is
# topology/routing-based and runs through the Topology Lab, not iperf3.
EXPERIMENT_SUITE = {
    "tcp_vs_udp": {
        "title": "Experiment A — TCP versus UDP",
        "description": "Compare TCP and UDP under identical link conditions.",
        "variants": [_variant("TCP", protocol="tcp"), _variant("UDP", protocol="udp")],
    },
    "propagation_delay": {
        "title": "Experiment B — Impact of propagation delay",
        "description": "Vary one-way delay and observe RTT and throughput.",
        "variants": [_variant(f"{d}ms", protocol="tcp", delay_ms=d) for d in (0, 10, 25, 50, 100)],
    },
    "packet_loss": {
        "title": "Experiment C — Impact of packet loss",
        "description": "Vary loss and compare TCP throughput vs UDP delivery.",
        "variants": [_variant(f"{p}%", protocol="tcp", loss_pct=p) for p in (0, 0.5, 1, 2, 5)],
    },
    "bandwidth_congestion": {
        "title": "Experiment D — Bandwidth and congestion",
        "description": "Vary link bandwidth under a fixed offered rate.",
        "variants": [_variant(f"{bw}Mbit", protocol="tcp", bandwidth_mbps=bw, offered_rate_mbps=50) for bw in (5, 10, 25, 50)],
    },
    "congestion_control": {
        "title": "Experiment E — TCP congestion-control algorithms",
        "description": "Compare TCP congestion-control algorithms (requires the Linux provider).",
        "variants": [_variant(cc, protocol="tcp", congestion_control=cc, delay_ms=25, loss_pct=0.5) for cc in ("reno", "cubic")],
        "requires": "linux",
    },
}


def run_trials(config: ExperimentConfig, trials: int = 3, provider: str = "software") -> dict[str, Any]:
    """Run a bounded number of trials and summarise each measured metric."""
    trials = max(1, min(int(trials), 20))
    results = []
    for index in range(trials):
        trial_config = ExperimentConfig(**{**config.as_dict(), "seed": config.seed + index})
        results.append(run_single(trial_config, provider).as_dict())
    return {
        "config": config.as_dict(),
        "provider": results[0]["provider"] if results else provider,
        "trials": results,
        "statistics": _aggregate([r["measured"] for r in results if not r.get("error")]),
        "errors": [r["error"] for r in results if r.get("error")],
    }


def _aggregate(measurements: list[dict[str, Any]]) -> dict[str, Any]:
    if not measurements:
        return {}
    keys = {key for row in measurements for key, value in row.items() if isinstance(value, (int, float))}
    summary: dict[str, Any] = {}
    for key in sorted(keys):
        values = [row[key] for row in measurements if isinstance(row.get(key), (int, float))]
        if not values:
            continue
        n = len(values)
        mean = sum(values) / n
        std = math.sqrt(sum((v - mean) ** 2 for v in values) / n) if n > 1 else 0.0
        item = {
            "mean": round(mean, 6),
            "median": round(median(values), 6),
            "std": round(std, 6),
            "min": round(min(values), 6),
            "max": round(max(values), 6),
            "n": n,
        }
        if n >= 2:
            half = 1.96 * std / math.sqrt(n)
            item["ci95"] = [round(mean - half, 6), round(mean + half, 6)]
            item["ci_note"] = "Approximate 95% CI assuming normality; interpret small-n intervals cautiously."
        summary[key] = item
    return summary


def compare_trials(experiments: list[dict[str, Any]]) -> dict[str, Any]:
    """Line up statistics across several experiments for side-by-side comparison."""
    metric_keys: list[str] = []
    for experiment in experiments:
        for key in experiment.get("statistics", {}):
            if key not in metric_keys:
                metric_keys.append(key)
    rows = []
    for key in metric_keys:
        row = {"metric": key, "values": []}
        for experiment in experiments:
            stats = experiment.get("statistics", {}).get(key)
            row["values"].append(stats["mean"] if stats else None)
        rows.append(row)
    return {
        "labels": [exp.get("label") or exp.get("config", {}).get("protocol", "experiment") for exp in experiments],
        "configs": [exp.get("config", {}) for exp in experiments],
        "rows": rows,
    }


def build_condition_dataset(conditions: list[dict[str, Any]], trials: int = 5, provider: str = "software"):
    """Produce a labelled dataset of measured experiment features for ML classification.

    ``conditions`` is a list of ``{"label": str, "config": {...}}`` entries.  Each
    trial becomes one row tagged with its condition label — real measurements from
    controlled experiments, as the specification requires for supervised training.
    """
    import pandas as pd

    rows = []
    for condition in conditions:
        label = condition["label"]
        base = ExperimentConfig(**{**ExperimentConfig().as_dict(), **condition.get("config", {})})
        for index in range(max(2, int(trials))):
            trial = ExperimentConfig(**{**base.as_dict(), "seed": base.seed + index})
            result = run_single(trial, provider).as_dict()
            measured = {k: v for k, v in result["measured"].items() if isinstance(v, (int, float))}
            if measured:
                # "session" tags the independent trial so the classifier can hold out
                # whole trials (leakage-safe) rather than splitting correlated rows.
                rows.append({**measured, "session": f"{label}-{index}", "condition": label})
    frame = pd.DataFrame(rows)
    return frame
