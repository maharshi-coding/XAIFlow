# XAIFLOW NET — PHASE 2: ADVANCED NETWORK ENGINEERING, VALIDATION AND RESEARCH

> **Specifications.** This file is the authoritative brief for the **XAIFlow Net** workspace.
> The original **XAIFlow ML** product requirements (formerly this file) are preserved verbatim
> in [`docs/XAIFLOW_ML_SPEC.md`](docs/XAIFLOW_ML_SPEC.md) and must be upheld — do not regress
> the ML workspace. Detailed networking requirements live in
> [`docs/XAIFLOW_NET_SPEC.md`](docs/XAIFLOW_NET_SPEC.md); networking acceptance status and
> per-requirement evidence live in [`docs/XAIFLOW_NET_ACCEPTANCE.md`](docs/XAIFLOW_NET_ACCEPTANCE.md).
> **ML** = existing machine-learning platform; **Net** = this networking platform;
> **Shared** = the DAG engine, run lifecycle, artifact storage, Dataset abstraction, ML/XAI
> engine and React design system, reused by both via a `workspace` discriminator (never duplicated).

## Primary objective

Continue working on the existing XAIFlow Net implementation on the `xaiflow-net` branch.

The initial implementation reportedly includes 86 passing backend tests, 43 passing frontend tests, a custom PCAP/PCAPNG parser, protocol decoders, network flow extraction, deterministic metrics, evidence provenance, a topology designer, a software socket emulator, networking workflows and 10 frontend pages.

Do not rebuild the application.

Your objective is to transform the existing implementation into a scientifically validated, technically advanced, fully integrated network engineering and explainable AI research platform suitable for a graduate-level Data Communications and Networks final project.

Prioritize technical correctness, actual networking operations, experimental evidence and complete end-to-end functionality.

## Phase 1 — Independent implementation audit

Before making further changes:

- Inspect all existing changes on the `xaiflow-net` branch.
- Review the 28 networking backend modules.
- Review all networking frontend pages.
- Inspect `docs/xaiflow-net.md`.
- Review the feature-status matrix.
- Review the database migration.
- Inspect the existing network-to-ML bridge.
- Run all existing backend and frontend tests.
- Identify incomplete implementations, placeholders, misleading labels, unsupported assumptions and untested functionality.
- Identify discrepancies between the original master development prompt and the current implementation.

Do not assume that passing unit tests proves that the networking algorithms are correct.

Establish a verified baseline before proceeding.

## Phase 2 — Independently validate the packet analysis engine

The current implementation uses a custom dependency-free PCAP/PCAPNG parser.

Retain this implementation if it is correct, but independently validate it.

Obtain legitimate publicly available sample packet captures or generate captures from authorized local networking experiments.

Do not use only fixtures created by our own packet builder.

Use Wireshark or TShark as an independent reference implementation.

Compare:

- Packet counts.
- Capture timestamps.
- Ethernet headers.
- IPv4 and IPv6 addresses.
- TCP and UDP ports.
- TCP flags.
- Sequence and acknowledgment numbers.
- Packet lengths.
- DNS queries and responses.
- ARP requests and replies.
- ICMP messages.
- Protocol identification.
- TCP handshake detection.
- Flow aggregation.
- Retransmission indicators.

Test additional edge cases:

- Truncated packets.
- Malformed capture files.
- Different PCAP byte orders.
- Microsecond and nanosecond timestamps.
- PCAPNG multiple interfaces.
- VLAN-tagged Ethernet frames.
- IPv4 fragmentation.
- IPv6 extension headers.
- TCP options.
- TCP sequence-number wraparound.
- Out-of-order packets.
- Duplicate packets.
- Incomplete TCP connections.
- Unsupported link-layer types.

Do not silently interpret unsupported packet formats as ordinary Ethernet.

Create an independently verified packet-parser validation report showing actual comparison results, discrepancies and known limitations.

Fix genuine discrepancies and add regression tests.

## Phase 3 — Enable genuine Linux network emulation

The environment audit identified Windows, WSL2 Ubuntu 24.04 and Docker.

Investigate the existing Linux emulation provider thoroughly.

Determine which requirements are missing and provide or execute appropriate installation steps where permissions allow.

Evaluate and configure:

- Linux network namespaces.
- Virtual Ethernet interfaces.
- Linux traffic control.
- netem.
- iperf3.
- iproute2.
- tcpdump.
- TShark.
- Mininet, if architecturally beneficial.

Use an isolated networking environment.

Implement genuine communication between virtual endpoints.

Support:

- Configurable bandwidth.
- One-way propagation delay.
- Packet loss.
- Queue limitations.
- Competing traffic.
- TCP streams.
- UDP streams.
- ICMP connectivity testing.
- Multiple concurrent flows.
- Controlled link interruptions.

