"""Error-detection algorithms: parity, Internet checksum, CRC, bit corruption."""

from __future__ import annotations

import zlib
from typing import Any


def parity_bit(bits: str, kind: str = "even") -> dict[str, Any]:
    """Return the parity bit that makes the total number of 1s even/odd."""
    if any(character not in "01" for character in bits):
        raise ValueError("Bits must be a string of 0s and 1s.")
    ones = bits.count("1")
    if kind == "even":
        bit = "0" if ones % 2 == 0 else "1"
    elif kind == "odd":
        bit = "1" if ones % 2 == 0 else "0"
    else:
        raise ValueError("Parity kind must be 'even' or 'odd'.")
    return {"parity_bit": bit, "ones": ones, "kind": kind, "codeword": bits + bit}


def internet_checksum(data: bytes) -> int:
    """16-bit one's-complement Internet checksum (RFC 1071)."""
    if len(data) % 2:
        data = data + b"\x00"
    total = 0
    for index in range(0, len(data), 2):
        total += (data[index] << 8) + data[index + 1]
    while total >> 16:
        total = (total & 0xFFFF) + (total >> 16)
    return (~total) & 0xFFFF


def verify_internet_checksum(data: bytes, checksum: int) -> bool:
    """A datagram is intact when the sum of its words and the checksum is all-ones."""
    if len(data) % 2:
        data = data + b"\x00"
    total = checksum
    for index in range(0, len(data), 2):
        total += (data[index] << 8) + data[index + 1]
    while total >> 16:
        total = (total & 0xFFFF) + (total >> 16)
    return total == 0xFFFF


def crc_remainder(message_bits: str, generator_bits: str) -> dict[str, Any]:
    """Textbook binary CRC: XOR long division of the message by the generator.

    Independently checkable: the transmitted codeword (message + remainder) is
    exactly divisible by the generator (remainder of zeros).
    """
    if not message_bits or any(c not in "01" for c in message_bits):
        raise ValueError("Message must be a nonempty string of 0s and 1s.")
    if len(generator_bits) < 2 or any(c not in "01" for c in generator_bits):
        raise ValueError("Generator must be at least 2 bits of 0s and 1s.")
    degree = len(generator_bits)
    bits = [int(c) for c in message_bits] + [0] * (degree - 1)
    generator = [int(c) for c in generator_bits]
    for i in range(len(message_bits)):
        if bits[i]:
            for j in range(degree):
                bits[i + j] ^= generator[j]
    remainder = "".join(str(b) for b in bits[len(message_bits):])
    codeword = message_bits + remainder
    return {
        "remainder": remainder,
        "codeword": codeword,
        "generator": generator_bits,
        "valid_codeword": set(_divide(codeword, generator_bits)) == {"0"},
    }


def _divide(codeword_bits: str, generator_bits: str) -> str:
    degree = len(generator_bits)
    bits = [int(c) for c in codeword_bits]
    generator = [int(c) for c in generator_bits]
    for i in range(len(codeword_bits) - degree + 1):
        if bits[i]:
            for j in range(degree):
                bits[i + j] ^= generator[j]
    return "".join(str(b) for b in bits[-(degree - 1):])


def crc32(data: bytes) -> int:
    """Real CRC-32 (IEEE 802.3 / Ethernet FCS) via zlib, for cross-checking."""
    return zlib.crc32(data) & 0xFFFFFFFF


def corrupt_bits(data: bytes, positions: list[int]) -> dict[str, Any]:
    """Flip specific bit positions (MSB-first across the byte stream)."""
    total_bits = len(data) * 8
    for position in positions:
        if not 0 <= position < total_bits:
            raise ValueError(f"Bit position {position} is outside 0..{total_bits - 1}.")
    mutable = bytearray(data)
    for position in positions:
        byte_index, bit_index = divmod(position, 8)
        mutable[byte_index] ^= 1 << (7 - bit_index)
    return {"corrupted": bytes(mutable), "flipped_positions": positions, "total_bits": total_bits}
