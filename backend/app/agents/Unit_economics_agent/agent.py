"""Unit Economics — CM1 / CM2 / CM3 decomposition and discount what-ifs."""

from __future__ import annotations

from ..runtime import AgentCard, AgentMeta, BaseAgent, ToolResult
from .._shared.utils import extract_percentage, load_sample_data, match_any
from .._shared.qoq_helper import build_qoq_card, try_plan_qoq
from    app.tools.unit_economics_quality import calculate_unit_economics
from    app.tools.discount_impact_analysis import discount_impact_analysis
from    app.tools.qoq_growth import qoq_growth
from    .prompts import SYSTEM_PROMPT


META = AgentMeta(
    id="unit_economics",
    name="Unit Economics Agent",
    emoji="⚙️",
    color="#00d87a",
    role="CM1 / CM2 / CM3 surgeon",
    one_liner="Decomposes every order into contribution margin layers.",
    tags=["unit-economics", "cm2", "discounts"],
)


def _aggregate_stack(orders: list[dict]) -> dict:
    """Average AOV/Discount/COGS/etc. across orders into one CM stack."""
    n = max(len(orders), 1)
    aov      = sum(o["aov"] for o in orders) / n
    discount = sum(o["discount"] for o in orders) / n
    cogs     = sum(o["cogs"] for o in orders) / n
    delivery = sum(o["delivery_cost"] for o in orders) / n
    platform = sum(o["aov"] * o["platform_fee_pct"] for o in orders) / n
    overhead = sum(o["dark_store_overhead"] for o in orders) / n

    cm1 = aov - discount - cogs
    cm2 = cm1 - delivery - platform
    cm3 = cm2 - overhead
    return {
        "aov":      round(aov, 2),
        "discount": round(discount, 2),
        "cogs":     round(cogs, 2),
        "cm1":      round(cm1, 2),
        "delivery": round(delivery, 2),
        "platform": round(platform, 2),
        "cm2":      round(cm2, 2),
        "overhead": round(overhead, 2),
        "cm3":      round(cm3, 2),
    }


class UnitEconomicsAgent(BaseAgent):
    meta = META
    system_prompt = SYSTEM_PROMPT
    tools = {
        "unit_economics":   calculate_unit_economics,
        "discount_impact":  discount_impact_analysis,
        "qoq_growth":       qoq_growth,
    }

    def plan(self, message: str, history: list[dict], context: dict) -> list[tuple[str, dict]]:
        plan: list[tuple[str, dict]] = [("unit_economics", {})]
        # Discount what-if: "test a 15% discount", "what if we run 20% off"
        if match_any(message, ["discount", "off", "promo", "coupon"]):
            pct = extract_percentage(message)
            if pct is None:
                # default — 15% is a common starva-style hackathon prompt
                pct = 15.0
            plan.append(("discount_impact", {"new_discount_pct": float(pct)}))
        plan += try_plan_qoq(message)
        return plan

    def build_cards(self, tool_results: list[ToolResult]) -> list[AgentCard]:
        cards: list[AgentCard] = []

        ue = next((r for r in tool_results if r.tool == "unit_economics" and r.ok), None)
        if ue:
            d = ue.data or {}
            if d.get("stack_data"):
                cards.append(AgentCard(
                    kind="unit-stack", title="MARGIN WATERFALL (AVG)",
                    payload=d.get("stack_data"), accent="#00B14F",
                ))
            
            data = load_sample_data()
            stack = _aggregate_stack(data["orders"])
            cards.append(AgentCard(
                kind="cm-stack", title="CM STACK (AVG ORDER)",
                payload=stack, accent=self.meta.color,
            ))
            d = ue.data or {}
            cards.append(AgentCard(
                kind="kpi", title="ORDER HEALTH",
                payload={"items": [
                    {"label": "Orders",        "value": d.get("total_orders_analyzed", "—")},
                    {"label": "CM2-positive",  "value": d.get("cm2_positive_orders", "—")},
                    {"label": "Avg CM2",       "value": f"₹{d.get('average_CM2','—')}"},
                    {"label": "Health",        "value": d.get("overall_health", "—")},
                ]},
                accent=self.meta.color,
            ))

        di = next((r for r in tool_results if r.tool == "discount_impact" and r.ok), None)
        if di:
            d = di.data or {}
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

        qoq_card = build_qoq_card(tool_results, self.meta.color)
        if qoq_card:
            cards.append(qoq_card)
        return cards

    def derive_metrics(self, tool_results, default_metrics):
        ue = next((r for r in tool_results if r.tool == "unit_economics" and r.ok), None)
        if not ue:
            return default_metrics
        d = ue.data or {}
        avg_cm2 = d.get("average_CM2")
        if avg_cm2 is None:
            return default_metrics
        # Map "avg CM2 health" to a margin% approximation for the dashboard.
        data = load_sample_data()
        stack = _aggregate_stack(data["orders"])
        margin_pct = (avg_cm2 / stack["aov"]) * 100 if stack["aov"] else 0
        new_arr = list(default_metrics["margin"])
        new_arr[-1] = round(margin_pct, 1)
        return {**default_metrics, "margin": new_arr}


def build(llm_fn):
    return UnitEconomicsAgent(llm_fn)
