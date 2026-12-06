import asyncio
import logging
import uuid
import time
from collections import deque
from fastapi import FastAPI, Request
from fastapi.responses import Response, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import generate_latest, CONTENT_TYPE_LATEST

from app.deployment import get_deployment
from app.logging_config import configure_logging
from app.metrics import HTTP_REQUESTS, HTTP_ERRORS, HTTP_LATENCY, SERVICE_HEALTH, DEPLOYMENT_VERSION

app = FastAPI(title="checkout-service")
app.add_middleware(CORSMiddleware, allow_origins=["http://127.0.0.1:5173", "http://localhost:5173"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
from app.api import router as api_router
app.include_router(api_router)

log = configure_logging()
_app_logs = deque(maxlen=500)

class ListHandler(logging.Handler):
    def emit(self, record):
        _app_logs.append({
            "timestamp": getattr(record, "created", None),
            "level": record.levelname,
            "service": "checkout-service",
            "endpoint": getattr(record, "endpoint", "unknown"),
            "request_id": getattr(record, "request_id", "-"),
            "message": record.getMessage(),
            "error_type": getattr(record, "error_type", None),
            "deployment_version": getattr(record, "deployment_version", "unknown"),
        })

logging.getLogger("checkout").addHandler(ListHandler())

@app.middleware("http")
async def telemetry(request: Request, call_next):
    request_id = request.headers.get("x-request-id", str(uuid.uuid4()))
    started = time.perf_counter()
    response = await call_next(request)
    duration = time.perf_counter() - started
    endpoint = request.url.path
    status = str(response.status_code)
    version = get_deployment()["current_version"]
    HTTP_REQUESTS.labels("checkout-service", endpoint, request.method, status).inc()
    HTTP_LATENCY.labels("checkout-service", endpoint, request.method).observe(duration)
    if response.status_code >= 500:
        HTTP_ERRORS.labels("checkout-service", endpoint, request.method, status).inc()
    log.info("HTTP request completed", extra={"endpoint": endpoint, "request_id": request_id, "deployment_version": version})
    return response

@app.on_event("startup")
async def startup():
    SERVICE_HEALTH.labels("checkout-service").set(1)

@app.get("/health")
async def health():
    state = get_deployment()
    healthy = state["database_config"]["valid"]
    SERVICE_HEALTH.labels("checkout-service").set(1 if healthy else 0)
    DEPLOYMENT_VERSION.labels("checkout-service", state["current_version"]).set(1)
    if healthy:
        return {"status": "pass", "service": "checkout-service", "deployment_version": state["current_version"]}
    return JSONResponse(status_code=503, content={"status": "fail", "service": "checkout-service", "deployment_version": state["current_version"]})

@app.get("/checkout")
async def checkout(request: Request):
    request_id = request.headers.get("x-request-id", str(uuid.uuid4()))
    state = get_deployment()
    if not state["database_config"]["valid"]:
        await asyncio.sleep(0.08)
        log.error("Database connection failed", extra={"endpoint": "/checkout", "request_id": request_id, "error_type": "DatabaseConnectionError", "deployment_version": state["current_version"]})
        return JSONResponse(status_code=503, content={"error": "DatabaseConnectionError", "detail": "invalid database configuration", "deployment_version": state["current_version"]})
    await asyncio.sleep(0.02)
    return {"status": "ok", "order_id": str(uuid.uuid4()), "deployment_version": state["current_version"]}

@app.post("/demo/deploy/v2")
async def deploy_v2():
    from app.deployment import deploy_v2 as change
    state = change()
    log.error("Faulty deployment activated", extra={"endpoint": "/demo/deploy/v2", "request_id": "demo-incident", "error_type": "BadDeploymentConfiguration", "deployment_version": state["current_version"]})
    return state

@app.post("/demo/rollback/v1")
async def rollback_v1():
    from app.deployment import rollback_v1 as change
    state = change()
    HTTP_REQUESTS.clear()
    HTTP_ERRORS.clear()
    HTTP_LATENCY.clear()
    _app_logs.clear()
    log.info("Rollback to v1 completed", extra={"endpoint": "/demo/rollback/v1", "request_id": "demo-remediation", "deployment_version": state["current_version"]})
    return state

@app.get("/metrics")
async def metrics():
    state = get_deployment()
    DEPLOYMENT_VERSION.labels("checkout-service", "v1").set(1 if state["current_version"] == "v1" else 0)
    DEPLOYMENT_VERSION.labels("checkout-service", "v2").set(1 if state["current_version"] == "v2" else 0)
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)

@app.get("/logs")
async def get_logs():
    return {"logs": list(_app_logs)}

@app.post("/logs/reset")
async def reset_logs():
    _app_logs.clear()
    return {"status": "success", "message": "Logs have been reset."}

@app.get("/demo/logs")
async def demo_logs(limit: int = 100):
    if limit < 1:
        return JSONResponse(status_code=400, content={"error": "limit must be at least 1"})
    logs = list(_app_logs)[-min(limit, 500):]
    return {"available": True, "count": len(logs), "logs": logs}

@app.get("/demo/deployment")
async def demo_deployment():
    return get_deployment()

@app.get("/demo/deployments")
async def demo_deployments(limit: int = 20):
    from app.deployment import get_history
    if limit < 1 or limit > 100:
        return JSONResponse(status_code=400, content={"error": "limit must be between 1 and 100"})
    return {"available": True, "deployments": get_history(limit)}

@app.post("/demo/reset")
async def reset_environment():
    from app.deployment import rollback_v1
    state = rollback_v1()
    _app_logs.clear()
    HTTP_REQUESTS.clear()
    HTTP_ERRORS.clear()
    HTTP_LATENCY.clear()
    SERVICE_HEALTH.labels("checkout-service").set(1)
    return {"status": "reset", "deployment": state}
