import argparse
import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from mcp import Client

async def main(approved: bool):
    async with Client("http://127.0.0.1:8081/mcp") as client:
        if not approved:
            print("Explicit approval not granted. Rollback was not executed.")
            return
        result = await client.call_tool("rollback_deployment_tool", {"target_version": "v1", "approved": True})
        print(result)

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--approve", action="store_true")
    args = parser.parse_args()
    asyncio.run(main(args.approve))
