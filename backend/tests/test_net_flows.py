"""Flow-extraction and capture-metric tests with hand-verified expectations."""

import pytest

from app.net.flows import extract_flows, FEATURE_IDS
from app.net.metrics import capture_metrics
from app.net.parse import read_capture
from app.net.parse import synth


def _eth(src_ip, dst_ip, payload, smac="aa:bb:cc:00:00:01", dmac="aa:bb:cc:00:00:02", proto=6):
    return synth.ethernet(dmac, smac, 0x0800, synth.ipv4(src_ip, dst_ip, proto, payload))


def _build_capture(tmp_path):
    client, server = "10.0.0.1", "10.0.0.2"
    data = synth.tcp(51000, 80, 1001, 5001, 0x18, payload=b"GET / HTTP/1.1\r\n\r\n")  # PSH,ACK
    frames = [
        (1.000, _eth(client, server, synth.tcp(51000, 80, 1000, 0, 0x02))),  # SYN
        (1.010, _eth(server, client, synth.tcp(80, 51000, 5000, 1001, 0x12),  # SYN-ACK
                     smac="aa:bb:cc:00:00:02", dmac="aa:bb:cc:00:00:01")),
        (1.020, _eth(client, server, synth.tcp(51000, 80, 1001, 5001, 0x10))),  # ACK
        (1.030, _eth(client, server, data)),  # data
        (1.200, _eth(client, server, data)),  # same segment -> retransmission
        (2.000, _eth(client, "8.8.8.8", synth.udp(40000, 53, synth.dns_query(1, "a.com")), proto=17)),
    ]
    capture = tmp_path / "flows.pcap"
    synth.write_pcap(capture, frames)
    return capture


def test_flow_extraction_and_features(tmp_path):
    packets = read_capture(_build_capture(tmp_path))["packets"]
    flows = extract_flows(packets)
    assert len(flows) == 2
    tcp_flow = next(f for f in flows if f["transport"] == "tcp")
    feats = tcp_flow["features"]
    assert set(FEATURE_IDS).issubset(feats.keys())
    assert feats["tcp_syn_count"] == 2  # SYN + SYN-ACK
    assert feats["fwd_packets"] == 4 and feats["bwd_packets"] == 1
    assert feats["retransmission_count"] == 1  # the duplicated data segment
    assert feats["observed_rtt"] == pytest.approx(0.010, abs=1e-6)
    assert feats["connection_establishment"] == pytest.approx(0.020, abs=1e-6)
    # Forward/backward ratio is available because backward bytes exist.
    assert tcp_flow["evidence"]["observed_rtt"]["provenance"] == "derived"


def test_single_point_udp_loss_is_unavailable(tmp_path):
    packets = read_capture(_build_capture(tmp_path))["packets"]
    flows = extract_flows(packets)
    metrics = capture_metrics(packets, flows)
    assert metrics["metrics"]["udp_packet_loss"]["provenance"] == "unavailable"
    assert metrics["metrics"]["udp_packet_loss"]["value"] is None
    assert metrics["metrics"]["tcp_retransmission_rate"]["value"] is not None
    assert metrics["flow_count"] == 2


def test_zero_duration_rate_unavailable(tmp_path):
    frame = _eth("10.0.0.1", "10.0.0.2", synth.tcp(51000, 80, 1, 0, 0x02))
    capture = tmp_path / "single.pcap"
    synth.write_pcap(capture, [(5.0, frame)])
    flows = extract_flows(read_capture(capture)["packets"])
    assert flows[0]["features"]["packets_per_second"] is None
    assert flows[0]["evidence"]["packets_per_second"]["provenance"] == "unavailable"
