"""
AI Finance Agent — the default CFO co-pilot.

This is the "router" agent: it inspects intent and delegates to the right
specialist tool (cash, growth, unit economics, ops). It is the fallback
when the user hasn't picked a specific agent in the UI.
"""

from __future__ import annotations

from ..runtime import AgentCard, AgentMeta, BaseAgent, ToolResult
from app.tools.runway import compute_burn_and_runway
from .._shared.utils import (
    extract_metric_label,
    extract_number_series,
    extract_percentage,
    format_inr,
    match_any,
)
from app.tools.cv_engine import get_cv_operational_signals
from app.tools.discount_impact_analysis import discount_impact_analysis
from app.tools.qoq_growth import qoq_growth
from app.tools.unit_economics_quality import calculate_unit_economics
from app.tools.growth_metrics import calculate_growth_metrics
from app.tools.rag_search import search_knowledge_base
from app.tools.neon_mcp import neon_list_tools, neon_describe_schema, neon_run_sql
from .prompts import SYSTEM_PROMPT


META = AgentMeta(
    id="ai_finance_agent",
    name="AI Finance Agent",
    emoji="🤖",
    color="#00e0b8",
    role="Default CFO co-pilot",
    one_liner="The everyday CFO chat — fast answers, charts auto-refresh.",
    tags=["default", "general", "chat"],
)


INTENT_KEYWORDS = {
    "cash":     ["cash", "runway", "burn", "months left", "afford"],
    "unit":     ["unit economics", "cm1", "cm2", "cm3", "margin", "profit per order"],
    "growth":   ["growth", "cac", "ltv", "payback", "churn", "retention"],
    "discount": ["discount", "promo", "coupon", "% off", "off "],
    "ops":      ["operations", "fulfillment", "zone", "delay", "packing"],
    "qoq":      [
        "qoq", "q-o-q", "quarter over quarter", "quarter-over-quarter",
        "quarterly growth", "growth %", "growth percent", "growth rate",
        "sequential growth", "quarter on quarter", "compare quarters",
    ],
}


