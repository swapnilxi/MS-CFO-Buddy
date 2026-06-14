# Microsoft CFOBuddy — Unified Command Center UI

A merged, three-pane financial-intelligence dashboard for the Microsoft everyday-everything
app. The Microsoft Command Center sits at the centre, an icon-based feature sidebar
runs down the left, and a collapsible agent chat lives on the right.

---

## What this build does

This UI takes the components that were previously scattered across
`src/App.jsx`, `src/components/agents/*`, `src/components/unit_economics/*`,
and `src/pages/Microsoft/components/MicrosoftCommandCenter.tsx` and stitches them
into a single layout under `src/pages/Microsoft/components/CommandLayout.tsx`.

The layout is the **single entry point** (used by both `src/App.jsx` and
`src/pages/Microsoft/page.tsx`). It composes three regions:

```
┌──────┬─────────────────────────────────────────────┬──────────────────┐
│      │                                             │                  │
│  ◧   │           Microsoft COMMAND CENTER               │   CFO BUDDY      │
│      │   ┌────┬─────────┬──────────┬───────────┐   │   (chat +        │
│ Feat │   │Overall │Food │ Car │ Pay │          │   │    agents +      │
│ icons│   └────┴─────────┴──────────┴───────────┘   │    workflows)    │
│      │                                             │                  │
│      │      KPIs · charts · expandable cards       │   collapsible →  │
│      │                                             │                  │
└──────┴─────────────────────────────────────────────┴──────────────────┘
   56px                 1fr                                 400px
```

---

## Features delivered

### Left sidebar — features (icon nav)
Each feature switches the centre pane. The active feature gets a
green left-rail accent.

| Icon | Feature           | Status   | What it shows                                                          |
|:----:|-------------------|----------|------------------------------------------------------------------------|
|  ▦   | **Command Center**| ✅ live  | Full Microsoft dashboards — Overall, MicrosoftFood, MicrosoftCar, MicrosoftPay tabs.       |
|  ▤   | **Unit Economics**| ✅ live  | CAC / ARPU / Churn / Margin sliders, break-even chart, agent advice.   |
|  ◉   | **Live Signals**  | 📐 stub  | Streaming green/amber/red signal board (placeholder — agent-fillable). |
|  ⛯   | **Agent Roster**  | ✅ live  | All registered agents + workflows, fetched live from `/agents`/`/workflows`. |
|  ☰   | **Logs**          | 📐 stub  | Agent activity, tool calls, LLM traces (placeholder).                  |
|  ⟳   | **History**       | 📐 stub  | Past chat sessions, replayable (placeholder).                          |
|  ⚙   | Settings (footer) | 📐 stub  | Reserved.                                                              |
|  💬  | Chat toggle       | ✅ live  | Collapses / re-opens the right chat sidebar.                           |
|  CEO | Avatar            | ✅ live  | Static role indicator.                                                 |

### Center pane — Microsoft Command Center
The original `MicrosoftCommandCenter.tsx` is preserved **unchanged**. It still
exposes its four tabs (Overall / MicrosoftFood / MicrosoftCar / MicrosoftPay) with:
- 4-up summary KPIs on Overall, 3-up KPIs per vertical
- GMV trend, CM, take-rate, default-rate, TPV-by-product charts
- Expandable vertical cards with a "VIEW FULL →" jump button
- Live SGT clock + LIVE pulse badge in its built-in nav

### Right sidebar — CFO Buddy chat (collapsible)
- **Chat thread** with the multi-agent backend (`POST /chat`).
- **Agent / Workflow picker** docked above the input (toggle tab between
  "AGENTS" multi-select chips and "WORKFLOWS" preset bundles).
- **Workflows**: Board Prep, Growth Review, Pricing Decision, Daily Pulse,
  Fundraise Prep, Full CFO Council — each pre-selects agents and suggests a prompt.
- **Structured agent reply cards** — KPI grid, CM-stack, scenarios, allocation,
  risks, tripwires, forecast SVG, discount-impact, growth, ops, summary.
- **File upload** (PDF, DOCX, CSV, XLSX, image) → `POST /upload`.
- **Health pinger** → `GET /health` every 15 s, surfaces offline banner.
- **Collapse button** in the header + a floating "OPEN AGENTS" pill when closed.

### Theming
- One global colour palette (Microsoft-green dark) defined as CSS variables in
  `CommandLayout.tsx`. The old `--bg2`, `--b0`, `--cyan`, `--blue3` … vars
  are remapped onto the Microsoft palette so the imported agent reply cards
  blend in without edits.
- Outfit (sans) for headings + IBM Plex Mono for numbers & labels.

---

## File map

New files (all under `src/pages/Microsoft/components/`):

```
CommandLayout.tsx      ← root layout, error boundary, palette, health ping
FeatureSidebar.tsx     ← left icon nav (Command, Metrics, Signals, Agents, Logs, History)
AgentChatPanel.tsx     ← right chat (messages, suggestions, upload, AgentPicker, input)
AgentRosterView.tsx    ← Agents + Workflows roster page (centre when "Agents" picked)
PlaceholderView.tsx    ← reusable empty-state for Signals / Logs / History views
```

Preserved unchanged:

```
src/pages/Microsoft/components/MicrosoftCommandCenter.tsx    ← original Microsoft dashboard
src/components/agents/*                            ← AgentPicker, AgentCard, AgentReplyCard, agents.js, workflows.js
src/components/unit_economics/*                    ← UnitEconomics, sliders, BreakEvenChart, AgentAdvice, MetricsGrid
```

Updated:

```
src/App.jsx          ← now a one-liner that renders <CommandLayout/>
src/pages/Microsoft/page.tsx ← also renders <CommandLayout/> (Next-style entry)
```

---

## Running locally

```bash
cd Microsoft_cfobuddy_agent/Microsoft-cfobuddy-ui
npm install
npm run dev
```

Backend (FastAPI / Llama 3.2) is expected at `http://127.0.0.1:8000`:

```bash
uvicorn server:app --reload --port 8000
```

When the backend is offline the UI still renders — agent/workflow lists
fall back to `agents.js` / `workflows.js`, and the chat shows an offline banner.

---

## What is NOT in this build

- **Logs / History / Live Signals** views are placeholders. They render
  an empty-state card pointing the user at the chat — the agents can be
  asked to populate them via tool-calls once those backend endpoints exist.
- **Settings** icon is a visual placeholder only.
- **Persistence** — chat history is lost on refresh (use the backend's
  session store once exposed).
- **Auth** — there is no login; the "CEO" avatar is static.
