"""
OpenTelemetry setup for the CFO Buddy backend.

Goals
-----
- Run locally with zero configuration. By default we log spans to stderr
  via the SDK's ConsoleSpanExporter so you can see traces flow without
  standing up a collector.
- If OTEL_EXPORTER_OTLP_ENDPOINT is set (e.g. http://localhost:4318 for
  a local Jaeger / Tempo / OTel Collector), we ALSO push spans to that
  endpoint over OTLP/HTTP. Both exporters run in parallel — useful for
  local debug + remote backend.
- The existing in-memory tracer (`observability.tracer`) keeps powering
  the UI Logger tab. OTel runs alongside it. `bridge_event()` mirrors a
  tracer event onto the current OTel span so both views stay in sync.

Env vars
--------
- OTEL_SERVICE_NAME            (default: "cfo-buddy-backend")
- OTEL_EXPORTER_OTLP_ENDPOINT  (default: unset → console-only)
- OTEL_CONSOLE_EXPORTER        ("1"/"0", default: "1")
- OTEL_DISABLED                ("1" disables OTel entirely)
"""

from __future__ import annotations

import logging
import os
from typing import Any, Optional

log = logging.getLogger("cfo_buddy.otel")

_initialized = False
_tracer = None
_meter = None


def _build_resource():
    from opentelemetry.sdk.resources import Resource, SERVICE_NAME, SERVICE_VERSION

    return Resource.create({
        SERVICE_NAME: os.getenv("OTEL_SERVICE_NAME", "cfo-buddy-backend"),
        SERVICE_VERSION: os.getenv("OTEL_SERVICE_VERSION", "0.1.0"),
        "deployment.environment": os.getenv("DEPLOY_ENV", "local"),
    })


def init_otel(fastapi_app: Optional[Any] = None) -> bool:
    """Initialize OpenTelemetry tracing + metrics. Idempotent.

    Returns True on success, False if OTel deps missing or disabled."""
    global _initialized, _tracer, _meter

    if _initialized:
        return True

    if os.getenv("OTEL_DISABLED", "0") == "1":
        log.info("[otel] disabled via OTEL_DISABLED=1")
        return False

    try:
        from opentelemetry import trace, metrics
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import (
            BatchSpanProcessor,
            ConsoleSpanExporter,
        )
        from opentelemetry.sdk.metrics import MeterProvider
        from opentelemetry.sdk.metrics.export import (
            PeriodicExportingMetricReader,
            ConsoleMetricExporter,
        )
    except ImportError as exc:
        log.warning(
            f"[otel] opentelemetry SDK not installed ({exc!s}) — "
            "spans will only land in the in-memory tracer. "
            "Install with: pip install opentelemetry-sdk "
            "opentelemetry-instrumentation-fastapi"
        )
        return False

    resource = _build_resource()

    # ── Tracer provider ───────────────────────────────────────────────
    provider = TracerProvider(resource=resource)

    if os.getenv("OTEL_CONSOLE_EXPORTER", "1") == "1":
        provider.add_span_processor(BatchSpanProcessor(ConsoleSpanExporter()))
        log.info("[otel] console span exporter enabled (stderr)")

    otlp_endpoint = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT")
    if otlp_endpoint:
        try:
            from opentelemetry.exporter.otlp.proto.http.trace_exporter import (
                OTLPSpanExporter,
            )
            provider.add_span_processor(
                BatchSpanProcessor(OTLPSpanExporter(endpoint=f"{otlp_endpoint.rstrip('/')}/v1/traces"))
            )
            log.info(f"[otel] OTLP span exporter → {otlp_endpoint}/v1/traces")
        except ImportError:
            log.warning(
                "[otel] OTLP HTTP exporter not installed; "
                "skipping remote export. Install: "
                "pip install opentelemetry-exporter-otlp-proto-http"
            )
        except Exception as exc:
            log.warning(f"[otel] OTLP exporter init failed: {exc!s}")

    trace.set_tracer_provider(provider)
    _tracer = trace.get_tracer("cfo_buddy.backend")

    # ── Meter provider ────────────────────────────────────────────────
    metric_readers = []
    if os.getenv("OTEL_CONSOLE_EXPORTER", "1") == "1":
        metric_readers.append(
            PeriodicExportingMetricReader(
                ConsoleMetricExporter(),
                export_interval_millis=int(os.getenv("OTEL_METRIC_INTERVAL_MS", "60000")),
            )
        )
    if otlp_endpoint:
        try:
            from opentelemetry.exporter.otlp.proto.http.metric_exporter import (
                OTLPMetricExporter,
            )
            metric_readers.append(
                PeriodicExportingMetricReader(
                    OTLPMetricExporter(endpoint=f"{otlp_endpoint.rstrip('/')}/v1/metrics"),
                    export_interval_millis=int(os.getenv("OTEL_METRIC_INTERVAL_MS", "60000")),
                )
            )
        except Exception as exc:
            log.warning(f"[otel] OTLP metric exporter init failed: {exc!s}")

    meter_provider = MeterProvider(resource=resource, metric_readers=metric_readers)
    metrics.set_meter_provider(meter_provider)
    _meter = metrics.get_meter("cfo_buddy.backend")

    # ── Auto-instrument FastAPI + logging ─────────────────────────────
    if fastapi_app is not None:
        try:
            from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
            FastAPIInstrumentor.instrument_app(fastapi_app)
            log.info("[otel] FastAPI instrumentation enabled")
        except ImportError:
            log.warning(
                "[otel] FastAPI instrumentation not installed; "
                "install: pip install opentelemetry-instrumentation-fastapi"
            )
        except Exception as exc:
            log.warning(f"[otel] FastAPI instrumentation failed: {exc!s}")

    try:
        from opentelemetry.instrumentation.logging import LoggingInstrumentor
        LoggingInstrumentor().instrument(set_logging_format=False)
    except ImportError:
        pass
    except Exception as exc:
        log.debug(f"[otel] LoggingInstrumentor skipped: {exc!s}")

    _initialized = True
    log.info("[otel] initialized")
    return True


