import threading
from datetime import datetime, timezone

_lock = threading.RLock()
_state = {
    "current_version": "v1",
    "previous_version": None,
    "deployed_at": datetime.now(timezone.utc).isoformat(),
    "status": "healthy",
    "active_scenario": "healthy",
    "database_config": {"host": "local-db", "port": 5432, "database": "checkout", "valid": True},
    "application_config": {"valid": True, "name": "checkout", "source": "environment"},
    "dependency": {"name": "payments-api", "status": "available", "latency_ms": 45},
}
_history = [dict(_state, action="deploy", timestamp=_state["deployed_at"])]

SCENARIOS = {
    "healthy": "All Demo App dependencies and configuration are healthy.",
    "bad_deployment": "Deployment v2 introduces invalid database configuration.",
    "high_latency": "The checkout service remains available but processing latency is abnormal.",
    "dependency_failure": "The downstream payments dependency is unavailable.",
    "invalid_configuration": "The application configuration is invalid.",
    "error_spike": "HTTP 5xx responses spike without changing deployment configuration.",
    "traffic_spike": "Request volume and processing overload increase latency.",
}


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def get_deployment():
    with _lock:
        return dict(_state)


def get_history(limit=20):
    with _lock:
        return list(reversed(_history[-limit:]))


def deploy_v2():
    with _lock:
        now = utc_now()
        previous = _state["current_version"]
        _state.update({
            "previous_version": previous,
            "current_version": "v2",
            "deployed_at": now,
            "status": "degraded",
            "active_scenario": "bad_deployment",
            "database_config": {"host": "invalid-db.local", "port": 5432, "database": "checkout", "valid": False},
            "application_config": {"valid": True, "name": "checkout", "source": "environment"},
            "dependency": {"name": "payments-api", "status": "available", "latency_ms": 45},
        })
        _history.append(dict(_state, action="deploy_v2", timestamp=now))
        return get_deployment()


def activate_scenario(name: str):
    if name not in SCENARIOS:
        raise ValueError("Unknown scenario")
    with _lock:
        now = utc_now()
        if name == "healthy":
            return rollback_v1()

        if name == "bad_deployment":
            return deploy_v2()

        previous = _state["current_version"]
        if name == "high_latency":
            status = "degraded"
            database = {"host": "local-db", "port": 5432, "database": "checkout", "valid": True}
            app_config = {"valid": True, "name": "checkout", "source": "environment"}
            dependency = {"name": "payments-api", "status": "available", "latency_ms": 45}
        elif name == "dependency_failure":
            status = "degraded"
            database = {"host": "local-db", "port": 5432, "database": "checkout", "valid": True}
            app_config = {"valid": True, "name": "checkout", "source": "environment"}
            dependency = {"name": "payments-api", "status": "unavailable", "latency_ms": 1800}
        elif name == "invalid_configuration":
            status = "degraded"
            database = {"host": "local-db", "port": 5432, "database": "checkout", "valid": True}
            app_config = {"valid": False, "name": "checkout", "source": "invalid-request-timeout:-1"}
            dependency = {"name": "payments-api", "status": "available", "latency_ms": 45}
        elif name == "error_spike":
            status = "degraded"
            database = {"host": "local-db", "port": 5432, "database": "checkout", "valid": True}
            app_config = {"valid": True, "name": "checkout", "source": "environment"}
            dependency = {"name": "payments-api", "status": "available", "latency_ms": 45}
        else:
            status = "degraded"
            database = {"host": "local-db", "port": 5432, "database": "checkout", "valid": True}
            app_config = {"valid": True, "name": "checkout", "source": "environment"}
            dependency = {"name": "payments-api", "status": "available", "latency_ms": 120}

        _state.update({
            "previous_version": previous,
            "deployed_at": now,
            "status": status,
            "active_scenario": name,
            "database_config": database,
            "application_config": app_config,
            "dependency": dependency,
        })
        _history.append(dict(_state, action="activate_scenario", scenario=name, timestamp=now))
        return get_deployment()


def rollback_v1():
    with _lock:
        now = utc_now()
        previous = _state["current_version"]
        _state.update({
            "previous_version": previous,
            "current_version": "v1",
            "deployed_at": now,
            "status": "healthy",
            "active_scenario": "healthy",
            "database_config": {"host": "local-db", "port": 5432, "database": "checkout", "valid": True},
            "application_config": {"valid": True, "name": "checkout", "source": "environment"},
            "dependency": {"name": "payments-api", "status": "available", "latency_ms": 45},
        })
        _history.append(dict(_state, action="rollback_v1", timestamp=now))
        return get_deployment()
