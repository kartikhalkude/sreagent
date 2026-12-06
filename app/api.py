import os
import asyncio
from datetime import datetime, timezone
from typing import Optional

import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from mcp import Client

from app.config import APP_URL, MCP_URL
from app.deployment import get_deployment

router = APIRouter(prefix="/api")

_investigation = {
    "status": "idle",
    "activity": [],
    "report": None,
    "before": None,
    "approval": "WAITING",
    "remediation": None,
    "validation": None,
}


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def add_activity(action: str, result: str):
    _investigation["activity"].append({"timestamp": utc_now(), "action": action, "result": result})


async def mcp_call(name: str, arguments: Optional[dict] = None):
    try:
        configured_url = os.getenv("MCP_URL", MCP_URL).strip()
        if not configured_url.startswith(("http://", "https://")):
            raw_port = os.getenv("PORT", "10000").strip()
            try:
                port = int(raw_port)
            except (TypeError, ValueError):
                port = 10000
            configured_url = f"http://127.0.0.1:{port}/mcp/"

        async with Client(configured_url) as client:
            result = await client.call_tool(name, arguments or {})
            if getattr(result, "is_error", False):
                raise RuntimeError("MCP tool returned an error")
            if getattr(result, "structured_content", None) is not None:
                return result.structured_content
            if getattr(result, "content", None):
                import json
                text = result.content[0].text
                try:
                    return json.loads(text)
                except Exception:
                    return {"text": text}
            return {"available": False, "error": "MCP tool returned no data"}
    except Exception as exc:
        return {"available": False, "error": f"{type(exc).__name__}: {exc}", "mcp_url": configured_url if 'configured_url' in locals() else MCP_URL}


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)


class LLMConfigurationRequest(BaseModel):
    provider: str = Field(default="openrouter", min_length=1, max_length=40)
    model: str = Field(min_length=1, max_length=200)
    api_key: str = Field(default="", max_length=500)


@router.get("/llm/config")
async def get_llm_configuration():
    from agent.model_config import get_llm_config, get_llm_status

    status = get_llm_status()
    try:
        config = get_llm_config()
        status["connection"] = "Available"
        status["model"] = config.model
    except RuntimeError as exc:
        status["connection"] = "Unavailable"
        status["error"] = str(exc)
    return status


@router.put("/llm/config")
async def update_llm_configuration(request: LLMConfigurationRequest):
    from agent.model_config import set_runtime_llm_config

    try:
        status = set_runtime_llm_config(request.provider, request.model, request.api_key)
        try:
            from agent.model_config import get_llm_config
            get_llm_config()
            status["connection"] = "Available"
        except RuntimeError as exc:
            status["connection"] = "Unavailable"
            status["error"] = str(exc)
        return status
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/health")
async def api_health():
    data = await mcp_call("get_service_health_tool")
    return data


@router.get("/metrics")
async def api_metrics():
    data = await mcp_call("get_metrics_tool")
    history = _investigation.get("metric_history", [])
    if data.get("available"):
        history.append({"timestamp": utc_now(), "error_rate": data.get("error_rate", 0), "request_count": data.get("request_count", 0), "latency": data.get("average_latency_seconds", 0)})
        _investigation["metric_history"] = history[-30:]
    return {**data, "history": _investigation.get("metric_history", [])}


@router.get("/logs")
async def api_logs(limit: int = 100):
    if limit < 1 or limit > 500:
        raise HTTPException(400, "limit must be between 1 and 500")
    return await mcp_call("get_recent_logs_tool", {"limit": limit})


@router.get("/deployments")
async def api_deployments(limit: int = 20):
    return await mcp_call("get_recent_deployments_tool", {"limit": limit})


@router.get("/incident")
async def api_incident():
    summary = await mcp_call("get_incident_summary_tool")
    deployment = summary.get("deployment", {}) if summary.get("available") else {}
    health = summary.get("health", {}) if summary.get("available") else {}
    metrics = summary.get("metrics", {}) if summary.get("available") else {}

    if not summary.get("available"):
        deployment = get_deployment()
        try:
            async with httpx.AsyncClient(timeout=3) as client:
                health_response = await client.get(f"{APP_URL}/health")
                health = {"available": True, "status_code": health_response.status_code, "body": health_response.json()}
        except Exception:
            health = {"available": True, "status_code": 503 if deployment.get("status") == "degraded" else 200}

    local_state = get_deployment()
    active = (
        deployment.get("current_version") == "v2"
        or local_state.get("current_version") == "v2"
        or local_state.get("status") == "degraded"
        or health.get("status_code") == 503
    )
    return {
        "active": active,
        "status": "ACTIVE" if active else "RESOLVED",
        "service": "checkout-service",
        "http_status": health.get("status_code", None),
        "deployment": deployment.get("current_version"),
        "started_at": deployment.get("deployed_at") if active else None,
        "error_rate": metrics.get("error_rate") if active else 0,
    }


