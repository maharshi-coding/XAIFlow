"""Linux (WSL2) emulation provider: real kernel netem + iperf3 in an isolated namespace.

Each experiment runs in a fresh network namespace connected by a veth pair, with
``tc netem`` applying the configured delay / jitter / loss / rate / queue limit, and
``iperf3`` driving a real TCP or UDP transfer whose throughput, loss, jitter and
retransmissions are **measured** (not formula-derived). The namespace, veth and qdisc are
torn down by an ``EXIT`` trap after every run.

Safety: no arbitrary shell is exposed. A fixed script template is filled only from a
validated :class:`ExperimentConfig`, written to a temp file, and executed with a hard
timeout. Only loopback-style private addresses inside the throwaway namespace are used.
Results never fabricate numbers: if the backend is missing or a run fails, an ``error``
result is returned and the caller falls back to the software emulator.
"""

from __future__ import annotations

import json
import os
import random
import shutil
import subprocess
import tempfile
import threading
from typing import Any

from .base import EmulationProvider, ExperimentConfig, ExperimentResult

_RUN_LOCK = threading.Lock()  # serialise experiments; namespaces/ports must not collide
_CAPABILITY_CACHE: dict[str, Any] | None = None
_IPERF3_PRESENT: bool | None = None


def _wsl() -> str | None:
    return shutil.which("wsl") or shutil.which("wsl.exe")


def _iperf3_present() -> bool:
    """Fast (cached) check that iperf3 exists in WSL, without running an experiment."""
    global _IPERF3_PRESENT
    if _IPERF3_PRESENT is None:
        wsl = _wsl()
        try:
            out = subprocess.run(
                [wsl, "--", "bash", "-lc", "command -v iperf3"], capture_output=True, text=True, timeout=12, errors="ignore"
            )
            _IPERF3_PRESENT = bool(wsl) and out.returncode == 0 and bool(out.stdout.strip())
        except (OSError, subprocess.SubprocessError):
            _IPERF3_PRESENT = False
    return _IPERF3_PRESENT


def _to_wsl_path(windows_path: str) -> str:
    path = os.path.abspath(windows_path)
    drive = path[0].lower()
    return f"/mnt/{drive}{path[2:].replace(os.sep, '/')}"


def _wsl_run(script_path: str, timeout: int) -> subprocess.CompletedProcess:
    return subprocess.run(
        [_wsl(), "--", "bash", _to_wsl_path(script_path)],
        capture_output=True,
        text=True,
        timeout=timeout,
        errors="ignore",
    )


def _available_cc_algorithms() -> list[str]:
    wsl = _wsl()
    if not wsl:
        return []
    try:
        out = subprocess.run(
            [wsl, "--", "cat", "/proc/sys/net/ipv4/tcp_available_congestion_control"],
            capture_output=True, text=True, timeout=10, errors="ignore",
        )
        return out.stdout.split()
    except (OSError, subprocess.SubprocessError):
        return []


_PROBE_SCRIPT = r"""#!/usr/bin/env bash
set -e
NS=xf_probe
V=xfpa; P=xfpb
cleanup(){ sudo tc qdisc del dev $V root 2>/dev/null||true; sudo ip netns del $NS 2>/dev/null||true; sudo ip link del $V 2>/dev/null||true; }
trap cleanup EXIT; cleanup 2>/dev/null||true
sudo ip netns add $NS
sudo ip link add $V type veth peer name $P
sudo ip link set $P netns $NS
sudo ip addr add 10.213.0.1/24 dev $V; sudo ip link set $V up
sudo ip netns exec $NS ip addr add 10.213.0.2/24 dev $P
sudo ip netns exec $NS ip link set $P up
sudo ip netns exec $NS ip link set lo up
sudo tc qdisc add dev $V root netem delay 5ms >/dev/null 2>&1
sudo ip netns exec $NS iperf3 -s -1 -p 5401 >/dev/null 2>&1 &
sleep 1
iperf3 -c 10.213.0.2 -p 5401 -t 1 -J 2>/dev/null
"""


