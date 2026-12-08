"""Cross-platform software emulator built on real loopback sockets.

Traffic is sent through the host network stack on 127.0.0.1 and passed through an
in-process "link" that applies a configurable one-way delay, bandwidth ceiling
(token bucket), loss and jitter.  The resulting throughput, goodput, delay, loss
and jitter are **measured** from the actual transfer — they are not computed from
a formula.  Because the link element is software, results are tagged with the
``simulated`` provenance class.

Design choices that keep this safe for a web backend: everything binds only to
127.0.0.1, every socket has a timeout, durations and packet counts are bounded,
and all worker threads are joined with a hard deadline so a run can never hang.
"""

from __future__ import annotations

import heapq
import random
import socket
import struct
import threading
import time

from .base import EmulationProvider, ExperimentConfig, ExperimentResult

_HEADER = struct.Struct("!Id")  # sequence number + send timestamp
_MAX_PACKETS = 8000


def _pstdev(values: list[float]) -> float:
    if len(values) < 2:
        return 0.0
    mean = sum(values) / len(values)
    return (sum((value - mean) ** 2 for value in values) / len(values)) ** 0.5


class SoftwareEmulator(EmulationProvider):
    name = "software"

    def available(self) -> bool:
        return True

    def run(self, config: ExperimentConfig) -> ExperimentResult:
        config.validate()
        try:
            if config.protocol == "udp":
                return self._run_udp(config)
            return self._run_tcp(config)
        except OSError as exc:
            return ExperimentResult(
                provider=self.name,
                protocol=config.protocol,
                configured=config.as_dict(),
                measured={},
                error=f"Socket error during emulation: {exc}",
            )

    # ------------------------------------------------------------------ UDP
    def _run_udp(self, config: ExperimentConfig) -> ExperimentResult:
        rng = random.Random(config.seed)
        delay = config.delay_ms / 1000.0
        jitter = config.jitter_ms / 1000.0
        bytes_per_sec = config.bandwidth_mbps * 1_000_000 / 8
        payload_size = config.packet_size
        total_packets = min(_MAX_PACKETS, max(1, int(config.duration_s * config.offered_rate_mbps * 1_000_000 / 8 / payload_size)))
        send_gap = payload_size * 8 / (config.offered_rate_mbps * 1_000_000)

        recv_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        recv_sock.bind(("127.0.0.1", 0))
        recv_sock.settimeout(0.5)
        recv_port = recv_sock.getsockname()[1]
        fwd_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        fwd_sock.bind(("127.0.0.1", 0))
        fwd_sock.settimeout(0.5)
        fwd_port = fwd_sock.getsockname()[1]

        received: list[tuple[int, float, float, int]] = []  # seq, recv_time, send_time, size
        dropped = {"count": 0}
        stop = threading.Event()
        deadline = time.perf_counter() + config.duration_s + delay + 3.0

        def receiver():
            while not stop.is_set() and time.perf_counter() < deadline:
                try:
                    data, _ = recv_sock.recvfrom(70000)
                except socket.timeout:
                    if stop.is_set():
                        break
                    continue
                except OSError:
                    break
                now = time.perf_counter()
                if len(data) >= _HEADER.size:
                    seq, send_time = _HEADER.unpack(data[: _HEADER.size])
                    received.append((seq, now, send_time, len(data)))

        delivery_heap: list[tuple[float, int, bytes]] = []
        heap_lock = threading.Condition()
        forwarding_done = threading.Event()

        def forwarder():
            next_free = time.perf_counter()
            counter = 0
            while not stop.is_set() and time.perf_counter() < deadline:
                try:
                    data, _ = fwd_sock.recvfrom(70000)
                except socket.timeout:
                    if forwarding_done.is_set():
                        break
                    continue
                except OSError:
                    break
                if rng.random() < config.loss_pct / 100.0:
                    dropped["count"] += 1
                    continue
                now = time.perf_counter()
                serialization = len(data) / bytes_per_sec
                next_free = max(now, next_free) + serialization
                jitter_offset = rng.uniform(-jitter, jitter) if jitter else 0.0
                deliver_at = max(next_free, now + delay + jitter_offset)
                with heap_lock:
                    heapq.heappush(delivery_heap, (deliver_at, counter, data))
                    counter += 1
                    heap_lock.notify()

        def delivery():
            while not stop.is_set() and time.perf_counter() < deadline:
                with heap_lock:
                    if not delivery_heap:
                        if forwarding_done.is_set():
                            break
                        heap_lock.wait(0.2)
                        continue
                    deliver_at, _, data = delivery_heap[0]
                    wait = deliver_at - time.perf_counter()
                    if wait > 0:
                        heap_lock.wait(min(wait, 0.2))
                        continue
                    heapq.heappop(delivery_heap)
                try:
                    recv_sock.sendto(data, ("127.0.0.1", recv_port))
                except OSError:
                    break

        threads = [threading.Thread(target=fn, daemon=True) for fn in (receiver, forwarder, delivery)]
        for thread in threads:
            thread.start()

        start = time.perf_counter()
        sent = 0
        for seq in range(total_packets):
            payload = _HEADER.pack(seq, time.perf_counter()) + b"\x00" * (payload_size - _HEADER.size)
            try:
                fwd_sock.sendto(payload, ("127.0.0.1", fwd_port))
                sent += 1
            except OSError:
                break
            target_time = start + (seq + 1) * send_gap
            now = time.perf_counter()
            if target_time > now:
                time.sleep(target_time - now)
        send_elapsed = time.perf_counter() - start

        forwarding_done.set()
        time.sleep(min(0.5, delay + 0.2))  # allow in-flight packets to drain
        with heap_lock:
            heap_lock.notify_all()
        stop.set()
        for thread in threads:
            thread.join(timeout=2.0)
        for sock in (recv_sock, fwd_sock):
            sock.close()

        duration = max(send_elapsed, 1e-6)
        received_bytes = sum(size for *_rest, size in received)
        one_way = [recv_time - send_time for _seq, recv_time, send_time, _size in received]
        measured = {
            "packets_sent": sent,
            "packets_received": len(received),
            "packets_dropped_by_link": dropped["count"],
            "observed_loss_pct": round((sent - len(received)) / sent * 100, 4) if sent else None,
            "throughput_mbps": round(received_bytes * 8 / duration / 1_000_000, 4),
            "goodput_mbps": round(received_bytes * 8 / duration / 1_000_000, 4),
            "mean_one_way_delay_ms": round(sum(one_way) / len(one_way) * 1000, 4) if one_way else None,
            "jitter_ms": round(_pstdev(one_way) * 1000, 4) if len(one_way) > 1 else None,
            "duration_s": round(duration, 4),
        }
        return ExperimentResult(
            provider=self.name,
            protocol="udp",
            configured=config.as_dict(),
            measured=measured,
            note="Measured over a real loopback UDP transfer through a software link element.",
        )

    # ------------------------------------------------------------------ TCP
    def _run_tcp(self, config: ExperimentConfig) -> ExperimentResult:
        delay = config.delay_ms / 1000.0
        bytes_per_sec = config.bandwidth_mbps * 1_000_000 / 8
        total_bytes = min(32_000_000, max(config.packet_size, int(config.offered_rate_mbps * 1_000_000 / 8 * config.duration_s)))
        chunk = min(65536, config.packet_size * 8)

        listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        relay_port = listener.getsockname()[1]
        sink = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sink.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sink.bind(("127.0.0.1", 0))
        sink.listen(1)
        sink_port = sink.getsockname()[1]

        received = {"bytes": 0}
        deadline = time.perf_counter() + config.duration_s + delay + 6.0

        def sink_server():
            sink.settimeout(5.0)
            try:
                conn, _ = sink.accept()
            except (socket.timeout, OSError):
                return
            conn.settimeout(3.0)
            with conn:
                while time.perf_counter() < deadline:
                    try:
                        data = conn.recv(131072)
                    except (socket.timeout, OSError):
                        break
                    if not data:
                        break
                    received["bytes"] += len(data)

        def relay_server():
            listener.settimeout(5.0)
            try:
                upstream, _ = listener.accept()
            except (socket.timeout, OSError):
                return
            downstream = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            downstream.settimeout(3.0)
            try:
                downstream.connect(("127.0.0.1", sink_port))
            except OSError:
                upstream.close()
                return
            upstream.settimeout(3.0)
            next_free = time.perf_counter() + delay  # propagation before first byte arrives
            with upstream, downstream:
                while time.perf_counter() < deadline:
                    try:
                        data = upstream.recv(131072)
                    except (socket.timeout, OSError):
                        break
                    if not data:
                        break
                    now = time.perf_counter()
                    next_free = max(now, next_free) + len(data) / bytes_per_sec
                    wait = next_free - time.perf_counter()
                    if wait > 0:
                        time.sleep(min(wait, 2.0))
                    try:
                        downstream.sendall(data)
                    except OSError:
                        break

        sink_thread = threading.Thread(target=sink_server, daemon=True)
        relay_thread = threading.Thread(target=relay_server, daemon=True)
        sink_thread.start()
        relay_thread.start()
        time.sleep(0.05)

        sender = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sender.settimeout(5.0)
        connect_start = time.perf_counter()
        sender.connect(("127.0.0.1", relay_port))
        connect_time = time.perf_counter() - connect_start
        payload = b"\x00" * chunk
        start = time.perf_counter()
        remaining = total_bytes
        sent_bytes = 0
        try:
            while remaining > 0 and time.perf_counter() < deadline:
                block = payload if remaining >= chunk else payload[:remaining]
                sender.sendall(block)
                sent_bytes += len(block)
                remaining -= len(block)
        except OSError:
            pass
        sender.close()
        send_elapsed = time.perf_counter() - start

        sink_thread.join(timeout=3.0)
        relay_thread.join(timeout=3.0)
        for sock in (listener, sink):
            sock.close()

        duration = max(send_elapsed, 1e-6)
        measured = {
            "bytes_sent": sent_bytes,
            "bytes_received": received["bytes"],
            "throughput_mbps": round(received["bytes"] * 8 / duration / 1_000_000, 4),
            "goodput_mbps": round(received["bytes"] * 8 / duration / 1_000_000, 4),
            "duration_s": round(duration, 4),
            "connect_time_ms": round(connect_time * 1000, 4),
            "loss_pct": None,  # software TCP relay preserves the byte stream; loss needs kernel netem
        }
        return ExperimentResult(
            provider=self.name,
            protocol="tcp",
            configured=config.as_dict(),
            measured=measured,
            note=(
                "Measured over a real loopback TCP transfer through a software link applying delay and a bandwidth "
                "ceiling. TCP loss emulation requires the Linux (netem) provider."
            ),
        )
