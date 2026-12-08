"""Protocol dissection for captured frames.

Each frame is decoded into an ordered list of layers (Ethernet -> IP -> TCP/UDP
-> application) plus a flattened summary used by the flow extractor and the
packet-inspection table.  Every reader is bounds-checked: a short or malformed
frame degrades to a ``Malformed`` / ``Raw`` layer rather than raising, because
captures are untrusted input.

Only legitimately observable header fields are extracted.  Encrypted payloads
(e.g. TLS application data) are never decrypted; TLS dissection is limited to
clear-text handshake metadata such as the SNI server name.
"""

from __future__ import annotations

import socket
import struct
from typing import Any

from .pcap import (
    LINKTYPE_ETHERNET,
    LINKTYPE_IPV4,
    LINKTYPE_IPV6,
    LINKTYPE_LINUX_SLL,
    LINKTYPE_NULL,
    LINKTYPE_RAW,
    LINKTYPE_RAW_ALT,
    RawFrame,
)

ETHERTYPE_IPV4 = 0x0800
ETHERTYPE_ARP = 0x0806
ETHERTYPE_IPV6 = 0x86DD
ETHERTYPE_VLAN = 0x8100

IP_PROTO_ICMP = 1
IP_PROTO_TCP = 6
IP_PROTO_UDP = 17
IP_PROTO_ICMPV6 = 58

_TCP_FLAG_BITS = [
    ("FIN", 0x01),
    ("SYN", 0x02),
    ("RST", 0x04),
    ("PSH", 0x08),
    ("ACK", 0x10),
    ("URG", 0x20),
    ("ECE", 0x40),
    ("CWR", 0x80),
]
_WELL_KNOWN = {
    20: "FTP-DATA",
    21: "FTP",
    22: "SSH",
    23: "TELNET",
    25: "SMTP",
    53: "DNS",
    67: "DHCP",
    68: "DHCP",
    80: "HTTP",
    110: "POP3",
    123: "NTP",
    143: "IMAP",
    443: "HTTPS",
    3389: "RDP",
    8080: "HTTP",
}
_DNS_TYPES = {1: "A", 2: "NS", 5: "CNAME", 6: "SOA", 12: "PTR", 15: "MX", 16: "TXT", 28: "AAAA", 33: "SRV"}
_DHCP_MSG = {1: "DISCOVER", 2: "OFFER", 3: "REQUEST", 4: "DECLINE", 5: "ACK", 6: "NAK", 7: "RELEASE", 8: "INFORM"}
_TLS_CONTENT = {20: "ChangeCipherSpec", 21: "Alert", 22: "Handshake", 23: "ApplicationData"}
_TLS_VERSION = {0x0301: "TLS 1.0", 0x0302: "TLS 1.1", 0x0303: "TLS 1.2", 0x0304: "TLS 1.3"}


def _mac(raw: bytes) -> str:
    return ":".join(f"{byte:02x}" for byte in raw)


def _ipv4(raw: bytes) -> str:
    return socket.inet_ntop(socket.AF_INET, raw)


def _ipv6(raw: bytes) -> str:
    return socket.inet_ntop(socket.AF_INET6, raw)


class Layer:
    __slots__ = ("protocol", "fields")

    def __init__(self, protocol: str, fields: dict[str, Any]):
        self.protocol = protocol
        self.fields = fields

    def as_dict(self) -> dict[str, Any]:
        return {"protocol": self.protocol, "fields": self.fields}


def decode_frame(frame: RawFrame, number: int, base_time: float | None) -> dict[str, Any]:
    """Return the structured, JSON-serialisable dissection of one frame."""

    summary: dict[str, Any] = {
        "number": number,
        "timestamp": frame.timestamp,
        "time_relative": 0.0 if base_time is None else round(frame.timestamp - base_time, 9),
        "length": frame.original_length,
        "captured_length": frame.captured_length,
        "source": None,
        "destination": None,
        "protocol": "UNKNOWN",
        "transport": None,
        "src_port": None,
        "dst_port": None,
        "info": "",
    }
    layers: list[Layer] = []
    payload, l3_type = _link_layer(frame, layers)
    if l3_type == ETHERTYPE_IPV4:
        _decode_ipv4(payload, layers, summary)
    elif l3_type == ETHERTYPE_IPV6:
        _decode_ipv6(payload, layers, summary)
    elif l3_type == ETHERTYPE_ARP:
        _decode_arp(payload, layers, summary)
    elif payload:
        layers.append(Layer("Raw", {"bytes": len(payload)}))
    summary["layers"] = [layer.as_dict() for layer in layers]
    if not summary["info"]:
        summary["info"] = f"{summary['protocol']} {summary['source'] or ''} -> {summary['destination'] or ''}".strip()
    return summary


