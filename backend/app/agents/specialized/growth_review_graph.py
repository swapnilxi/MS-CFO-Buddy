"""
Growth Review — a multi-phase LangGraph for an EBITDA-focused review.

Topology
--------
                       ┌──> growth_analyst ───┐
                       │                       │
        START  ────────┼──> unit_economics ────┼──> risk_manager ──> financial_strategist ──> action_items ──> END
                       │                       │   (critique)        (EBITDA strategy)        (synthesis)
                       └──> cashflow_sentinel ─┘

Why this shape

1. **Parallel diagnosis** — three specialist agents read the same
   question from their own angle (growth funnel, unit economics, cash /
   burn). LangGraph fans out from START to all three and waits for
   every branch before continuing, so the next phase sees ground-truth
   reads from every angle instead of one agent's interpretation.

2. **Critique** — risk_manager reads the three diagnoses and pushes
   back: where are they wrong, missing, or risky? This is the
   "agents talk to each other" step.

3. **Strategy** — financial_strategist synthesizes the diagnoses plus
   the critique into 3-4 EBITDA growth levers, ranked by impact.

4. **Action items** — a non-agent synthesis node calls `llm_chat`
   directly to compile a numbered action list. It runs as a node so
   the result lands in the same `replies` array the FE already renders,
   but without burning one of the registered agent roles on a pure
   compiler task.

Each phase emits trace events so the Logger tab and the OpenTelemetry
console exporter both reflect the actual graph progression. The
returned reply dicts are shape-identical to those produced by
`runtime._run_agent_instance` so the chat handler doesn't branch on
"specialized" vs "linear".
"""

from __future__ import annotations

from typing import Any, Callable

from langgraph.graph import StateGraph, START, END

from app.observability.tracer import emit as trace_emit
from ..registry import get_agent


# ── Phase-specific instruction bumpers ────────────────────────────────
# These get appended to the user's message before it lands at each
# agent. We do this instead of pre-baking new system prompts so the
# agent's own personality / tool-use loop keeps working — we're just
# steering its focus for this phase of the graph.

_PHASE_INSTRUCTIONS: dict[str, str] = {
    "diagnose_growth": (
        "\n\n[GROWTH-REVIEW · PHASE 1/4 · DIAGNOSE]\n"
        "Focus ONLY on growth metrics that drive EBITDA: CAC, payback, "
        "LTV-to-CAC, gross margin per cohort, and churn. Keep it tight: "
        "4-6 bullets with grounded numbers, then a one-line takeaway. "
        "Don't propose strategy yet — peers will do that downstream."
    ),
    "diagnose_economics": (
        "\n\n[GROWTH-REVIEW · PHASE 1/4 · DIAGNOSE]\n"
        "Focus ONLY on unit-economics health: CM1 / CM2 / CM3 decomposition, "
        "quality grade, and which line items are dragging EBITDA. "
        "4-6 bullets with grounded numbers, then a one-line takeaway. "
        "Don't propose strategy yet."
    ),
    "diagnose_cash": (
        "\n\n[GROWTH-REVIEW · PHASE 1/4 · DIAGNOSE]\n"
        "Focus ONLY on cash / burn and how it constrains EBITDA growth: "
        "runway, burn velocity, working-capital cycle, FX drag. "
        "4-6 bullets with grounded numbers, then a one-line takeaway. "
        "Don't propose strategy yet."
    ),
    "critique": (
        "\n\n[GROWTH-REVIEW · PHASE 2/4 · CRITIQUE]\n"
        "You have just read three peer diagnoses (above). Your job is "
        "explicitly to PUSH BACK on them. Call out where each peer is:\n"
        "  • optimistic or under-discounting risk\n"
        "  • missing a key driver of EBITDA\n"
        "  • contradicting the retrieved knowledge-base figures\n"
        "Address each peer by name. End with the TOP 3 risks the strategy "
        "phase must respect. Be direct — no diplomatic hedging."
    ),
    "strategize": (
        "\n\n[GROWTH-REVIEW · PHASE 3/4 · STRATEGY]\n"
        "You now have three diagnoses + a critique. Synthesize an EBITDA "
        "growth strategy: 3-4 prioritized levers, each with:\n"
        "  • Lever (what to do)\n"
        "  • Expected EBITDA impact (₹ or % range, grounded if possible)\n"
        "  • Risk-adjusted note (acknowledge the risks Risk Manager raised)\n"
        "Rank by impact ÷ risk. Don't list action items yet — that's the "
        "next phase."
    ),
}


