import os
import sys
import asyncio
import socket
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

def start_local_mcp():
    from mcp_server.server import run_http
    asyncio.run(run_http())


def wait_for_mcp(port: int, timeout: float = 15.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.25):
                return True
        except OSError:
            time.sleep(0.1)
    raise RuntimeError(f"MCP server did not start on port {port}")


if __name__ == "__main__":
    if os.getenv("MODE", "render") == "render":
        os.environ["APP_URL"] = os.getenv("DEMO_APP_URL", "")

    os.environ["MCP_URL"] = "http://127.0.0.1:8081/mcp"
    os.environ.setdefault("MCP_PORT", "8081")

    from app.config import get_server_port
    port = get_server_port(10000)

    thread = threading.Thread(target=start_local_mcp, daemon=True)
    thread.start()
    wait_for_mcp(8081)

    import uvicorn

    uvicorn.run("app.main:app", host="0.0.0.0", port=port, reload=False)
