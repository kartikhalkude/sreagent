from fastapi.testclient import TestClient

from app.main import app
from app.deployment import rollback_v1

client = TestClient(app)


def setup_function():
    rollback_v1()


def test_demo_status_is_real_and_structured():
    response = client.get("/demo/status")
    assert response.status_code == 200
    body = response.json()
    assert body["service"] == "checkout-service"
    assert body["health"] == "pass"
    assert body["deployment"]["current_version"] == "v1"
    assert "request_count" in body
    assert "error_rate" in body
    assert "average_latency_seconds" in body


def test_demo_status_reflects_bad_deployment():
    client.post("/demo/deploy/v2")
    response = client.get("/demo/status")
    assert response.status_code == 200
    body = response.json()
    assert body["incident_active"] is True
    assert body["scenario"] == "bad-deployment-v2"
    assert body["deployment"]["current_version"] == "v2"


def test_root_serves_built_demo_frontend():
    response = client.get("/")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert b"root" in response.content


def test_frontend_spa_fallback_does_not_replace_api_routes():
    api_response = client.get("/api/does-not-exist")
    assert api_response.status_code == 404
    fallback = client.get("/demo-route")
    assert fallback.status_code == 200


def test_scenarios_activate_and_reset():
    activated = client.post("/demo/scenario/high_latency")
    assert activated.status_code == 200
    assert activated.json()["active_scenario"] == "high_latency"

    checkout = client.get("/checkout")
    assert checkout.status_code == 200

    reset = client.post("/demo/reset")
    assert reset.status_code == 200
    assert reset.json()["deployment"]["active_scenario"] == "healthy"
