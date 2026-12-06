import asyncio
import httpx

async def main():
    async with httpx.AsyncClient(timeout=5) as client:
        r = await client.post("http://127.0.0.1:8080/demo/deploy/v2")
        r.raise_for_status()
        print(r.json())

if __name__ == "__main__":
    asyncio.run(main())
