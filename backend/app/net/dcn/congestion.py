"""Educational TCP congestion-control simulations (Tahoe, Reno, CUBIC).

Deterministic, round-based (one round = one RTT) cwnd trajectories demonstrating slow
start, congestion avoidance, fast retransmit and fast recovery. Loss events are specified
explicitly per round, so the output is reproducible and hand-checkable. These are **teaching
simulations of the algorithms**, clearly distinct from a kernel TCP stack's real cwnd (which
the Linux emulation provider can report via `iperf3` instrumentation).
"""

from __future__ import annotations

from typing import Any

CUBIC_C = 0.4
CUBIC_BETA = 0.3


def simulate_congestion(
    algorithm: str,
    rounds: int,
    initial_ssthresh: float = 16,
    loss_events: dict[int, str] | None = None,
    initial_cwnd: float = 1,
) -> dict[str, Any]:
    """Return the cwnd trajectory for one algorithm.

    ``loss_events`` maps a round index to ``"triple_dup"`` or ``"timeout"``.
    """
    if algorithm not in {"tahoe", "reno", "cubic"}:
        raise ValueError("Algorithm must be tahoe, reno or cubic.")
    loss_events = loss_events or {}
    cwnd = float(initial_cwnd)
    ssthresh = float(initial_ssthresh)
    w_max = float(initial_ssthresh)
    last_congestion = 0
    had_congestion = False  # CUBIC uses slow start / AIMD until its first loss
    trajectory: list[dict[str, Any]] = []

    for r in range(rounds):
        phase = "slow_start" if cwnd < ssthresh else "congestion_avoidance"
        event = loss_events.get(r)
        record = {"round": r, "cwnd": round(cwnd, 4), "ssthresh": round(ssthresh, 4), "phase": phase, "event": event}
        trajectory.append(record)

        if event == "timeout":
            ssthresh = max(cwnd / 2, 1)
            cwnd = 1
            w_max, last_congestion, had_congestion = max(cwnd, 1), r, True
        elif event == "triple_dup":
            if algorithm == "tahoe":
                ssthresh = max(cwnd / 2, 1)
                cwnd = 1
            elif algorithm == "reno":
                ssthresh = max(cwnd / 2, 1)
                cwnd = ssthresh  # fast recovery: halve, continue in congestion avoidance
            else:  # cubic multiplicative decrease
                w_max = cwnd
                cwnd = max(cwnd * (1 - CUBIC_BETA), 1)
                ssthresh = cwnd
                last_congestion, had_congestion = r, True
        else:
            if algorithm == "cubic" and had_congestion:
                t = (r + 1) - last_congestion
                k = (w_max * CUBIC_BETA / CUBIC_C) ** (1 / 3)
                cwnd = max(1.0, CUBIC_C * (t - k) ** 3 + w_max)
            elif cwnd < ssthresh:
                cwnd = cwnd * 2  # slow start: exponential growth per RTT
            else:
                cwnd = cwnd + 1  # congestion avoidance: additive increase

    return {
        "algorithm": algorithm,
        "rounds": rounds,
        "trajectory": trajectory,
        "max_cwnd": round(max(point["cwnd"] for point in trajectory), 4),
        "kind": "educational_simulation",
    }


def compare_algorithms(rounds: int, loss_events: dict[int, str] | None = None, initial_ssthresh: float = 16) -> dict[str, Any]:
    """Run tahoe/reno/cubic under identical conditions for side-by-side comparison."""
    return {
        algorithm: simulate_congestion(algorithm, rounds, initial_ssthresh, loss_events)
        for algorithm in ("tahoe", "reno", "cubic")
    }
