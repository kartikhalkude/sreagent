from fastapi.testclient import TestClient
from app.main import app
from app.deployment import rollback_v1

client = TestClient(app)

def setup_function():
    rollback_v1()

def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "pass"

def test_checkout_healthy():
    response = client.get("/checkout")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"

def test_metrics():
    response = client.get("/metrics")
    assert response.status_code == 200
    assert "http_requests_total" in response.text

def test_faulty_deployment_and_recovery():
    deployed = client.post("/demo/deploy/v2")
    assert deployed.status_code == 200
    assert deployed.json()["current_version"] == "v2"

    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "fail"
    assert health.json()["deployment_version"] == "v2"

    checkout = client.get("/checkout")
    assert checkout.status_code == 503
    assert checkout.json()["error"] == "DatabaseConnectionError"

    metrics = client.get("/metrics")
    assert metrics.status_code == 200
    assert "http_request_errors_total" in metrics.text

    rollback = client.post("/demo/rollback/v1")
    assert rollback.status_code == 200
    assert rollback.json()["current_version"] == "v1"
    assert client.get("/health").status_code == 200
    assert client.get("/checkout").status_code == 200
