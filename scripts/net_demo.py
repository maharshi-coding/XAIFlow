"""Seed a running server with the complete 'XAIFlow Net — DCN Research Laboratory' demo.

Builds a project containing a validated capture, a topology with a routing/link-failure
experiment, TCP/UDP experiments, a labelled condition dataset, a trained + explained
classifier, and a PDF research report. Standard library only.

    python scripts/net_demo.py                 # fast demo (short experiments)
    python scripts/net_demo.py --suite         # also run the packet-loss experiment sweep
"""

import argparse
import json
import urllib.error
import urllib.request


def request(base, path, data=None, method=None):
    req = urllib.request.Request(
        base + path,
        data=json.dumps(data).encode() if data is not None else None,
        headers={"Content-Type": "application/json"},
        method=method,
    )
    try:
        with urllib.request.urlopen(req, timeout=300) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        raise RuntimeError(f"{path}: {error.read().decode()}") from error


TOPOLOGY = {
    "devices": [
        {"id": "h1", "type": "host", "name": "Host A", "interfaces": [{"ip": "10.0.0.1", "prefix": 24, "gateway": "10.0.0.254"}]},
        {"id": "r1", "type": "router", "name": "Router 1", "interfaces": [{"ip": "10.0.0.254", "prefix": 24}]},
        {"id": "r2", "type": "router", "name": "Router 2", "interfaces": [{"ip": "10.0.1.254", "prefix": 24}]},
        {"id": "h2", "type": "host", "name": "Host B", "interfaces": [{"ip": "10.0.1.1", "prefix": 24, "gateway": "10.0.1.254"}]},
    ],
    "links": [
        {"id": "l1", "source": "h1", "target": "r1", "delay_ms": 1, "bandwidth_mbps": 100, "loss_pct": 0, "up": True},
        {"id": "l2", "source": "r1", "target": "r2", "delay_ms": 10, "bandwidth_mbps": 100, "loss_pct": 0, "up": True},
        {"id": "l3", "source": "r2", "target": "h2", "delay_ms": 1, "bandwidth_mbps": 100, "loss_pct": 0, "up": True},
        {"id": "l4", "source": "r1", "target": "h2", "delay_ms": 60, "bandwidth_mbps": 10, "loss_pct": 0, "up": True},
    ],
}


def experiment(base, project_id, name, protocol, **overrides):
    config = {"protocol": protocol, "duration_s": 0.4, "bandwidth_mbps": 50, "delay_ms": 20, "offered_rate_mbps": 20, "packet_size": 1000, **overrides}
    return request(base, "/net/experiments", {"project_id": project_id, "name": name, "provider": "software", "trials": 3, "config": config})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="http://localhost:8000/api/v1")
    parser.add_argument("--suite", action="store_true", help="Also run the packet-loss experiment sweep (slower).")
    args = parser.parse_args()
    base = args.base

    project = request(base, "/projects", {"name": "XAIFlow Net — DCN Research Laboratory", "description": "Complete, reproducible DCN demonstration."})
    pid = project["id"]
    print(f"project: {pid}")

    capture = request(base, "/net/captures/synthetic", {"project_id": pid, "name": "Congested demo", "scenario": "congested", "packets": 400, "seed": 7})
    print(f"capture: {capture['name']} · {capture['packet_count']} packets")

    topology = request(base, "/net/topologies", {"project_id": pid, "name": "Two-LAN lab", "definition": TOPOLOGY})
    routing = request(base, "/net/experiments/routing", {"project_id": pid, "topology_id": topology["id"], "source": "h1", "target": "h2", "link_id": "l2"})
    print(f"topology valid: {topology['validation']['valid']} · link-failure reroute: {routing['analysis']['path_changed']}")

    experiment(base, pid, "TCP baseline", "tcp")
    experiment(base, pid, "UDP baseline", "udp")
    if args.suite:
        request(base, "/net/experiments/suite", {"project_id": pid, "name": "packet_loss", "provider": "software", "trials": 3})
    print("experiments: TCP + UDP" + (" + packet-loss sweep" if args.suite else ""))

    conditions = [
        {"label": "normal", "config": {"protocol": "udp", "duration_s": 0.3, "offered_rate_mbps": 10, "packet_size": 1000, "loss_pct": 0, "delay_ms": 3}},
        {"label": "high_latency", "config": {"protocol": "udp", "duration_s": 0.3, "offered_rate_mbps": 10, "packet_size": 1000, "loss_pct": 0, "delay_ms": 150}},
        {"label": "packet_loss", "config": {"protocol": "udp", "duration_s": 0.3, "offered_rate_mbps": 10, "packet_size": 1000, "loss_pct": 25, "delay_ms": 10}},
    ]
    dataset = request(base, "/net/experiments/dataset", {"project_id": pid, "name": "Network conditions", "provider": "software", "trials": 5, "conditions": conditions})
    print(f"dataset: {dataset['name']} · classes {dataset['classes']}")

    trained = request(base, "/net/intelligence/train", {"dataset_id": dataset["id"], "model_type": "random_forest"})
    print(f"classifier accuracy: {trained['metrics'].get('accuracy'):.3f} (baseline {trained['baseline_metrics']['accuracy']:.3f})")

    report = request(base, "/net/reports/generate", {"project_id": pid, "dataset_id": dataset["id"]})
    print(f"report: {report['name']} ({report['size_bytes']} bytes) · {base}{report['download_url']}")
    print(json.dumps({"project_id": pid, "capture_id": capture["id"], "topology_id": topology["id"], "dataset_id": dataset["id"]}, indent=2))


if __name__ == "__main__":
    main()
