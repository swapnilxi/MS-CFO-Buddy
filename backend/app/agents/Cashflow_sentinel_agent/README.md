# Cashflow Sentinel Agent

> **Role:** Real-time cash watch · **Horizon:** Day → 90 days · **Color:** `#1a6ee8`

## What it does
The Cashflow Sentinel is the **always-on watcher**. It tracks cash on
hand, monthly burn, and runway in days — not quarters — and raises
its hand the moment any of them moves materially.

Think of it as a smoke detector for the bank account.

## When to pick this agent
- Daily / weekly pulse check
- Just before approving a large invoice or hire
- When the dashboard's burn signal flips amber or red
- "What's our cash situation right now?"

## Inputs it expects
- Cash balance, monthly burn (the dashboard provides these)
- Optional: upcoming payables, expected receivables

## Outputs it produces
- Cash pulse with the three core numbers
- What changed since last check
- 30 / 60 / 90 day forecast in three scenarios
- A list of tripwires (condition → action)

## Demo prompt for judges
> "Give me the cash pulse. What changes if I approve a ₹40L vendor
> payment this week and a 3-person hire next month?"

## Files
- `agent.py` — agent class and registry metadata
- `prompts.py` — system prompt
- `__init__.py` — package exports

## Sibling agents
- Feeds the live cash signal into [Risk Manager](../Risk_manager_agent/README.md).
- Escalates to [Financial Strategist](../Financial_Strategist/README.md) when
  runway drops below 12 months.
