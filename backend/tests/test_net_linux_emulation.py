"""Integration tests for the Linux (WSL2 netem + iperf3) emulation provider.

These execute REAL kernel-level networking in an isolated namespace. They are skipped
automatically when WSL/iperf3 are not operational, so environments without them stay green.
"""

import pytest

from app.net.emulation import ExperimentConfig
from app.net.emulation.linux import LinuxEmulator, probe_operational

_OPERATIONAL = probe_operational().get("operational", False)
pytestmark = pytest.mark.skipif(not _OPERATIONAL, reason="WSL2 netem + iperf3 not operational on this host")


def test_probe_reports_operational_with_throughput():
    probe = probe_operational()
    assert probe["operational"] is True
    assert probe["throughput_mbps"] > 0


def test_real_tcp_netem_experiment_measures_throughput():
    config = ExperimentConfig(protocol="tcp", duration_s=1, bandwidth_mbps=20, delay_ms=20, loss_pct=1)
    result = LinuxEmulator().run(config).as_dict()
    assert result["provider"] == "linux" and result["error"] is None
    assert result["measured"]["throughput_mbps"] > 0
    assert "kernel" in result["note"].lower()


def test_real_udp_netem_experiment_reports_loss():
    config = ExperimentConfig(protocol="udp", duration_s=1, bandwidth_mbps=20, delay_ms=10, loss_pct=5, offered_rate_mbps=15)
    result = LinuxEmulator().run(config).as_dict()
    assert result["error"] is None
    assert result["measured"]["throughput_mbps"] >= 0
    # iperf3 reports observed loss for UDP (key always present; value may be null if a trial lacks it).
    assert "observed_loss_pct" in result["measured"]
    loss = result["measured"]["observed_loss_pct"]
    assert loss is None or loss >= 0
