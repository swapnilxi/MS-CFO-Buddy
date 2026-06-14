"""Capital Allocator — splits a fixed budget across spend categories."""

from __future__ import annotations

from ..runtime import AgentCard, AgentMeta, BaseAgent, ToolResult
from app.tools.budget_allocator import allocate_budget
from app.tools.runway import compute_burn_and_runway
from .._shared.utils import extract_amount_inr, format_inr, match_any, load_sample_data
from .._shared.qoq_helper import build_qoq_card, try_plan_qoq
from  app.tools.qoq_growth import qoq_growth
from .prompts import SYSTEM_PROMPT


META = AgentMeta(
    id="capital_allocator",
    name="Capital Allocator",
    emoji="💰",
    color="#ffb020",
    role="Spend optimiser",
    one_liner="Splits a fixed budget across marketing, ops, hiring and reserves.",
    tags=["allocation", "budgeting", "roi"],
)


_DEFAULT_BUDGET = 12_000_000  # ₹1.2Cr — sensible default for a quarter
_FROZEN_KEYWORDS = {
    "hiring":     ["hiring freeze", "freeze hiring", "no hiring", "don't hire"],
    "marketing":  ["don't cut marketing", "protect marketing", "no marketing cut"],
}


class CapitalAllocatorAgent(BaseAgent):
    meta = META
    system_prompt = SYSTEM_PROMPT
    tools = {
        "allocate_budget": allocate_budget,
        "cash_pulse":      compute_burn_and_runway,
        "qoq_growth":      qoq_growth,
    }

    def plan(self, message: str, history: list[dict], context: dict) -> list[tuple[str, dict]]:
        amt = extract_amount_inr(message) or _DEFAULT_BUDGET
        constraints = {"freeze": []}
        for cat, words in _FROZEN_KEYWORDS.items():
            if match_any(message, words):
                constraints["freeze"].append(cat)

        # cash_pulse removed — its numbers came from the sample dataset
        # and don't reflect real Microsoft balances. The allocation tool
        # stands on its own (it operates on the budget the user names).
        plan: list[tuple[str, dict]] = [
            ("allocate_budget", {
                "total_budget": float(amt),
                "current_split": load_sample_data().get("current_split"),
                "constraints": constraints or None,
            }),
        ]
        plan += try_plan_qoq(message)
        return plan

    def build_cards(self, tool_results: list[ToolResult]) -> list[AgentCard]:
        cards: list[AgentCard] = []

        alloc = next((r for r in tool_results if r.tool == "allocate_budget" and r.ok), None)
        if alloc:
            d = alloc.data or {}
            cards.append(AgentCard(
                kind="allocation",
                title=f"PROPOSED SPLIT · {format_inr(d.get('total_budget'))}",
                payload={
                    "rows": d.get("rows", []),
                    "total": d.get("total_budget"),
                    "constraints": d.get("constraints"),
                },
                accent=self.meta.color,
            ))

        qoq_card = build_qoq_card(tool_results, self.meta.color)
        if qoq_card:
            cards.append(qoq_card)
        return cards


def build(llm_fn):
    return CapitalAllocatorAgent(llm_fn)
