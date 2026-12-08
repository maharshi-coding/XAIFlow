"""Integration tests for the XAIFlow Net API over a real migrated database."""

import time


def _wait_for_run(client, run_id, timeout=30):
    deadline = time.time() + timeout
    while time.time() < deadline:
        response = client.get(f"/api/v1/net/runs/{run_id}")
        assert response.status_code == 200, response.text
        status = response.json()["status"]
        if status in {"completed", "failed"}:
            return response.json()
        time.sleep(0.2)
    raise AssertionError("Networking run did not finish in time.")


def test_net_capabilities_and_nodes(client):
    caps = client.get("/api/v1/net/capabilities").json()
    assert caps["capabilities"]["software_emulator"]["available"] is True
    assert caps["providers"]["software"] is True
    nodes = client.get("/api/v1/net/nodes").json()
    assert any(node["type"] == "flow_extraction" for node in nodes)


def test_capture_import_inspect_and_flows(client, project):
    created = client.post(
        "/api/v1/net/captures/synthetic",
        json={"project_id": project["id"], "name": "Demo", "scenario": "congested", "packets": 150, "seed": 5},
    )
    assert created.status_code == 201, created.text
    capture = created.json()
    assert capture["source"] == "synthetic" and capture["packet_count"] > 0

    packets = client.get(f"/api/v1/net/captures/{capture['id']}/packets", params={"offset": 0, "limit": 10}).json()
    assert packets["total"] == capture["packet_count"]
    assert len(packets["packets"]) == 10
    assert packets["packets"][0]["layers"]  # layered dissection present

    flows = client.get(f"/api/v1/net/captures/{capture['id']}/flows").json()
    assert flows["flow_count"] >= 1
    assert "flow_duration" in flows["flows"][0]["features"]

    performance = client.get(f"/api/v1/net/captures/{capture['id']}/performance").json()
    assert performance["metrics"]["udp_packet_loss"]["provenance"] == "unavailable"


def test_net_pipeline_runs_and_exports_dataset(client, project):
    definition = {
        "nodes": [
            {"id": "src", "type": "synthetic_capture", "label": "Synthetic", "parameters": {"scenario": "packet_loss", "packets": 120, "seed": 3}, "position": {"x": 0, "y": 0}},
            {"id": "an", "type": "protocol_analyzer", "label": "Analyze", "parameters": {}, "position": {"x": 1, "y": 0}},
            {"id": "flows", "type": "flow_extraction", "label": "Flows", "parameters": {"expiration": 120.0}, "position": {"x": 2, "y": 0}},
            {"id": "exp", "type": "flow_feature_export", "label": "Export", "parameters": {"dataset_name": "Loss flows", "label": "", "persist": True}, "position": {"x": 3, "y": 0}},
        ],
        "edges": [
            {"id": "e1", "source": "src", "target": "an"},
            {"id": "e2", "source": "an", "target": "flows"},
            {"id": "e3", "source": "flows", "target": "exp"},
        ],
    }
    saved = client.post("/api/v1/net/pipelines", json={"project_id": project["id"], "name": "Flow export", "definition": definition})
    assert saved.status_code == 201, saved.text
    pipeline_id = saved.json()["id"]

    validation = client.post(f"/api/v1/net/pipelines/{pipeline_id}/validate").json()
    assert validation["valid"] is True

    started = client.post(f"/api/v1/net/pipelines/{pipeline_id}/runs")
    assert started.status_code == 202, started.text
    final = _wait_for_run(client, started.json()["id"])
    assert final["status"] == "completed", final

    datasets = client.get("/api/v1/datasets", params={"project_id": project["id"]}).json()
    assert any(d["name"] == "Loss flows" for d in datasets)
    # Networking runs must not pollute the ML experiments list.
    ml_runs = client.get("/api/v1/runs", params={"project_id": project["id"]}).json()
    assert all(run["id"] != started.json()["id"] for run in ml_runs)


