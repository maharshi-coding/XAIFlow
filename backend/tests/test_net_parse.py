"""Packet-engine tests against synthetic captures with independently known values."""

from app.net.parse import read_capture, summarize_packets
from app.net.parse.pcap import CaptureFormatError, detect_format
from app.net.parse import synth
import pytest


def _tcp_frame(flags, sport=51000, dport=80, seq=0, ack=0, payload=b""):
    segment = synth.tcp(sport, dport, seq, ack, flags, payload)
    packet = synth.ipv4("10.0.0.1", "10.0.0.2", 6, segment)
    return synth.ethernet("aa:bb:cc:00:00:02", "aa:bb:cc:00:00:01", 0x0800, packet)


def test_detects_pcap_and_rejects_garbage(tmp_path):
    capture = tmp_path / "c.pcap"
    synth.write_pcap(capture, [(1.0, _tcp_frame(0x02))])
    assert detect_format(capture) == "pcap"
    bad = tmp_path / "bad.bin"
    bad.write_bytes(b"not a capture at all")
    with pytest.raises(CaptureFormatError):
        detect_format(bad)


def test_decodes_tcp_handshake_fields(tmp_path):
    capture = tmp_path / "handshake.pcap"
    synth.write_pcap(
        capture,
        [
            (1.000, _tcp_frame(0x02, seq=1000)),  # SYN
            (1.010, synth.ethernet(  # SYN-ACK reverse direction
                "aa:bb:cc:00:00:01", "aa:bb:cc:00:00:02", 0x0800,
                synth.ipv4("10.0.0.2", "10.0.0.1", 6, synth.tcp(80, 51000, 5000, 1001, 0x12)),
            )),
            (1.020, _tcp_frame(0x10, seq=1001, ack=5001)),  # ACK
        ],
    )
    result = read_capture(capture)
    packets = result["packets"]
    assert len(packets) == 3
    syn = packets[0]
    assert syn["protocol"] == "TCP"
    assert syn["source"] == "10.0.0.1" and syn["destination"] == "10.0.0.2"
    assert syn["src_port"] == 51000 and syn["dst_port"] == 80
    assert syn["tcp_flags"]["SYN"] is True and syn["tcp_flags"]["ACK"] is False
    assert packets[1]["tcp_flags"]["SYN"] and packets[1]["tcp_flags"]["ACK"]
    assert packets[2]["tcp_flags"]["ACK"] and not packets[2]["tcp_flags"]["SYN"]
    assert result["summary"]["protocol_distribution"]["TCP"] == 3
    assert result["summary"]["conversations"] == 1
    assert result["summary"]["capture_duration"] == pytest.approx(0.02, abs=1e-6)


def test_decodes_udp_dns_and_icmp(tmp_path):
    dns = synth.udp(50000, 53, synth.dns_query(0x1234, "example.com", qtype=1))
    dns_frame = synth.ethernet(
        "aa:bb:cc:00:00:02", "aa:bb:cc:00:00:01", 0x0800, synth.ipv4("10.0.0.1", "8.8.8.8", 17, dns)
    )
    icmp = synth.ipv4("10.0.0.1", "10.0.0.3", 1, synth.icmp_echo(7, 1))
    icmp_frame = synth.ethernet("aa:bb:cc:00:00:03", "aa:bb:cc:00:00:01", 0x0800, icmp)
    capture = tmp_path / "mixed.pcap"
    synth.write_pcap(capture, [(2.0, dns_frame), (2.5, icmp_frame)])
    packets = read_capture(capture)["packets"]
    assert packets[0]["protocol"] == "DNS"
    dns_layer = next(layer for layer in packets[0]["layers"] if layer["protocol"] == "DNS")
    assert dns_layer["fields"]["questions"][0] == {"name": "example.com", "type": "A"}
    assert packets[1]["protocol"] == "ICMP"
    icmp_layer = next(layer for layer in packets[1]["layers"] if layer["protocol"] == "ICMP")
    assert icmp_layer["fields"]["type_name"] == "Echo Request"


def test_decodes_arp(tmp_path):
    frame = synth.ethernet("ff:ff:ff:ff:ff:ff", "aa:bb:cc:00:00:01", 0x0806, synth.arp("aa:bb:cc:00:00:01", "10.0.0.1", "10.0.0.2"))
    capture = tmp_path / "arp.pcap"
    synth.write_pcap(capture, [(1.0, frame)])
    packet = read_capture(capture)["packets"][0]
    assert packet["protocol"] == "ARP"
    arp_layer = next(layer for layer in packet["layers"] if layer["protocol"] == "ARP")
    assert arp_layer["fields"]["operation"] == "request"
    assert arp_layer["fields"]["sender_ip"] == "10.0.0.1"
    assert arp_layer["fields"]["target_ip"] == "10.0.0.2"


def test_truncated_record_stops_cleanly(tmp_path):
    capture = tmp_path / "truncated.pcap"
    synth.write_pcap(capture, [(1.0, _tcp_frame(0x02))])
    raw = capture.read_bytes()
    capture.write_bytes(raw[:-10])  # chop the last frame's payload
    result = read_capture(capture)
    assert isinstance(result["packets"], list)  # no crash on truncated input


def test_empty_summary_is_safe():
    assert summarize_packets([])["packet_count"] == 0
