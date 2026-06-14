# Growth Analyst Agent

> **Role:** Funnel detective · **Horizon:** Week → quarter · **Color:** `#5aa8ff`

## What it does
The Growth Analyst owns the **growth funnel maths**: CAC, LTV, LTV:CAC,
payback, cohort retention, channel ROI. It is the agent the CEO asks
"are we spending well?" and "where does our next customer come from?"

## When to pick this agent
- Monthly growth review
- Diagnosing a CAC spike or LTV dip
- Pre-launch math for a new acquisition channel
- Cohort retention analysis on uploaded exports

## Inputs it expects
- Marketing spend, new customers acquired, AOV, COGS, monthly churn,
  orders per customer per month
- Optional: cohort CSV/XLSX upload (the AI Finance Agent extracts text)

## Outputs it produces
- Current CAC, LTV, LTV:CAC, payback months — with trend
- Plain-text formula walkthrough
- One specific experiment for next week

## Demo prompt for judges
> "AOV is ₹520, COGS is ₹180, churn is 3.1%, marketing spend was ₹8L and
> we acquired 1,900 customers. Compute LTV, CAC and payback, and tell me
> which lever I should pull first."

## Files
- `agent.py` — agent class and registry metadata
- `prompts.py` — system prompt
- `__init__.py` — package exports

## Sibling agents
- Feeds CAC/LTV inputs into [Capital Allocator](../capital_allocator_agent/README.md).
- Hands off to [Unit Economics](../Unit_economics_agent/README.md) for
  per-order margin breakdowns.
