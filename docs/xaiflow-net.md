# XAIFlow Net — Visual Explainable Network Intelligence

XAIFlow Net extends the original XAIFlow ML platform with a second workspace for
**network communication analysis, controlled experimentation, and explainable
diagnostics**. It shares the original project's execution engine, run lifecycle,
artifact storage, dataset abstraction, and React design system; it adds a
dependency-light packet/flow/metric engine, a topology designer, a cross-platform
emulation backend, and an evidence-provenance layer.

Both workspaces coexist. The original XAIFlow ML app is unchanged and fully
operational; switch between them with the **XAIFlow ML / XAIFlow Net** toggle in
the sidebar.

---

## 1. Architecture

```
backend/app/net/
├── parse/          pcap + pcapng container readers; L2–L7 protocol decoders
│   ├── pcap.py         RawFrame readers (classic pcap, pcapng blocks)
│   ├── decode.py       Ethernet/ARP/IPv4/IPv6/TCP/UDP/ICMP/ICMPv6/DNS/DHCP/HTTP/TLS
│   ├── synth.py        frame + pcap builders (fixtures, sample generator)
│   └── __init__.py     read_capture(), summarize_packets()
├── flows/          deterministic bidirectional five-tuple flow extraction
│   ├── features.py     the flow-feature registry (id, unit, method, provenance…)
│   └── extract.py      extract_flows() with per-feature Evidence
├── metrics/        capture-level performance metrics with provenance
├── provenance/     Evidence vocabulary (observed / derived / simulated / …)
├── topology/       IP/subnet validation, VLSM, Dijkstra routing, link failure
├── emulation/      provider abstraction: software (default) + Linux (WSL2/Docker)
├── experiments/    repeated trials, statistics, labelled condition datasets
├── datasets/       synthetic traffic generator; flows → DataFrame bridge
├── nodes/          networking node operations (shared PipelineNode contract)
└── pipeline/       net catalog, validator, executor (reuses graph.topological_order)

backend/app/services/net.py             capture/topology/experiment service layer
backend/app/services/net_execution.py   net run lifecycle (reuses PipelineRun/NodeRun)
backend/app/api/net.py                   /api/v1/net/* endpoints

frontend/src/pages/net/*                 10 Net workspace pages
frontend/src/features/net/evidence.tsx   provenance-tagged value rendering
```

### Shared vs. new

| Reused from XAIFlow ML | New for XAIFlow Net |
| --- | --- |
| `pipeline/graph.py` topological sort | pcap/pcapng parser + protocol decoders |
| `PipelineNode` execution contract | flow extraction + feature registry |
| `PipelineRun` / `NodeRun` run + status lifecycle | capture-level metric engine + provenance |
| Artifact storage, run detail, `RunPanel` | topology validation / routing / subnetting |
| Dataset abstraction (the ML bridge) | software + Linux emulation backend |
| ML/XAI engine (SHAP, LIME, models) | experiment orchestration + statistics |
| React design system, charts, React Flow | workspace switcher + 10 Net pages |

A `workspace` discriminator (`"ml"` / `"net"`) on `Pipeline` and `PipelineRun`
keeps the two workspaces' pipelines and runs separate while sharing the tables.

---

## 2. Packet analysis engine

A **dependency-free** parser (pure Python `struct`) reads both pcap and pcapng
containers and decodes the common protocol stack. Writing our own keeps the tool
cross-platform (no Npcap needed for file reading), deterministic, and testable
against hand-built fixtures with independently known field values.

- **Containers**: classic pcap (µs and ns, both byte orders), pcapng (SHB/IDB/EPB/SPB,
  per-interface link type and timestamp resolution). Link types: Ethernet, raw IPv4/IPv6,
  BSD loopback, Linux SLL.
- **Protocols**: Ethernet (+ VLAN), ARP, IPv4, IPv6, TCP (all flags), UDP, ICMP, ICMPv6,
  DNS (questions/answers), DHCP (message type), HTTP (request/response line), TLS
  **metadata only** (content type, version, SNI — never decryption).
- **Safety**: every reader is bounds-checked; truncated or malformed input degrades to a
  `Malformed`/`Raw` layer and stops cleanly instead of crashing. A `max_frames` guard and a
  per-frame byte cap bound memory. Uploads are size-limited (`MAX_UPLOAD_BYTES`).

Each packet produces a layered dissection (`Ethernet → IP → transport → application`)
plus flattened fields for the flow extractor and the inspection table.

---

## 3. Flow extraction & features

`extract_flows()` groups packets into **bidirectional five-tuple flows**
(`src_ip, src_port, dst_ip, dst_port, transport`) with configurable idle
expiration. Each flow carries ~21 features, and **every feature value is paired
with an `Evidence` record** (value, provenance, unit, method, limitation).