def _link_layer(frame: RawFrame, layers: list[Layer]) -> tuple[bytes, int | None]:
    data = frame.data
    link = frame.link_type
    if link == LINKTYPE_ETHERNET:
        if len(data) < 14:
            layers.append(Layer("Malformed", {"reason": "Ethernet frame shorter than 14 bytes."}))
            return b"", None
        dst, src, ethertype = data[0:6], data[6:12], struct.unpack("!H", data[12:14])[0]
        offset = 14
        if ethertype == ETHERTYPE_VLAN and len(data) >= 18:
            vlan = struct.unpack("!H", data[14:16])[0]
            ethertype = struct.unpack("!H", data[16:18])[0]
            offset = 18
            layers.append(Layer("Ethernet", {"source": _mac(src), "destination": _mac(dst), "vlan_id": vlan & 0x0FFF}))
        else:
            layers.append(Layer("Ethernet", {"source": _mac(src), "destination": _mac(dst), "ethertype": hex(ethertype)}))
        return data[offset:], ethertype
    if link in (LINKTYPE_RAW, LINKTYPE_RAW_ALT, LINKTYPE_IPV4, LINKTYPE_IPV6):
        if not data:
            return b"", None
        version = data[0] >> 4
        return data, ETHERTYPE_IPV6 if version == 6 else ETHERTYPE_IPV4
    if link == LINKTYPE_NULL and len(data) >= 4:
        family = struct.unpack("=I", data[:4])[0]
        layers.append(Layer("Loopback", {"address_family": family}))
        return data[4:], ETHERTYPE_IPV6 if family in (24, 28, 30) else ETHERTYPE_IPV4
    if link == LINKTYPE_LINUX_SLL and len(data) >= 16:
        ethertype = struct.unpack("!H", data[14:16])[0]
        layers.append(Layer("Linux SLL", {"ethertype": hex(ethertype)}))
        return data[16:], ethertype
    layers.append(Layer("Unsupported link", {"link_type": link}))
    return b"", None


def _decode_ipv4(data: bytes, layers: list[Layer], summary: dict[str, Any]) -> None:
    if len(data) < 20:
        layers.append(Layer("Malformed", {"reason": "IPv4 header shorter than 20 bytes."}))
        return
    ihl = (data[0] & 0x0F) * 4
    total_length = struct.unpack("!H", data[2:4])[0]
    identification = struct.unpack("!H", data[4:6])[0]
    flags_frag = struct.unpack("!H", data[6:8])[0]
    ttl = data[8]
    proto = data[9]
    checksum = struct.unpack("!H", data[10:12])[0]
    src, dst = _ipv4(data[12:16]), _ipv4(data[16:20])
    summary.update({"source": src, "destination": dst, "ip_version": 4})
    layers.append(
        Layer(
            "IPv4",
            {
                "source": src,
                "destination": dst,
                "ttl": ttl,
                "protocol": proto,
                "header_length": ihl,
                "total_length": total_length,
                "identification": identification,
                "dont_fragment": bool(flags_frag & 0x4000),
                "more_fragments": bool(flags_frag & 0x2000),
                "fragment_offset": (flags_frag & 0x1FFF) * 8,
                "checksum": hex(checksum),
                "dscp": data[1] >> 2,
            },
        )
    )
    _decode_transport(proto, data[ihl : total_length or len(data)], layers, summary)


