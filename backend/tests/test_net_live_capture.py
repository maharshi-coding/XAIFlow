"""Authorized live-capture tests (real WSL2 tshark). Skipped where unavailable."""

import pytest

from app.services.net import live_capture_status

_AVAILABLE = live_capture_status()["available"]
pytestmark = pytest.mark.skipif(not _AVAILABLE, reason="WSL2 tshark live capture not available")


def test_live_capture_status_reports_method(client):
    status = client.get("/api/v1/net/capture/status").json()
    assert status["available"] is True
    assert status["method"] == "WSL2 tshark"
    assert "all" in status["filters"]


def test_live_capture_produces_real_capture(client, project):
    response = client.post(
        "/api/v1/net/capture/live",
        json={"project_id": project["id"], "duration": 4, "preset": "all", "probe": True, "name": "Test live"},
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["source"] == "live"
    assert body["packet_count"] >= 1  # the active probe guarantees real traffic
    # The live capture flows through the same analysis pipeline.
    flows = client.get(f"/api/v1/net/captures/{body['id']}/flows")
    assert flows.status_code == 200
