"""Dependency-free readers for the pcap and pcapng capture containers.

Only the container framing is handled here: each reader yields :class:`RawFrame`
records carrying the on-wire bytes, the capture timestamp and the link-layer
type.  Protocol decoding lives in :mod:`app.net.parse.decode` so the container
format and the packet dissection stay independently testable.

The readers are intentionally defensive.  Captures are untrusted input, so a
truncated or malformed block stops iteration cleanly instead of raising, and a
``max_frames`` guard bounds memory for very large files.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator

# Link-layer types we can dissect (DLT / LINKTYPE values from tcpdump.org).
LINKTYPE_NULL = 0
LINKTYPE_ETHERNET = 1
LINKTYPE_RAW = 101
LINKTYPE_RAW_ALT = 12
LINKTYPE_LINUX_SLL = 113
LINKTYPE_IPV4 = 228
LINKTYPE_IPV6 = 229

_PCAP_MAGIC_LE_US = b"\xd4\xc3\xb2\xa1"
_PCAP_MAGIC_BE_US = b"\xa1\xb2\xc3\xd4"
_PCAP_MAGIC_LE_NS = b"\x4d\x3c\xb2\xa1"
_PCAP_MAGIC_BE_NS = b"\xa1\xb2\x3c\x4d"
_PCAPNG_SHB_TYPE = 0x0A0D0D0A
_PCAPNG_BOM = 0x1A2B3C4D

# A single frame should never legitimately exceed this; guards malformed length fields.
_MAX_FRAME_BYTES = 262_144


@dataclass(frozen=True)
class RawFrame:
    """One captured frame with its container-level metadata."""

    timestamp: float  # epoch seconds, floating point
    captured_length: int  # bytes actually stored (snaplen limited)
    original_length: int  # bytes seen on the wire
    link_type: int
    data: bytes


class CaptureFormatError(ValueError):
    """Raised when a file is not a recognisable pcap or pcapng capture."""


def detect_format(path: str | Path) -> str:
    """Return ``"pcap"``, ``"pcapng"`` or raise :class:`CaptureFormatError`."""

    with open(path, "rb") as handle:
        head = handle.read(4)
    if len(head) < 4:
        raise CaptureFormatError("File is too small to be a capture.")
    if head in (_PCAP_MAGIC_LE_US, _PCAP_MAGIC_BE_US, _PCAP_MAGIC_LE_NS, _PCAP_MAGIC_BE_NS):
        return "pcap"
    if struct.unpack("<I", head)[0] == _PCAPNG_SHB_TYPE:
        return "pcapng"
    raise CaptureFormatError("Unrecognised capture format (expected pcap or pcapng magic bytes).")


def read_frames(path: str | Path, max_frames: int = 200_000) -> Iterator[RawFrame]:
    """Yield frames from a pcap or pcapng file, auto-detecting the container."""

    fmt = detect_format(path)
    reader = _read_pcap if fmt == "pcap" else _read_pcapng
    yield from reader(path, max_frames)


def _read_pcap(path: str | Path, max_frames: int) -> Iterator[RawFrame]:
    with open(path, "rb") as handle:
        header = handle.read(24)
        if len(header) < 24:
            raise CaptureFormatError("Truncated pcap global header.")
        magic = header[:4]
        if magic in (_PCAP_MAGIC_LE_US, _PCAP_MAGIC_LE_NS):
            endian = "<"
        elif magic in (_PCAP_MAGIC_BE_US, _PCAP_MAGIC_BE_NS):
            endian = ">"
        else:  # pragma: no cover - detect_format already gated this
            raise CaptureFormatError("Unknown pcap magic.")
        nanosecond = magic in (_PCAP_MAGIC_LE_NS, _PCAP_MAGIC_BE_NS)
        link_type = struct.unpack(endian + "I", header[20:24])[0]
        divisor = 1_000_000_000 if nanosecond else 1_000_000
        emitted = 0
        while emitted < max_frames:
            record = handle.read(16)
            if len(record) < 16:
                break
            ts_sec, ts_frac, incl_len, _orig_len = struct.unpack(endian + "IIII", record)
            if incl_len > _MAX_FRAME_BYTES:
                break
            data = handle.read(incl_len)
            if len(data) < incl_len:
                break
            yield RawFrame(
                timestamp=ts_sec + ts_frac / divisor,
                captured_length=incl_len,
                original_length=_orig_len,
                link_type=link_type,
                data=data,
            )
            emitted += 1


def _read_pcapng(path: str | Path, max_frames: int) -> Iterator[RawFrame]:
    with open(path, "rb") as handle:
        endian = "<"
        interfaces: list[tuple[int, int]] = []  # (link_type, ts_resolution_divisor)
        emitted = 0
        while emitted < max_frames:
            prefix = handle.read(8)
            if len(prefix) < 8:
                break
            block_type = struct.unpack(endian + "I", prefix[:4])[0]
            total_length = struct.unpack(endian + "I", prefix[4:8])[0]
            if block_type == _PCAPNG_SHB_TYPE:
                # Re-read the length with the byte order the section declares.
                bom_bytes = handle.read(4)
                if len(bom_bytes) < 4:
                    break
                if struct.unpack("<I", bom_bytes)[0] == _PCAPNG_BOM:
                    endian = "<"
                else:
                    endian = ">"
                total_length = struct.unpack(endian + "I", prefix[4:8])[0]
                remaining = total_length - 12
                if remaining < 0 or remaining > _MAX_FRAME_BYTES:
                    break
                handle.read(remaining)  # skip the rest of the section header
                interfaces = []
                continue
            if total_length < 12 or total_length > _MAX_FRAME_BYTES:
                break
            body = handle.read(total_length - 8)
            if len(body) < total_length - 8:
                break
            body = body[:-4]  # drop the trailing block-total-length echo
            if block_type == 0x00000001:  # Interface Description Block
                interfaces.append(_parse_idb(body, endian))
            elif block_type == 0x00000006:  # Enhanced Packet Block
                frame = _parse_epb(body, endian, interfaces)
                if frame is not None:
                    yield frame
                    emitted += 1
            elif block_type == 0x00000003:  # Simple Packet Block
                frame = _parse_spb(body, endian, interfaces)
                if frame is not None:
                    yield frame
                    emitted += 1


def _parse_idb(body: bytes, endian: str) -> tuple[int, int]:
    if len(body) < 8:
        return (LINKTYPE_ETHERNET, 1_000_000)
    link_type = struct.unpack(endian + "H", body[:2])[0]
    divisor = 1_000_000
    options = body[8:]
    offset = 0
    while offset + 4 <= len(options):
        code, length = struct.unpack(endian + "HH", options[offset : offset + 4])
        offset += 4
        value = options[offset : offset + length]
        if code == 0:  # opt_endofopt
            break
        if code == 9 and length >= 1:  # if_tsresol
            raw = value[0]
            if raw & 0x80:
                divisor = 1 << (raw & 0x7F)
            else:
                divisor = 10 ** (raw & 0x7F)
        offset += length + ((4 - length % 4) % 4)  # options are 32-bit padded
    return (link_type, divisor)


def _parse_epb(body: bytes, endian: str, interfaces: list[tuple[int, int]]):
    if len(body) < 20:
        return None
    iface_id, ts_high, ts_low, cap_len, orig_len = struct.unpack(endian + "IIIII", body[:20])
    link_type, divisor = interfaces[iface_id] if iface_id < len(interfaces) else (LINKTYPE_ETHERNET, 1_000_000)
    if cap_len > _MAX_FRAME_BYTES:
        return None
    data = body[20 : 20 + cap_len]
    if len(data) < cap_len:
        return None
    ticks = (ts_high << 32) | ts_low
    return RawFrame(
        timestamp=ticks / divisor,
        captured_length=cap_len,
        original_length=orig_len,
        link_type=link_type,
        data=data,
    )


def _parse_spb(body: bytes, endian: str, interfaces: list[tuple[int, int]]):
    if len(body) < 4:
        return None
    orig_len = struct.unpack(endian + "I", body[:4])[0]
    link_type, _divisor = interfaces[0] if interfaces else (LINKTYPE_ETHERNET, 1_000_000)
    data = body[4:]
    if orig_len > _MAX_FRAME_BYTES:
        return None
    return RawFrame(
        timestamp=0.0,
        captured_length=min(len(data), orig_len),
        original_length=orig_len,
        link_type=link_type,
        data=data[:orig_len],
    )
