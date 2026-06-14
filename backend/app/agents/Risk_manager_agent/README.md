# Risk Manager Agent

> **Role:** Threat radar · **Horizon:** This week → next quarter · **Color:** `#ff3d5a`

## What it does
The Risk Manager is the paranoid one. It looks at the same dashboard
metrics as the other agents but asks **"what could go wrong?"** — burn
shocks, churn spikes, CAC inflation, unit-economics decay, concentration
risk in a single segment, FX, regulatory, supplier.

It quantifies risks in ₹ or runway-months so the CEO can act on them.

## When to pick this agent
- Pre-board-meeting sanity check
- Before signing off on a budget the Capital Allocator proposed
- When the dashboard shows a yellow/red signal and the CEO wants context
- "What is the worst that could happen this quarter?"

## Inputs it expects
- Current cash, burn, churn, CAC, LTV (from the dashboard)
- Optional: pending commitments, supplier concentration, top-customer share

## Outputs it produces
- A risk snapshot with 🟢 / 🟡 / 🔴 statuses
- Top-3 risks with likelihood × impact × mitigation
- A stress-test of the user's question (worst-case numbers)
- One concrete mitigation action for this week

## Demo prompt for judges
> "If churn climbs from 3.1% to 5% over the next two quarters, what
> happens to LTV, CAC payback, and runway? What should we do this week?"

## Files
- `agent.py` — agent class and registry metadata
- `prompts.py` — system prompt
- `__init__.py` — package exports

## Sibling agents
- Stress-tests plans from [Financial Strategist](../Financial_Strategist/README.md)
  and [Capital Allocator](../capital_allocator_agent/README.md).
- Pulls live cash/burn signals from [Cashflow Sentinel](../Cashflow_sentinel_agent/README.md).
