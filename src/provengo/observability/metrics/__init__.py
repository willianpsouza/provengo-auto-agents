"""Prometheus metrics (§23). Local-only; external telemetry stays off by default."""
from __future__ import annotations

from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, Histogram, generate_latest

_NS = "provengo"

executions_total = Counter(
    f"{_NS}_executions_total", "Executions by workflow and terminal status",
    ["workflow", "status"],
)
execution_duration = Histogram(
    f"{_NS}_execution_duration_seconds", "Workflow execution wall time",
    ["workflow"], buckets=(1, 5, 15, 30, 60, 120, 300, 600),
)
agent_duration = Histogram(
    f"{_NS}_agent_duration_seconds", "Agent/participant execution time",
    ["agent", "provider"], buckets=(1, 5, 15, 30, 60, 120, 300, 600),
)
provider_requests = Counter(
    f"{_NS}_provider_requests_total", "Provider requests by outcome",
    ["provider", "outcome"],
)
provider_latency = Histogram(
    f"{_NS}_provider_latency_seconds", "Provider request latency",
    ["provider"], buckets=(0.5, 1, 2, 5, 10, 20, 40, 80),
)
active_executions = Gauge(
    f"{_NS}_active_executions", "Currently running executions",
)
tokens_total = Counter(
    f"{_NS}_tokens_total", "Token consumption when reported", ["provider", "kind"],
)


def render() -> tuple[bytes, str]:
    return generate_latest(), CONTENT_TYPE_LATEST
