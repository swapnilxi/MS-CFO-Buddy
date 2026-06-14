import json
from langchain_core.tools import tool
from app.observability.tracer import emit as trace_emit

@tool
def calculate_devtools_metrics(
    total_developers: int,
    enterprise_accounts: int,
    avg_revenue_per_enterprise: float,
    github_copilot_users: int,
    copilot_yearly_price: float
) -> str:
    """
    Calculates GitHub ARR and ecosystem value.
    
    Args:
        total_developers: Total number of active developers on GitHub (in millions)
        enterprise_accounts: Total number of enterprise orgs paying for GitHub
        avg_revenue_per_enterprise: Average yearly revenue per enterprise account
        github_copilot_users: Number of developers paying for GitHub Copilot (in millions)
        copilot_yearly_price: Yearly price for GitHub Copilot per user
    """
    trace_emit("note", "calculating GitHub Enterprise ARR")
    enterprise_arr = enterprise_accounts * avg_revenue_per_enterprise
    
    trace_emit("note", "calculating GitHub Copilot ARR")
    copilot_arr = github_copilot_users * 1000000 * copilot_yearly_price
    
    total_arr = enterprise_arr + copilot_arr

    result = {
        "ecosystem_scale": {
            "total_developers_millions": total_developers,
            "copilot_penetration_pct": f"{round((github_copilot_users / total_developers) * 100, 1)}%" if total_developers > 0 else "0%"
        },
        "revenue_run_rate": {
            "enterprise_arr": round(enterprise_arr, 2),
            "copilot_arr": round(copilot_arr, 2),
            "total_github_arr": round(total_arr, 2)
        }
    }

    return json.dumps(result, indent=2)
