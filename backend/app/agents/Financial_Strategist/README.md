# Financial Strategist Agent

> **Role:** Long-term planner · **Horizon:** 6–24 months · **Color:** `#2d88ff`

## What it does
The Financial Strategist takes the CEO's high-level intent ("we want to accelerate
Copilot rollout in Q3", "we need 24 months of runway") and turns it into concrete
financial trajectories. It is the agent you ask **before** you make a
quarter-defining decision.

## When to pick this agent
- Pre-board-meeting scenario modelling
- Fundraising timing — "how big a round, and when?"
- Segment expansion ROI ("Productivity vs Intelligent Cloud vs More Personal Computing — where does the next $10M go?")
- Profitability vs growth trade-offs

## Inputs it expects
- Current cash, burn, revenue, and margin (the dashboard already provides these)
- A strategic question or constraint ("hit profitability by Dec 2026")
- Optional: hiring plan, expansion targets, capex needs

## Outputs it produces
- A baseline trajectory + 2–3 scenarios (Conservative / Base / Aggressive)
- Trade-off table for each scenario
- One opinionated recommendation with a "next decision this week"

## Demo prompt for judges
> "We have $4.3M cash and $350k monthly burn. The board wants 18 months of
> runway. Model what hiring and marketing spend we can sustain."

## Files
- `agent.py` — agent class and registry metadata
- `prompts.py` — system prompt (the "personality")
- `__init__.py` — package exports

## Sibling agents
This agent **delegates to**:
- [Capital Allocator](../capital_allocator_agent/README.md) for the
  spend-split inside a chosen scenario
- [Risk Manager](../Risk_manager_agent/README.md) to stress-test the plan
