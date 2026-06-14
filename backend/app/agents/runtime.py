"""
Agent runtime — the shared contract every CFO Buddy agent obeys.

Design:
    1. The user message comes in.
    2. `BaseAgent.plan(message, context)` returns a deterministic list of
       (tool_name, args) — no LLM is used to choose tools, so the path is
       reproducible and testable.
    3. Each planned tool is executed via `_safe_call` and wrapped in a
       `ToolResult` (never raises).
    4. Tool outputs are stitched into an enriched system prompt and the
       LLM is asked to produce the human-facing narrative.
    5. `build_cards(tool_results)` translates raw tool JSON into typed
       `AgentCard`s the UI can render natively (no markdown parsing).
    6. `derive_metrics(tool_results)` returns the 6-key `<metrics>` block
       that drives the dashboard charts.
"""

from __future__ import annotations

import json
import logging
import re
import time
from dataclasses import dataclass, field, asdict
from typing import Any, Callable, Optional

from app.observability.tracer import emit, record_agent, span

log = logging.getLogger("cfobuddy.agent")


# Inline-chart contract — appended to every agent's system prompt by
# `_compose_system`. The frontend's Markdown renderer intercepts ```chart
# fences and feeds the JSON into a Recharts component, so the chart
# renders inline directly below the agent's text bubble.
CHART_CONTRACT = """
## Inline charts (optional)
When a visual would make the answer clearer (trend over time, comparison
across categories, share of a whole), emit ONE ```chart fenced JSON block
*after* your text. The UI parses it and draws the chart below your reply.

Schema:
```chart
{
  "type": "line" | "bar" | "area" | "pie",
  "title": "Short chart title",
  "x": ["Jan","Feb","Mar","Apr","May","Jun"],
  "series": [
    {"name": "Revenue", "data": [120, 135, 142, 150, 161, 175]},
    {"name": "Cost",    "data": [100, 110, 118, 122, 130, 138]}
  ],
  "yLabel": "₹ Cr",
  "stacked": false
}
```

Rules:
- Use real numbers from tool outputs or context. NEVER invent values.
- If a required value (a series, a time range, a comparison axis) is
  missing, ASK ONE clarifying question and DO NOT emit a chart block.
- `x` and every series `data` array must be the same length.
- `pie` charts ignore `x` and use one series — each entry in `data` pairs
  with the same-index entry in `series[0].labels` (or `x` if labels absent).
- Emit at most ONE chart block per reply. Keep it small (≤ 12 points).
- Skip the chart entirely for conceptual / qualitative questions.
""".strip()


# =========================================================
# Shared dataclasses
# =========================================================

@dataclass
class AgentMeta:
    id: str
    name: str
    emoji: str
    color: str
    role: str
    one_liner: str
    tags: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class ToolResult:
    """A single tool invocation — never raises; failures stored in `error`."""
    tool: str
    args: dict
    ok: bool
    data: Optional[dict] = None
    error: Optional[str] = None
    duration_ms: int = 0

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class AgentCard:
    """
    A structured payload the UI renders without parsing markdown.

    Recognised `kind` values (UI knows how to render each):
        - "kpi"            : { items: [{label,value,delta?,status?}] }
        - "cm-stack"       : { aov, discount, cogs, cm1, delivery, fee, cm2, overhead, cm3 }
        - "scenarios"      : { rows: [{label, runway_mo, end_cash, burn, note}] }
        - "allocation"     : { rows: [{category, current_pct, proposed_pct, amount, reason}] }
        - "risks"          : { items: [{name, severity, likelihood, impact, mitigation}] }
        - "tripwires"      : { items: [{condition, action}] }
        - "forecast"       : { points: [{day, optimistic, base, pessimistic}] }
        - "discount-impact": { scenario, viable, not_viable, avg_new_cm2, rows }
        - "growth"         : { cac, ltv, ratio, payback_mo, gross_margin_pct, health }
        - "ops"            : { status, label, avg_delay, avg_cost, zones }
        - "summary"        : { lines: [str, ...] }    # fallback bullet list
    """
    kind: str
    title: str
    payload: dict
    accent: Optional[str] = None  # CSS color override; defaults to the agent color

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class AgentReply:
    text: str                                  # human-facing narrative (from LLM)
    metrics: Optional[dict] = None             # 6-key <metrics> for the dashboard
    cards: list[AgentCard] = field(default_factory=list)
    tools_used: list[ToolResult] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "text": self.text,
            "metrics": self.metrics,
            "cards": [c.to_dict() for c in self.cards],
            "tools_used": [t.to_dict() for t in self.tools_used],
        }


# =========================================================
# Tool call helpers
# =========================================================

