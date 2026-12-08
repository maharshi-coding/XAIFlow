"""Topology routing, connectivity and link-failure reconvergence via networkx.

These are deterministic graph algorithms over the topology definition.  They are
clearly algorithm-level computations, not measurements taken from an operating
system's live routing table.
"""

from __future__ import annotations

from typing import Any

import networkx as nx


def _build_graph(topology: dict[str, Any], down_links: set[str] | None = None) -> nx.Graph:
    down_links = down_links or set()
    graph = nx.Graph()
    for device in topology.get("devices", []):
        graph.add_node(device["id"], type=device.get("type"), name=device.get("name", device["id"]))
    for link in topology.get("links", []):
        if link.get("id") in down_links or not link.get("up", True):
            continue
        source, target = link.get("source"), link.get("target")
        if source in graph and target in graph:
            graph.add_edge(
                source,
                target,
                id=link.get("id"),
                delay=float(link.get("delay_ms", 1.0)) or 0.1,
                bandwidth=float(link.get("bandwidth_mbps", 100.0)),
            )
    return graph


def shortest_path(topology, source, target, weight="delay", down_links=None) -> dict[str, Any]:
    """Compute a shortest path by delay (Dijkstra) or hop count."""
    graph = _build_graph(topology, down_links)
    if source not in graph or target not in graph:
        return {"reachable": False, "reason": "Unknown source or target device."}
    try:
        if weight == "hops":
            path = nx.shortest_path(graph, source, target)
            cost = len(path) - 1
        else:
            path = nx.dijkstra_path(graph, source, target, weight="delay")
            cost = nx.dijkstra_path_length(graph, source, target, weight="delay")
    except nx.NetworkXNoPath:
        return {"reachable": False, "reason": "No path exists between the devices."}
    return {
        "reachable": True,
        "path": path,
        "hops": len(path) - 1,
        "total_delay_ms": round(cost, 3) if weight != "hops" else None,
        "weight": weight,
    }


def connectivity_matrix(topology, down_links=None) -> dict[str, Any]:
    """Reachability + shortest hop counts between every pair of addressable devices."""
    graph = _build_graph(topology, down_links)
    endpoints = [n for n, data in graph.nodes(data=True) if data.get("type") in {"host", "client", "server", "router"}]
    matrix = []
    for source in endpoints:
        row = {"device": source, "reach": {}}
        lengths = nx.single_source_shortest_path_length(graph, source) if source in graph else {}
        for target in endpoints:
            if source == target:
                continue
            row["reach"][target] = lengths.get(target)  # hop count or None if unreachable
        matrix.append(row)
    return {"endpoints": endpoints, "matrix": matrix}


def link_failure_analysis(topology, source, target, link_id) -> dict[str, Any]:
    """Compare the shortest path before and after a link fails (reconvergence)."""
    before = shortest_path(topology, source, target)
    after = shortest_path(topology, source, target, down_links={link_id})
    changed = before.get("path") != after.get("path")
    return {
        "link_id": link_id,
        "before": before,
        "after": after,
        "path_changed": changed,
        "still_reachable": after.get("reachable", False),
        "note": (
            "Algorithmic reconvergence over the topology graph; not a measurement of OS routing-protocol convergence time."
        ),
    }
