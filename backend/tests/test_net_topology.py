"""Topology, subnetting and routing tests with independently known values."""

from app.net.topology import (
    analyze_ipv4,
    connectivity_matrix,
    link_failure_analysis,
    shortest_path,
    validate_topology,
    vlsm_allocate,
)


def test_ipv4_subnet_math():
    result = analyze_ipv4("192.168.1.10/24")
    assert result["network_address"] == "192.168.1.0"
    assert result["broadcast_address"] == "192.168.1.255"
    assert result["netmask"] == "255.255.255.0"
    assert result["usable_hosts"] == 254
    assert result["first_usable"] == "192.168.1.1"
    assert result["last_usable"] == "192.168.1.254"


def test_vlsm_allocation_orders_largest_first():
    result = vlsm_allocate("10.0.0.0/24", [{"name": "sales", "hosts": 100}, {"name": "ops", "hosts": 50}, {"name": "lab", "hosts": 20}])
    by_name = {a["name"]: a for a in result["allocations"]}
    assert by_name["sales"]["prefix_length"] == 25  # 126 usable
    assert by_name["ops"]["prefix_length"] == 26  # 62 usable
    assert by_name["lab"]["prefix_length"] == 27  # 30 usable
    assert by_name["sales"]["network_address"] == "10.0.0.0"


def _topology():
    return {
        "devices": [
            {"id": "h1", "type": "host", "name": "Host 1", "interfaces": [{"ip": "10.0.0.1", "prefix": 24, "gateway": "10.0.0.254"}]},
            {"id": "r1", "type": "router", "name": "Router", "interfaces": [{"ip": "10.0.0.254", "prefix": 24}]},
            {"id": "r2", "type": "router", "name": "Router 2", "interfaces": [{"ip": "10.0.1.254", "prefix": 24}]},
            {"id": "h2", "type": "host", "name": "Host 2", "interfaces": [{"ip": "10.0.1.1", "prefix": 24, "gateway": "10.0.1.254"}]},
        ],
        "links": [
            {"id": "l1", "source": "h1", "target": "r1", "delay_ms": 1, "bandwidth_mbps": 100, "loss_pct": 0, "up": True},
            {"id": "l2", "source": "r1", "target": "r2", "delay_ms": 10, "bandwidth_mbps": 100, "loss_pct": 0, "up": True},
            {"id": "l3", "source": "r2", "target": "h2", "delay_ms": 1, "bandwidth_mbps": 100, "loss_pct": 0, "up": True},
            {"id": "l4", "source": "r1", "target": "h2", "delay_ms": 50, "bandwidth_mbps": 10, "loss_pct": 0, "up": True},
        ],
    }


def test_topology_validation_flags_duplicate_ip():
    topo = _topology()
    topo["devices"][3]["interfaces"][0]["ip"] = "10.0.0.1"  # collide with h1, same /24
    topo["devices"][3]["interfaces"][0]["prefix"] = 24
    topo["links"] = topo["links"][:1]
    result = validate_topology(topo)
    assert not result["valid"]
    assert any(e["code"] == "DUPLICATE_IP" for e in result["errors"])


def test_routing_and_link_failure_reconvergence():
    topo = _topology()
    path = shortest_path(topo, "h1", "h2", weight="delay")
    assert path["reachable"] and path["path"] == ["h1", "r1", "r2", "h2"]
    assert path["total_delay_ms"] == 12  # 1 + 10 + 1
    failure = link_failure_analysis(topo, "h1", "h2", "l2")
    assert failure["path_changed"] and failure["still_reachable"]
    assert failure["after"]["path"] == ["h1", "r1", "h2"]  # reroutes over the slower direct link
    matrix = connectivity_matrix(topo)
    assert matrix["matrix"]