Verify the network capabilities by executing actual experiments, not merely checking whether software is installed.

Capability detection must distinguish:

- Installed.
- Available.
- Permission granted.
- Operationally verified.
- Unavailable.
- Blocked.

Do not mark WSL or Docker availability as proof that netem experiments work.

Ensure all network interfaces, namespaces, subprocesses and temporary resources are cleaned up after each experiment.

Never expose unrestricted privileged shell commands through the API.

If administrator approval or installation permissions are necessary, provide the exact required action and continue independently implementable work.

## Phase 4 — Advanced network experiment laboratory

Extend the existing Experiment Lab into a comprehensive experimental environment.

Support configuration of:

- Network topology.
- TCP or UDP.
- Link bandwidth.
- Propagation delay.
- Packet loss.
- Jitter.
- Queue size.
- Offered traffic rate.
- Concurrent flows.
- Experiment duration.
- Number of trials.
- Supported TCP congestion-control algorithm.

Provide capability-detected support for:

- TCP Reno.
- TCP CUBIC.
- TCP BBR, if available.

Collect genuine metrics from the experimental endpoints and networking tools:

- Sender throughput.
- Receiver throughput.
- Application goodput.
- Round-trip time.
- Packet loss.
- Jitter.
- Retransmissions.
- TCP congestion window, where endpoint instrumentation supports it.
- TCP receive window.
- Connection establishment time.
- Per-flow performance.
- Link utilization.
- Packet counts.

Clearly distinguish software-emulator measurements from Linux network-emulation measurements.

Never imply that an application-layer impairment emulator reproduces kernel-level TCP packet loss and congestion control unless that behavior has been demonstrated.

Implement experimental result comparison with:

- Time-series charts.
- Performance comparison tables.
- Statistical summaries.
- Configuration comparison.
- Repeatability analysis.
- Exportable experiment artifacts.

## Phase 5 — Conduct real DCN research experiments

Create a reproducible experimental suite.

### Experiment A — TCP versus UDP

Compare communication performance under identical configured link conditions.

Use multiple trials and measure throughput, jitter, delivery rate and retransmissions where applicable.

### Experiment B — Impact of propagation delay

Test several configured one-way delays, such as:

- 0 ms
- 10 ms
- 25 ms
- 50 ms
- 100 ms

Evaluate the relationship between delay, observed RTT and effective throughput.

### Experiment C — Impact of packet loss

Test several controlled loss rates, such as:

- 0%
- 0.5%
- 1%
- 2%
- 5%

Compare TCP and UDP communication behavior.

### Experiment D — Bandwidth and congestion

Test several bandwidth limits with single and competing communication flows.

Evaluate:

- Link utilization.
- Throughput.
- Goodput.
- Queueing effects.
- Latency.
- Retransmissions.
- Flow fairness.

### Experiment E — TCP congestion-control algorithms

Compare available TCP congestion-control algorithms under repeatable network conditions.

Only run algorithms that are genuinely supported by the environment.

Collect congestion-window measurements using valid endpoint instrumentation where possible.

### Experiment F — Network link failure

Construct a topology with alternative paths.

Compare:

- Initial shortest path.
- Link failure.
- Recomputed path.
- Connectivity after failure.
- Observed communication recovery, if actual routing is implemented.

Distinguish a graph algorithm simulation from real routing protocol convergence.

For each experiment:

- Save the complete configuration.
- Record tool versions.
- Record environment information.
- Capture actual output.
- Preserve raw measurements.
- Repeat trials where practical.
- Calculate meaningful statistical summaries.
- Document methodological limitations.
- Generate charts from actual results.

Do not fabricate experiment outcomes.

## Phase 6 — Build a genuine integrated network intelligence workflow

The existing networking implementation reportedly exports flow datasets into the original ML workspace.

Improve this integration.

Users should be able to perform a complete network intelligence workflow without manually switching workspaces:

PCAP or Experiment Dataset → Flow Extraction → Feature Processing → Model Training → Model Evaluation → SHAP Explanation → Network Diagnostic Report.

Reuse existing ML and explainability implementations.

Introduce network-specific ML nodes into the Net workspace where appropriate.

Support:

- Random Forest.
- Decision Tree.
- Logistic Regression.
- Isolation Forest.
- Existing compatible neural-network models.

The primary research task should be detecting controlled abnormal network conditions.

Potential conditions:

- Normal communication.
- High propagation delay.
- Packet loss.
- Bandwidth constraints.
- Congestion-related behavior.

If conditions overlap, use an appropriate multilabel design or clearly documented mutually exclusive experiment definitions.

Generate labeled datasets from actual controlled experiments.

