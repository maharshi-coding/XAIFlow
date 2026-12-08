"""Physical/link-layer theoretical calculations (Shannon, Nyquist, delays)."""

from __future__ import annotations

import math
from typing import Any

SPEED_OF_LIGHT = 299_792_458.0  # m/s
COPPER_SPEED = 2.0e8  # ~0.67c, typical signal propagation speed in copper/fibre


def snr_db_to_ratio(snr_db: float) -> float:
    """Convert an SNR in decibels to a linear power ratio."""
    return 10 ** (snr_db / 10)


def snr_ratio_to_db(snr_ratio: float) -> float:
    if snr_ratio <= 0:
        raise ValueError("SNR ratio must be positive.")
    return 10 * math.log10(snr_ratio)


def shannon_capacity(bandwidth_hz: float, snr_ratio: float | None = None, snr_db: float | None = None) -> dict[str, Any]:
    """Shannon–Hartley channel capacity: C = B · log2(1 + SNR) bits/s.

    This is a *theoretical upper bound*, not a measured rate.
    """
    if bandwidth_hz <= 0:
        raise ValueError("Bandwidth must be positive.")
    if snr_ratio is None:
        if snr_db is None:
            raise ValueError("Provide snr_ratio or snr_db.")
        snr_ratio = snr_db_to_ratio(snr_db)
    if snr_ratio < 0:
        raise ValueError("SNR ratio cannot be negative.")
    capacity = bandwidth_hz * math.log2(1 + snr_ratio)
    return {
        "capacity_bps": capacity,
        "capacity_mbps": capacity / 1_000_000,
        "bandwidth_hz": bandwidth_hz,
        "snr_ratio": snr_ratio,
        "snr_db": snr_db if snr_db is not None else round(snr_ratio_to_db(snr_ratio), 4) if snr_ratio > 0 else None,
        "formula": "C = B · log2(1 + SNR)",
        "kind": "theoretical_bound",
    }


def nyquist_bitrate(bandwidth_hz: float, levels: int) -> dict[str, Any]:
    """Nyquist maximum signalling rate: R = 2 · B · log2(L) bits/s (noiseless)."""
    if bandwidth_hz <= 0:
        raise ValueError("Bandwidth must be positive.")
    if levels < 2:
        raise ValueError("Signal levels must be at least 2.")
    rate = 2 * bandwidth_hz * math.log2(levels)
    return {
        "bitrate_bps": rate,
        "bitrate_mbps": rate / 1_000_000,
        "bandwidth_hz": bandwidth_hz,
        "levels": levels,
        "formula": "R = 2 · B · log2(L)",
        "kind": "theoretical_bound",
    }


def transmission_delay(packet_bits: float, rate_bps: float) -> dict[str, Any]:
    """Time to push all bits onto the link: packet size / transmission rate."""
    if rate_bps <= 0:
        raise ValueError("Transmission rate must be positive.")
    if packet_bits < 0:
        raise ValueError("Packet size cannot be negative.")
    seconds = packet_bits / rate_bps
    return {"seconds": seconds, "milliseconds": seconds * 1000, "formula": "d_trans = L / R", "kind": "derived"}


def propagation_delay(distance_m: float, speed_mps: float = COPPER_SPEED) -> dict[str, Any]:
    """Time for a signal to travel the link: distance / propagation speed."""
    if speed_mps <= 0:
        raise ValueError("Propagation speed must be positive.")
    if distance_m < 0:
        raise ValueError("Distance cannot be negative.")
    seconds = distance_m / speed_mps
    return {"seconds": seconds, "milliseconds": seconds * 1000, "formula": "d_prop = distance / speed", "kind": "derived"}


def bandwidth_delay_product(rate_bps: float, rtt_s: float) -> dict[str, Any]:
    """Bits in flight to keep a pipe full: BDP = bandwidth · RTT."""
    if rate_bps < 0 or rtt_s < 0:
        raise ValueError("Rate and RTT must be non-negative.")
    bits = rate_bps * rtt_s
    return {
        "bits": bits,
        "bytes": bits / 8,
        "kilobytes": bits / 8 / 1024,
        "formula": "BDP = bandwidth · RTT",
        "kind": "derived",
    }
