"""Risk Manager — surfaces and quantifies the top financial risks."""

from __future__ import annotations

from ..runtime import AgentCard, AgentMeta, BaseAgent, ToolResult
from app.tools.runway import compute_burn_and_runway
from app.tools.risk_and_stress import risk_scan, stress_test
from .._shared.utils import extract_percentage, match_any
from .._shared.qoq_helper import build_qoq_card, try_plan_qoq
from    app.tools.qoq_growth import qoq_growth
from .prompts import SYSTEM_PROMPT


META = AgentMeta(
    id="risk_manager",
    name="Risk Manager",
    emoji="🛡️",
    color="#ff3d5a",
    role="Threat radar",
    one_liner="Surfaces and quantifies the top financial risks each week.",
    tags=["risk", "stress-test", "alerts"],
)


_METRIC_KEYWORDS = {
    "churn":    ["churn", "retention"],
    "burn":     ["burn", "spend rate"],
    "cac":      ["cac", "acquisition cost", "marketing efficiency"],
    "aov":      ["aov", "ticket size"],
}


class RiskManagerAgent(BaseAgent):
    meta = META
    system_prompt = SYSTEM_PROMPT
    tools = {
        "risk_scan":   risk_scan,
        "stress_test": stress_test,
        "cash_pulse":  compute_burn_and_runway,
        "qoq_growth":  qoq_growth,
    }

    def plan(self, message: str, history: list[dict], context: dict) -> list[tuple[str, dict]]:
        # cash_pulse removed — its numbers came from the hardcoded
        # sample dataset. risk_scan still reads the same dataset
        # internally for now, but the visible "LIVE SIGNAL" KPI card
        # built from cash_pulse is gone.
        plan: list[tuple[str, dict]] = [("risk_scan", {})]

        # If the user named a metric + a shock, run a stress test.
        target_metric = None
        for metric, words in _METRIC_KEYWORDS.items():
            if match_any(message, words):
                target_metric = metric
                break

        shock = extract_percentage(message)
        if target_metric and shock is not None:
            # heuristics: "climbs to 5%" -> compute relative shift from baseline
            relative = self._relative_shock(target_metric, shock, message)
            plan.append(("stress_test", {"metric": target_metric, "shock_pct": relative}))

        plan += try_plan_qoq(message)
        return plan

    @staticmethod
    def _relative_shock(metric: str, observed_pct: float, message: str) -> float:
        """
        Translate 'climbs to 5%' or '+50%' into a relative shock for the
        stress_test tool. If the user typed something like '+30%' we use
        that directly; if they typed a level (e.g. '5%'), we map to the
        relative delta vs the current value.
        """
        if any(ch in message for ch in ("+", "-", "×", "x")):
            return observed_pct
        baselines = {
            "churn": 3.1,
            "cac":   420.0,
            "burn":  100.0,  # caller passes a level rarely for burn — treat as relative
            "aov":   520.0,
        }
        base = baselines.get(metric)
        if base is None or base == 0:
            return observed_pct
        # The user typed a target *level* in percent units (only meaningful for churn).
        if metric == "churn":
            return ((observed_pct - base) / base) * 100
        return observed_pct

    def build_cards(self, tool_results: list[ToolResult]) -> list[AgentCard]:
        cards: list[AgentCard] = []

        scan = next((r for r in tool_results if r.tool == "risk_scan" and r.ok), None)
        if scan:
            cards.append(AgentCard(
                kind="risks", title="TOP RISKS",
                payload={"items": (scan.data or {}).get("items", [])},
                accent=self.meta.color,
            ))

        stress = next((r for r in tool_results if r.tool == "stress_test" and r.ok), None)
        if stress:
            cards.append(AgentCard(
                kind="summary",
                title=f"STRESS TEST · {stress.data.get('metric','').upper()} "
                      f"{stress.data.get('shock_pct',0):+.0f}%",
                payload={"lines": [
                    f"{k}: {v}" for k, v in (stress.data or {}).items()
                    if k not in ("metric", "shock_pct")
                ]},
                accent=self.meta.color,
            ))

        qoq_card = build_qoq_card(tool_results, self.meta.color)
        if qoq_card:
            cards.append(qoq_card)
        return cards


def build(llm_fn):
    return RiskManagerAgent(llm_fn)
