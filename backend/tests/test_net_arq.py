"""ARQ simulation tests: exact Stop-and-Wait timing + protocol-distinguishing behaviour."""

import pytest

from app.net.dcn.arq import go_back_n, selective_repeat, stop_and_wait


def test_stop_and_wait_no_loss_timing():
    # cycle per packet = t_frame + 2·t_prop = 1 + 4 = 5; 3 packets -> 15; efficiency = 1/5
    result = stop_and_wait(packets=3, t_frame=1, t_prop=2, timeout=10)
    assert result.total_time == pytest.approx(15)
    assert result.efficiency == pytest.approx(0.2)
    assert result.packets_sent == 3 and result.retransmissions == 0
    assert result.delivered == 3


def test_stop_and_wait_recovers_from_data_loss():
    result = stop_and_wait(packets=3, t_frame=1, t_prop=2, timeout=8, drop_data=[1])
    assert result.delivered == 3
    assert result.retransmissions == 1 and result.packets_sent == 4
    assert any(event["event"] == "timeout" for event in result.timeline)
    assert any(event["event"] == "data_lost" for event in result.timeline)


def test_go_back_n_pipelines_faster_than_stop_and_wait():
    gbn = go_back_n(packets=5, window=4, t_frame=1, t_prop=3, timeout=20)
    sw = stop_and_wait(packets=5, t_frame=1, t_prop=3, timeout=20)
    assert gbn.delivered == 5 and gbn.retransmissions == 0
    assert gbn.total_time < sw.total_time  # the window pipelines transmissions


def test_selective_repeat_retransmits_less_than_go_back_n():
    common = dict(packets=6, window=4, t_frame=1, t_prop=3, timeout=12, drop_data=[2])
    gbn = go_back_n(**common)
    sr = selective_repeat(**common)
    assert gbn.delivered == 6 and sr.delivered == 6
    assert sr.retransmissions >= 1
    # A single mid-stream loss makes Go-Back-N resend the whole window; SR resends only the lost packet.
    assert sr.retransmissions < gbn.retransmissions


def test_timeline_has_expected_event_types():
    result = go_back_n(packets=3, window=2, t_frame=1, t_prop=2, timeout=10)
    kinds = {event["event"] for event in result.timeline}
    assert {"send", "receive", "ack"}.issubset(kinds)
