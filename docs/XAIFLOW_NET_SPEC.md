# XAIFlow Net — Development Specification

**Authoritative requirements for the networking workspace.** This document governs
all networking-related development. The root `CLAUDE.md` remains the authoritative
specification for the **XAIFlow ML** product and is unchanged; where networking
work is concerned, this file takes precedence.

Status of each capability is tracked in [`XAIFLOW_NET_ACCEPTANCE.md`](XAIFLOW_NET_ACCEPTANCE.md).

---

## 0. Product boundaries

| Workspace | Scope |
| --- | --- |
| **XAIFlow ML** (existing) | Visual ML pipeline orchestration, model registry, deployment, monitoring, backup/restore. Governed by root `CLAUDE.md`. **Preserve exactly.** |
| **XAIFlow Net** (this spec) | Network communication analysis, experimentation, DCN education, and explainable network intelligence. |
| **Shared infrastructure** | DAG topological sort (`pipeline/graph.py`), `PipelineNode` contract, `PipelineRun`/`NodeRun` run lifecycle, artifact storage, Dataset abstraction, the ML/XAI engine (adapters, SHAP, LIME, evaluation), React design system, charts, React Flow editor. Reused by both; never duplicated. |

A `workspace` discriminator (`"ml"` / `"net"`) on `Pipeline` and `PipelineRun`
keeps the two workspaces separate while sharing the tables and engine.

---

## 1. Core engineering principles

1. **No fabrication.** Never invent measurements, packets, metrics, or model results.
2. **Evidence provenance.** Every numeric result is tagged: `user_configured`,
   `observed`, `derived`, `estimated`, `model_predicted`, `simulated`, `ai_generated`,
   or `unavailable`. A value that cannot be honestly derived is `unavailable`, never `0`.
3. **Educational vs. real.** Deterministic educational simulations (ARQ, congestion
   algorithms, DCN math) are labelled distinctly from real measured experiments.
4. **Application-level vs. kernel-level.** Software loopback-socket impairment is labelled
   distinctly from kernel-level `netem` experiments.
5. **Honest blockers.** If a capability needs privilege/hardware that is unavailable,
   state the exact blocker and continue with everything else.
6. **Reuse, don't duplicate.** Network ML reuses the XAIFlow ML/XAI engine.

---

## 2. Packet analysis engine

- Dependency-free pcap + pcapng readers (both byte orders, µs/ns, SHB/IDB/EPB/SPB,
  per-interface link type and timestamp resolution).
- Decoders: Ethernet (+ VLAN), ARP, IPv4, IPv6 (+ extension headers), TCP (all flags,
  options), UDP, ICMP, ICMPv6, DNS, DHCP, HTTP, TLS metadata (incl. SNI; **never**
  decryption).
- Robust to malformed/truncated input; bounded memory; size-limited uploads.
- **Independently validated** against TShark/Wireshark and public sample captures
  (`docs/validation/packet-parser-validation.md`).

## 3. Flow extraction & metrics

- Deterministic bidirectional five-tuple flows with configurable expiration.
- ~21 features, each with an `Evidence` record (unit, method, limitation, provenance).
- Capture-level metrics (throughput, RTT, jitter, retransmission) with provenance and
  measurement window. Single-point UDP loss is `unavailable`.

## 4. Data Communications Laboratory (educational, deterministic)

Mathematically correct, labelled educational modules:

- **Physical/link**: transmission vs. propagation delay, bandwidth-delay product,
  **Shannon capacity**, **Nyquist bit-rate**, SNR (dB ↔ ratio), Ethernet frame structure,
  parity, **Internet checksum**, **CRC** (configurable polynomial), controlled bit corruption.
- **Reliable transmission (ARQ)**: Stop-and-Wait, Go-Back-N, Selective Repeat, sliding
  window — with sequence numbers, ACKs, timers, loss, out-of-order delivery; produces a
  packet/ACK **timeline**, efficiency, and completion time. User-configurable loss, window,
  timeout, bandwidth, propagation delay.
