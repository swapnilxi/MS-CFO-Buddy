from __future__ import annotations

from typing import Dict, Any

from ...core.schemas import (
    FinancialStrategistRequest,
    FinancialStrategistResponse,
    FormulaCalculationRequest,
    FormulaCalculationResponse,
)
from .llm_rag_service import LLMRagService


class EvaluationService(LLMRagService):
    """High-level financial evaluation orchestrator."""

    def evaluate_financials(
        self, payload: FinancialStrategistRequest
    ) -> FinancialStrategistResponse:
        unit = self.calculate_unit_economics(payload.price, payload.variable_cost)
        runway = self.calculate_cash_runway(
            payload.cash_balance,
            payload.revenue,
            payload.fixed_cost,
            payload.monthly_variable_cost,
        )
        break_even = self.calculate_break_even(
            payload.fixed_cost, unit["contribution_margin"]
        )
        discount = self.calculate_discount_impact(
            payload.price,
            payload.discount_pct,
            payload.variable_cost,
        )
        scenario = self.simulate_scenario(
            payload.price,
            payload.variable_cost,
            payload.orders,
            payload.growth_rate,
        )

        insight = (
            f"Current CM is {unit['cm_percent']}%, with runway at {runway['runway_months']} months. "
            "Discounting pressure can reduce CM quickly unless order growth compensates."
        )
        recommendation = (
            "Target CM >= 25%, keep burn under control, and run discount experiments only in "
            "high-retention cohorts to protect runway."
        )

        return FinancialStrategistResponse(
            unit_economics=unit,
            cash_runway=runway,
            break_even=break_even,
            discount_impact=discount,
            scenario=scenario,
            insight=insight,
            recommendation=recommendation,
        )

    def calculate_formula(
        self, payload: FormulaCalculationRequest
    ) -> FormulaCalculationResponse:
        formula_expressions = {
            "calculate_unit_economics": (
                "contribution_margin = price - variable_cost; "
                "cm_percent = (contribution_margin / price) * 100"
            ),
            "calculate_cash_runway": (
                "burn_rate = fixed_cost + variable_cost - revenue; "
                "runway_months = cash_balance / burn_rate"
            ),
            "calculate_break_even": "break_even_orders = fixed_cost / contribution_margin",
            "calculate_discount_impact": (
                "new_price = price * (1 - discount_pct); new_cm = new_price - cost"
            ),
            "calculate_ltv": "ltv = avg_revenue_per_month * avg_lifetime_months",
            "calculate_churn_rate": "churn_rate = (customers_lost / customers_start) * 100",
            "calculate_net_ltv": "net_ltv = ltv - cac; ltv_cac_ratio = ltv / cac",
            "calculate_payback_period": "payback = cac / (monthly_revenue * cm_percent / 100)",
        }

        inputs = payload.inputs

        if payload.formula_name == "calculate_unit_economics":
            result = self.calculate_unit_economics(
                inputs.get("price", 0.0),
                inputs.get("variable_cost", 0.0),
            )
        elif payload.formula_name == "calculate_cash_runway":
            result = self.calculate_cash_runway(
                inputs.get("cash_balance", 0.0),
                inputs.get("revenue", 0.0),
                inputs.get("fixed_cost", 0.0),
                inputs.get("variable_cost", 0.0),
            )
        elif payload.formula_name == "calculate_break_even":
            result = self.calculate_break_even(
                inputs.get("fixed_cost", 0.0),
                inputs.get("contribution_margin", 0.0),
            )
        elif payload.formula_name == "calculate_discount_impact":
            result = self.calculate_discount_impact(
                inputs.get("price", 0.0),
                inputs.get("discount_pct", 0.0),
                inputs.get("cost", 0.0),
            )
        elif payload.formula_name == "calculate_ltv":
            result = self.calculate_ltv(
                inputs.get("avg_revenue_per_month", 0.0),
                inputs.get("avg_lifetime_months", 0.0),
            )
        elif payload.formula_name == "calculate_churn_rate":
            result = self.calculate_churn_rate(
                inputs.get("customers_lost", 0.0),
                inputs.get("customers_start", 0.0),
            )
        elif payload.formula_name == "calculate_net_ltv":
            result = self.calculate_net_ltv(
                inputs.get("ltv", 0.0),
                inputs.get("cac", 0.0),
            )
        elif payload.formula_name == "calculate_payback_period":
            result = self.calculate_payback_period(
                inputs.get("cac", 0.0),
                inputs.get("monthly_revenue", 0.0),
                inputs.get("cm_percent", 0.0),
            )
        else:
            result = {"error": "Unknown formula"}

        return FormulaCalculationResponse(
            formula_name=payload.formula_name,
            formula_expression=formula_expressions.get(payload.formula_name, "unknown"),
            result=result,
        )