def _decode_arp(data: bytes, layers: list[Layer], summary: dict[str, Any]) -> None:
    if len(data) < 28:
        layers.append(Layer("Malformed", {"reason": "ARP packet shorter than 28 bytes."}))
        return
    opcode = struct.unpack("!H", data[6:8])[0]
    sender_mac, sender_ip = _mac(data[8:14]), _ipv4(data[14:18])
    target_mac, target_ip = _mac(data[18:24]), _ipv4(data[24:28])
    op_name = {1: "request", 2: "reply"}.get(opcode, f"opcode {opcode}")
    summary.update({"protocol": "ARP", "source": sender_ip, "destination": target_ip})
    summary["info"] = (
        f"ARP who-has {target_ip}? tell {sender_ip}" if opcode == 1 else f"ARP {sender_ip} is-at {sender_mac}"
    )
    layers.append(
        Layer(
            "ARP",
            {
                "operation": op_name,
                "sender_mac": sender_mac,
                "sender_ip": sender_ip,
                "target_mac": target_mac,
                "target_ip": target_ip,
            },
        )
    )


def _decode_ipv6(data: bytes, layers: list[Layer], summary: dict[str, Any]) -> None:
    if len(data) < 40:
        layers.append(Layer("Malformed", {"reason": "IPv6 header shorter than 40 bytes."}))
        return
    payload_length = struct.unpack("!H", data[4:6])[0]
    next_header = data[6]
    hop_limit = data[7]
    src, dst = _ipv6(data[8:24]), _ipv6(data[24:40])
    summary.update({"source": src, "destination": dst, "ip_version": 6})
    layers.append(
        Layer(
            "IPv6",
            {
                "source": src,
                "destination": dst,
                "next_header": next_header,
                "hop_limit": hop_limit,
                "payload_length": payload_length,
                "traffic_class": ((data[0] & 0x0F) << 4) | (data[1] >> 4),
                "flow_label": struct.unpack("!I", b"\x00" + data[1:4])[0] & 0xFFFFF,
            },
        )
    )
    _decode_transport(next_header, data[40:], layers, summary)


def _decode_transport(proto: int, data: bytes, layers: list[Layer], summary: dict[str, Any]) -> None:
    if proto == IP_PROTO_TCP:
        _decode_tcp(data, layers, summary)
    elif proto == IP_PROTO_UDP:
        _decode_udp(data, layers, summary)
    elif proto == IP_PROTO_ICMP:
        _decode_icmp(data, layers, summary)
    elif proto == IP_PROTO_ICMPV6:
        _decode_icmpv6(data, layers, summary)
    else:
        summary["protocol"] = f"IP-PROTO-{proto}"
        if data:
            layers.append(Layer("Payload", {"protocol": proto, "bytes": len(data)}))


def _tcp_flag_map(flag_byte: int) -> dict[str, bool]:
    return {name: bool(flag_byte & bit) for name, bit in _TCP_FLAG_BITS}


def _decode_tcp(data: bytes, layers: list[Layer], summary: dict[str, Any]) -> None:
    if len(data) < 20:
        layers.append(Layer("Malformed", {"reason": "TCP header shorter than 20 bytes."}))
        return
    src_port, dst_port, seq, ack = struct.unpack("!HHII", data[:12])
    data_offset = (data[12] >> 4) * 4
    flag_byte = data[13]
    window = struct.unpack("!H", data[14:16])[0]
    checksum = struct.unpack("!H", data[16:18])[0]
    flags = _tcp_flag_map(flag_byte)
    payload_length = max(0, len(data) - data_offset)
    summary.update(
        {
            "protocol": "TCP",
            "transport": "tcp",
            "src_port": src_port,
            "dst_port": dst_port,
            "tcp_flags": flags,
            "tcp_seq": seq,
            "tcp_ack": ack,
            "tcp_window": window,
            "payload_length": payload_length,
        }
    )
    active = [name for name, value in flags.items() if value]
    summary["info"] = (
        f"{src_port} -> {dst_port} [{', '.join(active) or 'NONE'}] Seq={seq} Ack={ack} Win={window} Len={payload_length}"
    )
    layers.append(
        Layer(
            "TCP",
            {
                "source_port": src_port,
                "destination_port": dst_port,
                "sequence": seq,
                "acknowledgment": ack,
                "header_length": data_offset,
                "flags": flags,
                "window_size": window,
                "checksum": hex(checksum),
                "payload_length": payload_length,
            },
        )
    )
    _decode_application(src_port, dst_port, data[data_offset:], layers, summary, "tcp")


