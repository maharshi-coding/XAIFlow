"""Structural, typed-port and parameter validation for networking workflows."""

from __future__ import annotations

from app.pipeline.graph import topological_order
from .registry import NET_INPUT_TYPES, NET_NODE_BY_TYPE, NET_SINK_TYPES, net_node_parameters


def validate_net_pipeline(definition: dict) -> dict:
    errors: list[dict] = []

    def error(node_id, code, message):
        errors.append({"node_id": node_id, "code": code, "message": message})

    nodes = definition.get("nodes", [])
    edges = definition.get("edges", [])
    if not isinstance(nodes, list) or not nodes:
        return {"valid": False, "errors": [{"node_id": None, "code": "EMPTY_PIPELINE", "message": "Add a capture source and an analysis node."}], "order": []}
    if any(not isinstance(n, dict) or not isinstance(n.get("id"), str) or not n["id"] for n in nodes):
        return {"valid": False, "errors": [{"node_id": None, "code": "INVALID_NODE", "message": "Every node needs a nonempty string ID."}], "order": []}

    by_id = {n["id"]: n for n in nodes}
    if len(by_id) != len(nodes):
        error(None, "DUPLICATE_ID", "Node IDs must be unique.")
    parents = {n["id"]: [] for n in nodes}
    seen = set()
    valid_edges = []
    for edge in edges:
        source, target = edge.get("source"), edge.get("target")
        if source not in by_id or target not in by_id:
            error(target, "DANGLING_EDGE", "Every edge must connect existing nodes.")
            continue
        if (source, target) in seen:
            error(target, "DUPLICATE_EDGE", "Duplicate connections are not supported.")
            continue
        seen.add((source, target))
        valid_edges.append(edge)
        parents[target].append(source)

    try:
        order = topological_order(nodes, valid_edges)
    except ValueError as exc:
        error(None, "CYCLE", str(exc))
        order = []

    if not any(n.get("type") in NET_INPUT_TYPES for n in nodes):
        error(None, "MISSING_INPUT_SOURCE", "Add a capture source (PCAP import or synthetic traffic).")
    if not any(n.get("type") in NET_SINK_TYPES for n in nodes):
        error(None, "MISSING_SINK", "Add at least one analysis node (flow extraction, performance analysis, export or report).")

    for node in nodes:
        node_id, kind = node["id"], node.get("type")
        spec = NET_NODE_BY_TYPE.get(kind)
        if spec is None:
            error(node_id, "UNKNOWN_NODE", f"Unknown networking node type: {kind}.")
            continue
        if not isinstance(node.get("parameters", {}), dict):
            error(node_id, "INVALID_PARAMETERS", "Parameters must be an object.")
            continue
        unknown = set(node.get("parameters", {})) - set(spec["parameters"])
        if unknown:
            error(node_id, "UNKNOWN_PARAMETER", f"Unsupported parameters for {spec['label']}: {', '.join(sorted(unknown))}.")
        if spec["input_kind"] is None:
            if parents[node_id]:
                error(node_id, "UNEXPECTED_INPUT", f"{spec['label']} is a source and cannot have inputs.")
        elif not parents[node_id]:
            error(node_id, "MISSING_INPUT", f"{spec['label']} requires an upstream {spec['input_kind']}.")
        elif len(parents[node_id]) > 1:
            error(node_id, "MULTIPLE_INPUTS", "This node accepts a single input; branch into separate paths.")
        for parent_id in parents[node_id]:
            parent_spec = NET_NODE_BY_TYPE.get(by_id[parent_id].get("type"))
            if parent_spec and spec["input_kind"] and parent_spec["output_kind"] != spec["input_kind"]:
                error(node_id, "INCOMPATIBLE_INPUT", f"{spec['label']} needs {spec['input_kind']} but receives {parent_spec['output_kind']}.")
        _validate_params(node_id, kind, net_node_parameters(node), error)

    return {"valid": not errors, "errors": errors, "order": order}


def _validate_params(node_id, kind, params, error) -> None:
    try:
        if kind == "synthetic_capture":
            from app.net.datasets import SCENARIOS

            if params["scenario"] not in SCENARIOS:
                raise ValueError(f"Unknown scenario. Choose one of: {', '.join(SCENARIOS)}.")
            if not 10 <= int(params["packets"]) <= 20000:
                raise ValueError("Packet budget must be between 10 and 20000.")
            if not 0 <= int(params["seed"]) < 2**32:
                raise ValueError("Seed must be a 32-bit unsigned integer.")
        elif kind == "protocol_filter" and not str(params["protocol"]).strip():
            raise ValueError("Choose a protocol to filter on.")
        elif kind == "flow_extraction" and not 1.0 <= float(params["expiration"]) <= 3600.0:
            raise ValueError("Flow expiration must be between 1 and 3600 seconds.")
        elif kind == "performance_analysis" and not 1 <= int(params["buckets"]) <= 500:
            raise ValueError("Timeline buckets must be between 1 and 500.")
        elif kind == "flow_feature_export" and not str(params["dataset_name"]).strip():
            raise ValueError("A dataset name is required.")
        elif kind == "net_report" and not str(params["title"]).strip():
            raise ValueError("A report title is required.")
    except (ValueError, TypeError, KeyError) as exc:
        error(node_id, "INVALID_CONFIGURATION", str(exc))