def probe_operational() -> dict[str, Any]:
    """Run a minimal real netem+iperf3 experiment once to prove operational capability."""
    global _CAPABILITY_CACHE
    if _CAPABILITY_CACHE is not None:
        return _CAPABILITY_CACHE
    wsl = _wsl()
    result: dict[str, Any] = {"installed": bool(wsl), "operational": False, "detail": ""}
    if not wsl:
        result["detail"] = "WSL not found on PATH."
        _CAPABILITY_CACHE = result
        return result
    try:
        with tempfile.NamedTemporaryFile("w", suffix=".sh", delete=False, newline="\n") as handle:
            handle.write(_PROBE_SCRIPT)
            script_path = handle.name
        with _RUN_LOCK:
            completed = _wsl_run(script_path, timeout=30)
        os.unlink(script_path)
        report = json.loads(completed.stdout)
        throughput = report["end"]["sum_received"]["bits_per_second"] / 1e6
        result.update(
            {"operational": True, "throughput_mbps": round(throughput, 3),
             "cc_algorithms": _available_cc_algorithms(), "detail": "netem+iperf3 verified in an isolated namespace."}
        )
    except json.JSONDecodeError:
        result["detail"] = "iperf3 produced no parseable output (iperf3/tc may be missing or sudo for tc denied)."
    except (OSError, subprocess.SubprocessError) as exc:
        result["detail"] = f"Linux probe failed: {exc}"
    _CAPABILITY_CACHE = result
    return result


