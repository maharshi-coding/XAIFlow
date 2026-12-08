"""The networking node catalog — a typed source of truth for editor + validator.

Port kinds specific to the Net workspace:
  * ``packets``  — a decoded packet collection
  * ``flows``    — extracted bidirectional flows
  * ``report``   — a provenance-tagged analysis report
  * ``dataset``  — a persisted flow-feature dataset handed to the ML workspace

Only nodes with a working implementation are listed here (specification rule:
"Only expose functional nodes as available").  Planned nodes live in the
feature-status matrix in the documentation, never as dead palette entries.
"""

NET_NODE_CATALOG = [
    {
        "type": "pcap_import",
        "label": "PCAP / PCAPNG Import",
        "category": "Network Input",
        "parameters": {"capture_id": ""},
        "input_kind": None,
        "output_kind": "packets",
        "description": "Load a stored pcap or pcapng capture and decode every frame.",
    },
    {
        "type": "synthetic_capture",
        "label": "Synthetic Traffic",
        "category": "Network Input",
        "parameters": {"scenario": "mixed", "packets": 200, "seed": 42},
        "input_kind": None,
        "output_kind": "packets",
        "description": "Generate a labelled synthetic capture (clearly marked as synthetic).",
    },
    {
        "type": "protocol_filter",
        "label": "Protocol Filter",
        "category": "Protocol Analysis",
        "parameters": {"protocol": "TCP"},
        "input_kind": "packets",
        "output_kind": "packets",
        "description": "Keep only packets matching a protocol (TCP/UDP/ICMP/DNS/ARP/...).",
    },
    {
        "type": "protocol_analyzer",
        "label": "Protocol Analyzer",
        "category": "Protocol Analysis",
        "parameters": {},
        "input_kind": "packets",
        "output_kind": "packets",
        "description": "Compute protocol distribution and conversation statistics.",
    },
    {
        "type": "flow_extraction",
        "label": "Flow Extraction",
        "category": "Preprocessing",
        "parameters": {"expiration": 120.0},
        "input_kind": "packets",
        "output_kind": "flows",
        "description": "Group packets into bidirectional five-tuple flows with features.",
    },
    {
        "type": "performance_analysis",
        "label": "Performance Analysis",
        "category": "Performance",
        "parameters": {"buckets": 30},
        "input_kind": "packets",
        "output_kind": "report",
        "description": "Deterministic throughput, RTT, jitter and retransmission metrics.",
    },
    {
        "type": "flow_feature_export",
        "label": "Flow Feature Export",
        "category": "Machine Learning",
        "parameters": {"dataset_name": "Network flows", "label": "", "persist": True},
        "input_kind": "flows",
        "output_kind": "dataset",
        "description": "Export flow features as a tabular dataset for the ML workspace.",
    },
    {
        "type": "net_report",
        "label": "Network Diagnostic Report",
        "category": "Output",
        "parameters": {"title": "Network analysis report"},
        "input_kind": "report",
        "output_kind": "report",
        "description": "Assemble a reproducible, provenance-tagged diagnostic report.",
    },
]

NET_NODE_BY_TYPE = {node["type"]: node for node in NET_NODE_CATALOG}
NET_INPUT_TYPES = {"pcap_import", "synthetic_capture"}
NET_SINK_TYPES = {"flow_extraction", "performance_analysis", "flow_feature_export", "protocol_analyzer", "net_report"}


def net_node_parameters(node: dict) -> dict:
    return {**NET_NODE_BY_TYPE[node["type"]]["parameters"], **node.get("parameters", {})}
