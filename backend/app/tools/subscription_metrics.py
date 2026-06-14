import json
from langchain_core.tools import tool
from app.observability.tracer import emit as trace_emit

@tool
def calculate_saas_metrics(
    total_seats: int,
    arpu: float,
    churn_rate_pct: float,
    cac: float
) -> str:
    """
    Calculates LTV, CAC Payback, MRR, and ARR for Office 365 or Game Pass.
    
    Args:
        total_seats: Number of active subscriptions (in millions)
        arpu: Average Revenue Per User per month (in dollars)
        churn_rate_pct: Monthly churn rate percentage (e.g. 2.5)
        cac: Customer Acquisition Cost per seat (in dollars)
    """
    trace_emit("note", "calculating MRR and ARR")
    mrr = total_seats * arpu
    arr = mrr * 12

    trace_emit("note", "calculating LTV")
    churn_rate = churn_rate_pct / 100
    ltv = arpu / churn_rate if churn_rate > 0 else 0

    trace_emit("note", "calculating Payback Period")
    payback_months = cac / arpu if arpu > 0 else 0

    ltv_cac_ratio = ltv / cac if cac > 0 else 0

    result = {
        "mrr_millions": round(mrr, 2),
        "arr_millions": round(arr, 2),
        "ltv": round(ltv, 2),
        "cac": round(cac, 2),
        "cac_payback_months": round(payback_months, 1),
        "ltv_cac_ratio": round(ltv_cac_ratio, 2)
    }

    return json.dumps(result, indent=2)
