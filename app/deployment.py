import threading
from datetime import datetime, timezone

_lock = threading.RLock()
_state = {
    "current_version": "v1",
    "previous_version": None,
    "deployed_at": datetime.now(timezone.utc).isoformat(),
    "status": "healthy",
    "database_config": {"host": "local-db", "port": 5432, "database": "checkout", "valid": True},
}
_history = [dict(_state, action="deploy", timestamp=_state["deployed_at"])]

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
            "database_config": {"host": "invalid-db.local", "port": 5432, "database": "checkout", "valid": False},
        })
        _history.append(dict(_state, action="deploy_v2", timestamp=now))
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
            "database_config": {"host": "local-db", "port": 5432, "database": "checkout", "valid": True},
        })
        _history.append(dict(_state, action="rollback_v1", timestamp=now))
        return get_deployment()
