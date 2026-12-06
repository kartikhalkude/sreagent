import os
from dotenv import load_dotenv

load_dotenv()
MODE = os.getenv("MODE", "local")
DEMO_APP_URL = os.getenv("DEMO_APP_URL", "")
APP_URL = os.getenv("APP_URL", DEMO_APP_URL or "http://127.0.0.1:8080")
MCP_URL = os.getenv("MCP_URL", "http://127.0.0.1:8081/mcp")
PROMETHEUS_URL = os.getenv("PROMETHEUS_URL", "http://127.0.0.1:9090")
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "openrouter")
LLM_MODEL = os.getenv("LLM_MODEL", "nvidia/nemotron-3-ultra:free")
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
APP_PORT = int(os.getenv("APP_PORT", "8080"))
MCP_PORT = int(os.getenv("MCP_PORT", "8081"))
