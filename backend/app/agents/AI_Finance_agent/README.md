# AI Finance Agent

> **Role:** Default CFO co-pilot · **Horizon:** Always-on · **Color:** `#00e0b8`

## What it does
The AI Finance Agent is the **default** agent in Microsoft Command Center.
It answers everyday CFO questions — margin, churn, runway, CAC, LTV —
and refreshes the dashboard charts via the `<metrics>` block in every reply.

If the user does not pick an agent, the system falls back to this one.

## When to pick this agent
- "Quick" questions: status of any KPI, a single what-if, a definition.
- File uploads (P&L, cohort export) — this agent summarises them.
- The CEO is exploring and doesn't yet know which specialist to ask.

## Inputs it expects
- A free-form question.
- Optionally an uploaded file (PDF / CSV / XLSX / DOCX / image).

## Outputs it produces
- A short, friendly answer.
- A `<metrics>` JSON block at the end — the UI parses this and re-renders
  the dashboard charts in real time.

## Demo prompt for judges
> "What's our runway, and what would change if monthly burn dropped to ₹280k?"

## Files
- `agent.py` — agent class and registry metadata
- `prompts.py` — system prompt
- `__init__.py` — package exports

## Sibling agents
- Hand off to [Financial Strategist](../Financial_Strategist/README.md) for
  multi-quarter scenarios.
- Hand off to [Unit Economics](../Unit_economics_agent/README.md) for
  deep CM1/CM2/CM3 cuts.