def _decode_udp(data: bytes, layers: list[Layer], summary: dict[str, Any]) -> None:
    if len(data) < 8:
        layers.append(Layer("Malformed", {"reason": "UDP header shorter than 8 bytes."}))
        return
    src_port, dst_port, length, checksum = struct.unpack("!HHHH", data[:8])
    payload = data[8:length] if 8 <= length <= len(data) else data[8:]
    summary.update(
        {
            "protocol": "UDP",
            "transport": "udp",
            "src_port": src_port,
            "dst_port": dst_port,
            "payload_length": len(payload),
        }
    )
    summary["info"] = f"{src_port} -> {dst_port} Len={len(payload)}"
    layers.append(
        Layer(
            "UDP",
            {
                "source_port": src_port,
                "destination_port": dst_port,
                "length": length,
                "checksum": hex(checksum),
                "payload_length": len(payload),
            },
        )
    )
    _decode_application(src_port, dst_port, payload, layers, summary, "udp")


def _decode_icmp(data: bytes, layers: list[Layer], summary: dict[str, Any]) -> None:
    if len(data) < 4:
        layers.append(Layer("Malformed", {"reason": "ICMP header shorter than 4 bytes."}))
        return
    icmp_type, code = data[0], data[1]
    names = {0: "Echo Reply", 3: "Destination Unreachable", 8: "Echo Request", 11: "Time Exceeded"}
    summary.update({"protocol": "ICMP", "transport": "icmp"})
    fields = {"type": icmp_type, "code": code, "type_name": names.get(icmp_type, "Other")}
    if icmp_type in (0, 8) and len(data) >= 8:
        identifier, sequence = struct.unpack("!HH", data[4:8])
        fields.update({"identifier": identifier, "sequence": sequence})
        summary["info"] = f"ICMP {names.get(icmp_type)} id={identifier} seq={sequence}"
    else:
        summary["info"] = f"ICMP {fields['type_name']}"
    layers.append(Layer("ICMP", fields))


def _decode_icmpv6(data: bytes, layers: list[Layer], summary: dict[str, Any]) -> None:
    if len(data) < 4:
        layers.append(Layer("Malformed", {"reason": "ICMPv6 header shorter than 4 bytes."}))
        return
    icmp_type, code = data[0], data[1]
    names = {128: "Echo Request", 129: "Echo Reply", 135: "Neighbor Solicitation", 136: "Neighbor Advertisement"}
    summary.update({"protocol": "ICMPv6", "transport": "icmpv6"})
    summary["info"] = f"ICMPv6 {names.get(icmp_type, 'Type ' + str(icmp_type))}"
    layers.append(Layer("ICMPv6", {"type": icmp_type, "code": code, "type_name": names.get(icmp_type, "Other")}))


def _decode_application(src: int, dst: int, payload: bytes, layers, summary, transport: str) -> None:
    if not payload:
        return
    if 53 in (src, dst):
        _decode_dns(payload, layers, summary)
    elif transport == "udp" and {src, dst} & {67, 68}:
        _decode_dhcp(payload, layers, summary)
    elif transport == "tcp" and (dst == 443 or src == 443):
        _decode_tls(payload, layers, summary)
    elif transport == "tcp" and {src, dst} & {80, 8080}:
        _decode_http(payload, layers, summary)
    else:
        service = _WELL_KNOWN.get(dst) or _WELL_KNOWN.get(src)
        if service:
            summary["application"] = service


def _read_dns_name(data: bytes, offset: int) -> tuple[str, int]:
    labels: list[str] = []
    jumped = False
    end = offset
    hops = 0
    while 0 <= offset < len(data) and hops < 128:
        length = data[offset]
        if length == 0:
            offset += 1
            if not jumped:
                end = offset
            break
        if length & 0xC0 == 0xC0:
            if offset + 2 > len(data):
                break
            pointer = ((length & 0x3F) << 8) | data[offset + 1]
            if not jumped:
                end = offset + 2
            offset = pointer
            jumped = True
            hops += 1
            continue
        labels.append(data[offset + 1 : offset + 1 + length].decode("ascii", "replace"))
        offset += 1 + length
        if not jumped:
            end = offset
    return ".".join(labels), end


