"""Independent parser validation against a real capture decoded by TShark.

``backend/tests/fixtures/real_capture.pcap`` was captured on a live interface with
``tshark`` (not our own packet builder). The expectations below are exactly what TShark
reported for that file, so this is a genuine reference-implementation comparison. See
``docs/validation/packet-parser-validation.md`` for the full side-by-side results.
"""

from pathlib import Path

from app.net.parse import read_capture

FIXTURE = Path(__file__).parent / "fixtures" / "real_capture.pcap"


def _flags(packet):
    return "".join(name for name, on in (packet.get("tcp_flags") or {}).items() if on)


def test_matches_tshark_on_real_capture():
    result = read_capture(FIXTURE)
    packets = result["packets"]
    # TShark reported exactly 20 packets.
    assert len(packets) == 20

    # Frames 1-6: ICMP echo request/reply between the host and 8.8.8.8.
    for packet in packets[:6]:
        assert packet["protocol"] == "ICMP"
        assert {packet["source"], packet["destination"]} == {"172.30.27.23", "8.8.8.8"}

    # Frames 7-8: DNS query/response, UDP ports 54032 <-> 53 (as TShark reported).
    assert packets[6]["protocol"] == "DNS"
    assert packets[6]["src_port"] == 54032 and packets[6]["dst_port"] == 53
    assert packets[7]["src_port"] == 53 and packets[7]["dst_port"] == 54032

    # Frames 9-11: TCP three-way handshake with TShark's exact flag bytes.
    assert _flags(packets[8]) == "SYN"  # 0x0002
    assert packets[8]["tcp_flags"]["SYN"] and not packets[8]["tcp_flags"]["ACK"]
    assert packets[9]["tcp_flags"]["SYN"] and packets[9]["tcp_flags"]["ACK"]  # 0x0012
    assert packets[10]["tcp_flags"]["ACK"] and not packets[10]["tcp_flags"]["SYN"]  # 0x0010

    # Frame 12: HTTP over the established connection (TShark labelled it HTTP).
    assert packets[11]["protocol"] == "HTTP"
    assert packets[11]["dst_port"] == 80


def test_protocol_distribution_matches_reference():
    summary = read_capture(FIXTURE)["summary"]
    distribution = summary["protocol_distribution"]
    assert distribution["ICMP"] == 6
    assert distribution["DNS"] == 2
    assert summary["packet_count"] == 20