def test_topology_validation_routing_and_subnetting(client, project):
    definition = {
        "devices": [
            {"id": "h1", "type": "host", "name": "H1", "interfaces": [{"ip": "10.0.0.1", "prefix": 24, "gateway": "10.0.0.254"}]},
            {"id": "r1", "type": "router", "name": "R1", "interfaces": [{"ip": "10.0.0.254", "prefix": 24}]},
            {"id": "h2", "type": "host", "name": "H2", "interfaces": [{"ip": "10.0.1.1", "prefix": 24, "gateway": "10.0.1.254"}]},
        ],
        "links": [
            {"id": "l1", "source": "h1", "target": "r1", "delay_ms": 1, "bandwidth_mbps": 100, "loss_pct": 0, "up": True},
            {"id": "l2", "source": "r1", "target": "h2", "delay_ms": 5, "bandwidth_mbps": 100, "loss_pct": 0, "up": True},
        ],
    }
    saved = client.post("/api/v1/net/topologies", json={"project_id": project["id"], "name": "Lab", "definition": definition})
    assert saved.status_code == 201, saved.text
    topology_id = saved.json()["id"]
    assert saved.json()["validation"]["valid"] is True

    route = client.post(f"/api/v1/net/topologies/{topology_id}/route", json={"source": "h1", "target": "h2", "weight": "delay"}).json()
    assert route["reachable"] and route["path"] == ["h1", "r1", "h2"]

    subnet = client.post("/api/v1/net/subnet", json={"cidr": "192.168.10.0/26"}).json()
    assert subnet["usable_hosts"] == 62
    vlsm = client.post("/api/v1/net/vlsm", json={"base_cidr": "10.1.0.0/24", "requirements": [{"name": "a", "hosts": 50}]}).json()
    assert vlsm["allocations"][0]["prefix_length"] == 26


def test_routing_experiment_persists(client, project):
    definition = {
        "devices": [
            {"id": "h1", "type": "host", "name": "H1", "interfaces": [{"ip": "10.0.0.1", "prefix": 24}]},
            {"id": "r1", "type": "router", "name": "R1", "interfaces": [{"ip": "10.0.0.254", "prefix": 24}]},
            {"id": "r2", "type": "router", "name": "R2", "interfaces": [{"ip": "10.0.1.254", "prefix": 24}]},
            {"id": "h2", "type": "host", "name": "H2", "interfaces": [{"ip": "10.0.1.1", "prefix": 24}]},
        ],
        "links": [
            {"id": "l1", "source": "h1", "target": "r1", "delay_ms": 1, "bandwidth_mbps": 100, "loss_pct": 0, "up": True},
            {"id": "l2", "source": "r1", "target": "r2", "delay_ms": 10, "bandwidth_mbps": 100, "loss_pct": 0, "up": True},
            {"id": "l3", "source": "r2", "target": "h2", "delay_ms": 1, "bandwidth_mbps": 100, "loss_pct": 0, "up": True},
            {"id": "l4", "source": "r1", "target": "h2", "delay_ms": 50, "bandwidth_mbps": 10, "loss_pct": 0, "up": True},
        ],
    }
    topology = client.post("/api/v1/net/topologies", json={"project_id": project["id"], "name": "Reroute", "definition": definition}).json()
    experiment = client.post(
        "/api/v1/net/experiments/routing",
        json={"project_id": project["id"], "topology_id": topology["id"], "source": "h1", "target": "h2", "link_id": "l2"},
    )
    assert experiment.status_code == 201, experiment.text
    assert experiment.json()["analysis"]["path_changed"] is True
    assert experiment.json()["protocol"] == "routing"
    # It appears in the project's experiment list (reproducible artifact).
    experiments = client.get("/api/v1/net/experiments", params={"project_id": project["id"]}).json()
    assert any(e["label"] == "link_failure" for e in experiments)


def test_experiment_run_compare_and_condition_dataset(client, project):
    def run(name, protocol, loss):
        body = {
            "project_id": project["id"],
            "name": name,
            "provider": "software",
            "trials": 2,
            "config": {"protocol": protocol, "duration_s": 0.2, "offered_rate_mbps": 2, "packet_size": 400, "loss_pct": loss, "bandwidth_mbps": 10, "delay_ms": 5},
        }
        response = client.post("/api/v1/net/experiments", json=body)
        assert response.status_code == 201, response.text
        return response.json()

    clean = run("Clean UDP", "udp", 0)
    lossy = run("Lossy UDP", "udp", 30)
    assert clean["statistics"]["throughput_mbps"]["n"] == 2

    compare = client.post("/api/v1/net/experiments/compare", json={"experiment_ids": [clean["id"], lossy["id"]]}).json()
    assert len(compare["labels"]) == 2 and compare["rows"]

    dataset = client.post(
        "/api/v1/net/experiments/dataset",
        json={
            "project_id": project["id"],
            "name": "Conditions",
            "provider": "software",
            "trials": 2,
            "conditions": [
                {"label": "normal", "config": {"protocol": "udp", "duration_s": 0.2, "offered_rate_mbps": 2, "packet_size": 400, "loss_pct": 0}},
                {"label": "lossy", "config": {"protocol": "udp", "duration_s": 0.2, "offered_rate_mbps": 2, "packet_size": 400, "loss_pct": 30}},
            ],
        },
    )
    assert dataset.status_code == 201, dataset.text
    assert set(dataset.json()["classes"]) == {"normal", "lossy"}
    assert dataset.json()["target_column"] == "condition"