- **Transport**: TCP handshake & termination state machines; sequence/ACK analysis from real
  captures; **congestion-control simulators** — slow start, congestion avoidance, fast
  retransmit, fast recovery; **Tahoe, Reno, CUBIC** cwnd trajectories.
- **Network**: IPv4/IPv6 addressing, CIDR, VLSM, routing tables, IP fragmentation,
  distance-vector, link-state, Dijkstra, link-failure reconvergence.
- **Application**: DNS/HTTP/DHCP/TLS timelines from actual decoded packets.

## 5. Topology designer

Drag/connect/configure computers, servers, routers, switches, interfaces, links;
configurable IP/mask/gateway/weight/bandwidth/delay/loss/queue; visualize shortest paths,
routing tables, connectivity, link failures, alternative routes. Simulated packet movement
is labelled distinctly from observed traffic.

## 6. Emulation & experiments

- **Software emulator** (default, cross-platform): real loopback-socket transfer through an
  in-process impairment link (delay, bandwidth token bucket, loss, jitter) → real measured
  throughput/goodput/loss/jitter/RTT. Labelled `simulated` / application-level.
- **Linux provider** (WSL2/Docker, capability-detected): genuine `tc netem` + `iperf3` in an
  isolated network namespace (veth pair) → kernel-level measurements. Supports bandwidth,
  delay, loss, jitter, queue limits, competing flows, TCP/UDP, link interruption, and
  supported TCP congestion-control algorithms. Falls back to software when unavailable; the
  result records which was used.
- **Experiment suite** A–F (TCP vs UDP; propagation delay; packet loss; congestion; CC
  algorithms; routing/link failure), multi-trial, with persisted configuration, environment,
  raw output, methodology, metrics, tool versions, timestamp, and statistics.

## 7. Explainable network intelligence (integrated)

The full workflow runs **inside XAIFlow Net**, reusing the ML/XAI engine:

```
Capture → Protocol Analysis → Flow Extraction → Feature Engineering
  → Model Training → Evaluation → SHAP → Network Diagnostics → Research Report
```

- Models: Random Forest, Logistic Regression, Decision Tree, **Isolation Forest**, neural network.
- Conditions: normal, elevated latency, packet loss, bandwidth constraint, congestion, abnormal.
- **Leakage prevention**: split by independent capture/experiment session; do not use the
  label or configured condition parameters as predictive features.
- Compare ML vs. a deterministic rule-based baseline.
- Metrics: accuracy, precision, recall, F1, confusion, FP/FN, ROC-AUC.
- Real SHAP linked to the exact model version, preprocessing, and feature values; attribution
  is contributing evidence, **not** proven root cause.

## 8. Reports

PDF/HTML/JSON/CSV export from saved experiments, with objectives, theory, architecture,
topology, methodology, configuration, actual measurements, protocol comparison, statistics,
ML evaluation, SHAP, provenance, limitations, conclusions. No paid services.

## 9. Frontend workspace

Overview · Workflow Studio · Packet Inspector · Protocol Analyzer · Topology Designer ·
Data Communications Laboratory · Addressing & Subnetting · Routing Laboratory · Reliable
Transmission Laboratory · Experiment Lab · Network Intelligence · Explainable AI · Live
Monitoring · Research Reports. Preserve the XAIFlow visual identity. Every visible control
works or states why it is unavailable.

## 10. Security

Offline analysis and software emulation need no privilege. Emulation binds to loopback,
bounded and schema-validated. No arbitrary shell. Linux provider runs allow-listed,
timeout-bounded commands. Uploads size-limited, checksum-verified, path-traversal-protected.
Live capture is capability-gated, never faked.

## 11. Testing

Independent parser-comparison tests; DCN math correctness; ARQ & sliding-window; routing;
real socket communication; Linux emulation integration; ML leakage prevention;
prediction-explanation linkage; report generation; network workflow end-to-end; browser
journeys. All original ML tests must keep passing. Never report untested work as passing.
