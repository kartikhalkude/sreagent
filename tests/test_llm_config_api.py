from fastapi.testclient import TestClient

from app.main import app
from agent.model_config import set_runtime_llm_config, clear_runtime_llm_config

client = TestClient(app)


def setup_function():
    clear_runtime_llm_config()


def test_llm_status_masks_api_key():
    set_runtime_llm_config("openrouter", "free/test-model", "sk-secret1234")
    response = client.get("/api/llm/config")
    assert response.status_code == 200
    body = response.json()
    assert body["provider"] == "openrouter"
    assert body["model"] == "free/test-model"
    assert body["api_key_configured"] is True
    assert "sk-secret1234" not in response.text
    assert body["api_key_masked"].endswith("1234")


def test_llm_configurable_model_and_provider():
    response = client.put("/api/llm/config", json={"provider": "openrouter", "model": "different/free-model", "api_key": "sk-test9876"})
    assert response.status_code == 200
    body = response.json()
    assert body["provider"] == "openrouter"
    assert body["model"] == "different/free-model"
    assert body["api_key_masked"].endswith("9876")


def test_invalid_llm_provider_is_rejected():
    response = client.put("/api/llm/config", json={"provider": "unknown", "model": "model", "api_key": "secret"})
    assert response.status_code == 400


def test_missing_api_token_is_reported():
    set_runtime_llm_config("openrouter", "free/test-model", "")
    response = client.get("/api/llm/config")
    assert response.status_code == 200
    body = response.json()
    assert body["api_key_configured"] is False
    assert body["connection"] in ("Unavailable", "Not checked")


def test_investigation_uses_runtime_configured_model(monkeypatch):
    set_runtime_llm_config("openrouter", "configured/free-model", "sk-focused-test")

    async def fake_mcp_call(name, arguments=None):
        if name == "get_service_health_tool":
            return {"available": True, "status_code": 200, "body": {"status": "pass"}}
        if name == "get_metrics_tool":
            return {"available": True, "error_rate": 0.0, "http_5xx": 0, "average_latency_seconds": 0.1}
        if name == "get_recent_logs_tool":
            return {"available": True, "logs": []}
        if name == "get_current_deployment_tool":
            return {"available": True, "deployment": {"current_version": "v1", "previous_version": None, "deployed_at": None}}
        if name == "get_recent_deployments_tool":
            return {"available": True, "deployments": []}
        return {"available": False}

    captured = {}

    async def fake_generate(prompt, model, api_key, timeout=60.0):
        captured.update(model=model, api_key=api_key)
        return {"reasoning": "test reasoning", "confidence": "HIGH", "technical_rca": "test", "business_update": "test", "recommendations": [], "preventive_actions": []}

    import app.api as api_module
    import agent.openrouter_client as openrouter_module
    monkeypatch.setattr(api_module, "mcp_call", fake_mcp_call)
    monkeypatch.setattr(openrouter_module, "generate_openrouter_json", fake_generate)

    response = client.post("/api/investigate")

    assert response.status_code == 200
    assert captured["model"] == "configured/free-model"
    assert captured["api_key"] == "sk-focused-test"
    assert response.json()["llm"]["model"] == "configured/free-model"


def test_chat_endpoint_returns_real_investigation_state():
    response = client.post("/api/chat", json={"message": "What changed recently?"})
    assert response.status_code == 200
    body = response.json()
    assert "investigation" in body
    assert isinstance(body["investigation"], dict)
