"""Financial Strategist — long-horizon scenario planner.

The strategist operates RAG-first: every turn pulls fresh Microsoft context
from the knowledge base, then layers deterministic financial tools
(scenarios, risk scan, capital allocation, stress tests, QoQ, …) on
top, then asks the LLM to write a CEO-view + CFO-view strategy brief.
"""

from __future__ import annotations

from ..runtime import AgentCard, AgentMeta, BaseAgent, ToolResult
from app.tools.budget_allocator import allocate_budget
from app.tools.runway import cash_forecast, compute_burn_and_runway
from app.tools.risk_and_stress import compute_tripwires, risk_scan, stress_test
from app.tools.scenarios import scenario_model
from .._shared.utils import (
    extract_amount_inr,
    extract_metric_label,
    extract_number,
    extract_number_series,
    extract_percentage,
    format_inr,
    format_months,
    match_any,
)
from app.tools.discount_impact_analysis import discount_impact_analysis
from app.tools.qoq_growth import qoq_growth
from app.tools.rag_search import search_knowledge_base
from app.tools.unit_economics_quality import calculate_unit_economics
from .prompts import SYSTEM_PROMPT


META = AgentMeta(
    id="financial_strategist",
    name="Financial Strategist",
    emoji="🧭",
    color="#2d88ff",
    role="Long-term planner",
    one_liner="Maps multi-quarter scenarios for runway, fundraising, and vertical bets.",
    tags=["strategy", "scenarios", "fundraising"],
)


# Intent keyword sets — each maps to one or more tools the planner can
# layer on top of the always-on RAG + scenario_model pair. Order matters
# only for readability; the planner unions matches across intents.
INTENT_KEYWORDS = {
    "runway":   ["runway", "months left", "cash out", "how long can we survive"],
    "risk":     ["risk", "exposure", "concentration", "threat", "downside"],
    "alloc":    ["allocate", "allocation", "budget split", "budget", "where to spend",
                 "capital allocation", "spend mix"],
    "stress":   ["stress test", "shock", "what if churn", "what if burn",
                 "what if cac", "what if aov", "downside scenario"],
    "discount": ["discount", "promo", "coupon", "% off", "off "],
    "unit":     ["unit economics", "cm1", "cm2", "cm3", "margin", "profit per order",
                 "ltv:cac", "ltv cac"],
    "qoq":      ["qoq", "q-o-q", "quarter over quarter", "quarter-over-quarter",
                 "quarterly growth", "growth %", "growth percent", "growth rate",
                 "sequential growth", "quarter on quarter", "compare quarters"],
    "tripwire": ["tripwire", "guardrail", "covenant", "alert", "trigger"],
    "forecast": ["forecast", "30 day", "60 day", "90 day", "projection", "project"],
}


_STRESS_METRICS = {
    "churn":    ["churn", "retention"],
    "cac":      ["cac", "acquisition cost"],
    "burn":     ["burn", "monthly burn"],
    "aov":      ["aov", "average order value", "basket size"],
    "discount": ["discount", "promo"],
}


def _detect_stress_metric(message: str) -> str | None:
    for metric, kws in _STRESS_METRICS.items():
        if match_any(message, kws):
            return metric
    return None


