"""
Reusable QoQ growth wiring.

Every CFO Buddy agent that could plausibly get a "quarter-over-quarter"
question — Growth Analyst, Cashflow Sentinel, Risk Manager, Unit
Economics, Capital Allocator, AI Finance, Financial Strategist — used
to either silently drop the request or require its own copy of the
intent-keywords / number-extraction / card-building plumbing.

This module centralises that surface so every agent only has to:

    tools = {..., "qoq_growth": qoq_growth}

    def plan(...):
        plan = [...]
        plan += try_plan_qoq(message)
        return plan

    def build_cards(...):
        cards = [...]
        card = build_qoq_card(tool_results, self.meta.color)
        if card: cards.append(card)
        return cards

Keeping it small + side-effect-free so agents stay easy to read.
"""

from __future__ import annotations

from ..runtime import AgentCard, ToolResult
from .utils import (
    extract_metric_label,
    extract_number_series,
    match_any,
)


# Surface-level keyword set that triggers a QoQ tool call. Kept here so
# adding a new phrase (e.g. "growth qoq") only requires editing one
# file, not seven agents.
QOQ_KEYWORDS: list[str] = [
    "qoq", "q-o-q", "quarter over quarter", "quarter-over-quarter",
    "quarterly growth", "growth %", "growth percent", "growth rate",
    "sequential growth", "quarter on quarter", "compare quarters",
]


def is_qoq_intent(message: str) -> bool:
    """Cheap intent check — true if the message contains any QoQ phrase."""
    return match_any(message, QOQ_KEYWORDS)


def try_plan_qoq(message: str) -> list[tuple[str, dict]]:
    """Return a single-element plan step for `qoq_growth` if the message
    asks for QoQ, else an empty list. The tool itself reports an error
    in its JSON output when fewer than two numbers parse — the agent
    narrative is then expected to ask a clarifying question, so we
    deliberately plan the call even when the series is empty / short.
    That way the user sees a "need 2+ numbers" message instead of
    silent nothing."""
    if not is_qoq_intent(message):
        return []
    series = extract_number_series(message)
    metric = extract_metric_label(message) or "value"
    return [(
        "qoq_growth",
        {
            "numbers":     ",".join(str(n) for n in series),
            "metric_name": metric,
        },
    )]


def build_qoq_card(
    tool_results: list[ToolResult],
    accent: str | None,
) -> AgentCard | None:
    """Project the first successful `qoq_growth` ToolResult into the
    standard KPI / summary card. Returns None when the tool wasn't run
    this turn, or when its single ok ToolResult is missing."""
    qoq = next((r for r in tool_results if r.tool == "qoq_growth" and r.ok), None)
    if qoq is None:
        return None

    d = qoq.data or {}
    metric_upper = str(d.get("metric", "value")).upper()
    if d.get("error"):
        return AgentCard(
            kind="summary",
            title=f"QoQ GROWTH · {metric_upper}",
            payload={"lines": [d["error"]]},
            accent=accent,
        )

    latest = d.get("latest") or {}
    pct = latest.get("qoq_pct")
    pct_s = f"{pct:+.2f}%" if isinstance(pct, (int, float)) else "n/a"
    return AgentCard(
        kind="kpi",
        title=f"QoQ GROWTH · {metric_upper}",
        payload={"items": [
            {"label": "Metric",        "value": d.get("metric", "value")},
            {"label": "Latest QoQ",    "value": pct_s,
             "status": (latest.get("direction") or "").upper()},
            {"label": "Previous",      "value": str(latest.get("previous", "—"))},
            {"label": "Current",       "value": str(latest.get("current", "—"))},
            {"label": "Quarters used", "value": str(len(d.get("values", [])))},
        ]},
        accent=accent,
    )