Do not allow model labels or directly encoded experiment configurations to leak into predictive input features.

Split datasets by experiment session or capture rather than randomly splitting correlated rows from the same communication session.

Fit preprocessing only on training data.

Use independently held-out experimental runs for final evaluation.

Report:

- Accuracy.
- Precision.
- Recall.
- F1-score.
- Confusion matrix.
- False positives.
- False negatives.
- ROC-AUC where appropriate.

Compare model performance against a simple deterministic rule-based baseline.

Do not assume ML provides better results than deterministic methods.

## Phase 7 — Complete evidence-backed explainable AI

Implement complete explainable networking diagnostics.

For every prediction, allow the user to inspect:

- Predicted condition.
- Model score.
- Actual network feature values.
- Feature contributions.
- Positive and negative influences.
- SHAP explanation.
- Original experiment or capture.
- Model version.
- Preprocessing version.
- Prediction identifier.
- Explanation identifier.

Create intuitive visualizations:

- SHAP waterfall plots.
- Global feature importance charts.
- Local prediction contribution charts.
- Explanation comparison.
- Network condition timeline.
- Evidence-linked diagnostic reports.

For example, when the model predicts possible congestion, show how measured RTT, retransmissions, throughput and other legitimate features contributed to the prediction.

Do not describe a high model score as a calibrated probability unless calibration has been performed.

Do not treat SHAP feature contributions as proof of physical causation.

Ensure the explanation corresponds to the exact model and preprocessing pipeline that produced the prediction.

Add end-to-end integration tests covering networking dataset creation, model training, prediction and explanation generation.

## Phase 8 — Interactive data communications visualization

Create a dedicated protocol visualization environment.

Implement visual demonstrations of:

### TCP three-way handshake

Show observed SYN, SYN-ACK and ACK packets.

Display:

- Source and destination.
- Sequence numbers.
- Acknowledgment numbers.
- TCP flags.
- Relative timestamps.
- Connection establishment time.

### Reliable data transfer

Visualize:

- Packet sequence.
- Acknowledgments.
- Missing sequence ranges.
- Retransmissions.
- Duplicate acknowledgments.
- Out-of-order delivery.

### TCP congestion control

Visualize genuine measured congestion-window changes where supported.

Provide separate educational simulations when actual instrumentation is unavailable.

Clearly label measured and simulated outputs.

### Packet encapsulation

Provide expandable visualization of:

- Ethernet frame.
- IP packet.
- TCP segment or UDP datagram.
- Observable application-protocol information.

### Routing visualization

Show:

- Network topology.
- Source and destination.
- Configured link weights.
- Shortest path.
- Alternative paths.
- Link failure.
- Recomputed route.

Introduce educational distance-vector and link-state algorithm simulations where feasible.

### Error detection

Implement interactive demonstrations of:

- Parity.
- Internet checksum.
- CRC.
- Controlled bit corruption.

### Sliding-window protocols

Implement educational simulations of:

- Stop-and-Wait ARQ.
- Go-Back-N ARQ.
- Selective Repeat ARQ.

Allow configurable:

- Window size.
- Timeout.
- Packet loss.
- Propagation delay.
- Transmission rate.

These modules should be mathematically correct and independently tested.

Clearly label educational simulations separately from actual network observations.

## Phase 9 — Enable authorized live packet monitoring

Investigate the Windows live-capture requirements.

Determine whether Npcap and TShark are necessary for the chosen capture implementation.

Do not silently install system-level drivers or request unrestricted administrator access.

If installation is required, provide the official dependency source and exact user actions.

Once the required capabilities are available, implement:

- Network interface selection.
- Permission validation.
- Start and stop capture.
- Capture duration limits.
- Protocol filtering.
- Live packet counts.
- Real-time flow aggregation.
- Observed throughput.
- Protocol distribution.
- Anomaly inference.
- Capture statistics.
- Monitoring history.

Restrict monitoring to authorized interfaces and networks.

Minimize sensitive payload collection.

Use bounded queues and memory limits.

The application must remain operational when live capture is unavailable.

## Phase 10 — Network intelligence dashboard and UI improvements

Audit the current networking interface and improve the professional user experience.

Create a cohesive network engineering workspace containing:

- Overview.
- Workflow Studio.
- Topology Designer.
- Packet Inspector.
- Protocol Analyzer.
- Addressing and Subnetting.
- Experiment Lab.
- Protocol Visualizer.
- Network Intelligence.
- Explainability.
- Live Monitoring.
- Research Reports.

Improve the existing design rather than replacing the frontend unnecessarily.

Ensure that:

