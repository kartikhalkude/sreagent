import os
import socket

from app.config import get_safe_int, get_server_port
from scripts.start_sre_agent import wait_for_mcp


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


def test_wait_for_mcp_detects_listener():
    server = socket.socket()
    server.bind(("127.0.0.1", 0))
    port = server.getsockname()[1]
    server.listen()
    try:
        assert wait_for_mcp(port, timeout=1) is True
    finally:
        server.close()
