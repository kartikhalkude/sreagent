import os
import sys
import asyncio
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import uvicorn
from app.config import get_server_port


def start_local_mcp():
    from mcp_server.server import run_http
    asyncio.run(run_http())


if __name__ == "__main__":
    port = get_server_port(10000)

    if os.getenv("MODE", "render") == "render":
        os.environ.setdefault("APP_URL", os.getenv("DEMO_APP_URL", ""))
        os.environ.setdefault("MCP_URL", "http://127.0.0.1:8081/mcp")

    if not os.getenv("MCP_URL"):
        os.environ["MCP_URL"] = "http://127.0.0.1:8081/mcp"

    os.environ.setdefault("MCP_PORT", "8081")

    # Run MCP locally inside the SRE Agent service. It remains MCP v2 and has no shell tools.
    thread = threading.Thread(target=start_local_mcp, daemon=True)
    thread.start()

    uvicorn.run("app.main:app", host="0.0.0.0", port=port, reload=False)
