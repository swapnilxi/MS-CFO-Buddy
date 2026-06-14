import logging
from typing import Optional
from app.agents._shared.utils import load_sample_data

logger = logging.getLogger("agents.tools.runway")

def _avg_per_order(data: dict) -> dict:
    """Per-order revenue / cost averages across the sample orders."""
    orders = data["orders"]
    n = len(orders)
    return {
        "aov":         sum(o["aov"] for o in orders) / n,
        "discount":    sum(o["discount"] for o in orders) / n,
        "cogs":        sum(o["cogs"] for o in orders) / n,
        "delivery":    sum(o["delivery_cost"] for o in orders) / n,
        "platform":    sum(o["aov"] * o["platform_fee_pct"] for o in orders) / n,
        "overhead":    sum(o["dark_store_overhead"] for o in orders) / n,
    }

def compute_burn_and_runway(data: Optional[dict] = None) -> dict:
    """
    Authoritative monthly burn + runway from sample data.
    """
    data = data or load_sample_data()
    cash = data.get("cash_in_bank", 0)
    fixed = data.get("monthly_fixed_costs", 0)
    volume = data.get("monthly_order_volume", 0)

    avg = _avg_per_order(data)
    rev_per_order = avg["aov"] - avg["discount"]
    cost_per_order = avg["cogs"] + avg["delivery"] + avg["platform"] + avg["overhead"]

    monthly_revenue = rev_per_order * volume
    monthly_variable = cost_per_order * volume
    monthly_costs = fixed + monthly_variable
    monthly_burn = monthly_costs - monthly_revenue

    if monthly_burn <= 0:
        runway = None
        status = "GREEN"
        label = "Cash flow positive"
    else:
        runway = cash / monthly_burn
        if runway > 18:
            status, label = "GREEN", "Safe"
        elif runway > 12:
            status, label = "GREEN", "Calm"
        elif runway > 6:
            status, label = "YELLOW", "Watch"
        else:
            status, label = "RED", "Critical"

    return {
        "cash_in_bank": round(cash, 2),
        "monthly_revenue": round(monthly_revenue, 2),
        "monthly_costs": round(monthly_costs, 2),
        "monthly_burn": round(monthly_burn, 2),
        "runway_months": round(runway, 1) if runway is not None else None,
        "status": status,
        "label": label,
    }

def cash_forecast(
    cash: Optional[float] = None,
    burn: Optional[float] = None,
    days: int = 90,
) -> dict:
    """
    30/60/90-day cash forecast with three scenarios.
    """
    if cash is None or burn is None:
        snap = compute_burn_and_runway()
        cash = cash if cash is not None else snap["cash_in_bank"]
        burn = burn if burn is not None else snap["monthly_burn"]

    burn = float(burn)
    cash = float(cash)
    points = []
    for d in (30, 60, 90):
        if d > days:
            break
        months = d / 30.0
        points.append({
            "day": d,
            "optimistic": round(cash - burn * 0.85 * months, 2),
            "base":       round(cash - burn * 1.00 * months, 2),
            "pessimistic":round(cash - burn * 1.20 * months, 2),
        })

    runway = cash / burn if burn > 0 else None
    return {
        "cash_today": round(cash, 2),
        "monthly_burn": round(burn, 2),
        "runway_months": round(runway, 1) if runway else None,
        "points": points,
    }
