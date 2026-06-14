# Unit Economics Agent

> **Role:** CM1 / CM2 / CM3 surgeon · **Horizon:** Per-seat / per-workload · **Color:** `#00d87a`

## What it does
The Unit Economics Agent decomposes every seat or workload into its
contribution margin layers:

```
CM1 = Seat/Consumption Revenue - Discount - COGS (cloud hosting)
CM2 = CM1 - Support & Delivery Cost - Partner/Channel Fee
CM3 = CM2 - Datacenter Overhead
```

It is the agent you ask whenever someone proposes a discount, a pricing
change, or a new go-to-market model.

## When to pick this agent
- Pricing or discount what-ifs ("test a 10% Copilot price change")
- Reviewing CM2 health across products / segments
- Diagnosing why margins are slipping despite revenue growth
- Pre-launch margin check for a new SKU or Azure region

## Inputs it expects
- Seat/consumption price, discount %, COGS, support cost, partner fee, datacenter overhead
- The `discount_impact_analysis` and `unit_economics_quality` tools in
  `backend/tools/` already provide these from sample data.

## Outputs it produces
- A full CM1/CM2/CM3 stack
- Health flag per layer
- A what-if recomputation if the user proposed a change
- The single knob to turn this week

## Demo prompt for judges
> "What happens to CM2 if we run a 10% Copilot price change on M365 Commercial
> for the next 30 days?"

## Files
- `agent.py` — agent class and registry metadata
- `prompts.py` — system prompt
- `__init__.py` — package exports

## Sibling agents
- Feeds margin signals into [Growth Analyst](../Growth_analyst_agent/README.md)
  (LTV calculation needs gross margin).
- Hands off to [Risk Manager](../Risk_manager_agent/README.md) when CM2 turns
  red across many workloads.