class LinuxEmulator(EmulationProvider):
    name = "linux"

    def __init__(self) -> None:
        self._wsl = _wsl()

    def available(self) -> bool:
        # Fast: WSL present + iperf3 installed. Operational verification is probe_operational().
        return bool(self._wsl) and _iperf3_present()

    def run(self, config: ExperimentConfig) -> ExperimentResult:
        config.validate()
        if not self._wsl:
            return self._error(config, "WSL not found on PATH.")
        script = self._build_script(config)
        try:
            with tempfile.NamedTemporaryFile("w", suffix=".sh", delete=False, newline="\n") as handle:
                handle.write(script)
                script_path = handle.name
            with _RUN_LOCK:
                completed = _wsl_run(script_path, timeout=int(config.duration_s) + 40)
            os.unlink(script_path)
        except subprocess.TimeoutExpired:
            return self._error(config, "Linux experiment timed out.")
        except OSError as exc:
            return self._error(config, f"Could not launch the Linux backend: {exc}")
        try:
            report = json.loads(completed.stdout)
        except json.JSONDecodeError:
            return self._error(config, f"iperf3 output was not parseable: {(completed.stderr or completed.stdout)[:300]}")
        return self._parse(config, report)

    def _build_script(self, config: ExperimentConfig) -> str:
        token = random.randint(100000, 999999)  # unique per experiment -> no namespace/port reuse
        ns = f"xf{token}"[:12]
        veth, vpeer = f"xa{token}"[:12], f"xb{token}"[:12]
        port = 5410 + (token % 400)
        netem = f"delay {config.delay_ms}ms"
        if config.jitter_ms:
            netem += f" {config.jitter_ms}ms"
        if config.loss_pct:
            netem += f" loss {config.loss_pct}%"
        netem += f" rate {config.bandwidth_mbps}mbit"
        cc = ""
        if config.protocol == "tcp" and getattr(config, "congestion_control", None):
            cc = config.congestion_control
        # --get-server-output makes the receiver's loss/jitter stats available in the client JSON.
        proto_flags = f"-u -b {config.offered_rate_mbps}M --get-server-output" if config.protocol == "udp" else "-b 0"
        cc_flag = f"-C {cc}" if cc else ""
        return f"""#!/usr/bin/env bash
set -e
NS={ns}; V={veth}; P={vpeer}
cleanup(){{ sudo tc qdisc del dev $V root 2>/dev/null||true; sudo ip netns del $NS 2>/dev/null||true; sudo ip link del $V 2>/dev/null||true; }}
trap cleanup EXIT; cleanup 2>/dev/null||true
sudo ip netns add $NS
sudo ip link add $V type veth peer name $P
sudo ip link set $P netns $NS
sudo ip addr add 10.214.0.1/24 dev $V; sudo ip link set $V up
sudo ip netns exec $NS ip addr add 10.214.0.2/24 dev $P
sudo ip netns exec $NS ip link set $P up
sudo ip netns exec $NS ip link set lo up
sudo tc qdisc add dev $V root netem {netem} >/dev/null 2>&1
sudo ip netns exec $NS tc qdisc add dev $P root netem delay {config.delay_ms}ms >/dev/null 2>&1
sudo ip netns exec $NS iperf3 -s -1 -p {port} >/dev/null 2>&1 &
sleep 1
iperf3 -c 10.214.0.2 -p {port} -t {int(max(1, config.duration_s))} {proto_flags} {cc_flag} -J 2>/dev/null
"""

    def _parse(self, config: ExperimentConfig, report: dict) -> ExperimentResult:
        end = report.get("end", {})
        measured: dict[str, Any] = {}
        if config.protocol == "udp":
            summary = end.get("sum", {})
            # Prefer the receiver's loss stats (via --get-server-output) when the client
            # sum lacks them, and derive loss from packet counts as a last resort.
            lost_pct = summary.get("lost_percent")
            lost_packets, total_packets = summary.get("lost_packets"), summary.get("packets")
            if lost_pct is None and isinstance(lost_packets, int) and total_packets:
                lost_pct = round(lost_packets / total_packets * 100, 4)
            measured = {
                "throughput_mbps": round(summary.get("bits_per_second", 0) / 1e6, 4),
                "goodput_mbps": round(summary.get("bits_per_second", 0) / 1e6, 4),
                "jitter_ms": summary.get("jitter_ms"),
                "packets_received": total_packets,
                "duration_s": summary.get("seconds"),
            }
            cleaned = {k: v for k, v in measured.items() if v is not None}
            cleaned["observed_loss_pct"] = lost_pct  # always present for UDP (may be null)
            return ExperimentResult(
                provider=self.name, protocol=config.protocol, configured=config.as_dict(), measured=cleaned,
                note="Measured by iperf3 across a kernel tc-netem link in an isolated WSL2 network namespace.",
            )
        else:
            received = end.get("sum_received", {})
            sent = end.get("sum_sent", {})
            stream = (end.get("streams") or [{}])[0].get("sender", {})
            measured = {
                "throughput_mbps": round(received.get("bits_per_second", 0) / 1e6, 4),
                "goodput_mbps": round(received.get("bits_per_second", 0) / 1e6, 4),
                "retransmits": sent.get("retransmits"),
                "mean_rtt_ms": round(stream.get("mean_rtt", 0) / 1000, 4) if stream.get("mean_rtt") else None,
                "max_cwnd_bytes": stream.get("max_snd_cwnd"),
                "bytes_received": received.get("bytes"),
                "duration_s": received.get("seconds"),
            }
        return ExperimentResult(
            provider=self.name,
            protocol=config.protocol,
            configured=config.as_dict(),
            measured={k: v for k, v in measured.items() if v is not None},
            note="Measured by iperf3 across a kernel tc-netem link in an isolated WSL2 network namespace.",
        )

    def _error(self, config: ExperimentConfig, reason: str) -> ExperimentResult:
        return ExperimentResult(
            provider=self.name, protocol=config.protocol, configured=config.as_dict(), measured={},
            error=reason, note="Linux backend unavailable; use the software emulator. " + reason,
        )
