"""Deterministic IPv4/IPv6 addressing and subnetting utilities (stdlib only)."""

from __future__ import annotations

import ipaddress
from typing import Any


def analyze_ipv4(cidr: str) -> dict[str, Any]:
    """Return network/broadcast/usable-range details for an IPv4 CIDR."""
    network = ipaddress.ip_network(cidr, strict=False)
    if network.version != 4:
        raise ValueError("Expected an IPv4 network.")
    hosts = list(network.hosts())
    usable_count = network.num_addresses - 2 if network.prefixlen <= 30 else network.num_addresses
    return {
        "cidr": str(network),
        "network_address": str(network.network_address),
        "broadcast_address": str(network.broadcast_address),
        "netmask": str(network.netmask),
        "wildcard": str(network.hostmask),
        "prefix_length": network.prefixlen,
        "total_addresses": network.num_addresses,
        "usable_hosts": max(0, usable_count),
        "first_usable": str(hosts[0]) if hosts else None,
        "last_usable": str(hosts[-1]) if hosts else None,
    }


def analyze_ipv6(cidr: str) -> dict[str, Any]:
    network = ipaddress.ip_network(cidr, strict=False)
    if network.version != 6:
        raise ValueError("Expected an IPv6 network.")
    return {
        "cidr": str(network),
        "network_address": str(network.network_address),
        "prefix_length": network.prefixlen,
        "total_addresses": network.num_addresses,
        "compressed": network.compressed,
        "exploded": network.exploded,
    }


def vlsm_allocate(base_cidr: str, requirements: list[dict[str, Any]]) -> dict[str, Any]:
    """Allocate variable-length subnets for host requirements, largest first."""
    base = ipaddress.ip_network(base_cidr, strict=False)
    if base.version != 4:
        raise ValueError("VLSM allocation currently supports IPv4.")
    ordered = sorted(enumerate(requirements), key=lambda item: int(item[1]["hosts"]), reverse=True)
    allocations: list[dict[str, Any]] = []
    cursor = int(base.network_address)
    end = int(base.broadcast_address)
    for original_index, requirement in ordered:
        needed = int(requirement["hosts"])
        prefix = 32
        while (2 ** (32 - prefix)) - 2 < needed and prefix > 0:
            prefix -= 1
        block_size = 2 ** (32 - prefix)
        # Align the cursor to the block boundary.
        if cursor % block_size:
            cursor += block_size - (cursor % block_size)
        if cursor + block_size - 1 > end:
            raise ValueError(f"Not enough address space in {base_cidr} for requirement '{requirement.get('name')}'.")
        subnet = ipaddress.ip_network((cursor, prefix))
        allocations.append(
            {
                "name": requirement.get("name", f"subnet-{original_index}"),
                "required_hosts": needed,
                **analyze_ipv4(str(subnet)),
            }
        )
        cursor += block_size
    allocations.sort(key=lambda item: ipaddress.ip_address(item["network_address"]))
    return {"base": str(base), "allocations": allocations}


def addresses_overlap(cidr_a: str, cidr_b: str) -> bool:
    return ipaddress.ip_network(cidr_a, strict=False).overlaps(ipaddress.ip_network(cidr_b, strict=False))
