"""DCN physical-layer and error-detection tests against textbook values."""

import math

import pytest

from app.net.dcn import (
    bandwidth_delay_product,
    corrupt_bits,
    crc_remainder,
    internet_checksum,
    nyquist_bitrate,
    parity_bit,
    propagation_delay,
    shannon_capacity,
    snr_db_to_ratio,
    snr_ratio_to_db,
    transmission_delay,
    verify_internet_checksum,
)
from app.net.dcn.errordetect import crc32


def test_shannon_and_nyquist():
    # 30 dB SNR == ratio 1000; C = 3000 · log2(1001)
    assert snr_db_to_ratio(30) == pytest.approx(1000)
    cap = shannon_capacity(3000, snr_db=30)
    assert cap["capacity_bps"] == pytest.approx(3000 * math.log2(1001), rel=1e-9)
    assert nyquist_bitrate(3000, 2)["bitrate_bps"] == pytest.approx(6000)
    assert nyquist_bitrate(3000, 4)["bitrate_bps"] == pytest.approx(12000)
    assert snr_ratio_to_db(100) == pytest.approx(20)


def test_delays_and_bdp():
    assert transmission_delay(1000, 1_000_000)["seconds"] == pytest.approx(0.001)
    assert propagation_delay(2000, 2e8)["seconds"] == pytest.approx(1e-5)
    assert bandwidth_delay_product(1_000_000, 0.1)["bits"] == pytest.approx(100_000)


def test_parity():
    assert parity_bit("1011", "even")["parity_bit"] == "1"  # 3 ones -> add 1
    assert parity_bit("1011", "odd")["parity_bit"] == "0"
    assert parity_bit("1010", "even")["parity_bit"] == "0"


def test_internet_checksum_roundtrip_and_corruption():
    data = b"\x45\x00\x00\x3c\x1c\x46\x40\x00"
    checksum = internet_checksum(data)
    assert verify_internet_checksum(data, checksum) is True
    corrupted = bytearray(data)
    corrupted[0] ^= 0x01
    assert verify_internet_checksum(bytes(corrupted), checksum) is False


def test_crc_division_and_crc32_vector():
    small = crc_remainder("1", "11")
    assert small["remainder"] == "1" and small["valid_codeword"] is True
    big = crc_remainder("1101011111", "10011")
    assert big["valid_codeword"] is True  # codeword divisible by the generator
    # Canonical CRC-32 check value for the ASCII string "123456789".
    assert crc32(b"123456789") == 0xCBF43926


def test_bit_corruption():
    result = corrupt_bits(b"\x00", [0])
    assert result["corrupted"] == b"\x80"
    assert corrupt_bits(b"\xff", [7])["corrupted"] == b"\xfe"
    with pytest.raises(ValueError):
        corrupt_bits(b"\x00", [8])
