# XAIFlow Net — Acceptance Checklist

Independent of the XAIFlow ML acceptance checklist (`docs/XAIFLOW_ML_SPEC.md` §66). **Passing
ML tests are not evidence of networking completeness.** Each row names its implementation
files, test coverage, and execution evidence.

**Status legend**
- ✅ **IV** — Implemented and independently verified (external tool / public data / real run)
- 🟢 **IT** — Implemented and internally tested (automated tests against known values)
- 🟡 **PARTIAL** — Implemented in part
- ⛔ **BLOCKED** — Blocked by environment/permissions (exact blocker recorded)
- ⬜ **TODO** — Not implemented

_Last updated: 2026-12-07._

| # | Requirement | Status | Implementation | Tests / evidence |
|---|---|---|---|---|
| 1 | Real PCAP & PCAPNG ingestion | 🟢 IT | `app/net/parse/pcap.py` | `test_net_parse.py`; real capture in fixtures |
| 2 | Independently validated packet decoding | ✅ IV | `app/net/parse/decode.py` | `test_net_parser_validation.py` vs **TShark**; `docs/validation/packet-parser-validation.md` |
| 3 | Protocol-layer inspection (UI) | 🟢 IT | `pages/net/PacketInspector.tsx` | live-verified layer expansion |
| 4 | Network flow extraction | 🟢 IT | `app/net/flows/` | `test_net_flows.py` |
| 5 | Correct deterministic metrics + provenance | 🟢 IT | `app/net/metrics/` | `test_net_flows.py`; UDP loss `unavailable` |
| 6 | Working visual networking pipelines | 🟢 IT | `app/net/pipeline/`, `pages/net/NetStudio.tsx` | `test_net_pipeline.py`, `test_net_api.py` |
| 7 | Interactive topology configuration | 🟢 IT | `pages/net/Topologies.tsx`, `app/net/topology/` | `test_net_topology.py`; live-verified editor + routing |
| 8 | Reliable-transmission simulations (ARQ) | 🟢 IT | `app/net/dcn/arq.py` | `test_net_arq.py` (SW/GBN/SR behaviour) |
| 9 | Subnetting & routing demonstrations | 🟢 IT | `app/net/topology/subnet.py`, `routing.py` | `test_net_topology.py` |
| 10 | Actual TCP & UDP experiments | ✅ IV | `app/net/emulation/{software,linux}.py` | `test_net_emulation.py` (software) + `test_net_linux_emulation.py` (**real kernel netem+iperf3**) |
| 11 | Network-condition classification | 🟢 IT | `app/net/ml/classifier.py` | `test_net_intelligence.py`, `test_net_api.py` |
| 12 | Integrated SHAP explanations (in Net) | 🟢 IT | reuse `app/xai/` via `app/net/ml/` | `test_net_intelligence.py` (global + local SHAP) |
| 13 | Reproducible experimental artifacts | 🟢 IT | `NetworkExperiment` table, experiment suite | `test_net_api.py`; suite persists config+trials+stats |
| 14 | Academic report export (PDF) | 🟢 IT | `app/net/reports/pdf.py` (reportlab) | `test_net_api.py` (asserts real `%PDF`) |
| 15 | Project persistence | 🟢 IT | captures/topologies/experiments tables | migration `25ef4f8d5e11` |
| 16 | Networking backup & restoration | 🟢 IT | `app/backups/service.py` (+ net tables) | `test_net_api.py::test_networking_backup_and_restore` (captures/topologies/experiments + pcap artifacts restored, UUID-remapped) |
| 17 | Original ML regression compatibility | ✅ IV | unchanged ML modules | full suite green (113 backend tests) |
| 18 | DCN math (Shannon/Nyquist/SNR/CRC/checksum) | ✅ IV | `app/net/dcn/{physical,errordetect}.py` | `test_net_dcn.py` incl. canonical CRC-32 vector `0xCBF43926` |
| 19 | TCP congestion-control simulators | 🟢 IT | `app/net/dcn/congestion.py` | `test_net_congestion.py` (Tahoe/Reno/CUBIC) |
| 20 | Isolation Forest anomaly detection | 🟢 IT | `app/net/ml/classifier.py` | `test_net_intelligence.py` |
| 21 | ML data-leakage prevention | 🟢 IT | `app/net/ml/classifier.py` (session holdout) | `test_net_intelligence.py` (session split + feature exclusion) |
| 22 | Experiment suite A–F | 🟢 IT | `app/net/experiments` + `/net/experiments/{suite,routing}` | A–E socket sweeps persisted; **F** routing/link-failure persisted (`test_routing_experiment_persists`) |
| 23 | Research report from real experiments | 🟢 IT | `services/net.py generate_report` | `test_net_api.py` |
| 24 | Authorized live capture | 🟢 IT (WSL) | `services/net.py run_live_capture`, `pages/net/LiveMonitoring.tsx` | `test_net_live_capture.py` (real WSL tshark); Windows-host NICs need Npcap |
| 25 | Demo project (DCN Research Laboratory) | ✅ IV | `scripts/net_demo.py` | ran end-to-end: capture + topology + reroute + TCP/UDP + dataset + classifier (acc 1.0) + PDF |

## Environment capability findings (2026-12-07, verified)

| Facility | Status | Detail |
| --- | --- | --- |
| Software emulator | ✅ operational | cross-platform loopback sockets; `test_net_emulation.py` |
| WSL2 Ubuntu-24.04 | ✅ operational | kernel 6.6 WSL2, passwordless sudo |
| `tc` netem + `ip netns` + veth | ✅ **operationally verified** | real experiment runs (`test_net_linux_emulation.py`) |
| `iperf3` (WSL) | ✅ installed + verified | iperf3 3.16; real measurements captured |
| `tshark` / `tcpdump` (WSL) | ✅ installed + used | parser validation reference |
| Docker | ✅ present | alternative isolation (not required; netem works via WSL) |
| `reportlab` (PDF) | ✅ installed | 4.5.1, pinned |
| Live capture via WSL `tshark` | ✅ operational | `run_live_capture` produces real captures (33+ packets verified); into the analysis pipeline |
| Windows-host NIC live capture (Npcap) | ⛔ blocked | needs a privileged Npcap install on Windows; WSL capture + offline analysis unaffected |

## Blockers requiring the user

- **Windows-host live capture (Phase 9):** requires a privileged Npcap driver install on
  Windows (https://npcap.com). Not installed. Offline PCAP analysis and WSL-based `tshark`
  capture are fully functional, so this blocks only live capture *on the Windows host itself*.
- Everything else (netem experiments, parser validation, PDF, ML/XAI) runs without further
  user intervention thanks to WSL2 passwordless sudo.
