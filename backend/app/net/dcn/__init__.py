"""Data Communications Laboratory — deterministic, mathematically-correct modules.

Everything here is an **educational simulation / theoretical calculation**, clearly
distinct from real measured network experiments. Results are exact given the inputs
and are independently testable against textbook formulas.
"""

from .physical import (
    bandwidth_delay_product,
    nyquist_bitrate,
    propagation_delay,
    shannon_capacity,
    snr_db_to_ratio,
    snr_ratio_to_db,
    transmission_delay,
)
from .errordetect import (
    corrupt_bits,
    crc_remainder,
    internet_checksum,
    parity_bit,
    verify_internet_checksum,
)
from .congestion import compare_algorithms, simulate_congestion

__all__ = [
    "simulate_congestion",
    "compare_algorithms",
    "shannon_capacity",
    "nyquist_bitrate",
    "snr_db_to_ratio",
    "snr_ratio_to_db",
    "transmission_delay",
    "propagation_delay",
    "bandwidth_delay_product",
    "parity_bit",
    "internet_checksum",
    "verify_internet_checksum",
    "crc_remainder",
    "corrupt_bits",
]