def _safe_call(
    tool_fn: Callable,
    tool_name: str,
    args: dict,
    agent_id: str | None = None,
) -> ToolResult:
    """
    Invoke a tool, swallow exceptions, and normalise the return into a dict.

    Handles:
      - langchain `@tool` wrappers (have `.func` attribute)
      - tools that return JSON strings
      - tools that return dicts
      - missing-arg / wrong-type errors

    Also emits a single `tool_call` trace event when a trace is active —
    `agent_id` becomes the event's `parent` so the Logger UI can nest
    tool calls under the agent that invoked them.
    """
    fn = getattr(tool_fn, "func", tool_fn)
    
    # User requested explicit print for debugging
    print(f"\n[TOOL CALLED] -> {tool_name}")
    print(f"[TOOL ARGS]   -> {_summarize(args)}\n")
    
    emit("tool_start", tool_name, detail={"args": _summarize(args)}, parent=agent_id)
    
    started = time.monotonic()
    try:
        raw = fn(**args) if args else fn()
        data: Any = raw
        if isinstance(raw, str):
            try:
                data = json.loads(raw)
            except json.JSONDecodeError:
                data = {"text": raw}
        if not isinstance(data, (dict, list)):
            data = {"value": data}
        duration_ms = int((time.monotonic() - started) * 1000)
        emit(
            "tool_call", tool_name,
            detail={"args": _summarize(args), "ok": True},
            duration_ms=duration_ms, ok=True, parent=agent_id,
        )
        return ToolResult(
            tool=tool_name,
            args=args,
            ok=True,
            data=data if isinstance(data, dict) else {"items": data},
            duration_ms=duration_ms,
        )
    except Exception as exc:  # pragma: no cover — surfaced to the user
        log.exception("tool %s failed", tool_name)
        duration_ms = int((time.monotonic() - started) * 1000)
        err = f"{exc.__class__.__name__}: {exc}"
        emit(
            "tool_call", tool_name,
            detail={"args": _summarize(args), "ok": False, "error": err},
            duration_ms=duration_ms, ok=False, parent=agent_id,
        )
        return ToolResult(
            tool=tool_name,
            args=args,
            ok=False,
            error=err,
            duration_ms=duration_ms,
        )


def _summarize(args: dict) -> dict:
    """Trim large string values in tool args so the trace JSON stays
    readable in the Logger UI. We don't need full prompts on screen — a
    head-of-string is enough to identify the call."""
    if not isinstance(args, dict):
        return {"value": str(args)[:120]}
    out: dict = {}
    for k, v in args.items():
        if isinstance(v, str) and len(v) > 120:
            out[k] = v[:117] + "…"
        else:
            out[k] = v
    return out


def extract_metrics_block(text: str) -> tuple[str, Optional[dict]]:
    """Strip and parse a `<metrics>{...}</metrics>` block off an LLM response."""
    match = re.search(r"<metrics>\s*([\s\S]*?)\s*</metrics>", text)
    if not match:
        return text, None
    try:
        metrics = json.loads(match.group(1))
    except json.JSONDecodeError:
        metrics = None
    cleaned = re.sub(r"<metrics>[\s\S]*?</metrics>", "", text).strip()
    return cleaned, metrics


# =========================================================
# BaseAgent
# =========================================================

