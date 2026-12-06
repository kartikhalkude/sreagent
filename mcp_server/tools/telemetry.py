import httpx
import re
from collections import deque
from app.config import APP_URL

_recent_app_logs = deque(maxlen=500)

def add_app_log(record):
    _recent_app_logs.append(record)

async def get_recent_logs(limit=100):
    try:
        async with httpx.AsyncClient(timeout=3) as client:
            response = await client.get(f"{APP_URL}/demo/logs", params={"limit": limit})
            response.raise_for_status()
            return response.json()
    except Exception as exc:
        return {"available": False, "error": str(exc), "count": 0, "logs": []}

async def get_service_health():
    try:
        async with httpx.AsyncClient(timeout=3) as client:
            response = await client.get(f"{APP_URL}/health")
            return {"available": True, "status_code": response.status_code, "body": response.json()}
    except Exception as exc:
        return {"available": False, "error": str(exc)}

async def get_raw_metrics():
    try:
        async with httpx.AsyncClient(timeout=3) as client:
            response = await client.get(f"{APP_URL}/metrics")
            response.raise_for_status()
            return {"available": True, "text": response.text}
    except Exception as exc:
        return {"available": False, "error": str(exc)}

def parse_metric(text, name):
    values=[]
    for line in text.splitlines():
        if line.startswith(name) and not line.startswith("#"):
            parts=line.rsplit(" ",1)
            if len(parts)==2:
                try: values.append(float(parts[1]))
                except ValueError: pass
    return sum(values)

async def get_metrics():
    raw=await get_raw_metrics()
    if not raw["available"]:
        return raw
    text=raw["text"]
    requests=parse_metric(text,"http_requests_total")
    errors=parse_metric(text,"http_request_errors_total")
    latency_samples=[]
    for line in text.splitlines():
        if line.startswith("http_request_duration_seconds_sum"):
            latency_samples.append(float(line.rsplit(" ",1)[1]))
    latency_sum=sum(latency_samples)

    http_2xx = 0
    http_4xx = 0
    http_5xx = 0
    for line in text.splitlines():
        if not line.startswith("http_requests_total") or line.startswith("http_requests_total_created"):
            continue
        match = re.search(r'status="(\d{3})"', line)
        if match:
            status = int(match.group(1))
            try:
                value = float(line.rsplit(" ", 1)[1])
            except (IndexError, ValueError):
                continue
            if 200 <= status < 300:
                http_2xx += int(value)
            elif 400 <= status < 500:
                http_4xx += int(value)
            elif 500 <= status < 600:
                http_5xx += int(value)

    count_samples=[]
    for line in text.splitlines():
        if line.startswith("http_request_duration_seconds_count"):
            count_samples.append(float(line.rsplit(" ",1)[1]))
    samples=sum(count_samples)
    return {"available": True, "request_count": int(requests), "error_count": int(errors), "error_rate": (errors/requests if requests else 0), "average_latency_seconds": (latency_sum/samples if samples else 0), "http_2xx": http_2xx, "http_4xx": http_4xx, "http_5xx": http_5xx, "raw_metrics_available": True}

async def get_deployment_state():
    try:
        async with httpx.AsyncClient(timeout=3) as client:
            response = await client.get(f"{APP_URL}/demo/deployment")
            response.raise_for_status()
            return {"available": True, "deployment": response.json()}
    except Exception as exc:
        return {"available": False, "error": str(exc)}

async def get_deployment_history(limit=20):
    try:
        async with httpx.AsyncClient(timeout=3) as client:
            response = await client.get(f"{APP_URL}/demo/deployments", params={"limit": limit})
            response.raise_for_status()
            return {"available": True, "deployments": response.json().get("deployments", [])}
    except Exception as exc:
        return {"available": False, "error": str(exc)}
