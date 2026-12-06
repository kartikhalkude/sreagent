from prometheus_client import Counter, Gauge, Histogram

HTTP_REQUESTS = Counter("http_requests_total", "Total HTTP requests", ["service", "endpoint", "method", "status"])
HTTP_ERRORS = Counter("http_request_errors_total", "Total HTTP errors", ["service", "endpoint", "method", "status"])
HTTP_LATENCY = Histogram("http_request_duration_seconds", "HTTP request latency", ["service", "endpoint", "method"])
SERVICE_HEALTH = Gauge("service_health", "Service health status", ["service"])
DEPLOYMENT_VERSION = Gauge("deployment_version", "Running deployment version (v1=1, v2=2)", ["service", "version"])
