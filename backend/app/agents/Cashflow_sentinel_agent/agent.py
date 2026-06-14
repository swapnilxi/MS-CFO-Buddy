"""Cashflow Sentinel — real-time cash + runway watcher."""

from __future__ import annotations

from ..runtime import AgentCard, AgentMeta, BaseAgent, ToolResult
from app.tools.runway import compute_burn_and_runway, cash_forecast
from app.tools.risk_and_stress import compute_tripwires
from .._shared.utils import extract_amount_inr, extract_number, format_inr, match_any
from .._shared.qoq_helper import build_qoq_card, try_plan_qoq
from app.tools.qoq_growth import qoq_growth
from .prompts import SYSTEM_PROMPT


META = AgentMeta(
    id="cashflow_sentinel",
    name="Cashflow Sentinel",
    emoji="💧",
    color="#1a6ee8",
    role="Real-time cash watch",
    one_liner="Watches cash, burn and runway by the day and flags tripwires.",
    tags=["cash", "burn", "runway", "alerts"],
)


class CashflowSentinelAgent(BaseAgent):
    meta = META
    system_prompt = SYSTEM_PROMPT
    tools = {
        "cash_pulse":      compute_burn_and_runway,
        "cash_forecast":   cash_forecast,
        "tripwires":       compute_tripwires,
        "qoq_growth":      qoq_growth,
    }

    def plan(self, message: str, history: list[dict], context: dict) -> list[tuple[str, dict]]:
        # Tripwires only. We removed cash_pulse (and the payment-impact
        # forecast that depended on it) because their numbers came from
        # the hardcoded sample dataset, not real Microsoft data. Reinstate
        # once a live cash feed lands.
        plan: list[tuple[str, dict]] = [("tripwires", {})]

        if match_any(message, ["forecast", "project", "next month", "next 30", "next 60", "next 90", "days"]):
            days = 90
            n = extract_number(message)
            if n and 7 <= n <= 365:
                days = int(n)
            plan.append(("cash_forecast", {"days": days}))

        plan += try_plan_qoq(message)
        return plan

    def build_cards(self, tool_results: list[ToolResult]) -> list[AgentCard]:
        cards: list[AgentCard] = []

        for r in tool_results:
            if r.tool == "cash_forecast" and r.ok:
                d = r.data or {}
                title = "90-DAY FORECAST"
                if "cash" in r.args:
                    title = f"FORECAST AFTER {format_inr(d.get('cash_today',0))} CASH (post-payment)"
                cards.append(AgentCard(
                    kind="forecast", title=title,
                    payload={"points": d.get("points", []),
                             "monthly_burn": d.get("monthly_burn"),
                             "cash_today":   d.get("cash_today")},
                    accent=self.meta.color,
                ))

        tripwires = next((r for r in tool_results if r.tool == "tripwires" and r.ok), None)
        if tripwires:
            cards.append(AgentCard(
                kind="tripwires", title="TRIPWIRES",
                payload={"items": (tripwires.data or {}).get("items", [])},
                accent=self.meta.color,
            ))

        qoq_card = build_qoq_card(tool_results, self.meta.color)
        if qoq_card:
            cards.append(qoq_card)
        return cards

    def derive_metrics(self, tool_results, default_metrics):
        # Without cash_pulse there's no deterministic cash/burn source.
        # The LLM's <metrics> block (grounded in RAG context) overrides
        # these defaults at the runtime level.
        return default_metrics


def build(llm_fn):
    return CashflowSentinelAgent(llm_fn)