@router.get("/investigation")
async def api_investigation():
    return _investigation


@router.post("/chat")
async def api_chat(request: ChatRequest):
    message = request.message.strip().lower()

    if ("approve" in message or "execute rollback" in message or "confirm rollback" in message):
        investigation = await api_approve() if _investigation.get("status") == "proposed" else {"status": "failed", "error": "No remediation is waiting for approval."}
        return {"message": "Rollback approval processed.", "investigation": investigation}

    if "reject" in message or "cancel" in message:
        investigation = await api_reject() if _investigation.get("status") == "proposed" else {"status": "failed", "error": "No remediation is waiting for a decision."}
        return {"message": "Remediation decision processed.", "investigation": investigation}

    if any(word in message for word in ("investigate", "failing", "checkout", "what is wrong", "root cause", "incident")):
        investigation = await api_investigate()
        return {"message": "I investigated checkout using the live MCP telemetry and LLM workflow.", "investigation": investigation}

    return {
        "message": "I can investigate checkout, show evidence, explain the root cause, recommend a rollback, or help validate recovery. Try: 'Investigate the current incident.'",
        "investigation": _investigation,
    }


def severity_for(metrics: dict, health: dict):
    rate = metrics.get("error_rate", 0) if metrics else 0
    if health.get("status_code") == 503 or rate >= 0.25:
        return "SEV-1"
    if rate >= 0.05:
        return "SEV-2"
    return "SEV-3"


