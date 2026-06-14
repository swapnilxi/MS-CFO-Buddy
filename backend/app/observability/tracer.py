"""
Tracer + in-memory session store used to power the Logger UI tab.

Design
------
- A `Trace` is one chat turn: it owns the question, started/ended time,
  per-event timeline, and a final status. Traces are appended to an
  in-memory ring buffer (`TraceStore`) so the frontend can list recent
  turns without re-running them.
- The "current trace" is held in a `contextvars.ContextVar`, which is the
  right primitive for async FastAPI handlers — each request's trace is
  isolated from sibling requests without any thread-locals.
- `emit()` is a no-op when no trace is active, so instrumented code (the
  RAG prefetch, runtime tool dispatch, LLM wrapper) is safe to leave in
  place — non-/chat code paths simply produce no events.
- The `span()` context manager is sugar for the very common pattern
  "emit a start event, do work, emit an end event with duration_ms",
  used around LLM calls and the RAG prefetch.
"""

from __future__ import annotations

import time
import threading
import uuid
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from typing import Any, Iterator, Optional


# Event `kind` values the UI knows how to render. Adding a new kind is
# safe — the frontend falls back to a neutral node for unknown kinds.
EVENT_KINDS = {
    "session_start",
    "session_end",
    "rag_start",
    "rag_end",
    "agent_start",
    "agent_plan",
    "tool_call",
    "llm_start",
    "llm_end",
    "agent_end",
    "error",
    "note",
}


@dataclass
class TraceEvent:
    ts: float
    kind: str
    label: str
    detail: dict | None = None
    duration_ms: int | None = None
    ok: bool | None = None
    parent: str | None = None  # for nesting (e.g. tool_call under agent_id)


@dataclass
class Trace:
    id: str
    started_at: str
    question: str
    request_type: str = "chat"
    agents: list[str] = field(default_factory=list)
    events: list[TraceEvent] = field(default_factory=list)
    duration_ms: int | None = None
    ended_at: str | None = None
    ok: bool = True
    error: str | None = None

    def summary(self) -> dict:
        """One-line projection used by the sessions list endpoint."""
        # Count the user-visible work: every tool call + every LLM hop +
        # the RAG retrieval. Pure markers (session_start/end) are dropped
        # so the UI doesn't show "2 events" for an empty session.
        work_kinds = {"tool_call", "llm_end", "rag_end"}
        work = sum(1 for e in self.events if e.kind in work_kinds)
        return {
            "id": self.id,
            "started_at": self.started_at,
            "ended_at": self.ended_at,
            "question": self.question,
            "request_type": self.request_type,
            "agents": list(self.agents),
            "duration_ms": self.duration_ms,
            "ok": self.ok,
            "error": self.error,
            "event_count": work,
        }


# ─── Store ──────────────────────────────────────────────────────────────

class TraceStore:
    """Bounded in-memory list of recent traces. Newest-first reads.

    Backed by a plain list + lock — capacity is small (default 200) so
    O(n) trimming is fine and avoids a dependency on collections.deque
    semantics that don't slice cleanly."""

    def __init__(self, capacity: int = 200):
        self._traces: list[Trace] = []
        self._capacity = max(1, capacity)
        self._lock = threading.Lock()

    def add(self, trace: Trace) -> None:
        with self._lock:
            self._traces.append(trace)
            if len(self._traces) > self._capacity:
                # Drop oldest first.
                self._traces = self._traces[-self._capacity:]

    def list_summaries(self) -> list[dict]:
        with self._lock:
            return [t.summary() for t in reversed(self._traces)]

    def get(self, trace_id: str) -> dict | None:
        with self._lock:
            for t in self._traces:
                if t.id == trace_id:
                    return asdict(t)
        return None

    def clear(self) -> int:
        with self._lock:
            n = len(self._traces)
            self._traces.clear()
            return n


_default_store: TraceStore | None = None


def get_store() -> TraceStore:
    global _default_store
    if _default_store is None:
        _default_store = TraceStore()
    return _default_store


# ─── ContextVar-backed current trace ────────────────────────────────────

current_trace: ContextVar[Optional[Trace]] = ContextVar(
    "cfobuddy_current_trace", default=None
)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def start_trace(question: str, request_type: str = "chat") -> Trace:
    """Begin a new trace for this turn. Returns the Trace so the caller
    can attach `trace.id` to the response payload for frontend drill-in."""
    trace = Trace(
        id=uuid.uuid4().hex[:12],
        started_at=_now_iso(),
        question=(question or "").strip()[:500],
        request_type=request_type,
    )
    get_store().add(trace)
    current_trace.set(trace)
    emit("session_start", f"{request_type}: {trace.question[:80]}",
         {"question": trace.question, "request_type": request_type})
    return trace


def end_trace(ok: bool = True, error: str | None = None) -> Optional[Trace]:
    """Finalize the current trace and persist it to the store. Safe to
    call when no trace is active (no-op)."""
    trace = current_trace.get()
    if trace is None:
        return None
    emit("session_end", "complete" if ok else "failed",
         {"ok": ok, "error": error}, ok=ok)
    trace.ok = ok
    trace.error = error
    trace.ended_at = _now_iso()
    if trace.events:
        trace.duration_ms = int(
            (trace.events[-1].ts - trace.events[0].ts) * 1000
        )
    current_trace.set(None)
    return trace


def emit(
    kind: str,
    label: str,
    detail: dict | None = None,
    duration_ms: int | None = None,
    ok: bool | None = None,
    parent: str | None = None,
) -> None:
    """Append an event to the current trace. No-op if no trace is active.

    Also mirrors the event onto the current OpenTelemetry span (if any)
    so external collectors see the same timeline."""
    trace = current_trace.get()
    if trace is not None:
        trace.events.append(TraceEvent(
            ts=time.time(),
            kind=kind,
            label=label,
            detail=detail,
            duration_ms=duration_ms,
            ok=ok,
            parent=parent,
        ))
    # Bridge to OTel — lazy import keeps tracer.py importable even if the
    # OTel deps aren't installed.
    try:
        from .otel import bridge_event
        bridge_event(kind, label, detail=detail, ok=ok)
    except Exception:
        pass


def record_agent(agent_id: str) -> None:
    """Mark that this agent participated in the turn (deduplicated). Used
    by the sessions list so the UI can show which agents ran without
    walking every event."""
    trace = current_trace.get()
    if trace is None:
        return
    if agent_id and agent_id not in trace.agents:
        trace.agents.append(agent_id)


@contextmanager
def span(
    kind_start: str,
    kind_end: str,
    label: str,
    detail: dict | None = None,
    parent: str | None = None,
) -> Iterator[dict]:
    """Emit a start event, run the block, emit an end event with elapsed
    ms. The yielded dict can be mutated to attach result metadata that
    will end up on the end-event's `detail`."""
    started = time.monotonic()
    end_detail: dict = {}
    emit(kind_start, label, detail=detail, parent=parent)
    try:
        yield end_detail
        elapsed = int((time.monotonic() - started) * 1000)
        emit(kind_end, label, detail=end_detail or detail,
             duration_ms=elapsed, ok=True, parent=parent)
    except Exception as exc:
        elapsed = int((time.monotonic() - started) * 1000)
        emit(kind_end, label,
             detail={**(end_detail or {}), "error": str(exc)},
             duration_ms=elapsed, ok=False, parent=parent)
        raise
