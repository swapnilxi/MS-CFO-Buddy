import json
from langchain_core.tools import tool
from app.observability.tracer import emit as trace_emit

@tool
def calculate_ai_adoption_metrics(
    total_enterprise_seats: int,
    copilot_adoption_pct: float,
    copilot_monthly_price: float,
    gpu_compute_cost: float
) -> str:
    """
    Calculates ROI and Revenue for AI/Copilot adoption across an enterprise base.
    
    Args:
        total_enterprise_seats: Total number of base Office/Enterprise seats (in millions)
        copilot_adoption_pct: Percentage of seats that adopt Copilot (e.g. 5.5 for 5.5%)
        copilot_monthly_price: Price of Copilot per user per month (e.g. $30)
        gpu_compute_cost: Estimated monthly infrastructure cost per active AI user
    """
    trace_emit("note", "calculating Copilot User Base")
    adopted_seats = total_enterprise_seats * (copilot_adoption_pct / 100)
    
    trace_emit("note", "calculating AI Revenue")
    monthly_revenue = adopted_seats * copilot_monthly_price
    annual_revenue = monthly_revenue * 12
    
    trace_emit("note", "calculating AI Infrastructure Costs")
    monthly_costs = adopted_seats * gpu_compute_cost
    annual_costs = monthly_costs * 12
    
    gross_profit = annual_revenue - annual_costs
    gross_margin = (gross_profit / annual_revenue) * 100 if annual_revenue > 0 else 0

    result = {
        "adopted_users_millions": round(adopted_seats, 2),
        "financials": {
            "annual_revenue_millions": round(annual_revenue, 2),
            "annual_compute_costs_millions": round(annual_costs, 2),
            "ai_gross_profit_millions": round(gross_profit, 2),
            "ai_gross_margin_pct": f"{round(gross_margin, 1)}%"
        }
    }

    return json.dumps(result, indent=2)
