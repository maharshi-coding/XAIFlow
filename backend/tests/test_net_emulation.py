"""Software-emulator and experiment tests (bounded, real loopback sockets)."""

import pytest

from app.net.emulation import ExperimentConfig, detect_capabilities, run_single
from app.net.experiments import build_condition_dataset, run_trials


def test_capability_detection_reports_software_available():
    caps = detect_capabilities()
    assert caps["software_emulator"]["available"] is True
    assert "linux_netem" in caps and "live_capture" in caps


def test_config_validation_rejects_unsafe_values():
    with pytest.raises(ValueError):
        ExperimentConfig(duration_s=600).validate()
    with pytest.raises(ValueError):
        ExperimentConfig(protocol="sctp").validate()


def test_udp_experiment_measures_real_transfer():
    config = ExperimentConfig(protocol="udp", duration_s=0.3, offered_rate_mbps=2, packet_size=512, loss_pct=20, seed=1)
    result = run_single(config, "software").as_dict()
    measured = result["measured"]
    assert result["provider"] == "software" and result["error"] is None
    assert measured["packets_sent"] > 0
    assert 0 <= measured["packets_received"] <= measured["packets_sent"]
    assert measured["observed_loss_pct"] is not None
    assert measured["throughput_mbps"] >= 0


def test_tcp_experiment_measures_real_transfer():
    config = ExperimentConfig(protocol="tcp", duration_s=0.3, bandwidth_mbps=10, offered_rate_mbps=40, seed=2)
    measured = run_single(config, "software").as_dict()["measured"]
    assert measured["bytes_sent"] > 0
    assert measured["bytes_received"] <= measured["bytes_sent"]
    assert measured["throughput_mbps"] >= 0
    assert measured["connect_time_ms"] >= 0


def test_trials_aggregate_statistics():
    config = ExperimentConfig(protocol="udp", duration_s=0.2, offered_rate_mbps=2, packet_size=512, seed=10)
    summary = run_trials(config, trials=3, provider="software")
    assert len(summary["trials"]) == 3
    assert "throughput_mbps" in summary["statistics"]
    assert summary["statistics"]["throughput_mbps"]["n"] == 3


def test_condition_dataset_is_labelled():
    conditions = [
        {"label": "normal", "config": {"protocol": "udp", "duration_s": 0.2, "offered_rate_mbps": 2, "packet_size": 400, "loss_pct": 0}},
        {"label": "lossy", "config": {"protocol": "udp", "duration_s": 0.2, "offered_rate_mbps": 2, "packet_size": 400, "loss_pct": 30}},
    ]
    frame = build_condition_dataset(conditions, trials=2, provider="software")
    assert "condition" in frame.columns
    assert set(frame["condition"]) == {"normal", "lossy"}
    assert len(frame) >= 4
