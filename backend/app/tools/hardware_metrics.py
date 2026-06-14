import json
from langchain_core.tools import tool
from app.observability.tracer import emit as trace_emit

@tool
def calculate_xbox_economics(
    console_price: float,
    console_cogs: float,
    software_attach_rate: float,
    game_avg_price: float,
    software_margin_pct: float
) -> str:
    """
    Calculates the blended hardware and software ecosystem margin for Xbox.
    
    Args:
        console_price: Retail price of the console
        console_cogs: Cost to manufacture the console
        software_attach_rate: Average number of games bought per console
        game_avg_price: Average price of a game
        software_margin_pct: Profit margin percentage on software sales (e.g. 70 for 70%)
    """
    trace_emit("note", "calculating Hardware Margin")
    hardware_margin = console_price - console_cogs

    trace_emit("note", "calculating Software Ecosystem Value")
    software_revenue = software_attach_rate * game_avg_price
    software_profit = software_revenue * (software_margin_pct / 100)

    trace_emit("note", "calculating Blended Margin")
    total_revenue = console_price + software_revenue
    total_profit = hardware_margin + software_profit
    blended_margin_pct = (total_profit / total_revenue) * 100 if total_revenue > 0 else 0

    result = {
        "hardware": {
            "margin_amount": round(hardware_margin, 2),
            "status": "Loss Leader" if hardware_margin < 0 else "Profitable"
        },
        "software": {
            "attach_revenue": round(software_revenue, 2),
            "ecosystem_profit": round(software_profit, 2)
        },
        "blended": {
            "total_profit": round(total_profit, 2),
            "margin_percentage": f"{round(blended_margin_pct, 1)}%"
        }
    }

    return json.dumps(result, indent=2)
