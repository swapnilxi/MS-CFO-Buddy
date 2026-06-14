import json
from langchain_core.tools import tool
from app.observability.tracer import emit as trace_emit

@tool
def calculate_cloud_margin(
    azure_revenue: float,
    server_costs: float,
    r_and_d_spend: float,
    marketing_spend: float,
    previous_azure_revenue: float = 0.0
) -> str:
    """
    Calculates Azure Cloud gross margins, operating margins, and YoY growth.
    
    Args:
        azure_revenue: Total Azure revenue in billions
        server_costs: Total costs for data centers and compute in billions
        r_and_d_spend: Research and Development spend in billions
        marketing_spend: Sales and Marketing spend in billions
        previous_azure_revenue: Azure revenue from the previous period for growth calc
    """
    trace_emit("note", "calculating Azure Cloud Gross Margin")
    gross_margin_amt = azure_revenue - server_costs
    gross_margin_pct = (gross_margin_amt / azure_revenue) * 100 if azure_revenue > 0 else 0

    trace_emit("note", "calculating Operating Margin")
    operating_profit = gross_margin_amt - (r_and_d_spend + marketing_spend)
    operating_margin_pct = (operating_profit / azure_revenue) * 100 if azure_revenue > 0 else 0

    trace_emit("note", "calculating Growth Rate")
    growth_rate = 0.0
    if previous_azure_revenue > 0:
        growth_rate = ((azure_revenue - previous_azure_revenue) / previous_azure_revenue) * 100

    result = {
        "revenue": round(azure_revenue, 2),
        "gross_margin": {
            "amount": round(gross_margin_amt, 2),
            "percentage": f"{round(gross_margin_pct, 1)}%"
        },
        "operating_margin": {
            "amount": round(operating_profit, 2),
            "percentage": f"{round(operating_margin_pct, 1)}%"
        },
        "growth": {
            "yoy_percentage": f"{round(growth_rate, 1)}%" if previous_azure_revenue > 0 else "N/A"
        }
    }

    return json.dumps(result, indent=2)