def test_networking_backup_and_restore(client, project):
    pid = project["id"]
    client.post(
        "/api/v1/net/captures/synthetic",
        json={"project_id": pid, "name": "Backup capture", "scenario": "normal", "packets": 60, "seed": 1},
    )
    client.post(
        "/api/v1/net/topologies",
        json={"project_id": pid, "name": "Backup topo", "definition": {"devices": [{"id": "h1", "type": "host", "name": "H", "interfaces": [{"ip": "10.0.0.1", "prefix": 24}]}], "links": []}},
    )
    client.post(
        "/api/v1/net/experiments",
        json={"project_id": pid, "name": "Backup exp", "provider": "software", "trials": 1, "config": {"protocol": "udp", "duration_s": 0.2, "offered_rate_mbps": 2, "packet_size": 400}},
    )

    created = client.post("/api/v1/backups", json={"project_id": pid})
    assert created.status_code == 201, created.text
    assert created.json()["summary"]["records"]["network_captures"] == 1
    archive = client.get(created.json()["download_url"])
    assert archive.status_code == 200

    restored = client.post("/api/v1/backups/restore", files={"file": ("backup.zip", archive.content, "application/zip")})
    assert restored.status_code == 201, restored.text
    new_pid = restored.json()["project_id"]
    assert restored.json()["restored_records"]["network_topologies"] == 1

    captures = client.get("/api/v1/net/captures", params={"project_id": new_pid}).json()
    assert len(captures) == 1 and captures[0]["name"] == "Backup capture"
    # The restored capture's pcad artifact is usable (flows can still be extracted).
    flows = client.get(f"/api/v1/net/captures/{captures[0]['id']}/flows")
    assert flows.status_code == 200 and flows.json()["flow_count"] >= 1
    assert len(client.get("/api/v1/net/experiments", params={"project_id": new_pid}).json()) == 1
    client.delete(f"/api/v1/projects/{new_pid}")


def test_dcn_lab_endpoints(client):
    shannon = client.post("/api/v1/net/dcn/shannon", json={"bandwidth_hz": 3000, "snr_db": 30}).json()
    assert shannon["capacity_bps"] > 0 and shannon["kind"] == "theoretical_bound"
    assert client.post("/api/v1/net/dcn/nyquist", json={"bandwidth_hz": 3000, "levels": 4}).json()["bitrate_bps"] == 12000
    arq = client.post(
        "/api/v1/net/dcn/arq",
        json={"protocol": "go_back_n", "packets": 5, "window": 3, "t_frame": 1, "t_prop": 2, "timeout": 10},
    ).json()
    assert arq["delivered"] == 5 and arq["kind"] == "educational_simulation"
    cong = client.post("/api/v1/net/dcn/congestion", json={"algorithm": "compare", "rounds": 8, "loss_events": {"4": "triple_dup"}}).json()
    assert set(cong) == {"tahoe", "reno", "cubic"}
    crc = client.post("/api/v1/net/dcn/error-detection", json={"operation": "crc", "bits": "1101011111", "generator": "10011"}).json()
    assert crc["valid_codeword"] is True


def test_intelligence_training_and_pdf_report(client, project):
    conditions = [
        {"label": "normal", "config": {"protocol": "udp", "duration_s": 0.2, "offered_rate_mbps": 8, "packet_size": 800, "loss_pct": 0, "delay_ms": 3}},
        {"label": "lossy", "config": {"protocol": "udp", "duration_s": 0.2, "offered_rate_mbps": 8, "packet_size": 800, "loss_pct": 30, "delay_ms": 3}},
    ]
    dataset = client.post(
        "/api/v1/net/experiments/dataset",
        json={"project_id": project["id"], "name": "Conditions ML", "provider": "software", "trials": 4, "conditions": conditions},
    ).json()
    trained = client.post("/api/v1/net/intelligence/train", json={"dataset_id": dataset["id"], "model_type": "random_forest"})
    assert trained.status_code == 200, trained.text
    body = trained.json()
    assert "accuracy" in body["metrics"]
    assert body["split"]["method"] in {"session_holdout", "stratified_random"}

    report = client.post("/api/v1/net/reports/generate", json={"project_id": project["id"], "dataset_id": dataset["id"]})
    assert report.status_code == 201, report.text
    download = client.get(report.json()["download_url"])
    assert download.status_code == 200
    assert download.content[:4] == b"%PDF"  # a real PDF was produced