def get_tracer():
    """Return the OTel tracer, or a no-op if OTel isn't initialized."""
    if _tracer is not None:
        return _tracer
    try:
        from opentelemetry import trace
        return trace.get_tracer("cfo_buddy.backend")
    except ImportError:
        return _NoopTracer()


def get_meter():
    if _meter is not None:
        return _meter
    try:
        from opentelemetry import metrics
        return metrics.get_meter("cfo_buddy.backend")
    except ImportError:
        return _NoopMeter()


def is_initialized() -> bool:
    return _initialized


def bridge_event(kind: str, label: str, detail: Optional[dict] = None,
                 ok: Optional[bool] = None) -> None:
    """Mirror an in-memory tracer event onto the current OTel span as an
    `add_event(...)` annotation. Safe no-op when no active span exists or
    OTel isn't installed.

    This is how the existing observability.tracer emit() calls flow into
    OTel without changing every call site."""
    try:
        from opentelemetry import trace
        span = trace.get_current_span()
        if span is None or not span.is_recording():
            return
        attrs: dict = {"cfobuddy.event_kind": kind}
        if ok is not None:
            attrs["cfobuddy.ok"] = ok
        if detail:
            for k, v in detail.items():
                if isinstance(v, (str, int, float, bool)):
                    attrs[f"cfobuddy.{k}"] = v
                else:
                    attrs[f"cfobuddy.{k}"] = repr(v)[:512]
        span.add_event(label[:120], attributes=attrs)
    except Exception:
        pass


# ── No-op fallbacks ────────────────────────────────────────────────────

class _NoopSpan:
    def __enter__(self): return self
    def __exit__(self, *a): return False
    def set_attribute(self, *a, **kw): pass
    def add_event(self, *a, **kw): pass
    def set_status(self, *a, **kw): pass
    def end(self): pass
    def is_recording(self): return False


class _NoopTracer:
    def start_as_current_span(self, *a, **kw): return _NoopSpan()
    def start_span(self, *a, **kw): return _NoopSpan()


class _NoopCounter:
    def add(self, *a, **kw): pass


class _NoopHistogram:
    def record(self, *a, **kw): pass


class _NoopMeter:
    def create_counter(self, *a, **kw): return _NoopCounter()
    def create_histogram(self, *a, **kw): return _NoopHistogram()
    def create_up_down_counter(self, *a, **kw): return _NoopCounter()
