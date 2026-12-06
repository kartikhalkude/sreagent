import asyncio
import logging
import uuid
import time
from contextlib import asynccontextmanager
from collections import deque
from fastapi import FastAPI, Request
from fastapi.responses import Response, JSONResponse, FileResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from prometheus_client import generate_latest, CONTENT_TYPE_LATEST
from pathlib import Path

from app.deployment import get_deployment
from app.logging_config import configure_logging
from app.metrics import HTTP_REQUESTS, HTTP_ERRORS, HTTP_LATENCY, SERVICE_HEALTH, DEPLOYMENT_VERSION

from app.config import MODE

_mcp_manager = None
if MODE == "render":
    from mcp_server.server import mcp
    mcp_app = mcp.streamable_http_app(
        streamable_http_path="/",
        json_response=True,
        stateless_http=True,
        host="0.0.0.0",
    )
    _mcp_manager = mcp_app.routes[0].app.session_manager

@asynccontextmanager
async def lifespan(application: FastAPI):
    if _mcp_manager is not None:
        async with _mcp_manager.run():
            yield
    else:
        yield

app = FastAPI(title="checkout-service", lifespan=lifespan)

if MODE == "render":
    app.mount("/mcp", mcp_app)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5173", "http://localhost:5173"],
    allow_origin_regex=r"https://.*\.onrender\.com",
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)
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
    healthy = (
        state["active_scenario"] == "healthy"
        and state["database_config"]["valid"]
        and state["application_config"]["valid"]
        and state["dependency"]["status"] == "available"
    )
    SERVICE_HEALTH.labels("checkout-service").set(1 if healthy else 0)
    DEPLOYMENT_VERSION.labels("checkout-service", state["current_version"]).set(1)
    # Keep liveness available during a real application incident. Render restarts
    # or marks services unhealthy based on probe status, which must not be driven
    # by degraded checkout behavior. Readiness/degradation is reported in the body.
    return {
        "status": "pass" if healthy else "fail",
        "service": "checkout-service",
        "deployment_version": state["current_version"],
    }

@app.get("/checkout")
async def checkout(request: Request):
    request_id = request.headers.get("x-request-id", str(uuid.uuid4()))
    state = get_deployment()
    scenario = state["active_scenario"]

    if scenario == "bad_deployment" or not state["database_config"]["valid"]:
        await asyncio.sleep(0.08)
        log.error("Database connection failed", extra={"endpoint": "/checkout", "request_id": request_id, "error_type": "DatabaseConnectionError", "deployment_version": state["current_version"]})
        return JSONResponse(status_code=503, content={"error": "DatabaseConnectionError", "detail": "invalid database configuration", "deployment_version": state["current_version"]})
    if scenario == "dependency_failure":
        await asyncio.sleep(0.18)
        log.error("Dependency unavailable", extra={"endpoint": "/checkout", "request_id": request_id, "error_type": "DependencyUnavailable", "deployment_version": state["current_version"]})
        return JSONResponse(status_code=502, content={"error": "DependencyUnavailable", "detail": "payments-api unavailable", "deployment_version": state["current_version"]})
    if scenario == "invalid_configuration":
        await asyncio.sleep(0.06)
        log.error("Configuration validation failed", extra={"endpoint": "/checkout", "request_id": request_id, "error_type": "InvalidConfiguration", "deployment_version": state["current_version"]})
        return JSONResponse(status_code=500, content={"error": "InvalidConfiguration", "detail": "invalid application configuration", "deployment_version": state["current_version"]})
    if scenario == "error_spike":
        await asyncio.sleep(0.03)
        log.error("HTTP 5xx error spike", extra={"endpoint": "/checkout", "request_id": request_id, "error_type": "ErrorSpike", "deployment_version": state["current_version"]})
        return JSONResponse(status_code=503, content={"error": "ErrorSpike", "detail": "sudden upstream 5xx increase", "deployment_version": state["current_version"]})
    if scenario == "high_latency":
        await asyncio.sleep(1.2)
        log.warning("High processing latency", extra={"endpoint": "/checkout", "request_id": request_id, "error_type": "HighLatency", "deployment_version": state["current_version"]})
    elif scenario == "traffic_spike":
        await asyncio.sleep(0.75)
        log.warning("Traffic overload detected", extra={"endpoint": "/checkout", "request_id": request_id, "error_type": "TrafficOverload", "deployment_version": state["current_version"]})
    else:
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

