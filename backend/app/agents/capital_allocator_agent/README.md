# Capital Allocator Agent

> **Role:** Spend optimiser · **Horizon:** 1–2 quarters · **Color:** `#ffb020`

## What it does
The Capital Allocator answers a very specific question: **"Given a fixed
budget, what is the best way to split it across marketing, ops, hiring,
R&D, expansion, and reserves?"**

It is the agent you ask once the [Financial Strategist](../Financial_Strategist/README.md)
has chosen a scenario and you need to turn it into a line-item budget.

## When to pick this agent
- Monthly / quarterly budget review
- "I have ₹X to spend next quarter — where should it go?"
- Pressure-testing a finance plan that ops or marketing has proposed
- Stress-testing reallocation ("what if we move 10% from marketing to ops?")

## Inputs it expects
- Total budget for the period
- Current split across categories (the dashboard provides marketing spend
  and cash usage; the rest you supply)
- Any hard constraints ("hiring freeze", "double down on Copilot")

## Outputs it produces
- A proposed split that sums to 100%
- Expected return and payback per category
- One short sentence on the downside if the bet is wrong

## Demo prompt for judges
> "Next quarter we have ₹1.2Cr to deploy across marketing, ops, hiring, and
> reserves. Current LTV:CAC is 4.2x. How should we split it to keep runway
> above 14 months?"

## Files
- `agent.py` — agent class and registry metadata
- `prompts.py` — system prompt
- `__init__.py` — package exports

## Sibling agents
- Receives the chosen scenario from [Financial Strategist](../Financial_Strategist/README.md).
- Hands off to [Risk Manager](../Risk_manager_agent/README.md) to stress-test.
- Pulls CAC/LTV inputs from [Growth Analyst](../Growth_analyst_agent/README.md).
