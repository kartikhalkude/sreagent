import argparse
import asyncio
import httpx

async def main(count: int):
    async with httpx.AsyncClient(timeout=5) as client:
        for i in range(count):
            try:
                r = await client.get("http://127.0.0.1:8080/checkout")
                print(i + 1, r.status_code, r.text)
            except httpx.RequestError as exc:
                print(i + 1, "REQUEST_ERROR", exc)

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--count", type=int, default=50)
    args = parser.parse_args()
    asyncio.run(main(args.count))
