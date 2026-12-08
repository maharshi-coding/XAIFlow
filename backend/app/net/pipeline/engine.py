"""Reusable synchronous executor for networking workflows.

Mirrors the ML executor's lifecycle (queued -> running -> completed/failed/skipped
with artifact passing) so that networking runs reuse the same run records, node
status callbacks and artifact storage as the ML workspace.
"""

from __future__ import annotations

import time
from pathlib import Path

from app.net.nodes.operations import NET_NODE_IMPLEMENTATIONS
from .registry import net_node_parameters
from .validator import validate_net_pipeline


class NetPipelineExecutionError(ValueError):
    def __init__(self, message, node_id=None, errors=None):
        super().__init__(message)
        self.node_id = node_id
        self.errors = errors or []


def execute_net_pipeline(definition, context, on_node, on_log):
    """Execute a validated networking workflow, driving status via callbacks."""
    validation = validate_net_pipeline(definition)
    if not validation["valid"]:
        raise NetPipelineExecutionError(
            "Pipeline validation failed: " + "; ".join(error["message"] for error in validation["errors"]),
            errors=validation["errors"],
        )
    Path(context.artifact_dir).mkdir(parents=True, exist_ok=True)
    by_id = {node["id"]: node for node in definition["nodes"]}
    parent = {edge["target"]: edge["source"] for edge in definition.get("edges", [])}
    order = validation["order"]
    outputs: dict[str, object] = {}
    node_summaries: dict[str, dict] = {}

    for node_id in order:
        on_node(node_id, "queued", {})
    for position, node_id in enumerate(order):
        node = by_id[node_id]
        start = time.perf_counter()
        on_node(node_id, "running", {})
        on_log("info", f"Starting {node.get('label') or node['type']}", node_id)
        try:
            operation = NET_NODE_IMPLEMENTATIONS[node["type"]](node, net_node_parameters(node))
            operation.validate()
            output = operation.execute(outputs.get(parent.get(node_id)), context)
            outputs[node_id] = output
            summary = operation.serialize_output(output)
            node_summaries[node_id] = summary
            on_node(node_id, "completed", {**summary, "duration": time.perf_counter() - start})
            on_log("info", f"Completed {node.get('label') or node['type']}", node_id)
        except Exception as exc:
            on_node(node_id, "failed", {"error": str(exc), "duration": time.perf_counter() - start})
            on_log("error", str(exc), node_id)
            for remaining in order[position + 1 :]:
                on_node(remaining, "skipped", {"reason": f"Execution stopped after node {node_id} failed."})
            raise NetPipelineExecutionError(f"Node {node_id} failed: {exc}", node_id) from exc

    report_payload = {}
    datasets = list(context.datasets)
    for node_id in reversed(order):
        output = outputs.get(node_id)
        if hasattr(output, "payload") and getattr(output, "payload"):
            report_payload = {"title": output.title, "sections": output.sections, "payload": output.payload}
            break
    return {
        "node_summaries": node_summaries,
        "artifacts": context.artifacts,
        "datasets": datasets,
        "report": report_payload,
    }
