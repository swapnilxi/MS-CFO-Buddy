import logging
from typing import Optional
from app.agents._shared.utils import load_sample_data
from app.tools.runway import compute_burn_and_runway
from app.observability.tracer import emit as trace_emit

logger = logging.getLogger("agents.tools.risk")

def risk_scan(metrics: Optional[dict] = None) -> dict:
    """
    Score the live business risks and return them ordered worst-first.
    """
    trace_emit("note", "Evaluating overall runway risk")
    snap = compute_burn_and_runway()
    runway = snap["runway_months"] or 999
    burn = snap["monthly_burn"]
    cash = snap["cash_in_bank"]

    items: list[dict] = []

    if runway < 6:
        sev = "HIGH"
    elif runway < 12:
        sev = "MED"
    else:
        sev = "LOW"
    items.append({
        "name": "Runway",
        "severity": sev,
        "likelihood": "Realised" if runway < 12 else "Possible",
        "impact": f"{snap['runway_months']} months of cash at current burn",
        "mitigation": "Trim discretionary spend OR begin fundraising conversations now.",
    })

    trace_emit("note", "Calculating burn intensity vs cash balance")
    burn_pct = (burn / cash * 100) if cash > 0 else 100
    if burn_pct > 8:
        sev = "HIGH"
    elif burn_pct > 5:
        sev = "MED"
    else:
        sev = "LOW"
    items.append({
        "name": "Burn intensity",
        "severity": sev,
        "likelihood": "Realised",
        "impact": f"Monthly burn is {burn_pct:.1f}% of cash balance",
        "mitigation": "Cap monthly burn at 5% of cash — defer non-critical hires.",
    })

    trace_emit("note", "Scanning unit economics for negative-margin SKUs")
    data = load_sample_data()
    orders = data["orders"]
    cm2_pos = 0
    for o in orders:
        cm2 = o["aov"] - o["discount"] - o["cogs"] - o["delivery_cost"] - (o["aov"] * o["platform_fee_pct"])
        if cm2 > 0:
            cm2_pos += 1
    pct_pos = (cm2_pos / len(orders) * 100) if orders else 0
    if pct_pos < 50:
        sev = "HIGH"
    elif pct_pos < 80:
        sev = "MED"
    else:
        sev = "LOW"
    items.append({
        "name": "Unit economics",
        "severity": sev,
        "likelihood": "Realised",
        "impact": f"{pct_pos:.0f}% of orders are CM2-positive (sample)",
        "mitigation": "Tighten discount ladder; renegotiate platform fee on CM2-negative SKUs.",
    })

    items.append({
        "name": "Vertical concentration",
        "severity": "MED",
        "likelihood": "Possible",
        "impact": "Single-vertical revenue exposure (no diversification buffer)",
        "mitigation": "Carve a small experimental allocation toward a second vertical.",
    })

    rank = {"HIGH": 0, "MED": 1, "LOW": 2}
    items.sort(key=lambda r: rank.get(r["severity"], 9))

    return {
        "as_of": snap,
        "items": items,
    }

def stress_test(metric: str, shock_pct: float) -> dict:
    """
    Apply a percentage shock to one metric and project the impact.
    """
    trace_emit("note", f"Applying {shock_pct}% shock to {metric}")
    data = load_sample_data()
    growth = data.get("growth", {})
    snap = compute_burn_and_runway(data)
    metric = metric.lower()
    factor = 1 + (shock_pct / 100.0)

    baseline = {
        "churn":     growth.get("monthly_churn_pct"),
        "cac":       round((growth.get("marketing_spend", 0) /
                            max(growth.get("new_customers_acquired", 1), 1)), 2),
        "burn":      snap["monthly_burn"],
        "aov":       growth.get("aov"),
        "discount":  None,
    }

    impact: dict = {"metric": metric, "shock_pct": shock_pct, "baseline": baseline.get(metric)}

    if metric == "churn":
        trace_emit("note", "Re-calculating LTV with shocked churn rate")
        old_churn = baseline["churn"] or 0.0
        new_churn = old_churn * factor
        aov = growth.get("aov", 0)
        avg_orders = growth.get("avg_orders_per_month", 0)
        gm_pct = 1 - (growth.get("cogs", 0) / max(aov, 1))
        old_ltv = (aov * avg_orders * gm_pct) / (old_churn / 100) if old_churn else 0
        new_ltv = (aov * avg_orders * gm_pct) / (new_churn / 100) if new_churn else 0
        impact.update({
            "old_value": round(old_churn, 2),
            "new_value": round(new_churn, 2),
            "old_ltv":   round(old_ltv, 2),
            "new_ltv":   round(new_ltv, 2),
            "delta_ltv": round(new_ltv - old_ltv, 2),
        })

    elif metric == "burn":
        trace_emit("note", "Projecting new runway based on shocked burn")
        old_burn = baseline["burn"] or 0
        new_burn = old_burn * factor
        cash = snap["cash_in_bank"]
        impact.update({
            "old_value": round(old_burn, 2),
            "new_value": round(new_burn, 2),
            "old_runway_mo": round(cash / old_burn, 1) if old_burn else None,
            "new_runway_mo": round(cash / new_burn, 1) if new_burn else None,
        })

    elif metric == "cac":
        old_cac = baseline["cac"] or 0
        new_cac = old_cac * factor
        impact.update({
            "old_value": round(old_cac, 2),
            "new_value": round(new_cac, 2),
            "comment": "LTV unchanged — LTV:CAC ratio shifts inversely with this shock.",
        })

    else:
        impact["comment"] = f"Metric '{metric}' not yet wired for stress testing."

    return impact

def compute_tripwires() -> dict:
    """
    Cash-side guardrails that should fire as conditions are crossed.
    """
    snap = compute_burn_and_runway()
    cash = snap["cash_in_bank"]
    burn = snap["monthly_burn"]
    runway = snap["runway_months"] or 0

    items = [
        {
            "condition": f"Cash < ₹{cash * 0.8:,.0f}",
            "action":    "Freeze net-new hires; review every spend ≥ ₹2L.",
            "fired":     False,
        },
        {
            "condition": f"Monthly burn > ₹{burn * 1.15:,.0f}",
            "action":    "Audit marketing channels — kill any with payback > 9 months.",
            "fired":     False,
        },
        {
            "condition": "Runway < 9 months",
            "action":    "Open fundraising conversations this week.",
            "fired":     runway < 9 if runway else False,
        },
        {
            "condition": "Runway < 6 months",
            "action":    "Emergency: trim variable costs 20%, bridge-loan options on the table.",
            "fired":     runway < 6 if runway else False,
        },
    ]

    return {"as_of": snap, "items": items}
