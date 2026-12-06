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
