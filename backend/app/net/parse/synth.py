"""Builders for valid pcap captures used by tests and the demo sample generator.

These craft real, standards-compliant frame bytes and write a real pcap file, so
the parser is exercised against genuine binary structures with independently
known field values.  Captures produced here are **synthetic** and are always
labelled as such by the sample generator; they are not represented as real
network measurements.
"""

from __future__ import annotations

import socket
import struct

LINKTYPE_ETHERNET = 1


def _checksum(data: bytes) -> int:
    if len(data) % 2:
        data += b"\x00"
    total = sum(struct.unpack("!%dH" % (len(data) // 2), data))
    total = (total >> 16) + (total & 0xFFFF)
    total += total >> 16
    return (~total) & 0xFFFF


def mac(value: str) -> bytes:
    return bytes(int(part, 16) for part in value.split(":"))


def ethernet(dst: str, src: str, ethertype: int, payload: bytes) -> bytes:
    return mac(dst) + mac(src) + struct.pack("!H", ethertype) + payload


def ipv4(src: str, dst: str, proto: int, payload: bytes, ttl: int = 64, identification: int = 0) -> bytes:
    version_ihl = 0x45
    total_length = 20 + len(payload)
    header = struct.pack(
        "!BBHHHBBH4s4s",
        version_ihl,
        0,
        total_length,
        identification,
        0x4000,  # Don't Fragment
        ttl,
        proto,
        0,
        socket.inet_aton(src),
        socket.inet_aton(dst),
    )
    checksum = _checksum(header)
    header = header[:10] + struct.pack("!H", checksum) + header[12:]
    return header + payload


def tcp(sport: int, dport: int, seq: int, ack: int, flags: int, payload: bytes = b"", window: int = 64240) -> bytes:
    offset_reserved = (5 << 4)
    header = struct.pack("!HHIIBBHHH", sport, dport, seq, ack, offset_reserved, flags, window, 0, 0)
    return header + payload


def udp(sport: int, dport: int, payload: bytes = b"") -> bytes:
    length = 8 + len(payload)
    return struct.pack("!HHHH", sport, dport, length, 0) + payload


def icmp_echo(identifier: int, sequence: int, request: bool = True, payload: bytes = b"ping") -> bytes:
    icmp_type = 8 if request else 0
    header = struct.pack("!BBHHH", icmp_type, 0, 0, identifier, sequence)
    checksum = _checksum(header + payload)
    return struct.pack("!BBHHH", icmp_type, 0, checksum, identifier, sequence) + payload


def dns_query(txn_id: int, name: str, qtype: int = 1) -> bytes:
    header = struct.pack("!HHHHHH", txn_id, 0x0100, 1, 0, 0, 0)
    question = b"".join(struct.pack("!B", len(label)) + label.encode() for label in name.split(".")) + b"\x00"
    return header + question + struct.pack("!HH", qtype, 1)


def arp(sender_mac: str, sender_ip: str, target_ip: str, opcode: int = 1, target_mac: str = "00:00:00:00:00:00") -> bytes:
    return (
        struct.pack("!HHBBH", 1, 0x0800, 6, 4, opcode)
        + mac(sender_mac)
        + socket.inet_aton(sender_ip)
        + mac(target_mac)
        + socket.inet_aton(target_ip)
    )


def write_pcap(path, frames: list[tuple[float, bytes]], link_type: int = LINKTYPE_ETHERNET) -> None:
    """Write frames as a little-endian microsecond pcap file."""
    with open(path, "wb") as handle:
        handle.write(struct.pack("<IHHIIII", 0xA1B2C3D4, 2, 4, 0, 0, 65535, link_type))
        for timestamp, data in frames:
            seconds = int(timestamp)
            micros = int(round((timestamp - seconds) * 1_000_000))
            handle.write(struct.pack("<IIII", seconds, micros, len(data), len(data)))
            handle.write(data)
