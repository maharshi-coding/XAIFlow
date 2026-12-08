"""Concrete networking node operations on the shared PipelineNode contract."""

from __future__ import annotations

import json
from pathlib import Path

from app.nodes.base import PipelineNode
from app.net.datasets import flows_to_frame, write_scenario
from app.net.flows import extract_flows
from app.net.metrics import capture_metrics
from app.net.parse import read_capture, summarize_packets
from app.net.pipeline.context import DatasetContext, FlowContext, PacketContext, ReportContext

_PROTOCOL_ALIASES = {"tcp": "TCP", "udp": "UDP", "icmp": "ICMP", "dns": "DNS", "arp": "ARP", "tls": "TLS", "http": "HTTP"}


def _node_dir(root: Path, node_id: str) -> Path:
    import hashlib

    path = root / hashlib.sha256(node_id.encode()).hexdigest()[:16]
    path.mkdir(parents=True, exist_ok=True)
    return path


def _write_json(path: Path, value) -> None:
    path.write_text(json.dumps(value, indent=2, allow_nan=False, default=str), encoding="utf-8")


class PcapImportNode(PipelineNode):
    def execute(self, upstream, context):
        if context.capture_resolver is None:
            raise ValueError("No capture store is available in this execution context.")
        capture_id = self.parameters["capture_id"]
        if not capture_id:
            raise ValueError("Select a stored capture to import.")
        data = context.capture_resolver(capture_id)
        context.on_log("info", f"Decoded {len(data['packets'])} packets from capture {capture_id}.", self.definition["id"])
        return PacketContext(source_id=capture_id, packets=data["packets"], summary=data["summary"])

    def serialize_output(self, output):
        return {"packets": len(output.packets), "protocols": output.summary.get("protocol_distribution", {})}


class SyntheticCaptureNode(PipelineNode):
    def execute(self, upstream, context):
        path = _node_dir(context.artifact_dir, self.definition["id"]) / "synthetic.pcap"
        label = write_scenario(path, self.parameters["scenario"], int(self.parameters["packets"]), int(self.parameters["seed"]))
        context.artifact(path, "capture", "synthetic.pcap")
        result = read_capture(path)
        context.on_log(
            "info",
            f"Generated SYNTHETIC '{self.parameters['scenario']}' capture ({len(result['packets'])} packets) — not a real measurement.",
            self.definition["id"],
        )
        return PacketContext(source_id="synthetic", packets=result["packets"], summary=result["summary"], label=label)

    def serialize_output(self, output):
        return {"synthetic": True, "label": output.label, "packets": len(output.packets)}


class ProtocolFilterNode(PipelineNode):
    def execute(self, upstream, context):
        wanted = _PROTOCOL_ALIASES.get(str(self.parameters["protocol"]).lower(), str(self.parameters["protocol"]).upper())
        kept = [p for p in upstream.packets if p["protocol"] == wanted or (p.get("transport") or "").upper() == wanted]
        for index, packet in enumerate(kept, start=1):
            packet["number"] = index
        return PacketContext(source_id=upstream.source_id, packets=kept, summary=summarize_packets(kept), label=upstream.label)

    def serialize_output(self, output):
        return {"packets": len(output.packets), "protocol": self.parameters["protocol"]}


class ProtocolAnalyzerNode(PipelineNode):
    def execute(self, upstream, context):
        summary = summarize_packets(upstream.packets)
        path = _node_dir(context.artifact_dir, self.definition["id"]) / "protocol_summary.json"
        _write_json(path, summary)
        context.artifact(path, "protocol_summary")
        return PacketContext(source_id=upstream.source_id, packets=upstream.packets, summary=summary, label=upstream.label)

    def serialize_output(self, output):
        return {
            "protocol_distribution": output.summary.get("protocol_distribution", {}),
            "conversations": output.summary.get("conversations", 0),
        }


class FlowExtractionNode(PipelineNode):
    def execute(self, upstream, context):
        flows = extract_flows(upstream.packets, expiration=float(self.parameters["expiration"]))
        path = _node_dir(context.artifact_dir, self.definition["id"]) / "flows.json"
        _write_json(path, flows)
        context.artifact(path, "flows")
        context.on_log("info", f"Extracted {len(flows)} bidirectional flows.", self.definition["id"])
        return FlowContext(source_id=upstream.source_id, flows=flows, label=getattr(upstream, "label", None))

    def serialize_output(self, output):
        return {"flows": len(output.flows)}


class PerformanceAnalysisNode(PipelineNode):
    def execute(self, upstream, context):
        packets = upstream.packets
        flows = extract_flows(packets)
        metrics = capture_metrics(packets, flows, buckets=int(self.parameters["buckets"]))
        path = _node_dir(context.artifact_dir, self.definition["id"]) / "performance.json"
        _write_json(path, metrics)
        context.artifact(path, "performance_metrics")
        sections = [{"heading": "Performance metrics", "metrics": metrics["metrics"]}]
        return ReportContext(title="Network performance", sections=sections, payload=metrics)

    def serialize_output(self, output):
        return {"metrics": {k: v.get("value") for k, v in output.payload.get("metrics", {}).items()}}


class FlowFeatureExportNode(PipelineNode):
    def execute(self, upstream, context):
        label = self.parameters.get("label") or upstream.label or None
        frame = flows_to_frame(upstream.flows, label)
        if frame.empty:
            raise ValueError("No flows available to export; add a capture with observable flows upstream.")
        if context.dataset_sink is None:
            raise ValueError("No dataset store is available in this execution context.")
        target = "condition" if label else None
        dataset = context.dataset_sink(self.parameters["dataset_name"], frame, target)
        context.datasets.append(dataset)
        context.on_log(
            "info",
            f"Exported {len(frame)} flow rows as dataset '{self.parameters['dataset_name']}'"
            + (f" labelled '{label}'." if label else " (unlabelled)."),
            self.definition["id"],
        )
        return DatasetContext(dataset_id=dataset["id"], name=dataset["name"], rows=len(frame), columns=list(frame.columns))

    def serialize_output(self, output):
        return {"dataset_id": output.dataset_id, "rows": output.rows, "columns": len(output.columns)}


class NetReportNode(PipelineNode):
    def execute(self, upstream, context):
        report = ReportContext(
            title=self.parameters["title"],
            sections=list(getattr(upstream, "sections", [])),
            payload=dict(getattr(upstream, "payload", {})),
        )
        path = _node_dir(context.artifact_dir, self.definition["id"]) / "report.json"
        _write_json(path, {"title": report.title, "sections": report.sections, "payload": report.payload})
        context.artifact(path, "report")
        return report

    def serialize_output(self, output):
        return {"title": output.title, "sections": len(output.sections)}


NET_NODE_IMPLEMENTATIONS = {
    "pcap_import": PcapImportNode,
    "synthetic_capture": SyntheticCaptureNode,
    "protocol_filter": ProtocolFilterNode,
    "protocol_analyzer": ProtocolAnalyzerNode,
    "flow_extraction": FlowExtractionNode,
    "performance_analysis": PerformanceAnalysisNode,
    "flow_feature_export": FlowFeatureExportNode,
    "net_report": NetReportNode,
}