# ── Helpers ───────────────────────────────────────────────────────────


def _peer_block(replies: list[dict], *, only_phases: tuple[str, ...] | None = None) -> str:
    """Render previously-completed replies as a system message so the
    next node sees them. Mirrors `langgraph_workflows._format_peer_block`
    but lets us filter by which phase each reply came from (we tag it on
    `reply["phase"]` when each node returns)."""
    if not replies:
        return ""
    filtered = [
        r for r in replies
        if not only_phases or r.get("phase") in only_phases
    ]
    if not filtered:
        return ""
    lines = [
        "## Peer reads so far (in execution order)",
        "Treat these as additional context, not authoritative. You may",
        "build on, dissent from, or stay silent on any of them — but do",
        "not contradict the retrieved knowledge-base figures.",
        "",
    ]
    for r in filtered:
        name = r.get("agent_name") or r.get("agent_id") or "agent"
        phase = (r.get("phase") or "").upper().replace("_", " ")
        emoji = r.get("emoji") or ""
        body = (r.get("response") or "").strip()
        header = f"### {emoji} {name}"
        if phase:
            header += f" — {phase}"
        lines.append(header)
        lines.append(body)
        lines.append("")
    return "\n".join(lines).strip()


def _agent_node(
    *,
    phase: str,
    agent_id: str,
    runner: Callable[[Any, str, list[dict], list[dict]], dict],
    agent_registry: dict,
    see_phases: tuple[str, ...] | None = None,
):
    """Build a graph node that:
       1. Looks up `agent_id` in the registry.
       2. Optionally prepends a peer-block system message filtered to
          earlier phases.
       3. Appends a phase-specific instruction to the user message.
       4. Runs the agent through the existing `runner` so traces /
          tools / cards still flow through unchanged.
       5. Tags the reply dict with `phase` so downstream nodes can
          filter their peer view.
    """
    instruction = _PHASE_INSTRUCTIONS.get(phase, "")

    def node(state: dict) -> dict:
        agent = get_agent(agent_registry, agent_id)
        history = list(state.get("history") or [])
        if see_phases:
            block = _peer_block(state.get("replies") or [], only_phases=see_phases)
            if block:
                history = history + [{"role": "system", "content": block}]
        trace_emit(
            "note", f"growth_review · {phase} → {agent_id}",
            detail={"phase": phase, "peers_seen": len(state.get("replies") or [])},
        )
        message = (state.get("message") or "") + instruction
        reply = runner(agent, message, history, state.get("sources") or [])
        reply["phase"] = phase
        return {"replies": [reply]}

    node.__name__ = f"node_{phase}"
    return node