@router.post("/investigate")
async def api_investigate():
    _investigation["status"] = "investigating"
    _investigation["activity"] = []
    _investigation["approval"] = "WAITING"
    _investigation["remediation"] = None
    _investigation["validation"] = None

    add_activity("Checking service health", "In progress")
    health = await mcp_call("get_service_health_tool")
    if health.get("available"):
        add_activity("Checking service health", f"HTTP {health.get('status_code')} / {health.get('body', {}).get('status')}")
    else:
        add_activity("Checking service health", "Telemetry unavailable")

    add_activity("Querying recent metrics", "In progress")
    metrics = await mcp_call("get_metrics_tool")
    if metrics.get("available"):
        add_activity("Querying recent metrics", f"Error rate {metrics.get('error_rate', 0):.2%}; 5xx {metrics.get('http_5xx', 0)}")
    else:
        add_activity("Querying recent metrics", "Telemetry unavailable")

    add_activity("Inspecting recent logs", "In progress")
    logs = await mcp_call("get_recent_logs_tool", {"limit": 100})
    db_error_logs = [row for row in logs.get("logs", []) if row.get("error_type") in ("DatabaseConnectionError", "BadDeploymentConfiguration")]
    if logs.get("available"):
        add_activity("Inspecting recent logs", f"{len(db_error_logs)} database/configuration error records")
    else:
        add_activity("Inspecting recent logs", "Log telemetry unavailable")

    add_activity("Checking deployment history", "In progress")
    deployment = await mcp_call("get_current_deployment_tool")
    deployments = await mcp_call("get_recent_deployments_tool", {"limit": 20})
    current = deployment.get("deployment", {})
    if deployment.get("available"):
        add_activity("Checking deployment history", f"Current deployment {current.get('current_version')}")
    else:
        add_activity("Checking deployment history", "Deployment telemetry unavailable")

    add_activity("Correlating evidence", "In progress")
    evidence_available = health.get("available") and metrics.get("available") and deployment.get("available") and logs.get("available")
    if evidence_available:
        add_activity("Correlating evidence", "Health, metrics, logs, and deployment correlated")

    if not evidence_available:
        _investigation.update({
            "status": "failed",
            "before": None,
            "report": None,
        })
        return {
            "status": "failed",
            "error": "Fix or investigation evidence unavailable: MCP telemetry could not be retrieved.",
            "activity": _investigation["activity"],
        }

    _investigation["before"] = {
        "deployment": current.get("current_version"),
        "health": "PASS" if health.get("status_code") == 200 else "FAIL",
        "http_status": health.get("status_code"),
        "error_rate": metrics.get("error_rate", 0),
        "http_failures": metrics.get("http_5xx", metrics.get("error_count", 0)),
        "latency": metrics.get("average_latency_seconds", 0),
        "database_errors": len(db_error_logs),
    }

    deployed_at = current.get("deployed_at")
    previous = current.get("previous_version")
    db_error_count = len(db_error_logs)
    probable_v2 = current.get("current_version") == "v2" and db_error_count > 0 and health.get("status_code") == 503
    confidence = "HIGH" if probable_v2 and deployments.get("available") else "MEDIUM"

    observed = [
        f"Current deployment is {current.get('current_version')}.",
        f"Checkout health returned HTTP {health.get('status_code')} and service status {health.get('body', {}).get('status')}.",
        f"Recorded HTTP 5xx count is {metrics.get('http_5xx', 0)}; calculated error rate is {metrics.get('error_rate', 0):.2%}.",
        f"Recent logs contain {db_error_count} database/configuration error records.",
        f"Deployment v2 was deployed at {deployed_at}." if deployed_at else "Deployment v2 has a deployment timestamp.",
    ]
    inference = [
        "The service failure is strongly correlated with deployment v2 because database/configuration errors and HTTP 503 responses occur in the v2 state.",
        "The available evidence does not prove every external dependency state, so the conclusion is probabilistic rather than absolute.",
    ]
    conclusion = "Deployment v2 is the most probable root cause because it introduced the invalid database configuration associated with the database connection failures." if probable_v2 else "No evidence-backed probable root cause can be confirmed; continue investigation and do not claim success."

    report = f"""INCIDENT SUMMARY

Service:
checkout-service

Incident:
HTTP 503 responses and database/configuration failures detected.

Severity:
{severity_for(metrics, health)}

---

OBSERVED FACTS

{chr(10).join('- ' + item for item in observed)}

---

INFERENCES

{chr(10).join('- ' + item for item in inference)}

---

EVIDENCE

Health:
HTTP {health.get('status_code')}; service status {health.get('body', {}).get('status')}

Error rate:
{metrics.get('error_rate', 0):.2%}

Recent logs:
{db_error_count} database/configuration records

Current deployment:
{current.get('current_version')}

Previous deployment:
{previous or 'unknown'}

Timeline:
v2 deployment timestamp: {deployed_at or 'unavailable'}

---

ROOT CAUSE ANALYSIS

Probable root cause:
Deployment v2 introduced invalid database configuration.

Confidence:
{confidence}

Reasoning:
{conclusion}

---

RECOMMENDED REMEDIATION

Action:
Rollback v2 → v1

Why:
The previous v1 deployment is the available known configuration that was healthy before v2.

Risk:
Low, limited to the local demo deployment state.

---

HUMAN APPROVAL

Status:
WAITING
"""

    llm_analysis = None
    llm_error = None
    llm_config_metadata = None
    try:
        from agent.model_config import get_llm_config, get_llm_status
        from agent.openrouter_client import generate_openrouter_json

        runtime_status = get_llm_status()
        llm_config_metadata = {"provider": runtime_status["provider"], "model": runtime_status["model"]}
        config = get_llm_config()
        if config.provider == "openrouter":
            llm_prompt = f"""Analyze this MCP evidence and produce a professional incident analysis. Return JSON with keys: probable_root_cause, confidence, reasoning, technical_rca, business_update, recommendations, preventive_actions.

Use only this evidence:
OBSERVED: {observed}
INFERENCES: {inference}
METRICS: {metrics}
HEALTH: {health}
LOGS: {logs}
DEPLOYMENT: {current}
DEPLOYMENT_HISTORY: {deployments}
Before-remediation values are authoritative."""
            llm_analysis = await generate_openrouter_json(llm_prompt, config.model, config.api_key)
            if llm_analysis:
                conclusion = llm_analysis.get("reasoning") or conclusion
                confidence = llm_analysis.get("confidence") or confidence
    except Exception as exc:
        llm_error = str(exc)

    _investigation.update({
        "status": "proposed",
        "report": report,
        "observed": observed,
        "inferences": inference,
        "conclusion": conclusion,
        "confidence": confidence,
        "recommended_action": "Rollback v2 → v1",
        "approval": "WAITING",
        "llm": {
            "provider": llm_config_metadata["provider"] if llm_config_metadata else os.getenv("LLM_PROVIDER", "openrouter"),
            "model": llm_config_metadata["model"] if llm_config_metadata else get_llm_status()["model"],
            "status": "available" if llm_analysis is not None else "unavailable",
            "error": llm_error,
            "technical_rca": llm_analysis.get("technical_rca") if llm_analysis else None,
            "business_update": llm_analysis.get("business_update") if llm_analysis else None,
            "recommendations": llm_analysis.get("recommendations") if llm_analysis else None,
            "preventive_actions": llm_analysis.get("preventive_actions") if llm_analysis else None,
        }
    })
    add_activity("Root cause identified", f"Deployment v2 is the probable root cause; confidence {confidence}")
    return _investigation


