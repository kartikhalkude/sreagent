import os
from dotenv import load_dotenv

load_dotenv()


def get_safe_int(name: str, default: int) -> int:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        return int(raw)
    except (TypeError, ValueError):
        return default


def get_server_port(default: int) -> int:
    return get_safe_int("PORT", default)


MODE = os.getenv("MODE", "local")
DEMO_APP_URL = os.getenv("DEMO_APP_URL", "").strip()
if not DEMO_APP_URL and MODE == "render":
    DEMO_APP_URL = "https://demo-app-ayke.onrender.com"

configured_app_url = os.getenv("APP_URL", "").strip()
APP_URL = configured_app_url or DEMO_APP_URL or "http://127.0.0.1:8080"
MCP_URL = os.getenv("MCP_URL", "http://127.0.0.1:8081/mcp")
PROMETHEUS_URL = os.getenv("PROMETHEUS_URL", "http://127.0.0.1:9090")
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "openrouter")
LLM_MODEL = os.getenv("LLM_MODEL", "nvidia/nemotron-3-ultra:free")
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
APP_PORT = get_safe_int("APP_PORT", 8080)
MCP_PORT = get_safe_int("MCP_PORT", 8081)
