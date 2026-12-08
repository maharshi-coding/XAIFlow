"""Educational, deterministic ARQ / sliding-window protocol simulations.

These are **teaching simulations**, not real network measurements. Loss is specified
deterministically (which packets/ACKs are dropped on their first transmission) so the
outcome is reproducible and hand-checkable. The simulator is fully event-driven: frame
transmission is serialised on the sender's link (one frame at a time), each direction adds
one-way propagation delay, and the receiver follows the correct per-protocol logic — a
Go-Back-N receiver discards out-of-order frames and re-sends a cumulative ACK, while a
Selective-Repeat receiver buffers them and ACKs individually.

Parameters share one time unit (e.g. seconds):
  packets   number of data packets to deliver
  window    sender window size (1 for Stop-and-Wait)
  t_frame   data-frame transmission time
  t_prop    one-way propagation delay
  timeout   retransmission timeout
  drop_data sequence numbers whose FIRST data transmission is lost
  drop_ack  sequence numbers whose FIRST acknowledgment is lost
"""

from __future__ import annotations

import heapq
from dataclasses import dataclass, field
from typing import Any


@dataclass
class ArqResult:
    protocol: str
    packets: int
    window: int
    timeline: list[dict] = field(default_factory=list)
    packets_sent: int = 0
    retransmissions: int = 0
    total_time: float = 0.0
    efficiency: float = 0.0
    delivered: int = 0

    def as_dict(self) -> dict[str, Any]:
        return {**self.__dict__, "kind": "educational_simulation"}


def _simulate(protocol, packets, window, t_frame, t_prop, timeout, drop_data, drop_ack, label=None):
    drop_data = set(drop_data or [])
    drop_ack = set(drop_ack or [])
    timeline: list[dict] = []
    events: list[tuple] = []
    order = 0

    # sender state
    base = next_seq = 0
    link_free = 0.0
    attempts: dict[int, int] = {}
    timers: dict[int, float] = {}
    acked: set[int] = set()
    sent = 0
    completion = 0.0
    # receiver state
    rcv_expected = 0            # GBN: next in-order sequence
    rcv_buffer: set[int] = set()  # SR: out-of-order packets received
    rcv_base = 0                # SR: receiver window base
    ack_emitted: set[int] = set()

    def push(time, kind, seq):
        nonlocal order
        heapq.heappush(events, (time, order, kind, seq))
        order += 1

    def transmit(seq):
        nonlocal link_free, sent
        start = link_free
        link_free = start + t_frame
        attempt = attempts.get(seq, 0)
        attempts[seq] = attempt + 1
        sent += 1
        timeline.append({"event": "send", "seq": seq, "time": round(start, 9), "attempt": attempt})
        if seq in drop_data and attempt == 0:
            timeline.append({"event": "data_lost", "seq": seq, "time": round(start + t_frame + t_prop, 9)})
        else:
            push(start + t_frame + t_prop, "data", seq)
        timers[seq] = start + t_frame + timeout
        push(timers[seq], "timeout", seq)

    def fill_window():
        nonlocal next_seq
        while next_seq < min(base + window, packets):
            transmit(next_seq)
            next_seq += 1

    def emit_ack(ack_seq, data_seq, time):
        """Send an ACK back to the sender unless its first copy is configured lost."""
        if data_seq in drop_ack and data_seq not in ack_emitted:
            ack_emitted.add(data_seq)
            timeline.append({"event": "ack_lost", "seq": ack_seq, "for": data_seq, "time": round(time, 9)})
            return
        ack_emitted.add(data_seq)
        push(time + t_prop, "ack", ack_seq)

    fill_window()
    guard = 0
    while base < packets and events and guard < 200000:
        guard += 1
        time, _, kind, seq = heapq.heappop(events)

        if kind == "data":
            timeline.append({"event": "receive", "seq": seq, "time": round(time, 9)})
            if protocol == "go_back_n":
                if seq == rcv_expected:
                    rcv_expected += 1
                emit_ack(rcv_expected - 1, seq, time)  # cumulative ACK (duplicate if out-of-order)
            else:  # selective repeat (window==1 -> stop-and-wait)
                if seq >= rcv_base and seq < rcv_base + window and seq not in rcv_buffer:
                    rcv_buffer.add(seq)
                    while rcv_base in rcv_buffer:
                        rcv_buffer.discard(rcv_base)
                        rcv_base += 1
                emit_ack(seq, seq, time)  # individual ACK

        elif kind == "ack":
            if protocol == "go_back_n":
                if seq >= base:
                    base = seq + 1
                    timeline.append({"event": "ack", "seq": seq, "time": round(time, 9), "cumulative": True})
            else:
                acked.add(seq)
                timeline.append({"event": "ack", "seq": seq, "time": round(time, 9)})
                while base in acked:
                    base += 1
            completion = max(completion, time)
            link_free = max(link_free, time)
            fill_window()

        else:  # timeout
            if seq < base or seq in acked or timers.get(seq) != time:
                continue
            timeline.append({"event": "timeout", "seq": seq, "time": round(time, 9)})
            link_free = max(link_free, time)
            if protocol == "go_back_n":
                if seq == base:
                    next_seq = base
                    fill_window()
            else:
                transmit(seq)

    total_time = completion if completion else link_free
    efficiency = (packets * t_frame) / total_time if total_time > 0 else 0.0
    return ArqResult(
        protocol=label or protocol,
        packets=packets,
        window=window,
        timeline=timeline,
        packets_sent=sent,
        retransmissions=sent - packets,
        total_time=round(total_time, 9),
        efficiency=round(efficiency, 6),
        delivered=base,
    )


def stop_and_wait(packets, t_frame, t_prop, timeout, drop_data=None, drop_ack=None) -> ArqResult:
    # Stop-and-Wait is selective repeat with a window of one.
    return _simulate("selective_repeat", packets, 1, t_frame, t_prop, timeout, drop_data, drop_ack, label="stop_and_wait")


def go_back_n(packets, window, t_frame, t_prop, timeout, drop_data=None, drop_ack=None) -> ArqResult:
    return _simulate("go_back_n", packets, max(1, window), t_frame, t_prop, timeout, drop_data, drop_ack)


def selective_repeat(packets, window, t_frame, t_prop, timeout, drop_data=None, drop_ack=None) -> ArqResult:
    return _simulate("selective_repeat", packets, max(1, window), t_frame, t_prop, timeout, drop_data, drop_ack)
