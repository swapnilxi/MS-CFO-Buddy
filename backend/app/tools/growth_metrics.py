import json
from langchain_core.tools import tool
from app.observability.tracer import emit as trace_emit


@tool
def calculate_growth_metrics(
    aov: float,
    cogs: float,
    avg_orders_per_month: float,   # added
    monthly_churn_pct: float,
    total_marketing_spend: float,
    new_customers_acquired: int,
    cohort_data: str = "[]"
) -> str:
    """
    Calculates LTV, Gross Margin, CAC, CAC Payback Period, and Churn Rate.

    Args:
        aov: Average Order Value in rupees
        cogs: Cost of Goods Sold per order in rupees
        avg_orders_per_month: Average orders per customer per month   # added
        monthly_churn_pct: Monthly churn rate as percentage (e.g. 5 means 5%)
        total_marketing_spend: Total marketing + sales spend this month in rupees
        new_customers_acquired: Number of new customers acquired this month
        cohort_data: Optional JSON string of cohort breakdown
                     e.g. '[{"month":"Jan","customers":200,"avg_orders":3.2},...]'
    """

    # ── Gross Margin ────────────────────────────────────────────
    trace_emit("note", "calculating Gross Margin")
    gross_margin_amt = aov - cogs
    gross_margin_pct = (gross_margin_amt / aov) * 100 if aov > 0 else 0   # fixed

    # ── CAC ─────────────────────────────────────────────────────
    trace_emit("note", "calculating Customer Acquisition Cost (CAC)")
    cac = total_marketing_spend / new_customers_acquired if new_customers_acquired > 0 else 0

    # ── LTV ─────────────────────────────────────────────────────
    trace_emit("note", "calculating Lifetime Value (LTV)")
    # LTV = (AOV × Avg Orders × Gross Margin %) / Monthly Churn Rate
    churn_rate = monthly_churn_pct / 100
    ltv = (
        aov *
        avg_orders_per_month *
        (gross_margin_pct / 100)
    ) / churn_rate if churn_rate > 0 else 0

    # ── Net LTV ────────────────────────────────────────────────
    net_ltv = ltv - cac

    # ── Unit Economics ────────────────────────────────────────
    unit_economics = gross_margin_amt - cac

    # ── CAC Payback Period ───────────────────────────────────────
    trace_emit("note", "calculating CAC Payback Period")
    monthly_margin_per_customer = (
        aov *
        avg_orders_per_month *
        (gross_margin_pct / 100)
    )
    payback_months = cac / monthly_margin_per_customer if monthly_margin_per_customer > 0 else 0

    # ── LTV:CAC Ratio ────────────────────────────────────────────
    ltv_cac_ratio = ltv / cac if cac > 0 else 0

    # ── LTV:CAC Health ───────────────────────────────────────────
    if ltv_cac_ratio >= 3:
        ltv_cac_health = "✅ HEALTHY — LTV:CAC above 3x. Good unit economics."
    elif ltv_cac_ratio >= 1:
        ltv_cac_health = "⚠️ WATCH — LTV:CAC between 1-3x. Improve margins or reduce CAC."
    else:
        ltv_cac_health = "❌ CRITICAL — LTV:CAC below 1x. Spending more to acquire than you earn."

    # ── Cohort Analysis ──────────────────────────────────────────
    cohort_summary = []
    try:
        cohorts = json.loads(cohort_data)
        for c in cohorts:
            cohort_ltv = c.get("avg_orders", 1) * gross_margin_amt
            segment_unit_economics = cohort_ltv - cac   # added

            cohort_summary.append({
                "cohort_month": c.get("month", "N/A"),
                "customers": c.get("customers", 0),
                "avg_orders": c.get("avg_orders", 0),
                "cohort_gross_ltv": round(cohort_ltv, 2),
                "segment_unit_economics": round(segment_unit_economics, 2),   # added
                "recovered_cac": "✅ YES" if cohort_ltv >= cac else "❌ NO"
            })
    except Exception:
        cohort_summary = []

    # ── Payback health ───────────────────────────────────────────
    if payback_months <= 6:
        payback_health = "✅ Excellent — recovered in under 6 months"
    elif payback_months <= 12:
        payback_health = "⚠️ Acceptable — but aim for under 6 months"
    else:
        payback_health = "❌ Too long — taking over a year to recover CAC"

    # ── Payback Projection (Chart Data) ──────────────────────────
    # Create a 24-month projection of cumulative margin vs CAC
    projection = []
    cumulative_margin = 0
    # Monthly retention factor
    retention = 1 - churn_rate
    
    # Also create a Growth / Retention chart
    growth_chart = []
    initial_cohort = 1000
    current_cohort = initial_cohort

    for month in range(25): # 0 to 24
        if month > 0:
            # Simple model: margin decays with churn
            active_pct = retention ** (month - 1)
            cumulative_margin += monthly_margin_per_customer * active_pct
            current_cohort *= retention
        
        projection.append({
            "day": month, # using 'day' as 'month' index for ForecastChart compatibility
            "base": round(cumulative_margin, 2),
            "optimistic": round(cumulative_margin * 1.1, 2),
            "pessimistic": round(cumulative_margin * 0.9, 2),
            "cac_line": round(cac, 2)
        })

        growth_chart.append({
            "day": month,
            "base": round(current_cohort, 0),
            "optimistic": round(initial_cohort * (0.98 ** month), 0), # 2% churn
            "pessimistic": round(initial_cohort * (0.9 ** month), 0)   # 10% churn
        })

    result = {
        "gross_margin": {
            "amount": round(gross_margin_amt, 2),
            "percentage": f"{round(gross_margin_pct, 1)}%"
        },
        "cac": {
            "value": round(cac, 2),
            "spend": total_marketing_spend,
            "new_customers": new_customers_acquired
        },
        "ltv": {
            "value": round(ltv, 2),
            "formula": f"(₹{aov} × {avg_orders_per_month} × {round(gross_margin_pct,1)}%) ÷ {monthly_churn_pct}% churn"
        },
        "net_ltv": {   # added
            "value": round(net_ltv, 2)
        },
        "unit_economics": {   # added
            "value": round(unit_economics, 2)
        },
        "cac_payback": {
            "months": round(payback_months, 1),
            "health": payback_health
        },
        "ltv_cac_ratio": {
            "ratio": round(ltv_cac_ratio, 2),
            "health": ltv_cac_health
        },
        "churn": {
            "monthly_pct": monthly_churn_pct,
            "annual_pct": round(1 - (1 - churn_rate) ** 12, 3) * 100,
            "avg_customer_life_months": round(1 / churn_rate, 1) if churn_rate > 0 else "∞"
        },
        "payback_projection": projection,
        "growth_projection": growth_chart,
        "cohort_analysis": cohort_summary if cohort_summary else "No cohort data provided"
    }

    return json.dumps(result, indent=2)

