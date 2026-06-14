from typing import Dict, Any, List

class CFOBuddyCalculations:
    """Utility class containing all financial calculation methods originally in service.py."""

    def calculate_growth_metrics(
        self,
        aov: float,
        cogs: float,
        churn_rate: float,
        marketing_spend: float,
        new_customers: float,
        frequency: float = 1.0,
        cac: float | None = None,
    ) -> Dict[str, Any]:
        """Core business logic for growth metrics calculation."""
        gross_profit = aov - cogs
        gross_margin_pct = (gross_profit / aov * 100) if aov > 0 else 0
        if cac is None:
            cac = (marketing_spend / new_customers) if new_customers > 0 else 0
        churn_decimal = churn_rate / 100 if churn_rate > 0 else 0.01
        monthly_profit_per_customer = (aov - cogs) * frequency
        ltv = monthly_profit_per_customer / churn_decimal
        payback_period = (cac / monthly_profit_per_customer) if monthly_profit_per_customer > 0 else 0
        ltv_cac_ratio = (ltv / cac) if cac > 0 else 0
        status = "HEALTHY" if ltv_cac_ratio >= 3 else "WARNING"
        if payback_period < 6:
            payback_status = "Excellent - recovered in under 6 months"
        elif payback_period < 12:
            payback_status = "Good - recovered within a year"
        else:
            payback_status = "High - taking over a year to recover acquisition cost"
        return {
            "gross_margin_pct": round(gross_margin_pct, 2),
            "cac": round(cac, 2),
            "ltv": round(ltv, 2),
            "payback_period_months": round(payback_period, 2),
            "ltv_cac_ratio": round(ltv_cac_ratio, 2),
            "status": status,
            "status_message": f"{status} - LTV:CAC is {round(ltv_cac_ratio, 1)}x. Payback is {payback_status}.",
        }

    def calculate_unit_economics(self, price: float, variable_cost: float) -> Dict[str, float]:
        cm = price - variable_cost
        cm_percent = (cm / price) * 100 if price else 0.0
        return {"contribution_margin": round(cm, 2), "cm_percent": round(cm_percent, 2)}

    def calculate_cash_runway(
        self,
        cash_balance: float,
        revenue: float,
        fixed_cost: float,
        variable_cost: float,
    ) -> Dict[str, float]:
        burn_rate = fixed_cost + variable_cost - revenue
        runway = cash_balance / burn_rate if burn_rate > 0 else float("inf")
        return {"burn_rate": round(burn_rate, 2), "runway_months": round(runway, 2) if runway != float("inf") else runway}

    def calculate_break_even(self, fixed_cost: float, contribution_margin: float) -> Dict[str, float]:
        break_even_orders = (fixed_cost / contribution_margin) if contribution_margin > 0 else 0.0
        return {"break_even_orders": round(break_even_orders, 2)}

    def calculate_discount_impact(self, price: float, discount_pct: float, cost: float) -> Dict[str, float]:
        new_price = price * (1 - discount_pct)
        new_cm = new_price - cost
        return {"new_price": round(new_price, 2), "new_cm": round(new_cm, 2)}

    def calculate_ltv(self, avg_revenue_per_month: float, avg_lifetime_months: float) -> Dict[str, float]:
        ltv = avg_revenue_per_month * avg_lifetime_months
        return {"avg_revenue_per_month": round(avg_revenue_per_month, 2), "avg_lifetime_months": round(avg_lifetime_months, 2), "ltv": round(ltv, 2)}

    def calculate_churn_rate(self, customers_lost: float, customers_start: float) -> Dict[str, float]:
        churn_rate = (customers_lost / customers_start * 100) if customers_start > 0 else 0.0
        return {"customers_lost": round(customers_lost, 2), "customers_start": round(customers_start, 2), "churn_rate_pct": round(churn_rate, 2)}

    def calculate_net_ltv(self, ltv: float, cac: float) -> Dict[str, float]:
        net_ltv = ltv - cac
        ltv_cac_ratio = (ltv / cac) if cac > 0 else 0.0
        return {"ltv": round(ltv, 2), "cac": round(cac, 2), "net_ltv": round(net_ltv, 2), "ltv_cac_ratio": round(ltv_cac_ratio, 2)}

    def calculate_payback_period(self, cac: float, monthly_revenue: float, cm_percent: float) -> Dict[str, float]:
        monthly_contribution = monthly_revenue * (cm_percent / 100)
        payback = (cac / monthly_contribution) if monthly_contribution > 0 else 0.0
        return {"cac": round(cac, 2), "monthly_contribution": round(monthly_contribution, 2), "payback_months": round(payback, 2)}

    def simulate_scenario(self, price: float, cost: float, orders: float, growth_rate: float) -> Dict[str, float]:
        new_orders = orders * (1 + growth_rate)
        revenue = new_orders * price
        total_cost = new_orders * cost
        return {"new_orders": round(new_orders, 2), "revenue": round(revenue, 2), "cost": round(total_cost, 2), "profit": round(revenue - total_cost, 2)}