def _decode_dns(payload: bytes, layers, summary) -> None:
    if len(payload) < 12:
        return
    txn_id, flags, qd, an, _ns, _ar = struct.unpack("!HHHHHH", payload[:12])
    is_response = bool(flags & 0x8000)
    summary["protocol"] = "DNS"
    summary["application"] = "DNS"
    questions = []
    offset = 12
    for _ in range(min(qd, 20)):
        name, offset = _read_dns_name(payload, offset)
        if offset + 4 > len(payload):
            break
        qtype, _qclass = struct.unpack("!HH", payload[offset : offset + 4])
        offset += 4
        questions.append({"name": name, "type": _DNS_TYPES.get(qtype, str(qtype))})
    summary["info"] = ("DNS response" if is_response else "DNS query") + (
        f" {questions[0]['type']} {questions[0]['name']}" if questions else ""
    )
    layers.append(
        Layer(
            "DNS",
            {
                "transaction_id": txn_id,
                "response": is_response,
                "question_count": qd,
                "answer_count": an,
                "questions": questions,
            },
        )
    )


def _decode_dhcp(payload: bytes, layers, summary) -> None:
    if len(payload) < 240 or payload[236:240] != b"\x63\x82\x53\x63":
        return
    op = payload[0]
    message_type = None
    offset = 240
    while offset + 2 <= len(payload):
        code = payload[offset]
        if code == 255:
            break
        if code == 0:
            offset += 1
            continue
        length = payload[offset + 1]
        value = payload[offset + 2 : offset + 2 + length]
        if code == 53 and value:
            message_type = _DHCP_MSG.get(value[0], str(value[0]))
        offset += 2 + length
    summary["protocol"] = "DHCP"
    summary["application"] = "DHCP"
    summary["info"] = f"DHCP {message_type or ('Request' if op == 1 else 'Reply')}"
    layers.append(Layer("DHCP", {"op": "request" if op == 1 else "reply", "message_type": message_type}))


def _decode_http(payload: bytes, layers, summary) -> None:
    try:
        head = payload[:256].decode("ascii", "replace")
    except Exception:  # pragma: no cover - decode uses replace, never raises
        return
    first = head.split("\r\n", 1)[0]
    methods = ("GET", "POST", "PUT", "DELETE", "HEAD", "OPTIONS", "PATCH")
    if first.startswith(methods) or first.startswith("HTTP/"):
        summary["protocol"] = "HTTP"
        summary["application"] = "HTTP"
        summary["info"] = f"HTTP {first[:80]}"
        layers.append(Layer("HTTP", {"start_line": first[:120]}))


def _decode_tls(payload: bytes, layers, summary) -> None:
    if len(payload) < 5 or payload[0] not in _TLS_CONTENT:
        return
    content_type = _TLS_CONTENT[payload[0]]
    version = struct.unpack("!H", payload[1:3])[0]
    fields: dict[str, Any] = {"content_type": content_type, "version": _TLS_VERSION.get(version, hex(version))}
    sni = _tls_sni(payload) if payload[0] == 22 else None
    if sni:
        fields["server_name"] = sni
    summary["protocol"] = "TLS"
    summary["application"] = "TLS"
    summary["info"] = f"TLS {content_type}" + (f" SNI={sni}" if sni else "")
    layers.append(Layer("TLS", fields))


def _tls_sni(payload: bytes) -> str | None:
    """Extract the SNI from a TLS ClientHello (observable handshake metadata only)."""
    try:
        if len(payload) < 43 or payload[5] != 0x01:  # handshake type 1 = ClientHello
            return None
        offset = 43  # record(5) + handshake(4) + version(2) + random(32)
        session_len = payload[offset]
        offset += 1 + session_len
        cipher_len = struct.unpack("!H", payload[offset : offset + 2])[0]
        offset += 2 + cipher_len
        comp_len = payload[offset]
        offset += 1 + comp_len
        if offset + 2 > len(payload):
            return None
        offset += 2  # extensions total length
        while offset + 4 <= len(payload):
            ext_type, ext_len = struct.unpack("!HH", payload[offset : offset + 4])
            offset += 4
            if ext_type == 0x0000:  # server_name
                name_offset = offset + 5  # list len(2) + type(1) + name len(2)
                name_len = struct.unpack("!H", payload[offset + 3 : offset + 5])[0]
                return payload[name_offset : name_offset + name_len].decode("ascii", "replace")
            offset += ext_len
    except (struct.error, IndexError):
        return None
    return None