class AIFinanceAgent(BaseAgent):
    meta = META
    system_prompt = SYSTEM_PROMPT
    tools = {
        "cash_pulse":      compute_burn_and_runway,
        "unit_economics":  calculate_unit_economics,
        "growth_metrics":  calculate_growth_metrics,
        "discount_impact": discount_impact_analysis,
        "ops_signals":     get_cv_operational_signals,
        "qoq_growth":      qoq_growth,
        # RAG retrieval — available for agents that opt to call it from
        # plan(). The /chat endpoint also auto-prefetches once per turn,
        # so most flows don't need to call this explicitly.
        "search_knowledge_base": search_knowledge_base,
        # Live Neon MCP access — discover what's there, describe schemas,
        # run a SELECT. plan() doesn't invoke these by default; agents
        # call them when they need fresh database state instead of the
        # cached pgvector snapshot. Safety in tools/neon_mcp.py.
        "neon_list_tools":      neon_list_tools,
        "neon_describe_schema": neon_describe_schema,
        "neon_run_sql":         neon_run_sql,
    }

    def _intent(self, message: str) -> set[str]:
        hits = set()
        for intent, words in INTENT_KEYWORDS.items():
            if match_any(message, words):
                hits.add(intent)
        return hits

    def plan(self, message: str, history: list[dict], context: dict) -> list[tuple[str, dict]]:
        hits = self._intent(message)
        # Ground every turn in retrieved Microsoft documents first. Intent-
        # driven tools (unit econ, discount what-if, ops, QoQ) layer on
        # top. We deliberately do NOT call `cash_pulse` here — its data
        # source is the hardcoded sample dataset (not Microsoft), so showing
        # it as a "live KPI" was misleading. Real numbers come from the
        # RAG-retrieved context the agent narrates over.
        plan: list[tuple[str, dict]] = [
            ("search_knowledge_base", {"query": message, "top_k": 5}),
        ]

        if "unit" in hits or "discount" in hits:
            plan.append(("unit_economics", {}))
        if "growth" in hits:
            # Default growth metrics for Microsoft
            plan.append(("growth_metrics", {
                "aov": 520, "cogs": 180, "avg_orders_per_month": 3.4,
                "monthly_churn_pct": 3.1, "total_marketing_spend": 800000,
                "new_customers_acquired": 1900
            }))
        if "discount" in hits:
            pct = extract_percentage(message) or 15.0
            plan.append(("discount_impact", {"new_discount_pct": float(pct)}))
        if "ops" in hits:
            plan.append(("ops_signals", {}))
        if "qoq" in hits:
            # Pull every number out of the user message and hand the
            # sequence to the QoQ tool. The tool itself reports an error
            # in its JSON when fewer than 2 numbers parse, so the agent
            # narrative can ask a clarifying question instead of guessing.
            series = extract_number_series(message)
            metric = extract_metric_label(message) or "value"
            plan.append((
                "qoq_growth",
                {
                    "numbers":     ",".join(str(n) for n in series),
                    "metric_name": metric,
                },
            ))

        return plan

    def build_cards(self, tool_results: list[ToolResult]) -> list[AgentCard]:
        cards: list[AgentCard] = []

        for r in tool_results:
            if not r.ok:
                continue

            if r.tool == "unit_economics":
                d = r.data or {}
                if d.get("stack_data"):
                    cards.append(AgentCard(
                        kind="unit-stack", title="MARGIN WATERFALL (AVG)",
                        payload=d.get("stack_data"), accent="#00B14F",
                    ))
                cards.append(AgentCard(
                    kind="kpi", title="UNIT ECONOMICS",
                    payload={"items": [
                        {"label": "Orders",       "value": d.get("total_orders_analyzed", "—")},
                        {"label": "CM2-positive", "value": d.get("cm2_positive_orders", "—")},
                        {"label": "Avg CM2",      "value": f"₹{d.get('average_CM2','—')}"},
                        {"label": "Health",       "value": d.get("overall_health", "—")},
                    ]},
                    accent=self.meta.color,
                ))

            elif r.tool == "growth_metrics":
                d = r.data or {}
                if d.get("payback_projection"):
                    cards.append(AgentCard(
                        kind="forecast", title="PAYBACK CURVE · 24 MO",
                        payload={"points": d.get("payback_projection"), "unit": "mo"},
                        accent="#00B14F",
                    ))
                if d.get("growth_projection"):
                    cards.append(AgentCard(
                        kind="forecast", title="COHORT RETENTION FORECAST",
                        payload={"points": d.get("growth_projection"), "unit": "mo"},
                        accent="#1a6ee8",
                    ))

            elif r.tool == "discount_impact":
                d = r.data or {}
                cards.append(AgentCard(
                    kind="discount-impact",
                    title=f"DISCOUNT WHAT-IF · {d.get('scenario','')}",
                    payload={
                        "scenario":     d.get("scenario"),
                        "viable":       d.get("still_cm2_positive"),
                        "not_viable":   d.get("gone_cm2_negative"),
                        "total":        d.get("total_orders"),
                        "avg_new_cm2":  d.get("average_new_CM2"),
                        "recommendation": d.get("recommendation"),
                        "rows":         d.get("order_breakdown", []),
                    },
                    accent=self.meta.color,
                ))

            elif r.tool == "ops_signals":
                d = r.data or {}
                cards.append(AgentCard(
                    kind="ops", title=f"OPERATIONS · {d.get('status','')}",
                    payload={
                        "status":    d.get("status"),
                        "label":     d.get("label"),
                        "avg_delay": d.get("avg_delay_minutes"),
                        "avg_cost":  d.get("avg_extra_cost"),
                        "message":   d.get("message"),
                        "zones":     d.get("zone_breakdown", []),
                    },
                    accent=self.meta.color,
                ))

            elif r.tool == "qoq_growth":
                d = r.data or {}
                # If the tool couldn't parse 2+ numbers, surface that as
                # a single-line "summary" KPI so the UI shows the error
                # plainly instead of an empty card.
                if d.get("error"):
                    cards.append(AgentCard(
                        kind="summary",
                        title=f"QoQ GROWTH · {d.get('metric','value').upper()}",
                        payload={"lines": [d["error"]]},
                        accent=self.meta.color,
                    ))
                else:
                    latest = d.get("latest") or {}
                    pct    = latest.get("qoq_pct")
                    pct_s  = (f"{pct:+.2f}%" if isinstance(pct, (int, float))
                              else "n/a")
                    items  = [
                        {"label": "Metric",        "value": d.get("metric", "value")},
                        {"label": "Latest QoQ",    "value": pct_s,
                         "status": (latest.get("direction") or "").upper()},
                        {"label": "Previous",      "value": str(latest.get("previous", "—"))},
                        {"label": "Current",       "value": str(latest.get("current", "—"))},
                        {"label": "Quarters used", "value": str(len(d.get("values", [])))},
                    ]
                    cards.append(AgentCard(
                        kind="kpi",
                        title=f"QoQ GROWTH · {d.get('metric','value').upper()}",
                        payload={"items": items},
                        accent=self.meta.color,
                    ))

        return cards

    def derive_metrics(self, tool_results, default_metrics):
        # No deterministic source for live cash/burn now that cash_pulse
        # is gone — the LLM's <metrics> block (grounded in RAG context)
        # is the authoritative override path. Falling back to defaults
        # is safe: the UI handles `None`/missing arrays cleanly.
        return default_metrics


def build(llm_fn):
    return AIFinanceAgent(llm_fn)
