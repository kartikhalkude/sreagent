import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import uvicorn
from app.config import get_server_port

if __name__ == "__main__":
    uvicorn.run("app.main:app", host="0.0.0.0", port=get_server_port(8080), reload=False)
