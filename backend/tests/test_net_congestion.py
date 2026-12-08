"""TCP congestion-control simulation tests (Tahoe/Reno/CUBIC behaviour)."""

import pytest

from app.net.dcn import compare_algorithms, simulate_congestion


def test_slow_start_then_congestion_avoidance():
    traj = simulate_congestion("tahoe", rounds=8, initial_ssthresh=16)["trajectory"]
    cwnds = [point["cwnd"] for point in traj]
    assert cwnds[:4] == [1, 2, 4, 8]  # exponential slow start (doubles per RTT)
    assert traj[4]["phase"] == "congestion_avoidance"  # reached ssthresh
    assert cwnds[5] == cwnds[4] + 1  # additive increase


def test_reno_fast_recovery_vs_tahoe_reset_on_triple_dup():
    loss = {4: "triple_dup"}
    tahoe = simulate_congestion("tahoe", 8, 16, loss)["trajectory"]
    reno = simulate_congestion("reno", 8, 16, loss)["trajectory"]
    assert tahoe[5]["cwnd"] == 1  # Tahoe collapses to 1 on any loss
    assert reno[5]["cwnd"] == 8  # Reno halves (fast recovery) instead of resetting
    assert reno[5]["cwnd"] > tahoe[5]["cwnd"]


def test_timeout_resets_everyone_to_one():
    for algorithm in ("tahoe", "reno", "cubic"):
        traj = simulate_congestion(algorithm, 8, 16, {4: "timeout"})["trajectory"]
        assert traj[5]["cwnd"] == 1


def test_cubic_multiplicative_decrease():
    traj = simulate_congestion("cubic", 8, 16, {4: "triple_dup"})["trajectory"]
    assert traj[4]["cwnd"] == 16
    assert traj[5]["cwnd"] == pytest.approx(16 * (1 - 0.3), abs=1e-6)  # beta = 0.3 reduction


def test_compare_runs_all_three():
    comparison = compare_algorithms(rounds=6, loss_events={3: "triple_dup"})
    assert set(comparison) == {"tahoe", "reno", "cubic"}
    assert all(comparison[a]["kind"] == "educational_simulation" for a in comparison)