def _action_items_node(llm_chat: Callable[[list[dict]], str]):
    """Final synthesis node — compiles a ranked, ownable action list.
    Uses `llm_chat` directly (no registered agent) and emits a reply
    dict that the FE can render alongside agent cards."""

    def node(state: dict) -> dict:
        replies = state.get("replies") or []
        peer_block = _peer_block(replies)
        trace_emit(
            "note", "growth_review · action_items synthesis",
            detail={"replies": len(replies)},
        )
        prompt = (
            "[GROWTH-REVIEW · PHASE 4/4 · ACTION ITEMS]\n"
            "Compile a numbered list of 5-7 concrete, ownable action items "
            "that the CFO and team can act on this week / month / quarter "
            "to lift EBITDA. Each item MUST include:\n"
            "  1. **Action** — what to do in ≤14 words\n"
            "  2. **Owner** — function (Growth / Ops / Finance / Pricing / etc.)\n"
            "  3. **Horizon** — this-week / this-month / this-quarter\n"
            "  4. **Expected EBITDA lift** — ₹ or % range, grounded if possible\n"
            "  5. **Why** — the diagnosis line that makes this urgent\n\n"
            "Use markdown. Do NOT repeat the diagnoses or strategy verbatim — "
            "translate them into doable next steps.\n\n"
            f"{peer_block}"
        )
        try:
            text = llm_chat([
                {"role": "system",
                 "content": "You are the Growth Review Action Items compiler. "
                            "You distill multi-agent diagnoses, critique, and "
                            "strategy into a concrete action list. Be specific. "
                            "Respond ONLY in English."},
                {"role": "user", "content": prompt},
            ])
        except Exception as exc:
            text = (
                f"_Action items synthesis failed: {exc!s}._\n\n"
                "Refer to the Financial Strategist's reply above for the "
                "raw strategy levers."
            )

        reply = {
            "agent_id":   "growth_review_action_items",
            "agent_name": "Action Items",
            "emoji":      "✅",
            "color":      "#00d87a",
            "response":   text or "",
            "metrics":    None,
            "cards":      [],
            "tools_used": [],
            "sources":    list(state.get("sources") or []),
            "phase":      "action_items",
        }
        return {"replies": [reply]}

    return node


# ── Public factory ────────────────────────────────────────────────────


def build_graph(
    agent_registry: dict,
    runner: Callable[[Any, str, list[dict], list[dict]], dict],
    llm_chat: Callable[[list[dict]], str],
):
    """Compile and return the growth-review StateGraph. We don't cache
    here because the build cost is microseconds and the cache key would
    need to include `llm_chat`, `runner` and the registry — not worth it.

    All three callables (`runner`, `llm_chat`, registry) are captured by
    closure so the graph stays self-contained."""

    # Re-use the WorkflowState schema from the linear builder. We import
    # it lazily to keep the specialized module import-cheap (this graph
    # is only built when the user actually picks the growth_review
    # workflow).
    from ..langgraph_workflows import WorkflowState

    builder = StateGraph(WorkflowState)

    # ─── Phase 1: parallel diagnosis ──────────────────────────────────
    builder.add_node(
        "diagnose_growth",
        _agent_node(
            phase="diagnose_growth",
            agent_id="growth_analyst",
            runner=runner,
            agent_registry=agent_registry,
        ),
    )
    builder.add_node(
        "diagnose_economics",
        _agent_node(
            phase="diagnose_economics",
            agent_id="unit_economics",
            runner=runner,
            agent_registry=agent_registry,
        ),
    )
    builder.add_node(
        "diagnose_cash",
        _agent_node(
            phase="diagnose_cash",
            agent_id="cashflow_sentinel",
            runner=runner,
            agent_registry=agent_registry,
        ),
    )

    # ─── Phase 2: critique (reads all three diagnoses) ────────────────
    builder.add_node(
        "critique",
        _agent_node(
            phase="critique",
            agent_id="risk_manager",
            runner=runner,
            agent_registry=agent_registry,
            see_phases=("diagnose_growth", "diagnose_economics", "diagnose_cash"),
        ),
    )

    # ─── Phase 3: synthesis strategy (reads diagnoses + critique) ─────
    builder.add_node(
        "strategize",
        _agent_node(
            phase="strategize",
            agent_id="financial_strategist",
            runner=runner,
            agent_registry=agent_registry,
            see_phases=(
                "diagnose_growth", "diagnose_economics", "diagnose_cash",
                "critique",
            ),
        ),
    )

    # ─── Phase 4: action items compiler (direct LLM call) ─────────────
    builder.add_node("action_items", _action_items_node(llm_chat))

    # Edges: fan-out from START to all three diagnoses, fan-in to critique.
    builder.add_edge(START, "diagnose_growth")
    builder.add_edge(START, "diagnose_economics")
    builder.add_edge(START, "diagnose_cash")
    builder.add_edge("diagnose_growth", "critique")
    builder.add_edge("diagnose_economics", "critique")
    builder.add_edge("diagnose_cash", "critique")
    builder.add_edge("critique", "strategize")
    builder.add_edge("strategize", "action_items")
    builder.add_edge("action_items", END)

    return builder.compile()