class BaseAgent:
    """
    Subclasses provide:
      - `meta`           : AgentMeta
      - `system_prompt`  : str
      - `tools`          : dict[str, Callable]  (name -> python function)
      - `plan(...)`      : list[(tool_name, args_dict)]
      - `build_cards(...)`: list[AgentCard]
    """

    meta: AgentMeta
    system_prompt: str
    # `Any` so subclasses can mix plain callables and langchain @tool objects
    # (which are BaseTool, not Callable). _safe_call peels `.func` off either.
    tools: dict[str, Any] = {}

    def __init__(self, llm_fn: Callable[[list[dict]], str]):
        self.llm = llm_fn

    # ---- planner / cards (defaults; override in subclasses) ----

    def plan(self, message: str, history: list[dict], context: dict) -> list[tuple[str, dict]]:
        return []

    def build_cards(self, tool_results: list[ToolResult]) -> list[AgentCard]:
        return []

    def derive_metrics(
        self, tool_results: list[ToolResult], default_metrics: dict
    ) -> dict:
        # Each agent can override to update one specific array.
        return default_metrics

    # ---- the public entry point ----

    def respond(
        self,
        message: str,
        history: Optional[list[dict]] = None,
        context: Optional[dict] = None,
    ) -> AgentReply:
        ctx = context or {}
        agent_id = self.meta.id

        # Trace: this agent participated in the turn.
        record_agent(agent_id)
        agent_started = time.monotonic()
        emit(
            "agent_start", self.meta.name,
            detail={"agent_id": agent_id, "role": self.meta.role},
            parent=agent_id,
        )

        # 1. plan → 2. execute tools
        planned = self.plan(message, history or [], ctx)
        emit(
            "agent_plan", f"plan: {len(planned)} tool(s)",
            detail={"tools": [name for name, _ in planned]},
            parent=agent_id,
        )
        tool_results: list[ToolResult] = []
        for name, args in planned:
            fn = self.tools.get(name)
            if fn is None:
                emit(
                    "tool_call", name,
                    detail={"ok": False, "error": "unknown tool"},
                    ok=False, parent=agent_id,
                )
                tool_results.append(
                    ToolResult(tool=name, args=args, ok=False,
                               error=f"Unknown tool: {name}")
                )
                continue
            tool_results.append(_safe_call(fn, name, args, agent_id=agent_id))

        # 3. compose system prompt with tool outputs as ground truth
        sys_text = self._compose_system(ctx, tool_results)
        messages: list[dict] = [{"role": "system", "content": sys_text}]
        if history:
            messages.extend(history)
        messages.append({"role": "user", "content": message})

        # 4. LLM narrative (best-effort — fall back to a deterministic summary)
        try:
            with span(
                "llm_start", "llm_end", "LLM call",
                detail={"messages": len(messages)}, parent=agent_id,
            ) as llm_detail:
                raw = self.llm(messages)
                llm_detail["output_chars"] = len(raw or "")
        except Exception as exc:
            log.exception("LLM call failed for %s", agent_id)
            raw = self._fallback_narrative(tool_results, exc)

        text, metrics_from_llm = extract_metrics_block(raw)

        # 5. metrics — prefer the deterministic version derived from tools
        default_metrics = ctx.get("default_metrics") or _DEFAULT_METRICS_BLOCK
        metrics = self.derive_metrics(tool_results, default_metrics)
        if metrics_from_llm:
            metrics = {**metrics, **metrics_from_llm}

        # 6. cards
        cards = self.build_cards(tool_results)

        agent_duration_ms = int((time.monotonic() - agent_started) * 1000)
        emit(
            "agent_end", self.meta.name,
            detail={
                "agent_id": agent_id,
                "tools_used": [r.tool for r in tool_results],
                "tools_ok":   sum(1 for r in tool_results if r.ok),
                "tools_failed": sum(1 for r in tool_results if not r.ok),
                "cards": len(cards),
                "has_metrics": metrics is not None,
            },
            duration_ms=agent_duration_ms, ok=True, parent=agent_id,
        )

        return AgentReply(
            text=text,
            metrics=metrics,
            cards=cards,
            tools_used=tool_results,
        )

    # ---- internals ----

    def _compose_system(self, context: dict, tool_results: list[ToolResult]) -> str:
        parts = [self.system_prompt, CHART_CONTRACT]
        if context:
            ctx_lines = [f"- {k}: {v}" for k, v in context.items() if k != "default_metrics"]
            if ctx_lines:
                parts.append("## Current Business Context\n" + "\n".join(ctx_lines))
        if tool_results:
            tool_dump = "\n\n".join(
                f"### {r.tool}({json.dumps(r.args)})\n"
                + (json.dumps(r.data, indent=2) if r.ok else f"ERROR: {r.error}")
                for r in tool_results
            )
            parts.append(
                "## Tool Outputs (authoritative — use these numbers verbatim)\n"
                + tool_dump
            )
        return "\n\n".join(parts)

    def _fallback_narrative(
        self, tool_results: list[ToolResult], exc: Exception
    ) -> str:
        """If the LLM is down, still return something useful from the tools."""
        if not tool_results:
            return f"(LLM unavailable: {exc}) — no tool data to summarise."
        lines = [f"(LLM unavailable — falling back to raw tool output)"]
        for r in tool_results:
            if r.ok:
                lines.append(f"### {r.tool}")
                lines.append("```json")
                lines.append(json.dumps(r.data, indent=2))
                lines.append("```")
            else:
                lines.append(f"### {r.tool} — error: {r.error}")
        return "\n".join(lines)


# Default <metrics> block when no historical data is provided.
_DEFAULT_METRICS_BLOCK = {
    "months":  ["Jan", "Feb", "Mar", "Apr", "May", "Jun"],
    "margin":  [65.0, 66.2, 67.1, 67.8, 68.0, 68.4],
    "churn":   [2.7, 2.9, 2.8, 3.0, 2.9, 3.1],
    "net_ltv": [3200, 3350, 3500, 3600, 3630, 3840],
    "cash":    [5800, 5500, 5200, 4900, 4600, 4300],
    "burn":    [300, 310, 320, 330, 340, 350],
}
