import os
import importlib

from app.config import get_safe_int, get_server_port


def test_empty_port_falls_back(monkeypatch):
    monkeypatch.setenv("PORT", "")
    assert get_server_port(8080) == 8080


def test_missing_port_falls_back(monkeypatch):
    monkeypatch.delenv("PORT", raising=False)
    assert get_server_port(8080) == 8080


def test_invalid_port_falls_back(monkeypatch):
    monkeypatch.setenv("PORT", "not-a-port")
    assert get_server_port(8080) == 8080


def test_valid_port_is_preserved(monkeypatch):
    monkeypatch.setenv("PORT", "10000")
    assert get_server_port(8080) == 10000


def test_empty_app_and_mcp_ports(monkeypatch):
    monkeypatch.setenv("APP_PORT", "")
    monkeypatch.setenv("MCP_PORT", "")
    assert get_safe_int("APP_PORT", 8080) == 8080
    assert get_safe_int("MCP_PORT", 8081) == 8081


def test_render_app_url_falls_back_to_demo_url(monkeypatch):
    monkeypatch.setenv("MODE", "render")
    monkeypatch.setenv("DEMO_APP_URL", "https://demo-app-ayke.onrender.com")
    monkeypatch.setenv("APP_URL", "")

    import app.config
    importlib.reload(app.config)

    assert app.config.APP_URL == "https://demo-app-ayke.onrender.com"
