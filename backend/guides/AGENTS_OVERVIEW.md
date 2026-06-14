# Microsoft Command Center — Agent Roster

> A judge-friendly tour of every CFO Buddy agent. Each agent lives in its
> own folder under `backend/agents/` and is fully self-contained: one
> system prompt, one agent class, one README.

## The cast

| # | Agent | Role | Color | Folder |
|---|---|---|---|---|
| 1 | 🤖 **AI Finance Agent** | Default CFO co-pilot | `#00e0b8` | [AI_Finance_agent/](./AI_Finance_agent/README.md) |
| 2 | 🧭 **Financial Strategist** | Long-term planner | `#2d88ff` | [Financial_Strategist/](./Financial_Strategist/README.md) |
| 3 | 💰 **Capital Allocator** | Spend optimiser | `#ffb020` | [capital_allocator_agent/](./capital_allocator_agent/README.md) |
| 4 | 🛡️ **Risk Manager** | Threat radar | `#ff3d5a` | [Risk_manager_agent/](./Risk_manager_agent/README.md) |
| 5 | 📈 **Growth Analyst** | Funnel detective | `#5aa8ff` | [Growth_analyst_agent/](./Growth_analyst_agent/README.md) |
| 6 | ⚙️ **Unit Economics** | CM1/CM2/CM3 surgeon | `#00d87a` | [Unit_economics_agent/](./Unit_economics_agent/README.md) |
| 7 | 💧 **Cashflow Sentinel** | Real-time cash watch | `#1a6ee8` | [Cashflow_sentinel_agent/](./Cashflow_sentinel_agent/README.md) |

The first four are the **mandatory hackathon agents**. The remaining
three are supporting specialists that demonstrate how the architecture
scales — adding an agent is a single folder and one line in
[`registry.py`](./registry.py).

## How the agents work together

```
                ┌───────────────────────────────┐
                │  Financial Strategist  🧭     │   (chooses the scenario)
                └────────────┬──────────────────┘
                             │
              ┌──────────────┼──────────────┐
              ▼              ▼              ▼
   ┌────────────────┐ ┌────────────┐ ┌────────────────┐
   │ Capital        │ │ Growth     │ │ Unit Economics │
   │ Allocator 💰   │ │ Analyst 📈 │ │ ⚙️             │
   └───────┬────────┘ └─────┬──────┘ └────────┬───────┘
           │                │                 │
           └──────► Risk Manager 🛡️ ◄─────────┘
                          ▲
                          │
                  Cashflow Sentinel 💧  (always-on watcher)
                          ▲
                          │
                  AI Finance Agent 🤖  (default chat surface)
```

## Architecture

Each agent folder follows the same shape:

```
<agent_name>/
├── __init__.py         # exports META, AgentClass, build()
├── agent.py            # AgentMeta + BaseAgent subclass
├── prompts.py          # the system prompt (the "personality")
└── README.md           # this judge-facing card
```

The shared contract is in [`base.py`](./base.py):

- `AgentMeta` — id, name, emoji, color, role, one_liner, tags
- `BaseAgent` — one method `respond(message, history, context)` that
  composes the system prompt + history + user message and calls the LLM.

The runtime registry is in [`registry.py`](./registry.py):

- `list_agents()` — used by `/agents` API to populate the UI picker.
- `build_registry(llm_fn)` — instantiates every agent for the current
  LLM provider (Ollama for local, Bedrock for prod).
- `get_agent(registry, agent_id)` — id lookup with a friendly error.

## Adding a new agent in 4 steps

1. `mkdir backend/agents/My_new_agent`
2. Copy any existing agent's four files and rename the class.
3. Edit `prompts.py` with the system prompt and `agent.py` with the
   `AgentMeta` (id, color, emoji, role, one-liner, tags).
4. Append the module to `_AGENT_MODULES` in `registry.py`. Done — the
   UI picker auto-discovers it via `/agents`.

## Multi-agent mode

The UI supports selecting **one or many** agents at once. When multiple
agents are selected, the backend fans the user's question out to each
agent and the UI renders each reply as a labelled message — so judges
can literally see "what does the Risk Manager say vs the Capital
Allocator?" side-by-side on the same prompt.

## Demo prompts (one per agent)

| Agent | Prompt to try |
|---|---|
| AI Finance | "What's our runway, and what if burn drops to ₹280k?" |
| Financial Strategist | "Model 18 months of runway given current cash and hiring plans." |
| Capital Allocator | "₹1.2Cr next quarter — how do I split it across marketing, ops, hiring?" |
| Risk Manager | "If churn climbs from 3.1% to 5%, what breaks first?" |
| Growth Analyst | "AOV ₹520, COGS ₹180, churn 3.1%, spend ₹8L, 1.9k customers — compute LTV and CAC." |
| Unit Economics | "What happens to CM2 under a 10% Copilot price change on M365 Commercial?" |
| Cashflow Sentinel | "Cash pulse — and what changes if I approve a ₹40L invoice this week?" |
