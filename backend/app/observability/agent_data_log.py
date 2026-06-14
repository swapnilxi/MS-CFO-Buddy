"""
Append-only JSON log for supervisor planning + critique summaries.

Why this exists
---------------
The /chat handler already persists conversation turns and feedback
critiques into SQLite. That's good for the running app, but ops /
debugging / replay want a single newline-delimited JSON file they can
`tail -f`, grep, and ship to any external pipeline without touching
the DB.

This module is the only writer for `agent-data-log.json`. It captures
two event types, both used for agentic calls AND workflow calls:

    {"kind": "plan",     "agent_id": ..., "tools": [...], ...}
    {"kind": "critique", "feedback_id": ..., "lesson": ..., ...}

Design notes
------------
- Writes are append-only and serialised through a module-level lock,
  so concurrent `/chat` threads can't interleave half-written lines.
- Every entry is one JSON object per line (JSONL). The `.json`
  extension is per the product ask; readers should treat it as JSONL.
- Failures are swallowed and logged. The log is observability, not a
  source of truth — never let it block the user-facing response.
- Path defaults to `backend/agent-data-log.json` next to
  conversation.log. Override with AGENT_DATA_LOG_PATH if you want a
  different location in tests / containers.
"""

from __future__ import annotations

import json
import logging
import os
import threading
from datetime import datetime
from typing import Any

_log = logging.getLogger("cfobuddy.agent_data_log")

_DEFAULT_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "agent-data-log.json",
)

_lock = threading.Lock()


def _path() -> str:
    return os.environ.get("AGENT_DATA_LOG_PATH") or _DEFAULT_PATH


def _write(entry: dict[str, Any]) -> None:
    """Append a single JSON object on its own line. Best-effort: any
    IO error is logged and swallowed so the caller never raises."""
    try:
        entry.setdefault("timestamp", datetime.utcnow().isoformat() + "Z")
        path = _path()
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        line = json.dumps(entry, default=str, ensure_ascii=False)
        with _lock:
            with open(path, "a", encoding="utf-8") as f:
                f.write(line + "\n")
    except Exception as exc:  # pragma: no cover — best-effort logging
        _log.warning("[agent-data-log] write failed: %s", exc)


def _summarise_tools(tools_used: list[Any] | None) -> list[dict[str, Any]]:
    """Project ToolResult-shaped dicts into the slimmer view we keep on
    disk. We deliberately drop `data` bodies — they can be megabytes —
    and keep the small bits useful for replay: name, ok flag, duration,
    error string if any."""
    out: list[dict[str, Any]] = []
    for t in tools_used or []:
        if isinstance(t, dict):
            out.append({
                "tool":        t.get("tool"),
                "ok":          t.get("ok"),
                "duration_ms": t.get("duration_ms"),
                "error":       t.get("error"),
            })
        else:
            out.append({
                "tool":        getattr(t, "tool", None),
                "ok":          getattr(t, "ok", None),
                "duration_ms": getattr(t, "duration_ms", None),
                "error":       getattr(t, "error", None),
            })
    return out


def log_agent_plan(
    *,
    agent_id: str,
    agent_name: str | None,
    message: str,
    tools_used: list[Any] | None,
    trace_id: str | None = None,
    workflow_id: str | None = None,
    sources_count: int = 0,
) -> None:
    """Record one agent's plan summary — what the supervisor decided
    to run for this turn. Called from both the single-agent and the
    LangGraph workflow paths so every agentic call produces one row."""
    tools = _summarise_tools(tools_used)
    _write({
        "kind":          "plan",
        "scope":         "workflow" if workflow_id else "agent",
        "trace_id":      trace_id,
        "workflow_id":   workflow_id,
        "agent_id":      agent_id,
        "agent_name":    agent_name,
        "message":       (message or "")[:500],
        "tools_planned": [t["tool"] for t in tools],
        "tools":         tools,
        "tools_ok":      sum(1 for t in tools if t.get("ok")),
        "tools_failed":  sum(1 for t in tools if t.get("ok") is False),
        "sources_count": sources_count,
    })


def log_workflow_summary(
    *,
    workflow_id: str,
    workflow_name: str | None,
    agents: list[str],
    trace_id: str | None = None,
    message: str = "",
    phase: str = "end",
) -> None:
    """Record a workflow-level supervisor summary. `phase` is "start"
    or "end" — the end row is the one most readers care about (it has
    the executed agent order)."""
    _write({
        "kind":          "workflow_plan",
        "phase":         phase,
        "trace_id":      trace_id,
        "workflow_id":   workflow_id,
        "workflow_name": workflow_name,
        "agents":        list(agents or []),
        "message":       (message or "")[:500],
    })


def clear() -> int:
    """Truncate the JSONL log. Returns the number of bytes removed.
    Used by the Logger UI's CLEAR button so wiping the session trace
    also wipes the supervisor-plan / critique feed."""
    path = _path()
    try:
        if not os.path.exists(path):
            return 0
        size = os.path.getsize(path)
        with _lock:
            with open(path, "w", encoding="utf-8") as f:
                f.truncate(0)
        return size
    except Exception as exc:
        _log.warning("[agent-data-log] clear failed: %s", exc)
        return 0


def log_critique(
    *,
    feedback_id: str,
    trace_id: str | None,
    agent_id: str | None,
    vote: str,
    what_worked: str,
    what_missed: str,
    lesson: str,
    model: str | None = None,
) -> None:
    """Record the critique agent's structured summary. Mirrors the row
    written into SQLite by `feedback_record_critique` so the JSON log
    is a complete trail without needing to join against the DB."""
    _write({
        "kind":        "critique",
        "feedback_id": feedback_id,
        "trace_id":    trace_id,
        "agent_id":    agent_id,
        "vote":        vote,
        "what_worked": (what_worked or "")[:2000],
        "what_missed": (what_missed or "")[:2000],
        "lesson":      (lesson or "")[:2000],
        "model":       model,
    })
