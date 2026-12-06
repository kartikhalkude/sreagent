from typing import Literal
import httpx
from mcp.server import MCPServer
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.config import APP_URL
from mcp_server.tools.telemetry import get_service_health, get_metrics, get_recent_logs, get_deployment_state, get_deployment_history

mcp = MCPServer("checkout-sre-tools", description="Read-only and controlled remediation tools for the local checkout-service demo")

@mcp.tool()
async def get_service_health_tool() -> dict:
    """Use before and after an incident to check local checkout-service health. Read-only; do not use for shell access or unrelated networks."""
    return await get_service_health()

@mcp.tool()
async def get_recent_logs_tool(limit: int = 100) -> dict:
    """Get recent structured application logs from checkout-service. Read-only. Limit must be between 1 and 500."""
    if limit < 1 or limit > 500:
        return {"available": False, "error": "limit must be between 1 and 500", "logs": []}
    return await get_recent_logs(limit)

@mcp.tool()
async def get_metrics_tool() -> dict:
    """Get actual Prometheus-format checkout-service metrics and derived request/error/latency values. Read-only."""
    return await get_metrics()

@mcp.tool()
async def get_error_rate_tool() -> dict:
    """Get the current real checkout-service error rate and error count. Read-only; use instead of estimating from logs."""
    data = await get_metrics()
    if not data.get("available"):
        return data
    return {"available": True, "error_rate": data["error_rate"], "error_count": data["error_count"]}

@mcp.tool()
async def get_latency_tool() -> dict:
    """Get the current observed average request latency from real Prometheus metrics. Read-only."""
    data = await get_metrics()
    if not data.get("available"):
        return data
    return {"available": True, "average_latency_seconds": data["average_latency_seconds"]}

@mcp.tool()
async def get_current_deployment_tool() -> dict:
    """Get the actual controlled current deployment state from the running checkout-service. Read-only."""
    return await get_deployment_state()

@mcp.tool()
async def get_recent_deployments_tool(limit: int = 20) -> dict:
    """Get controlled live deployment history from checkout-service. Read-only. Limit must be between 1 and 100."""
    if limit < 1 or limit > 100:
        return {"available": False, "error": "limit must be between 1 and 100"}
    return await get_deployment_history(limit)

@mcp.tool()
async def get_incident_summary_tool() -> dict:
    """Correlate actual health, logs, metrics, and live deployment state. Read-only and does not conclude a root cause automatically."""
    health = await get_service_health()
    logs = await get_recent_logs(100)
    metrics = await get_metrics()
    deployment = await get_deployment_state()
    db_errors = sum(1 for row in logs.get("logs", []) if row.get("error_type") == "DatabaseConnectionError")
    return {"available": health.get("available") and metrics.get("available") and logs.get("available") and deployment.get("available"), "health": health, "logs": logs, "metrics": metrics, "deployment": deployment.get("deployment", {}), "database_connection_error_count": db_errors}

@mcp.tool()
async def rollback_deployment_tool(target_version: Literal["v1"] = "v1", approved: bool = False) -> dict:
    """LOCAL-DEMO-ONLY WRITE/REMEDIATION: Roll back checkout-service to v1 only after explicit human approval. Requires approved=true. The only accepted target is v1. Never call without approval."""
    if approved is not True:
        return {"available": False, "success": False, "error": "Explicit human approval required; rollback not executed"}
    if target_version != "v1":
        return {"available": False, "success": False, "error": "Only v1 rollback is supported by this local demo"}
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            response = await client.post(f"{APP_URL}/demo/rollback/v1")
            response.raise_for_status()
            state = response.json()
        return {"available": True, "success": True, "deployment": state, "message": "LOCAL-DEMO-ONLY rollback to v1 completed"}
    except Exception as exc:
        return {"available": False, "success": False, "error": str(exc)}

@mcp.tool()
async def validate_recovery_tool() -> dict:
    """Collect fresh post-remediation health, metrics, logs, and deployment evidence. Read-only. A result is proven only when actual telemetry supports it."""
    health = await get_service_health()
    metrics = await get_metrics()
    logs = await get_recent_logs(100)
    deployment = await get_deployment_state()
    db_errors = sum(1 for row in logs.get("logs", []) if row.get("error_type") == "DatabaseConnectionError")
    return {"available": health.get("available") and metrics.get("available") and logs.get("available") and deployment.get("available"), "health": health, "metrics": metrics, "logs": logs, "deployment": deployment.get("deployment", {}), "database_connection_error_count": db_errors}

async def run_http():
    from app.config import get_safe_int
    await mcp.run_streamable_http_async(host="0.0.0.0", port=get_safe_int("MCP_PORT", 8081), streamable_http_path="/mcp", json_response=True)

if __name__ == "__main__":
    import asyncio
    asyncio.run(run_http())
