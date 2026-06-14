"""
Per-request guardrail decision channel.

The chat handler kicks off a turn, then `llm_chat()` (possibly invoked
several times — primary path, sub-agents, etc.) writes a "decision"
record into a contextvars-backed slot whenever a guardrail fires. After
the LLM call returns, the chat handler reads the slot via
`take_last_decision()` so it can attach the guardrail metadata to the
JSON response sent to the frontend.

Why contextvars: FastAPI runs request handlers in async tasks; threadlocals
would leak across requests, contextvars are the right primitive.
"""

from __future__ import annotations

from contextvars import ContextVar
from typing import Optional

_slot: ContextVar[Optional[dict]] = ContextVar("cfobuddy_guardrail_decision",
                                               default=None)


def record_decision(decision: dict) -> None:
    """Store the most recent guardrail decision for this request."""
    _slot.set(decision)


def take_last_decision() -> Optional[dict]:
    """Read and clear the slot. The /chat handler uses this so the
    record is consumed once per response."""
    value = _slot.get()
    _slot.set(None)
    return value


def peek_last_decision() -> Optional[dict]:
    """Read without clearing."""
    return _slot.get()


def clear_decision() -> None:
    _slot.set(None)
