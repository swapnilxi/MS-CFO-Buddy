# UI Agents Module

> Source: `ui/src/components/agents/` · Backend twin: `backend/agents/`

## What lives here

| File | What it does |
|---|---|
| `agents.js` | Hard-coded fallback roster + the `DEFAULT_AGENT_ID` constant. |
| `AgentPicker.jsx` | The chip-style multi-select that sits above the chat input. |
| `AgentReplyCard.jsx` | The labelled bubble used when several agents reply at once. |
| `README.md` | This file. |

## How agent selection flows end-to-end

```
   ┌──────────────────────┐
   │  AgentPicker.jsx     │   ← chips, multi-select
   └──────────┬───────────┘
              │ onChange(ids: string[])
              ▼
   ┌──────────────────────┐
   │   App.jsx state      │   ← `selectedAgents`
   └──────────┬───────────┘
              │ body: { message, agents: ids }
              ▼
   ┌──────────────────────┐
   │  POST /chat (backend)│   ← fans out to each agent
   └──────────┬───────────┘
              │ { response, metrics, responses: [...] }
              ▼
   ┌──────────────────────┐
   │  Chat panel          │
   │  • 0 selected → one default bubble
   │  • 1 selected → one labelled bubble
   │  • N selected → N AgentReplyCards in order
   └──────────────────────┘
```

## Rules

- **Source of truth = backend.** `AgentPicker` always tries `GET /agents`
  first; `agents.js` is only used while loading or if the backend is offline.
- **Empty selection = default.** When `selectedAgents` is empty, no
  `agents` field is sent — the backend uses the original `SYSTEM_PROMPT`
  path (preserves the existing dashboard behaviour).
- **Double-click = solo.** A power-user shortcut to pick exactly one agent.
- **The `<metrics>` block still drives the dashboard.** When multiple
  agents reply, the backend returns the first non-null metrics block as
  the primary one so the charts keep refreshing.

## Adding a new agent (UI side)

In most cases you only need to:

1. Add a folder in `backend/agents/` and register it in `registry.py`.
2. Refresh the UI — `AgentPicker` discovers the new agent via `/agents`.

Only edit `agents.js` if you also want the new agent to show up when the
backend is offline (judges' demo machines, mostly).
