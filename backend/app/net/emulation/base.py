"""Emulation provider interface, configuration and capability detection."""

from __future__ import annotations

import shutil
import subprocess
from dataclasses import asdict, dataclass
from typing import Any


@dataclass
class ExperimentConfig:
    """A validated, allow-listed experiment specification."""

    protocol: str = "tcp"  # "tcp" or "udp"
    bandwidth_mbps: float = 50.0
    delay_ms: float = 10.0
    loss_pct: float = 0.0
    jitter_ms: float = 0.0
    duration_s: float = 2.0
    packet_size: int = 1200
    offered_rate_mbps: float = 20.0
    parallel: int = 1
    seed: int = 42
    congestion_control: str | None = None  # TCP CC algorithm for the Linux provider (reno/cubic/bbr)

    def validate(self) -> None:
        if self.protocol not in {"tcp", "udp"}:
            raise ValueError("Protocol must be 'tcp' or 'udp'.")
        if not 0.1 <= self.bandwidth_mbps <= 10000:
            raise ValueError("Bandwidth must be between 0.1 and 10000 Mbps.")
        if not 0 <= self.delay_ms <= 2000:
            raise ValueError("One-way delay must be between 0 and 2000 ms.")
        if not 0 <= self.loss_pct <= 90:
            raise ValueError("Loss must be between 0 and 90 percent.")
        if not 0 <= self.jitter_ms <= 1000:
            raise ValueError("Jitter must be between 0 and 1000 ms.")
        if not 0.1 <= self.duration_s <= 20:
            raise ValueError("Duration must be between 0.1 and 20 seconds (bounded for safety).")
        if not 64 <= self.packet_size <= 65000:
            raise ValueError("Packet size must be between 64 and 65000 bytes.")
        if not 0.1 <= self.offered_rate_mbps <= 10000:
            raise ValueError("Offered rate must be between 0.1 and 10000 Mbps.")
        if not 1 <= self.parallel <= 8:
            raise ValueError("Parallel streams must be between 1 and 8.")
        if self.congestion_control is not None and (
            not isinstance(self.congestion_control, str) or not self.congestion_control.isalnum()
        ):
            raise ValueError("Congestion-control algorithm must be an alphanumeric name.")

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ExperimentResult:
    """Real measured outcomes of a single experiment trial, with provenance."""

    provider: str
    protocol: str
    configured: dict[str, Any]
    measured: dict[str, Any]
    provenance: str = "simulated"
    note: str = ""
    error: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "provider": self.provider,
            "protocol": self.protocol,
            "configured": self.configured,
            "measured": self.measured,
            "provenance": self.provenance,
            "note": self.note,
            "error": self.error,
        }


class EmulationProvider:
    name = "base"

    def available(self) -> bool:  # pragma: no cover - overridden
        raise NotImplementedError

    def run(self, config: ExperimentConfig) -> ExperimentResult:  # pragma: no cover - overridden
        raise NotImplementedError


def detect_capabilities() -> dict[str, Any]:
    """Report which emulation and capture facilities this host actually exposes."""
    wsl = shutil.which("wsl") or shutil.which("wsl.exe")
    docker = shutil.which("docker")
    iperf3 = shutil.which("iperf3")
    tshark = shutil.which("tshark")
    linux_distro = None
    if wsl:
        try:
            output = subprocess.run([wsl, "-l", "-q"], capture_output=True, timeout=8)
            # `wsl -l -q` emits UTF-16LE; decode and strip stray NULs.
            text = output.stdout.decode("utf-16-le", errors="ignore").replace("\x00", "")
            linux_distro = next((line.strip() for line in text.splitlines() if line.strip()), None)
        except (OSError, subprocess.SubprocessError):
            linux_distro = None
    return {
        "software_emulator": {"available": True, "note": "Cross-platform loopback-socket emulator (default)."},
        "wsl": {"available": bool(wsl), "distro": linux_distro},
        "docker": {"available": bool(docker)},
        "iperf3": {"available": bool(iperf3)},
        "linux_netem": {
            "available": bool(wsl or docker),
            "note": "Kernel netem/iperf3 via WSL2 or Docker; experiments run in a Linux namespace.",
        },
        "live_capture": {
            "available": bool(tshark),
            "note": "Live capture needs tshark/Npcap privileges; offline PCAP analysis always works.",
        },
        "pdf_reports": {"available": _module_available("reportlab")},
    }


def _module_available(name: str) -> bool:
    import importlib.util

    return importlib.util.find_spec(name) is not None