Honest missing-value handling is enforced: rates on zero-duration flows, inter-arrival
variation on <3-packet flows, forward/backward ratio with no backward bytes, and
handshake RTT with no complete handshake are all returned as **`unavailable`**, never as
a fabricated `0`.

See `backend/app/net/flows/features.py` for the full registry.

---

## 4. Deterministic performance metrics

`capture_metrics()` aggregates capture-wide indicators, each tagged with provenance
and its measurement window:

| Metric | Provenance | Note |
| --- | --- | --- |
| Throughput (bits/s) | derived | aggregate on-wire bits / capture duration |
| Mean / median RTT | derived | from TCP handshake samples only |
| Mean jitter | derived | inter-arrival jitter at the capture point, **not** one-way |
| TCP retransmission rate | derived | **heuristic proxy** for loss/congestion, not a loss measurement |
| Handshake completion rate | derived | handshakes visible at the capture point |
| **UDP packet loss** | **unavailable** | cannot be derived from a single-point capture without sequence info |

---

## 5. Network topology designer

`backend/app/net/topology/` provides deterministic:

- **Addressing**: IPv4/IPv6 subnet math (network, broadcast, mask, usable range) and
  **VLSM** allocation (largest-first).
- **Validation**: invalid addresses, duplicate IPs within a subnet, inappropriate subnet
  overlap (warning), gateway-off-subnet, invalid link parameters, disconnected / partitioned
  topologies.
- **Routing** (via `networkx`): Dijkstra shortest path (delay-weighted or hop count),
  connectivity matrix, and **link-failure reconvergence** (shortest path before vs. after a
  link is downed). Clearly labelled as graph-algorithm computation, not OS routing-table
  measurement.

---

## 6. Emulation & experiments

A provider abstraction (`backend/app/net/emulation/`) runs **bounded, allow-listed**
TCP/UDP experiments and reports **real measurements**, tagged with the `simulated`
provenance class.

- **Software emulator (default, cross-platform)**: a real loopback-socket transfer passed
  through an in-process "link" element that applies a configurable one-way delay, bandwidth
  ceiling (token bucket), loss, and jitter. UDP reports measured throughput/goodput,
  observed loss, one-way delay, and jitter. TCP reports measured throughput/goodput and
  connect time under delay + bandwidth (TCP loss emulation needs the Linux provider). Binds
  only to `127.0.0.1`, every socket has a timeout, and all worker threads are joined under a
  hard deadline — a run can never hang.
- **Linux provider (capability-detected)**: runs genuine `iperf3` (+ `tc netem` when
  passwordless `sudo` is available) inside **WSL2/Docker**. It never fabricates results: if
  the backend or `iperf3` is missing it returns an error result with setup guidance and the
  caller falls back to the software emulator. No privileged shell is exposed to the web layer
  — only a fixed command built from the validated configuration, with a timeout.

`experiments/` runs repeated trials and reports **mean, median, std, min, max** and an
approximate 95% CI, and can build a **labelled condition dataset** (normal / high-latency /
packet-loss / congested) from controlled experiments for supervised ML.

---

## 7. Machine learning & explainability (the bridge)

Network ML reuses the **existing XAIFlow ML/XAI engine** rather than duplicating it.
A networking workflow (or the Experiment Lab) emits a first-class **Dataset**; the ML
workspace then trains and explains on it exactly as for any tabular dataset:

```
Experiment Lab / Flow Feature Export → Dataset
  → ML Workspace: Dataset → Split → Random Forest → Evaluation → SHAP/LIME
```

Every explanation stays linked to its model version, preprocessing, feature values and
run. The XAI pages carry the standard caveat: **feature attribution explains model
behaviour under the method's assumptions; it indicates contributing evidence, not proven
physical causation.**

---