@app.get("/demo/status")
async def demo_status(limit: int = 100):
    state = get_deployment()
    telemetry_text = generate_latest().decode("utf-8")

    request_count = 0
    error_count = 0
    latency_sum = 0.0
    latency_count = 0.0

    for line in telemetry_text.splitlines():
        if line.startswith("http_requests_total") and not line.startswith("http_requests_total_created"):
            try:
                request_count += int(float(line.rsplit(" ", 1)[1]))
            except (IndexError, ValueError):
                pass
        elif line.startswith("http_request_errors_total") and not line.startswith("http_request_errors_total_created"):
            try:
                error_count += int(float(line.rsplit(" ", 1)[1]))
            except (IndexError, ValueError):
                pass
        elif line.startswith("http_request_duration_seconds_sum"):
            try:
                latency_sum += float(line.rsplit(" ", 1)[1])
            except (IndexError, ValueError):
                pass
        elif line.startswith("http_request_duration_seconds_count"):
            try:
                latency_count += float(line.rsplit(" ", 1)[1])
            except (IndexError, ValueError):
                pass

    logs = list(_app_logs)[-min(max(limit, 1), 500):]
    healthy = (
        state["active_scenario"] == "healthy"
        and state["database_config"]["valid"]
        and state["application_config"]["valid"]
        and state["dependency"]["status"] == "available"
    )
    return {
        "service": "checkout-service",
        "health": "pass" if healthy else "fail",
        "http_status": 200 if healthy else 503,
        "deployment": state,
        "scenario": "bad-deployment-v2" if state["active_scenario"] == "bad_deployment" else state["active_scenario"],
        "request_count": request_count,
        "error_count": error_count,
        "error_rate": error_count / request_count if request_count else 0.0,
        "average_latency_seconds": latency_sum / latency_count if latency_count else 0.0,
        "logs": list(reversed(logs)),
        "incident_active": not healthy,
    }

DEMO_FRONTEND_DIST = Path(__file__).resolve().parents[1] / "demo-frontend" / "dist"
DEMO_FRONTEND_ASSETS = DEMO_FRONTEND_DIST / "assets"
if DEMO_FRONTEND_ASSETS.is_dir():
    app.mount("/assets", StaticFiles(directory=str(DEMO_FRONTEND_ASSETS)), name="demo-assets")


@app.get("/")
async def read_root():
    index_file = DEMO_FRONTEND_DIST / "index.html"
    if index_file.is_file():
        return FileResponse(index_file)
    return JSONResponse(status_code=503, content={"status": "demo frontend build unavailable", "build": "Run npm run build in demo-frontend"})


@app.get("/{frontend_path:path}")
async def spa_fallback(frontend_path: str, request: Request):
    reserved_prefixes = ("api/", "demo/", "health", "metrics", "checkout", "logs/")
    if frontend_path.startswith(reserved_prefixes):
        return JSONResponse(status_code=404, content={"detail": "Not Found"})
    index_file = DEMO_FRONTEND_DIST / "index.html"
    if index_file.is_file():
        return FileResponse(index_file)
    return JSONResponse(status_code=503, content={"status": "demo frontend build unavailable"})


@app.get("/demo/scenarios")
async def demo_scenarios():
    from app.deployment import SCENARIOS
    return {"available": True, "scenarios": [{"name": name, "description": description} for name, description in SCENARIOS.items()]}

@app.post("/demo/scenario/{name}")
async def demo_activate_scenario(name: str):
    from app.deployment import activate_scenario
    try:
        state = activate_scenario(name)
        log.warning("Demo scenario activated", extra={"endpoint": f"/demo/scenario/{name}", "request_id": "demo-scenario", "error_type": name, "deployment_version": state["current_version"]})
        return state
    except ValueError as exc:
        return JSONResponse(status_code=400, content={"error": str(exc)})
