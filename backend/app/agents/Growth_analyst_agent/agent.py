"""Growth Analyst — CAC, LTV, payback, retention."""

from __future__ import annotations

import re

from ..runtime import AgentCard, AgentMeta, BaseAgent, ToolResult
from .._shared.utils import load_sample_data, match_any
from .._shared.qoq_helper import build_qoq_card, try_plan_qoq
from app.tools.growth_metrics import calculate_growth_metrics
from app.tools.qoq_growth import qoq_growth
from .prompts import SYSTEM_PROMPT


META = AgentMeta(
    id="growth_analyst",
    name="Growth Analyst",
    emoji="📈",
    color="#5aa8ff",
    role="Funnel detective",
    one_liner="Cracks open CAC, LTV, payback and cohort retention.",
    tags=["growth", "cac", "ltv", "cohorts"],
)


_FIELD_PATTERNS = {
    "aov":      r"(?:aov|average order value)[^\d]*?(\d+(?:\.\d+)?)",
    "cogs":     r"(?:cogs|cost of goods sold)[^\d]*?(\d+(?:\.\d+)?)",
    "orders":   r"(\d+(?:\.\d+)?)\s*orders",
    "churn":    r"(?:(\d+(?:\.\d+)?)\s*%[^\d]*?churn|churn[^\d]*?(\d+(?:\.\d+)?)\s*%)",
    "spend":    r"(?:spend|spent|marketing|budget)[^\d]*?(\d+(?:\.\d+)?)\s*(l|lakh|k|cr|crore)?",
    "customers":r"(\d+(?:\.\d+)?)[^\d]*?customers",
}


def _scale(num: float, unit: str | None) -> float:
    unit = (unit or "").lower()
    if unit in ("cr", "crore"): return num * 1_00_00_000
    if unit in ("l", "lakh"):   return num * 1_00_000
    if unit == "k":             return num * 1_000
    return num


