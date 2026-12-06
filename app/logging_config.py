import json
import logging
import sys
from datetime import datetime, timezone

class JsonFormatter(logging.Formatter):
    def format(self, record):
        payload = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "service": "checkout-service",
            "endpoint": getattr(record, "endpoint", "unknown"),
            "request_id": getattr(record, "request_id", "-"),
            "message": record.getMessage(),
            "error_type": getattr(record, "error_type", None),
            "deployment_version": getattr(record, "deployment_version", "unknown"),
        }
        return json.dumps(payload)

def configure_logging():
    logger = logging.getLogger("checkout")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    logger.addHandler(handler)
    logger.propagate = False
    return logger
