import json
from langchain_core.tools import tool
from app.observability.tracer import emit as trace_emit

@tool
def calculate_collab_metrics(
    teams_mau: int,
    teams_premium_users: int,
    premium_monthly_price: float,
    telecom_revenue: float
) -> str:
    """
    Calculates Microsoft Teams collaboration monetization and penetration.
    
    Args:
        teams_mau: Total Monthly Active Users on Teams (in millions)
        teams_premium_users: Number of users paying for Teams Premium (in millions)
        premium_monthly_price: Monthly price of Teams Premium per user
        telecom_revenue: Additional revenue from Teams Phone/Rooms/Telecom
    """
    trace_emit("note", "calculating Premium Penetration")
    premium_penetration = (teams_premium_users / teams_mau) * 100 if teams_mau > 0 else 0
    
    trace_emit("note", "calculating Collaboration ARR")
    premium_arr = teams_premium_users * 1000000 * premium_monthly_price * 12
    total_collab_revenue = premium_arr + telecom_revenue

    result = {
        "user_metrics": {
            "total_mau_millions": teams_mau,
            "premium_users_millions": teams_premium_users,
            "premium_penetration_pct": f"{round(premium_penetration, 1)}%"
        },
        "financials": {
            "teams_premium_arr": round(premium_arr, 2),
            "telecom_rooms_revenue": round(telecom_revenue, 2),
            "total_collab_monetization": round(total_collab_revenue, 2)
        }
    }

    return json.dumps(result, indent=2)
