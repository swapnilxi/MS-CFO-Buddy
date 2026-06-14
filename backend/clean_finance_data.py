import os
import json

# 1. Update sample_data.json
sample_path = 'app/data/sample_data.json'
with open(sample_path, 'r', encoding='utf-8') as f:
    data = json.load(f)

if "scenarios_config" in data:
    data["scenarios_config"] = {
        "default_target_runway_months": 24,
        "scenarios": [
            {
                "label": "Conservative",
                "burn_multiplier": 0.85,
                "note": "Cap AI infrastructure spend; defer new data center builds in EMEA; trim Marketing."
            },
            {
                "label": "Base",
                "burn_multiplier": 1.0,
                "note": "Hold current Azure CapEx run rate; ship Copilot expansions on schedule."
            },
            {
                "label": "Aggressive",
                "burn_multiplier": 1.2,
                "note": "Front-load GPU cluster acquisitions; aggressive rollout of localized LLM models."
            }
        ]
    }

if "cash_in_bank" in data:
    data["cash_in_bank"] = 80000000000  # 80 Billion

if "monthly_fixed_costs" in data:
    data["monthly_fixed_costs"] = 4000000000  # 4 Billion

if "growth" in data:
    data["growth"] = {
        "aov": 1500,
        "cogs": 300,
        "avg_orders_per_month": 5.0,
        "monthly_churn_pct": 1.2,
        "marketing_spend": 2500000000,
        "new_customers_acquired": 150000
    }

with open(sample_path, 'w', encoding='utf-8') as f:
    json.dump(data, f, indent=2)

# 2. Update AgentCard.jsx
agent_card_path = '../../grab-cfobuddy-ui/src/components/agents/AgentCard.jsx'
if os.path.exists(agent_card_path):
    with open(agent_card_path, 'r', encoding='utf-8') as f:
        content = f.read()
    content = content.replace('₹', '$')
    with open(agent_card_path, 'w', encoding='utf-8') as f:
        f.write(content)

# 3. Update backend utils formatting (Crores/Lakhs -> Billions/Millions)
utils_path = 'app/agents/_shared/utils.py'
if os.path.exists(utils_path):
    with open(utils_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # Replace rupees with dollars
    content = content.replace('₹', '$')
    content = content.replace('INR formatter: 4300000 -> \'$43.0L\'', 'Compact USD formatter')
    
    # We'll just replace the Cr/L logic roughly:
    # 1_00_00_000 -> 1_000_000_000 (B)
    # 1_00_000 -> 1_000_000 (M)
    content = content.replace('av / 1_00_00_000:.2f}Cr', 'av / 1_000_000_000:.2f}B')
    content = content.replace('av / 1_00_000:.1f}L', 'av / 1_000_000:.1f}M')
    content = content.replace('1_00_00_000', '1_000_000_000')
    content = content.replace('1_00_000', '1_000_000')
    
    with open(utils_path, 'w', encoding='utf-8') as f:
        f.write(content)

print("Finance data cleaned!")