- Every visible action works.
- Tables support large datasets.
- Charts display actual backend results.
- Users can inspect metric definitions.
- Evidence provenance is easily accessible.
- Unsupported capabilities have descriptive explanations.
- Workflows can be saved and restored.
- Experiment status is visible.
- Long-running operations can be cancelled safely.
- Errors are actionable.

Implement a polished demonstration mode using explicitly labeled sample data.

Never mix synthetic data with real measurements without clear provenance.

## Phase 11 — Academic report generation

Complete PDF and other supported report export functionality.

Generate an academic-ready research report containing:

1. Abstract.
2. Introduction.
3. Problem statement.
4. Research objectives.
5. Networking fundamentals.
6. Existing XAIFlow architecture.
7. XAIFlow Net architecture.
8. Packet analysis implementation.
9. Network emulation methodology.
10. TCP and UDP experiments.
11. Experiment configurations.
12. Actual performance measurements.
13. Machine-learning methodology.
14. Model evaluation.
15. Explainable AI results.
16. Statistical analysis.
17. Security and privacy considerations.
18. Limitations.
19. Conclusions.
20. References.

Include charts, diagrams, tables and traceable evidence.

Generate reports from saved experiment artifacts rather than hardcoded numerical values.

Provide reproducible experiment instructions.

## Phase 12 — Comprehensive verification

The existing reported baseline is:

- Backend: 86 passing tests.
- Frontend: 43 passing tests.

Preserve the original functionality.

Expand testing to include:

- External PCAP compatibility.
- Protocol parser edge cases.
- Independent reference-tool comparisons.
- Linux emulation integration.
- Experiment resource cleanup.
- Real TCP and UDP measurements.
- Network metric correctness.
- Routing validation.
- ML data leakage prevention.
- Model training.
- Prediction and explanation linkage.
- Network workflow execution.
- Report generation.
- Live monitoring lifecycle.
- Database migration upgrade and compatibility.
- Backup and restoration.
- Existing ML workspace regressions.

Add real browser-based end-to-end tests where appropriate.

Perform a complete user journey:

Create project → Build topology → Run experiment → Inspect packets → Extract flows → Train model → Evaluate model → Generate explanation → Compare experiments → Export report.

Document which tests use mocks and which execute real networking operations.

Run lint, type checking, production builds and complete test suites.

## Phase 13 — Final demonstration preparation

Create a fully functional demonstration project called:

**XAIFlow Net — DCN Research Laboratory**

Include:

- Validated packet capture examples.
- At least one verified network topology.
- Reusable network analysis workflow.
- TCP versus UDP comparison.
- Packet loss experiment.
- Delay experiment.
- Congestion-related experiment.
- Routing and link-failure demonstration.
- Trained network condition classifier.
- Explainable AI results.
- Exportable research report.

Prepare a presentation walkthrough that demonstrates actual implemented capabilities and explains the underlying DCN concepts.

The demonstration must not depend on paid services.

Provide an offline-capable fallback using previously saved genuine experimental artifacts if live execution is unavailable during the presentation.

Clearly identify previously recorded experiments.

## Phase 14 — Git and implementation integrity

Preserve all existing changes.

Inspect Git status before editing.

Do not overwrite unrelated user work.

Commit verified changes incrementally when authorized.

Use meaningful commit messages.

Do not push remotely, force-push, rewrite history or open public pull requests without explicit authorization.

Maintain accurate documentation and an honest feature-status matrix.

## Mandatory rules

- No fabricated measurements.
- No fabricated research results.
- No fake model accuracy.
- No fake live monitoring.
- No nonfunctional UI controls disguised as working features.
- No unsupported claims about network protocol behavior.
- No invented AI explanations.
- No model training and testing on overlapping experimental sessions.
- No replacing real networking operations with simplistic formulas.
- No presenting simulated results as measured results.
- No unrestricted privileged command execution.
- No regressions in the original XAIFlow ML workspace.
- No unnecessary paid dependencies.
- No hiding incomplete functionality.

## Final deliverables

At completion, provide:

- Verified implementation summary.
- Updated feature-status matrix.
- Independently validated packet-parser results.
- Actual Linux emulation results, if operational.
- Actual experiment configurations and measurements.
- Network ML evaluation results.
- Explainable AI outputs.
- Screenshots of working functionality.
- Academic-ready research report.
- Complete test results.
- Known limitations.
- Remaining blockers.
- Exact installation instructions.
- Exact launch instructions.
- Final presentation walkthrough.
- Git changes and commit status.

Do not simply report that the application is complete.

Demonstrate its completeness through independently verifiable measurements, test results, real experiments and executable workflows.

Begin with the implementation audit and proceed systematically through the remaining phases. Prioritize the minimum complete academic workflow before optional advanced functionality. Continue implementation wherever possible and only request user intervention when genuinely required for permissions, credentials or system-level installations.