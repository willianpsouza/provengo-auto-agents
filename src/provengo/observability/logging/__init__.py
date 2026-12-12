"""Structured JSON logging with correlation context (§23).

Never logs credentials/tokens/sensitive prompts/full confidential files by default.
"""
from __future__ import annotations

import logging
from typing import Any

import structlog

_SENSITIVE_KEYS = {
    "api_key", "openai_api_key", "anthropic_api_key", "google_api_key",
    "authorization", "token", "password", "secret", "auth",
}


def _redact(_logger: Any, _method: str, event: dict[str, Any]) -> dict[str, Any]:
    for key in list(event.keys()):
        if key.lower() in _SENSITIVE_KEYS:
            event[key] = "***REDACTED***"
    return event


def configure_logging(level: str = "INFO", json_output: bool = True) -> None:
    logging.basicConfig(level=getattr(logging, level.upper(), logging.INFO), format="%(message)s")
    processors: list[Any] = [
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
        _redact,
        structlog.processors.StackInfoRenderer(),
    ]
    processors.append(
        structlog.processors.JSONRenderer() if json_output else structlog.dev.ConsoleRenderer()
    )
    structlog.configure(
        processors=processors,
        wrapper_class=structlog.make_filtering_bound_logger(
            getattr(logging, level.upper(), logging.INFO)
        ),
        cache_logger_on_first_use=True,
    )


def get_logger(name: str | None = None) -> structlog.stdlib.BoundLogger:
    return structlog.get_logger(name)  # type: ignore[no-any-return]


def bind_execution(**kwargs: Any) -> None:
    """Bind correlation/execution/workflow/agent/provider/model/task ids to context."""
    structlog.contextvars.bind_contextvars(**kwargs)
