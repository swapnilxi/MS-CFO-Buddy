"""Per-turn execution tracing for the CFO Buddy backend.

The tracer captures a structured timeline of what happened inside a single
chat turn (RAG retrieval, agent invocations, tool calls, LLM round-trips)
so the UI's Logger tab can render it as a line/arrow diagram. Use is
opt-in: code paths call `start_trace()` to begin a turn, `emit()` to
record events, and `end_trace()` to finalize. When no trace is active,
`emit()` is a cheap no-op, so instrumentation stays safe to leave in.
"""

from .tracer import (
    Trace,
    TraceEvent,
    TraceStore,
    get_store,
    current_trace,
    start_trace,
    end_trace,
    emit,
    span,
)
from .otel import (
    init_otel,
    get_tracer,
    get_meter,
    is_initialized as otel_initialized,
    bridge_event,
)
from .agent_data_log import (
    log_agent_plan,
    log_workflow_summary,
    log_critique,
)

__all__ = [
    "Trace",
    "TraceEvent",
    "TraceStore",
    "get_store",
    "current_trace",
    "start_trace",
    "end_trace",
    "emit",
    "span",
    "init_otel",
    "get_tracer",
    "get_meter",
    "otel_initialized",
    "bridge_event",
    "log_agent_plan",
    "log_workflow_summary",
    "log_critique",
]
