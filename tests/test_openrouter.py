import os
import pytest

from agent.model_config import get_llm_config, clear_runtime_llm_config


@pytest.fixture(autouse=True)
def reset_runtime_config():
    clear_runtime_llm_config()
    yield
    clear_runtime_llm_config()


def test_openrouter_config_is_environment_driven(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "openrouter")
    monkeypatch.setenv("LLM_MODEL", "test/free-model")
    monkeypatch.setenv("OPENROUTER_API_KEY", "secret-test-key")
    config = get_llm_config()
    assert config.provider == "openrouter"
    assert config.model == "test/free-model"
    assert config.api_key == "secret-test-key"


def test_openrouter_missing_key_is_clear(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "openrouter")
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="OPENROUTER_API_KEY"):
        get_llm_config()


def test_gemini_compatibility_config(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "gemini-test-key")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-test-model")
    config = get_llm_config()
    assert config.provider == "gemini"
    assert config.model == "gemini-test-model"
