import json
from langchain_core.tools import tool
from app.observability.tracer import emit as trace_emit

@tool
def calculate_security_growth(
    security_customers: int,
    avg_revenue_per_customer: float,
    previous_year_revenue: float
) -> str:
    """
    Calculates Cybersecurity segment growth and ARR.
    
    Args:
        security_customers: Number of enterprise security customers
        avg_revenue_per_customer: Average yearly revenue from security products per customer
        previous_year_revenue: Total security revenue from the previous year
    """
    trace_emit("note", "calculating Security ARR")
    current_arr = security_customers * avg_revenue_per_customer
    
    trace_emit("note", "calculating YoY Growth")
    growth_rate = ((current_arr - previous_year_revenue) / previous_year_revenue) * 100 if previous_year_revenue > 0 else 0

    result = {
        "customer_base": security_customers,
        "financials": {
            "current_security_arr": round(current_arr, 2),
            "previous_revenue": round(previous_year_revenue, 2),
            "yoy_growth_pct": f"{round(growth_rate, 1)}%"
        }
    }

    return json.dumps(result, indent=2)