@router.post("/remediation/approve")
async def api_approve():
    if _investigation.get("status") != "proposed":
        raise HTTPException(409, "There is no remediation waiting for approval")
    before = _investigation.get("before")
    _investigation["approval"] = "APPROVED"
    _investigation["status"] = "remediating"
    add_activity("Human approval received", "Rollback v2 → v1 approved")

    result = await mcp_call("rollback_deployment_tool", {"target_version": "v1", "approved": True})
    if not result.get("success"):
        _investigation["status"] = "failed"
        _investigation["approval"] = "APPROVED"
        _investigation["remediation"] = {"action_executed": False, "result": result.get("error", "Remediation failed")}
        add_activity("Rollback failed", result.get("error", "Unknown remediation failure"))
        return _investigation

    add_activity("Executing controlled rollback", "rollback_deployment_tool approved=true")
    _investigation["status"] = "validating"
    await asyncio.sleep(1)

    validation = await mcp_call("validate_recovery_tool")
    if not validation.get("available"):
        _investigation["status"] = "failed"
        _investigation["validation"] = {"available": False, "message": "Fix validation could not be completed because telemetry was unavailable."}
        _investigation["remediation"] = {"action_executed": True, "result": "Rollback completed; fresh telemetry unavailable"}
        add_activity("Validation failed", "Fresh telemetry unavailable")
        return _investigation

    health = validation.get("health", {})
    metrics = validation.get("metrics", {})
    logs = validation.get("logs", {})
    current = validation.get("deployment", {})
    db_errors = validation.get("database_connection_error_count", 0)

    after = {
        "deployment": current.get("current_version"),
        "health": "PASS" if health.get("status_code") == 200 else "FAIL",
        "http_status": health.get("status_code"),
        "error_rate": metrics.get("error_rate", 0),
        "http_failures": metrics.get("http_5xx", metrics.get("error_count", 0)),
        "latency": metrics.get("average_latency_seconds", 0),
        "database_errors": db_errors,
    }

    validated = (
        after["deployment"] == "v1"
        and after["health"] == "PASS"
        and after["error_rate"] < 0.05
        and after["database_errors"] == 0
    )

    _investigation["remediation"] = {"action_executed": True, "result": "Rollback completed successfully"}
    _investigation["validation"] = {"available": True, "before": before, "after": after, "fix_validated": validated}
    _investigation["status"] = "resolved" if validated else "validation_failed"
    add_activity("Fresh telemetry collected", f"Health {after['health']}; error rate {after['error_rate']:.2%}; deployment {after['deployment']}")
    add_activity("Fix validation complete", "FIX VALIDATED" if validated else "FIX NOT VALIDATED")

    report = _investigation.get("report") or ""
    if report:
        report += f"\n\n---\n\nREMEDIATION RESULT\n\nAction executed:\nRollback v2 → v1\n\nResult:\n{'Rollback completed' if result.get('success') else 'Rollback failed'}\n\n---\n\nVALIDATION\n\nBEFORE:\n{before}\n\nAFTER:\n{after}\n\n---\n\nFINAL CONCLUSION\n\n{'FIX VALIDATED' if validated else 'FIX NOT VALIDATED'}"
        _investigation["report"] = report
    return _investigation


@router.post("/remediation/reject")
async def api_reject():
    _investigation["approval"] = "REJECTED"
    _investigation["status"] = "rejected"
    add_activity("Remediation rejected", "Human rejected rollback v2 → v1")
    return _investigation


@router.post("/incident/trigger")
async def api_trigger_incident():
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            response = await client.post(f"{APP_URL}/demo/deploy/v2")
            response.raise_for_status()
            try:
                from app.deployment import deploy_v2
                deploy_v2()
            except Exception:
                pass
            return response.json()
    except Exception:
        try:
            from app.deployment import deploy_v2
            return deploy_v2()
        except Exception as exc:
            raise HTTPException(503, f"Demo service unavailable: {exc}")


@router.post("/reset")
async def api_reset():
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            response = await client.post(f"{APP_URL}/demo/reset")
            response.raise_for_status()
        _investigation.update({"status": "idle", "activity": [], "report": None, "before": None, "approval": "WAITING", "remediation": None, "validation": None})
        return response.json()
    except Exception as exc:
        raise HTTPException(503, f"Demo service unavailable: {exc}")
