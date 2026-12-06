import pytest

from agent.openrouter_client import OpenRouterError, generate_openrouter_json


@pytest.mark.asyncio
async def test_malformed_openrouter_response(monkeypatch):
    class FakeResponse:
        status_code = 200
        text = "{}"
        def json(self):
            return {"choices": [{"message": {"content": "not-json"}}]}

    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass
        async def __aenter__(self):
            return self
        async def __aexit__(self, exc_type, exc, tb):
            return False
        async def post(self, *args, **kwargs):
            return FakeResponse()

    monkeypatch.setattr("agent.openrouter_client.httpx.AsyncClient", FakeClient)
    with pytest.raises(OpenRouterError, match="malformed"):
        await generate_openrouter_json("evidence", "free/model", "test-key")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("status_code", "expected_message"),
    [(429, "rate limit"), (404, "HTTP 404"), (500, "HTTP 500")],
)
async def test_openrouter_http_failures(monkeypatch, status_code, expected_message):
    class FakeResponse:
        text = "provider failure"
        def __init__(self):
            self.status_code = status_code
        def json(self):
            return {}

    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass
        async def __aenter__(self):
            return self
        async def __aexit__(self, exc_type, exc, tb):
            return False
        async def post(self, *args, **kwargs):
            return FakeResponse()

    monkeypatch.setattr("agent.openrouter_client.httpx.AsyncClient", FakeClient)
    with pytest.raises(OpenRouterError, match=expected_message):
        await generate_openrouter_json("evidence", "free/model", "test-key")