class FinancialStrategistAgent(BaseAgent):
    meta = META
    system_prompt = SYSTEM_PROMPT
    tools = {
        # RAG retrieval — always on. Grounds the whole turn in Microsoft
        # filings / earnings / CFO commentary.
        "search_knowledge_base": search_knowledge_base,

        # Cash & runway primitives
        "cash_pulse":      compute_burn_and_runway,
        "cash_forecast":   cash_forecast,
        "scenario_model":  scenario_model,
        "compute_tripwires": compute_tripwires,

        # Risk & capital
        "risk_scan":       risk_scan,
        "allocate_budget": allocate_budget,
        "stress_test":     stress_test,

        # Unit economics & growth levers
        "unit_economics":  calculate_unit_economics,
        "discount_impact": discount_impact_analysis,
        "qoq_growth":      qoq_growth,
    }

    def _intent(self, message: str) -> set[str]:
        hits: set[str] = set()
        for intent, words in INTENT_KEYWORDS.items():
            if match_any(message, words):
                hits.add(intent)
        return hits

    def plan(self, message: str, history: list[dict], context: dict) -> list[tuple[str, dict]]:
        # 1) Target runway parsing — same as before.
        target = 18
        m_num = extract_number(message)
        if m_num and 3 <= m_num <= 60:
            target = int(m_num)
        if match_any(message, ["two years", "2 years"]):
            target = 24
        if match_any(message, ["year", "12 months"]) and not m_num:
            target = 12

        rag_hits = context.get("rag_hits") or []
        hits = self._intent(message)

        # 2) Always start with a fresh RAG retrieval. /chat usually
        #    pre-fetches once per turn and stashes it on context, but
        #    calling the tool here puts the snippets into ## Tool
        #    Outputs as a citable block the LLM can quote directly.
        plan: list[tuple[str, dict]] = [
            ("search_knowledge_base", {"query": message, "top_k": 6}),
        ]

        # 3) Scenarios are the strategist's bread-and-butter.
        #    However, we only run it if the intent involves runway/stress/forecast
        #    or if it's a general strategic question (no specific intent hits).
        #    This prevents specific 'Microsoft' scenarios from appearing in every answer.
        if "runway" in hits or "stress" in hits or "forecast" in hits or not hits:
            plan.append((
                "scenario_model",
                {"target_runway_months": target, "rag_hits": rag_hits},
            ))

        # 4) Layer in tools by detected intent. Each tool is cheap
        #    and deterministic, so the cost of being generous here
        #    is small and the LLM benefits from extra grounded data.
        if "risk" in hits or "stress" in hits:
            plan.append(("risk_scan", {}))

        if "alloc" in hits:
            total = extract_amount_inr(message) or 1_00_00_000  # ₹1Cr default
            plan.append(("allocate_budget", {"total_budget": float(total)}))

        if "stress" in hits:
            metric = _detect_stress_metric(message) or "burn"
            shock = extract_percentage(message) or 20.0
            plan.append((
                "stress_test",
                {"metric": metric, "shock_pct": float(shock)},
            ))

        if "unit" in hits or "discount" in hits:
            plan.append(("unit_economics", {}))

        if "discount" in hits:
            pct = extract_percentage(message) or 15.0
            plan.append(("discount_impact", {"new_discount_pct": float(pct)}))

        if "qoq" in hits:
            series = extract_number_series(message)
            metric_name = extract_metric_label(message) or "value"
            plan.append((
                "qoq_growth",
                {
                    "numbers":     ",".join(str(n) for n in series),
                    "metric_name": metric_name,
                },
            ))

        if "tripwire" in hits:
            plan.append(("compute_tripwires", {}))

        if "forecast" in hits or "runway" in hits:
            plan.append(("cash_forecast", {}))

        return plan

    def build_cards(self, tool_results: list[ToolResult]) -> list[AgentCard]:
        cards: list[AgentCard] = []

        for r in tool_results:
            if not r.ok:
                continue
            d = r.data or {}

            if r.tool == "scenario_model":
                rows = [{
                    "label":     row["label"],
                    "burn":      format_inr(row["burn"]),
                    "runway_mo": format_months(row["runway_mo"]),
                    "end_cash":  format_inr(row["end_cash"]),
                    "note":      row["note"],
                    "meets_target": row.get("meets_target", False),
                } for row in d.get("rows", [])]
                cards.append(AgentCard(
                    kind="scenarios",
                    title=f"SCENARIOS · TARGET {d.get('target_runway_months')} MO",
                    payload={
                        "rows": rows,
                        "burn_ceiling_for_target": format_inr(d.get("burn_ceiling_for_target")),
                        "target": d.get("target_runway_months"),
                    },
                    accent=self.meta.color,
                ))

            elif r.tool == "risk_scan":
                cards.append(AgentCard(
                    kind="risks",
                    title="RISK SCAN",
                    payload={"items": d.get("items", [])},
                    accent=self.meta.color,
                ))

            elif r.tool == "allocate_budget":
                cards.append(AgentCard(
                    kind="allocation",
                    title=f"CAPITAL ALLOCATION · {format_inr(d.get('total_budget'))}",
                    payload={"rows": d.get("rows", [])},
                    accent=self.meta.color,
                ))

            elif r.tool == "stress_test":
                metric = (d.get("metric") or "metric").upper()
                lines = [
                    f"Shock: {d.get('shock_pct')}% on {metric}",
                ]
                if "old_value" in d and "new_value" in d:
                    lines.append(f"Old: {d['old_value']} → New: {d['new_value']}")
                if "old_runway_mo" in d:
                    lines.append(
                        f"Runway: {d.get('old_runway_mo')} mo → {d.get('new_runway_mo')} mo"
                    )
                if "old_ltv" in d:
                    lines.append(
                        f"LTV: {d.get('old_ltv')} → {d.get('new_ltv')} "
                        f"(Δ {d.get('delta_ltv')})"
                    )
                if d.get("comment"):
                    lines.append(d["comment"])
                cards.append(AgentCard(
                    kind="summary",
                    title=f"STRESS TEST · {metric}",
                    payload={"lines": lines},
                    accent=self.meta.color,
                ))

            elif r.tool == "compute_tripwires":
                cards.append(AgentCard(
                    kind="tripwires",
                    title="TRIPWIRES",
                    payload={"items": d.get("items", [])},
                    accent=self.meta.color,
                ))

            elif r.tool == "cash_forecast":
                cards.append(AgentCard(
                    kind="forecast",
                    title=f"CASH FORECAST · runway {d.get('runway_months')} mo",
                    payload={"points": d.get("points", [])},
                    accent=self.meta.color,
                ))

            elif r.tool == "unit_economics":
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

            elif r.tool == "discount_impact":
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

            elif r.tool == "qoq_growth":
                metric_upper = str(d.get("metric", "value")).upper()
                if d.get("error"):
                    cards.append(AgentCard(
                        kind="summary",
                        title=f"QoQ GROWTH · {metric_upper}",
                        payload={"lines": [d["error"]]},
                        accent=self.meta.color,
                    ))
                else:
                    latest = d.get("latest") or {}
                    pct = latest.get("qoq_pct")
                    pct_s = f"{pct:+.2f}%" if isinstance(pct, (int, float)) else "n/a"
                    cards.append(AgentCard(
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
                        accent=self.meta.color,
                    ))

        return cards


def build(llm_fn):
    return FinancialStrategistAgent(llm_fn)