## 8. API reference (`/api/v1/net`)

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/net/nodes` | networking node catalog |
| GET | `/net/capabilities` | detected emulation/capture facilities + providers |
| GET/POST/DELETE | `/net/captures` | list / import pcap / delete |
| POST | `/net/captures/synthetic` | generate labelled synthetic capture |
| GET | `/net/captures/{id}/packets?offset&limit` | paginated decoded packets |
| GET | `/net/captures/{id}/flows` | extracted flows + features |
| GET | `/net/captures/{id}/performance` | capture metrics with provenance |
| CRUD | `/net/topologies` | topology designer |
| POST | `/net/topologies/{id}/route` · `/link-failure` · GET `/connectivity` | routing analysis |
| POST | `/net/subnet` · `/net/vlsm` | addressing utilities |
| GET/POST | `/net/experiments` | run trials / list |
| POST | `/net/experiments/compare` · `/dataset` | compare / build labelled dataset |
| CRUD | `/net/pipelines` (+ `/validate`, `/runs`) | networking workflows |
| GET | `/net/runs` · `/net/runs/{id}` | networking run status/detail |

---

## 9. Security & privacy

- Offline PCAP analysis and the software emulator work with **no elevated privileges**.
- Emulation binds only to `127.0.0.1`; durations, packet counts, bandwidth and sizes are
  bounded and validated by Pydantic schemas before any socket is opened.
- No arbitrary shell execution is exposed; the Linux provider runs a single allow-listed,
  timeout-bounded command.
- Uploaded captures are size-limited, checksum-verified, and stored under the confined
  artifact root (path-traversal protected). Synthetic captures are always labelled synthetic.
- Live capture requires OS-level privileges/Npcap and is **capability-gated**, never faked.

---

## 10. Install & run

No new system dependencies beyond the ML stack; the only added Python package is
`networkx` (pinned in `backend/requirements.txt`). Packet parsing and emulation use the
standard library.

```bash
# Backend (Windows, from the repo root)
PYTHONPATH=backend DATABASE_URL="sqlite:///./xaiflow.db" ARTIFACT_ROOT="./artifacts" \
  .venv/Scripts/python.exe -m uvicorn app.main:app --port 8000 --app-dir backend

# Frontend
cd frontend && npm run dev     # Vite proxies /api → :8000
```

Open http://localhost:5173, choose **XAIFlow Net** in the sidebar, select a project, and
either generate a synthetic capture or import a `.pcap`/`.pcapng` file.

---

## 11. Feature status matrix

Legend: ✅ implemented & verified · 🟡 implemented, lightly verified · 🧩 partial · ⛔ blocked by environment · 🔭 planned

| Area | Status | Notes |
| --- | --- | --- |
| pcap / pcapng import + decode (Eth/ARP/IPv4/IPv6/TCP/UDP/ICMP/ICMPv6/DNS/DHCP/HTTP/TLS-meta) | ✅ | unit-tested against known fixtures; verified live |
| Packet inspector (paginated, expandable layers) | ✅ | verified live on a 323-packet capture |
| Flow extraction + feature registry + provenance | ✅ | unit-tested, verified live |
| Deterministic capture metrics (throughput/RTT/jitter/retransmit) | ✅ | provenance-tagged; UDP loss correctly `unavailable` |
| Synthetic traffic generator (labelled) | ✅ | deterministic by seed |
| Networking workflow studio + executor (shared engine) | ✅ | save/validate/run, node status, logs, artifacts |
| Flow → Dataset export (ML bridge) | ✅ | creates a first-class Dataset |
| Topology designer: validation, subnetting, VLSM | ✅ | unit-tested |
| Routing: Dijkstra path, connectivity, link-failure reconvergence | ✅ | unit-tested |
| Software emulator TCP/UDP experiments (real measurements) | ✅ | real loopback sockets; verified |
| Experiment trials + statistics + comparison | ✅ | mean/median/std/CI |
| Labelled condition dataset for ML | ✅ | real measurements per trial |
| Network ML + SHAP/LIME (via ML workspace) | ✅ | reuses the verified XAIFlow ML/XAI engine |
| Reports (JSON / HTML export, provenance-preserving) | ✅ | client-side export |
| Linux (WSL2/Docker netem + iperf3) backend | 🧩 | capability-detected; runs where `iperf3`/sudo-`tc` exist, else software fallback (WSL2 + Docker detected on this host; `iperf3` not installed) |
| Live packet capture / real-time monitoring | ⛔ | needs Npcap/tshark privileges on this host; offline analysis unaffected |
| PDF report export | 🔭 | HTML/JSON/CSV implemented; PDF via browser print or a future `reportlab` adapter |
| Isolation Forest / unsupervised anomaly presets | 🔭 | supervised condition classification is implemented end-to-end |
| TCP congestion-window instrumentation | 🔭 | requires endpoint instrumentation; receive-window is distinguished and not conflated with cwnd |

---

## 12. Tests

- `backend/tests/test_net_parse.py` — container detection, TCP handshake, DNS/ICMP/ARP, truncation safety.
- `backend/tests/test_net_flows.py` — flow features, retransmission detection, honest `unavailable` metrics.
- `backend/tests/test_net_pipeline.py` — net validation, typed ports, full workflow execution.
- `backend/tests/test_net_topology.py` — subnet math, VLSM, duplicate-IP validation, routing + link failure.
- `backend/tests/test_net_emulation.py` — capability detection, config validation, real UDP/TCP measurement, trial statistics, labelled dataset.
- `backend/tests/test_net_api.py` — captures, packets, flows, performance, net pipeline run → dataset, topology/subnet/VLSM, experiment run/compare/dataset.
- `frontend/src/pages/net/*.test.tsx` — subnet calculator, experiment lab flow.

Run everything:

```bash
.venv/Scripts/python.exe -m pytest        # backend
cd frontend && npm run test               # frontend
```