class GrowthAnalystAgent(BaseAgent):
    meta = META
    system_prompt = SYSTEM_PROMPT
    tools = {
        "growth_metrics": calculate_growth_metrics,
        "qoq_growth":     qoq_growth,
    }

    def _extract_inputs(self, message: str, history: list[dict]) -> tuple[dict, list[str], bool]:
        """Pull aov/cogs/orders/churn/spend/customers out of the user prompt and history.
        Returns: (inputs, missing_fields, is_strict_mode)
        """
        defaults = load_sample_data().get("growth", {})
        
        # Combine all user messages from history + current message
        user_msgs = [h.get("content", "") for h in history if h.get("role") == "user"]
        full_text = " ".join(user_msgs + [message]).lower()
        
        is_strict_mode = match_any(full_text, ["my value", "my values", "custom scenario", "proceed with", "use my"])

        def first(pat: str):
            return re.search(pat, full_text)

        missing = []
        
        aov_match = first(_FIELD_PATTERNS["aov"])
        if aov_match:
            aov = float(aov_match.group(1))
        else:
            aov = defaults.get("aov", 520)
            missing.append("aov")
        cogs_match = first(_FIELD_PATTERNS["cogs"])
        if cogs_match:
            cogs = float(cogs_match.group(1))
        else:
            cogs = defaults.get("cogs", 180)
            missing.append("cogs")
        
        # Handle "per day" vs "per month" for orders
        ord_match = first(_FIELD_PATTERNS["orders"])
        if ord_match:
            v_ord = float(ord_match.group(1))
            orders = v_ord * 30 if ("per day" in full_text or "/day" in full_text) else v_ord
        else:
            orders = defaults.get("avg_orders_per_month", 3.4)
            missing.append("orders")

        # Churn check (two possible groups)
        ch_match = first(_FIELD_PATTERNS["churn"])
        if ch_match:
            churn = float(ch_match.group(1) or ch_match.group(2))
        else:
            churn = defaults.get("monthly_churn_pct", 3.1)
            missing.append("churn")

        sp = first(_FIELD_PATTERNS["spend"])
        if sp:
            spend = _scale(float(sp.group(1)), sp.group(2))
        else:
            spend = defaults.get("marketing_spend", 800_000)
            missing.append("spend")

        cu = first(_FIELD_PATTERNS["customers"])
        if cu:
            customers = int(_scale(float(cu.group(1)), "k" if "k customer" in full_text or "k\xa0customer" in full_text else None))
        else:
            customers = int(defaults.get("new_customers_acquired", 1900))
            missing.append("customers")

        return {
            "aov": aov,
            "cogs": cogs,
            "avg_orders_per_month": orders,
            "monthly_churn_pct": churn,
            "total_marketing_spend": spend,
            "new_customers_acquired": customers,
        }, missing, is_strict_mode

    def plan(self, message: str, history: list[dict], context: dict) -> list[tuple[str, dict]]:
        plan: list[tuple[str, dict]] = []
        inputs, missing, is_strict_mode = self._extract_inputs(message, history)
        
        has_numbers = match_any(message, ["aov", "cogs", "churn", "spend", "customer", "%"])
        is_conceptual = match_any(message, ["what is", "define", "meaning"]) and not has_numbers

        if not is_conceptual:
            if is_strict_mode and missing:
                plan.append(("missing_parameters", {"missing": missing}))
            else:
                plan.append(("growth_metrics", inputs))
            
        plan += try_plan_qoq(message)
        return plan

    def build_cards(self, tool_results: list[ToolResult]) -> list[AgentCard]:
        cards: list[AgentCard] = []
        gm = next((r for r in tool_results if r.tool == "growth_metrics" and r.ok), None)
        if gm:
            d = gm.data or {}
            # Main summary card
            cards.append(AgentCard(
                kind="growth", title="GROWTH METRICS",
                payload={
                    "cac":              d.get("cac", {}).get("value"),
                    "ltv":              d.get("ltv", {}).get("value"),
                    "net_ltv":          d.get("net_ltv", {}).get("value"),
                    "ratio":            d.get("ltv_cac_ratio", {}).get("ratio"),
                    "payback_mo":       d.get("cac_payback", {}).get("months"),
                    "gross_margin_pct": d.get("gross_margin", {}).get("percentage"),
                    "payback_health":   d.get("cac_payback", {}).get("health"),
                    "ratio_health":     d.get("ltv_cac_ratio", {}).get("health"),
                    "formula":          d.get("ltv", {}).get("formula"),
                },
                accent=self.meta.color,
            ))
            
            # Payback Projection Chart
            if d.get("payback_projection"):
                cards.append(AgentCard(
                    kind="forecast", title="PAYBACK CURVE · 24 MO",
                    payload={
                        "points": d.get("payback_projection"),
                        "unit": "mo"
                    },
                    accent="#00B14F",
                ))

            # Retention / Growth Projection Chart
            if d.get("growth_projection"):
                cards.append(AgentCard(
                    kind="forecast", title="RETENTION CURVE (COHORT)",
                    payload={
                        "points": d.get("growth_projection"),
                        "unit": "mo"
                    },
                    accent="#1a6ee8",
                ))

        qoq_card = build_qoq_card(tool_results, self.meta.color)
        if qoq_card:
            cards.append(qoq_card)
        return cards

    def derive_metrics(self, tool_results, default_metrics):
        gm = next((r for r in tool_results if r.tool == "growth_metrics" and r.ok), None)
        if not gm:
            return default_metrics
        d = gm.data or {}
        net_ltv = d.get("net_ltv", {}).get("value")
        if not net_ltv:
            return default_metrics
        new_arr = list(default_metrics["net_ltv"])
        new_arr[-1] = round(float(net_ltv), 0)
        return {**default_metrics, "net_ltv": new_arr}


def build(llm_fn):
    return GrowthAnalystAgent(llm_fn)
