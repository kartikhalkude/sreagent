from fastapi.testclient import TestClient
from app.main import app
from app.deployment import rollback_v1

client = TestClient(app)


def setup_function():
    rollback_v1()


def test_dashboard_health_endpoint():
    response = client.get("/api/health")
    assert response.status_code == 200


def test_dashboard_metrics_endpoint():
    response = client.get("/api/metrics")
    assert response.status_code == 200


def test_dashboard_trigger_reset_flow():
    trigger = client.post("/api/incident/trigger")
    assert trigger.status_code == 200
    assert trigger.json()["current_version"] == "v2"

    incident = client.get("/api/incident")
    assert incident.status_code == 200
    assert incident.json()["active"] is True

    reset = client.post("/api/reset")
    assert reset.status_code == 200
    assert reset.json()["deployment"]["current_version"] == "v1"


def test_investigation_requires_real_evidence():
    response = client.post("/api/investigate")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] in ("failed", "proposed")


def test_reject_gate_rejects_remediation():
    client.post("/api/incident/trigger")
    response = client.post("/api/remediation/reject")
    assert response.status_code in (200, 409)
    client.post("/api/reset")
