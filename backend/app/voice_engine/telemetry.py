"""
Telemetry — Lightweight tracer stub.

Provides a no-op tracer so that AgentCore's tracing calls work without
requiring the full OpenTelemetry SDK.  Swap this with the real OTel setup
when deploying to production with AWS X-Ray.
"""

import logging
from contextlib import contextmanager

logger = logging.getLogger("voice-engine")


class _NoOpSpan:
    """Span-like object that silently ignores all attribute/event calls."""

    def set_attribute(self, key, value):
        pass

    def add_event(self, name, attributes=None):
        pass

    def record_exception(self, exc):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass


class _NoOpTracer:
    """Tracer that returns no-op spans."""

    @contextmanager
    def start_as_current_span(self, name):
        yield _NoOpSpan()


_tracer = _NoOpTracer()


def init_telemetry():
    """No-op init — replace with OTel setup for production."""
    logger.info("[Telemetry] Using no-op tracer (local mode)")


def get_tracer(module_name: str):
    """Return the global no-op tracer."""
    return _tracer
