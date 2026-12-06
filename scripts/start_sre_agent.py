import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


if __name__ == "__main__":
    if os.getenv("MODE", "render") == "render":
        os.environ["APP_URL"] = os.getenv("DEMO_APP_URL", "")

    raw_port = os.getenv("PORT", "10000").strip()
    try:
        port = int(raw_port)
    except (TypeError, ValueError):
        port = 10000

    os.environ["MCP_URL"] = f"http://127.0.0.1:{port}/mcp/"

    from app.config import get_server_port

    import uvicorn

    uvicorn.run("app.main:app", host="0.0.0.0", port=port, reload=False)
