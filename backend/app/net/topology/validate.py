"""Deterministic validation of a network topology definition."""

from __future__ import annotations

import ipaddress
from typing import Any

DEVICE_TYPES = {"host", "client", "server", "switch", "router"}
_ADDRESSED = {"host", "client", "server", "router"}


def validate_topology(topology: dict[str, Any]) -> dict[str, Any]:
    """Return {valid, errors, warnings} for a topology definition."""
    errors: list[dict] = []
    warnings: list[dict] = []
    devices = topology.get("devices", [])
    links = topology.get("links", [])

    def err(ref, code, message):
        errors.append({"ref": ref, "code": code, "message": message})

    def warn(ref, code, message):
        warnings.append({"ref": ref, "code": code, "message": message})

    ids = [d.get("id") for d in devices]
    if len(set(ids)) != len(ids):
        err(None, "DUPLICATE_DEVICE_ID", "Device IDs must be unique.")

    subnet_members: dict[str, list[tuple[str, ipaddress.IPv4Address]]] = {}
    declared_networks: list[tuple[str, ipaddress.IPv4Network]] = []
    for device in devices:
        dev_id = device.get("id")
        if device.get("type") not in DEVICE_TYPES:
            err(dev_id, "INVALID_DEVICE_TYPE", f"Unknown device type '{device.get('type')}'.")
        for interface in device.get("interfaces", []):
            ip = interface.get("ip")
            prefix = interface.get("prefix")
            if device.get("type") == "switch":
                continue  # L2 switches need no IP
            if not ip:
                if device.get("type") in _ADDRESSED:
                    warn(dev_id, "NO_ADDRESS", f"{device.get('name', dev_id)} has an interface without an IP.")
                continue
            try:
                interface_net = ipaddress.ip_interface(f"{ip}/{prefix}")
            except (ValueError, TypeError):
                err(dev_id, "INVALID_ADDRESS", f"Invalid IP/prefix '{ip}/{prefix}' on {device.get('name', dev_id)}.")
                continue
            if interface_net.version == 4:
                network = interface_net.network
                subnet_members.setdefault(str(network), []).append((dev_id, interface_net.ip))
                declared_networks.append((dev_id, network))
                gateway = interface.get("gateway")
                if gateway:
                    try:
                        if ipaddress.ip_address(gateway) not in network:
                            err(dev_id, "GATEWAY_OFF_SUBNET", f"Gateway {gateway} is outside {network} on {device.get('name', dev_id)}.")
                    except ValueError:
                        err(dev_id, "INVALID_GATEWAY", f"Invalid gateway address '{gateway}'.")

    for network, members in subnet_members.items():
        seen: dict[str, str] = {}
        for dev_id, address in members:
            key = str(address)
            if key in seen:
                err(dev_id, "DUPLICATE_IP", f"Address {key} is assigned to multiple devices in {network}.")
            seen[key] = dev_id

    # Flag inappropriate overlaps between *distinct* declared networks.
    for i in range(len(declared_networks)):
        for j in range(i + 1, len(declared_networks)):
            net_a, net_b = declared_networks[i][1], declared_networks[j][1]
            if net_a != net_b and net_a.overlaps(net_b):
                warn(None, "OVERLAPPING_SUBNETS", f"Networks {net_a} and {net_b} overlap; routing may be ambiguous.")

    device_ids = set(ids)
    for link in links:
        for endpoint in ("source", "target"):
            if link.get(endpoint) not in device_ids:
                err(link.get("id"), "DANGLING_LINK", f"Link endpoint '{link.get(endpoint)}' is not a known device.")
        _validate_link_params(link, err)

    _check_connectivity(devices, links, warn)
    return {"valid": not errors, "errors": errors, "warnings": warnings}


def _validate_link_params(link: dict, err) -> None:
    link_id = link.get("id")
    bandwidth = link.get("bandwidth_mbps", 100)
    delay = link.get("delay_ms", 0)
    loss = link.get("loss_pct", 0)
    queue = link.get("queue", 100)
    try:
        if float(bandwidth) <= 0 or float(bandwidth) > 100000:
            err(link_id, "INVALID_BANDWIDTH", "Link bandwidth must be between 0 and 100000 Mbps.")
        if float(delay) < 0 or float(delay) > 10000:
            err(link_id, "INVALID_DELAY", "Link delay must be between 0 and 10000 ms.")
        if not 0 <= float(loss) <= 100:
            err(link_id, "INVALID_LOSS", "Link loss must be between 0 and 100 percent.")
        if int(queue) < 1 or int(queue) > 1_000_000:
            err(link_id, "INVALID_QUEUE", "Queue size must be a positive integer.")
    except (TypeError, ValueError):
        err(link_id, "INVALID_LINK_PARAMS", "Link parameters must be numeric.")


def _check_connectivity(devices, links, warn) -> None:
    if len(devices) < 2:
        return
    try:
        import networkx as nx
    except ImportError:  # pragma: no cover - networkx is a declared dependency
        return
    graph = nx.Graph()
    for device in devices:
        graph.add_node(device.get("id"))
    for link in links:
        if link.get("up", True) and link.get("source") in graph and link.get("target") in graph:
            graph.add_edge(link["source"], link["target"])
    components = list(nx.connected_components(graph))
    if len(components) > 1:
        isolated = [node for node in graph.nodes if graph.degree(node) == 0]
        if isolated:
            warn(None, "DISCONNECTED_DEVICES", f"Devices with no active links: {', '.join(map(str, isolated))}.")
        else:
            warn(None, "PARTITIONED_TOPOLOGY", f"The topology has {len(components)} disconnected segments.")
