"""OpenTelemetry tracing scaffold (§23). OFF by default; external telemetry never on
unless explicitly enabled AND the otel extra is installed. No-op otherwise.

Enable: pip install '.[otel]' and set OTEL_ENABLED=true (+ OTEL_EXPORTER_OTLP_ENDPOINT).
"""
from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from provengo.observability.logging import get_logger
from provengo.settings import Settings

log = get_logger("tracing")
_tracer: Any = None


def init_tracing(settings: Settings) -> None:
    """Initialize OTel only when enabled and the optional deps are present."""
    global _tracer
    if not settings.otel_enabled:
        log.info("tracing.disabled")  # default path
        return
    try:
        from opentelemetry import trace
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import (
            BatchSpanProcessor,
            ConsoleSpanExporter,
            SimpleSpanProcessor,
        )
    except ImportError:
        log.warning("tracing.deps_missing", hint="pip install '.[otel]'")
        return
    provider = TracerProvider(resource=Resource.create({"service.name": "provengo"}))
    # Local-first: with an OTLP endpoint set, export there; otherwise print spans to the console
    # (still local — no external transmission without an explicit endpoint).
    if settings.otel_exporter_otlp_endpoint:
        try:
            from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
            provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))
            exporter = "otlp"
        except ImportError:
            provider.add_span_processor(SimpleSpanProcessor(ConsoleSpanExporter()))
            exporter = "console"
    else:
        provider.add_span_processor(SimpleSpanProcessor(ConsoleSpanExporter()))
        exporter = "console"
    trace.set_tracer_provider(provider)
    _tracer = trace.get_tracer("provengo")
    log.info("tracing.enabled", exporter=exporter)


@contextmanager
def span(name: str, **attrs: Any) -> Iterator[None]:
    """Start a span if tracing is on; otherwise a zero-cost no-op."""
    if _tracer is None:
        yield
        return
    with _tracer.start_as_current_span(name) as s:
        for k, v in attrs.items():
            if v is not None:
                s.set_attribute(k, v)
        try:
            yield
        except Exception as exc:  # record then re-raise so the span reflects failures
            s.record_exception(exc)
            raise
