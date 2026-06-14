# Microsoft CFO Buddy - End-to-End Product Explainer

Audience: developers, designers, founders, judges, and anyone preparing a pitch deck or product walkthrough.

This document explains what Microsoft CFO Buddy is, why it exists, how the application works, what each screen does, how the agent system is built, and what a designer or developer should understand before extending it.

---

## 1. One-Line Summary

Microsoft CFO Buddy is a finance command center for Microsoft Corporation that combines a CEO dashboard, a multi-agent CFO copilot, public and private document comparison, RAG over Microsoft financial reports, unit-economics simulation, observability logs, and optional voice interaction.

---

## 2. Product Idea

Microsoft is a multi-segment business with Productivity & Business Processes, Intelligent Cloud, and More Personal Computing. A CEO or CFO needs to answer questions like:

- Are we growing profitably?
- Which segment is creating or consuming cash?
- What changed versus last quarter?
- What risks should leadership act on today?
- What happens if we change Copilot pricing, accelerate Azure datacenter capex, or reallocate marketing budget?
- Can private internal notes change the answer compared with public investor reports?

Microsoft CFO Buddy turns those questions into an interactive command center.

Instead of a static dashboard, the product gives leadership a live finance workspace where:

- The dashboard summarizes group and segment performance.
- AI agents explain numbers and debate actions from different finance roles.
- Uploaded Microsoft reports become searchable knowledge.
- Private documents can be compared against the public knowledge base without permanently storing them.
- Charts, cards, citations, and logs make AI output easier to inspect.
- Voice mode enables hands-free CFO-style conversation.

---

## 3. Target Users

### CEO / Founder

Needs quick, board-ready answers and action items. The product gives them top risks, segment status, CEO action items, and agent recommendations.

### CFO / Finance Team

Needs deeper analysis, unit economics, scenario planning, capital allocation, runway, margin, and risk explanation.

### Strategy / Growth Team

Needs to test growth levers such as discounts, CAC, payback, churn, ARPU, and contribution margin.

### Designer

Needs to understand the interface metaphor: this is not a marketing website. It is an operational command center for repeated executive use.

### Developer

Needs to understand the backend contracts, agent registry, RAG pipeline, UI views, and extension points.

---

## 4. Core Value Proposition

Microsoft CFO Buddy helps leaders move from "what happened?" to "what should we do next?".

The product does this through four layers:

1. Financial dashboard: structured KPIs, segment charts, action items, recent actions.
2. Knowledge layer: Microsoft reports, earnings decks, prepared remarks, uploads, and pgvector retrieval.
3. Agent layer: specialist finance agents with tools and structured cards.
4. Decision layer: workflows, compare mode, simulations, citations, and logs.

---

## 5. High-Level Architecture

```text
User
  |
  v
React / Vite UI
  |
  | REST + WebSocket
  v
FastAPI Backend
  |
  |-- Dashboard APIs
  |-- Chat / Multi-agent APIs
  |-- Compare Response APIs
  |-- FAQ APIs
  |-- Logger / Session APIs
  |-- Voice WebSocket
  |
  v
Agent Runtime
  |
  |-- AI Finance Agent
  |-- Financial Strategist
  |-- Capital Allocator
  |-- Risk Manager
  |-- Growth Analyst
  |-- Unit Economics Agent
  |-- Cashflow Sentinel
  |
  v
RAG + Tools + LLM
  |
  |-- Microsoft reports and uploaded docs
  |-- Neon Postgres / pgvector
  |-- AWS Bedrock embeddings / LLM
  |-- Ollama fallback
  |-- Optional Neon MCP sync
```

---

## 6. Repository Map

Important folders:

```text
Microsoft_cfobuddy_agent/
  backend/
    main.py                         FastAPI application and API routes
    data/
      sample_data.json              Dashboard seed/cache data
      Microsoft Reports/                 Public Microsoft reports, presentations, transcripts
      faqs.sqlite                   FAQ prompt persistence
    rag_engine/                     Extraction, chunking, embeddings, retrieval, pgvector store
    agents/                         Multi-agent runtime and specialist agents
    compare/                        Session-only private document store
    voice_engine/                   AWS Nova Sonic voice streaming
    observability/                  In-memory traces for Logger tab
    tools/                          Agent tools for finance, risk, RAG, metrics, etc.
    mcp/                            Neon MCP integration

  ms-cfobuddy-ui/
    src/pages/microsoft/components/      Command center UI components
    src/components/agents/          Agent picker and reply cards
    src/components/unit_economics/  Financial simulation tool
    src/components/voice/           Browser audio capture/playback/WebSocket hooks
```

---

## 7. Main Application Screens

### 7.1 Command Center

File: `ms-cfobuddy-ui/src/pages/microsoft/components/MicrosoftCommandCenter.tsx`

This is the main executive dashboard. It presents:

- Business Health Quick View
- Group revenue, Microsoft Cloud revenue, operating income, operating margin, free cash flow
- Segment performance for Productivity & Business Processes, Intelligent Cloud, and More Personal Computing
- Revenue by segment
- CEO Action Items
- Recent Actions
- Customer / Enterprise satisfaction analysis
- AI-generated segment explanations

The dashboard is built around Q4 2025 sample data in `backend/data/sample_data.json`.

Design intent:

- Dense, operational, and executive-facing.
- Dark and light theme support.
- Microsoft Blue is the primary brand signal.
- Charts are compact and decision-oriented, not decorative.
- AI outputs appear as cards and action recommendations, not long essays.

### 7.2 Agent Chat Panel

File: `ms-cfobuddy-ui/src/pages/microsoft/components/AgentChatPanel.tsx`

The right-side chat panel is the main AI interaction surface.

Capabilities:

- Send finance questions to `/chat`.
- Select one or more agents.
- Select a preset workflow.
- Upload documents to the persistent public knowledge base through `/upload`.
- Manage FAQ prompt chips through `/faqs`.
- Display citations from retrieved sources.
- Display agent cards and inline charts.
- Start voice interaction through `/ws`.

Default behavior:

- If no agent is selected, the backend uses the default single-prompt CFO Buddy path.
- If agents are selected, the backend runs the selected agents.
- If a workflow is selected, the backend routes through LangGraph workflow orchestration.

### 7.3 Financial Simulation

File: `ms-cfobuddy-ui/src/components/unit_economics/UnitEconomics.jsx`

This screen lets the user change core unit-economics assumptions:

- CAC
- ARPU
- Churn
- Gross margin

It computes:

- LTV
- LTV:CAC ratio
- Payback period
- Break-even month
- Projection chart

The "Ask Agent" drawer gives context-aware analysis of the current slider state.

### 7.4 Compare Response

File: `ms-cfobuddy-ui/src/pages/microsoft/components/CompareResponseView.tsx`

This is a key differentiator.

It compares two answers side by side:

- Left column: public knowledge base only.
- Right column: public knowledge base plus private session-only documents.

Important behavior:

- Public uploads go to `/upload` and are persisted into pgvector.
- Private uploads go to `/compare/attach` and stay in memory only.
- Private documents are cleared when the session is cleared or expires.
- This lets users test how confidential internal files change the recommendation without polluting the shared knowledge base.

### 7.5 Agent Roster

File: `ms-cfobuddy-ui/src/pages/microsoft/components/AgentRosterView.tsx`

Shows the available specialist agents and their roles.

### 7.6 Skills View

File: `ms-cfobuddy-ui/src/pages/microsoft/components/skills/SkillsView.tsx`

Displays available product skills/capabilities.

### 7.7 How-To Map

File: `ms-cfobuddy-ui/src/pages/microsoft/components/MindmapView.tsx`

Explains how users should navigate the product and combine features.

### 7.8 Logs

File: `ms-cfobuddy-ui/src/pages/microsoft/components/LoggerView.tsx`

Uses `/sessions` and `/sessions/{trace_id}` to display backend trace timelines:

- RAG retrieval start/end
- LLM calls
- Agent execution
- Tool calls
- Errors
- Duration

This is useful for demos because it makes the AI system inspectable.

---

## 8. Left Navigation

File: `ms-cfobuddy-ui/src/pages/microsoft/components/FeatureSidebar.tsx`

Navigation items:

- Command Center
- Financial Simulation
- Compare Response
- Live Signals
- List of agents available
- List of skills available
- How-To Map
- Logs
- History

The sidebar also includes:

- Theme toggle
- Settings
- Chat show/hide
- User avatar

---

## 9. Backend Overview

File: `backend/main.py`

The backend is a FastAPI application. It owns:

- LLM provider selection
- RAG lifecycle
- Agent registry
- Workflows
- Dashboard AI generation
- FAQ persistence
- File upload and ingestion
- Compare mode private document sessions
- Observability sessions
- Voice router mounting

The backend starts with:

```bash
cd Microsoft_cfobuddy_agent/backend
python main.py
```

Default URL:

```text
http://127.0.0.1:8000
```

---

## 10. Frontend Overview

The frontend is a React + Vite application.

Start it with:

```bash
cd Microsoft_cfobuddy_agent/ms-cfobuddy-ui
npm install
npm run dev
```

The UI expects the backend at:

```text
http://127.0.0.1:8000
```

Main entry path:

```text
src/pages/microsoft/page.tsx
```

The app shell is:

```text
src/pages/microsoft/components/CommandLayout.tsx
```

---

## 11. LLM Provider Strategy

The backend supports multiple LLM modes through `LLM_PROVIDER`.

Supported values:

- `bedrock_deepseek`: default path, Bedrock DeepSeek primary with Ollama fallback.
- `ollama`: local testing through Ollama only.
- `bedrock`: legacy AWS Bedrock Claude path.

Main LLM wrapper:

```text
backend/rag_engine/llm.py
```

Default behavior for `bedrock_deepseek`:

1. Try AWS Bedrock DeepSeek.
2. If Bedrock fails, fall back to local Ollama Qwen.
3. Keep the agent loop running instead of returning a 5xx.

Useful environment variables:

```text
LLM_PROVIDER
BEDROCK_DEEPSEEK_MODEL_ID
AWS_REGION
BEDROCK_MAX_TOKENS
DEEPSEEK_THINKING_ENABLED
DEEPSEEK_REASONING_EFFORT
OLLAMA_FALLBACK_MODEL
OLLAMA_HOST
```

---

## 12. RAG Knowledge System

RAG means Retrieval-Augmented Generation. The app uses it to ground answers in Microsoft reports and uploaded documents.

Key files:

```text
backend/rag_engine/extract.py      File text extraction
backend/rag_engine/chunker.py      Text chunking
backend/rag_engine/embeddings.py   Embedding generation
backend/rag_engine/ingest.py       Text -> chunks -> embeddings -> DB rows
backend/rag_engine/retriever.py    Query embedding + similarity search
backend/rag_engine/store.py        pgvector persistence/search
backend/rag_engine/source_meta.py  Filename metadata parsing
```

RAG flow:

```text
File upload
  -> extract text
  -> parse source metadata
  -> chunk text
  -> generate embeddings
  -> write rows to pgvector
  -> later retrieve top-K chunks for a question
  -> inject retrieved context into the agent/system prompt
```

When the user asks a question, `_prefetch_kb_block()` in `main.py`:

1. Embeds the user query.
2. Searches top-K chunks.
3. Formats a system context block.
4. Builds a structured source list for the UI citations accordion.

Important design choice:

- If RAG is not configured or retrieval fails, chat still works.
- The answer may be less grounded, but the product does not crash.

---

## 13. Public vs Private Knowledge

The application has two different document modes.

### Public Knowledge Base

Endpoint:

```text
POST /upload
```

Behavior:

- Extracts file text.
- Ingests into the persistent Microsoft CFO Buddy knowledge base.
- Stores chunks in pgvector.
- Version-checks by source filename and content hash.
- Replaces old chunks if a file changes.
- Returns a finance summary.

Use this for:

- Investor reports
- Earnings presentations
- Prepared remarks
- Reports that should become part of shared knowledge

### Private Session Documents

Endpoint:

```text
POST /compare/attach
```

Behavior:

- Extracts file text.
- Stores it only in memory under a session id.
- Does not write to pgvector.
- Expires by TTL or when cleared.
- Used only in Compare Response mode.

Use this for:

- Internal memos
- Draft board notes
- Confidential commentary
- Temporary scenario files

---

## 14. Agent System

Agent registry:

```text
backend/agents/registry.py
```

Shared runtime:

```text
backend/agents/runtime.py
```

Each agent is a self-contained folder:

```text
backend/agents/<agent_name>/
  __init__.py
  agent.py
  prompts.py
  README.md
```

Registered agents:

| Agent | Role |
|---|---|
| AI Finance Agent | Default CFO copilot |
| Financial Strategist | Long-term scenarios and board-ready planning |
| Capital Allocator | Spend allocation and budget optimization |
| Risk Manager | Risk, downside, mitigation, tripwires |
| Growth Analyst | Funnel, CAC, LTV, payback, growth efficiency |
| Unit Economics Agent | CM1, CM2, CM3, discount and margin impact |
| Cashflow Sentinel | Cash watch, runway, burn, liquidity risks |

### How an Agent Responds

The `BaseAgent` contract is:

```text
user message
  -> deterministic tool plan
  -> safe tool execution
  -> tool results added to system context
  -> LLM produces final narrative
  -> runtime extracts metrics block
  -> runtime builds structured UI cards
```

Why this matters:

- Tool selection is deterministic and testable.
- Tool failures are captured instead of crashing the agent.
- The UI receives both human text and structured cards.
- Metrics can refresh charts.
- Tool calls are traced for Logger view.

---

## 15. Workflows

Workflows are preset bundles of agents.

Files:

```text
backend/agents/workflows.py
backend/agents/langgraph_workflows.py
```

Available workflows:

| Workflow | Agents |
|---|---|
| Board Prep | Financial Strategist, Risk Manager, Cashflow Sentinel |
| Growth Review | Growth Analyst, Unit Economics, AI Finance Agent |
| Pricing Decision | Unit Economics, Risk Manager, Capital Allocator |
| Daily Pulse | Cashflow Sentinel, Risk Manager |
| Fundraise Prep | Financial Strategist, Capital Allocator, Cashflow Sentinel |
| Full CFO Council | All agents |

Workflow execution uses LangGraph:

```text
START -> agent A -> agent B -> agent C -> END
```

Each later agent sees the replies from earlier agents. This makes workflow output more coherent than simply running every agent in parallel.

---

## 16. Chat Response Contract

Main endpoint:

```text
POST /chat
```

Request shape:

```json
{
  "message": "Test a 10% Copilot price change on M365 Commercial",
  "reset": false,
  "agents": ["unit_economics", "risk_manager"],
  "workflow_id": "pricing_decision"
}
```

Response shape:

```json
{
  "response": "Combined response text",
  "metrics": {},
  "responses": [
    {
      "agent_id": "risk_manager",
      "agent_name": "Risk Manager",
      "emoji": "...",
      "color": "#ff3d5a",
      "response": "Agent response text",
      "metrics": {},
      "cards": [],
      "tools_used": [],
      "sources": []
    }
  ],
  "sources": [],
  "workflow": {},
  "trace_id": "..."
}
```

The UI can render:

- Plain response text
- Multi-agent response cards
- Structured agent cards
- Source citations
- Metrics-driven chart refreshes
- Trace links for logs

---

## 17. Metrics Block Contract

Agents and the default CFO Buddy prompt can return a metrics block:

```xml
<metrics>
{
  "months": ["Q1", "Q2", "Q3", "Q4"],
  "revenue": [773, 819, 873, 906],
  "ebitda": [106, 109, 136, 148]
}
</metrics>
```

Valid keys include:

```text
months
margin
churn
net_ltv
cash
burn
revenue
ebitda
operating_income
cloud_revenue
```

Rule:

Only include arrays grounded in real data. Do not pad or fabricate values.

---

## 18. Inline Chart Contract

The agent runtime tells the LLM it may emit one chart block:

````markdown
```chart
{
  "type": "line",
  "title": "Revenue Trend",
  "x": ["Q1", "Q2", "Q3", "Q4"],
  "series": [
    { "name": "Revenue", "data": [773, 819, 873, 906] }
  ],
  "yLabel": "USD million"
}
```
````

The frontend Markdown renderer can convert this into a chart.

---

## 19. Dashboard AI Generation

Several dashboard cards are generated or refreshed by the backend and cached into `sample_data.json`.

### Customer / Enterprise Satisfaction

Endpoint:

```text
POST /satisfaction/analyze
```

Behavior:

- Runs RAG over CFO/CEO commentary and events.
- Scores satisfaction posture as `poor`, `satisfactory`, or `good`.
- Returns score, headline, drivers, reasoning, recommendations, sources.
- Caches result in `dashboard_data.customer_satisfaction`.

### Business Function Explanation

Endpoint:

```text
GET /business-function/{name}/explain
```

Supported names:

```text
productivity
intelligent_cloud
personal_computing
```

Behavior:

- Reads segment KPIs from `sample_data.json`.
- Generates CFO-grade explanation, drivers, outlook, and action items.
- Caches result under the segment.

### CEO Action Items

Endpoint:

```text
POST /ceo-actions/generate
```

Behavior:

- Reads dashboard signals.
- Generates two CEO-level action items.
- First item is an approval-style item.
- Second item is a recommendation-style item.
- Caches result in `dashboard_data.ceo_action_items`.

---

## 20. Observability

Files:

```text
backend/observability/tracer.py
ms-cfobuddy-ui/src/pages/microsoft/components/LoggerView.tsx
```

Endpoints:

```text
GET /sessions
GET /sessions/{trace_id}
DELETE /sessions
```

The backend records traces for:

- Chat turns
- Workflow runs
- RAG retrieval
- LLM calls
- Tool calls
- Dashboard AI calls
- Errors

This is important for developer debugging and for demo trust: users can see what the system did behind the answer.

---

## 21. Voice Mode

Files:

```text
backend/voice_engine/ws_endpoint.py
backend/voice_engine/bedrock_session.py
ms-cfobuddy-ui/src/components/voice/
```

Endpoints:

```text
WS  /ws
GET /voice/health
GET /voice/memory/status
```

Voice mode uses AWS Nova Sonic bidirectional streaming.

Browser flow:

```text
microphone audio
  -> browser PCM stream
  -> WebSocket /ws
  -> Bedrock Nova Sonic session
  -> agent core + memory
  -> streamed audio/text response
```

Voice features initialize lazily and are allowed to fail without bringing down the rest of the backend.

---

## 22. Neon MCP Integration

Endpoints:

```text
GET  /rag/mcp-neon/status
GET  /rag/mcp-neon/tools
POST /rag/sync/mcp-neon
```

Purpose:

- Verify Neon MCP transport and credentials.
- List MCP tools.
- Sync project/table/branch information into the RAG store.

This is an extension path for live database-aware finance analysis.

---

## 23. API Summary

| Area | Endpoint | Purpose |
|---|---|---|
| Health | `GET /health` | Backend status and active model |
| Chat | `POST /chat` | Default, multi-agent, or workflow chat |
| Agents | `GET /agents` | Agent roster |
| Workflows | `GET /workflows` | Preset agent bundles |
| Upload | `POST /upload` | Persistent public KB upload |
| RAG | `GET /rag/status` | RAG health and row count |
| RAG | `DELETE /rag/clear` | Clear this backend's RAG rows |
| FAQ | `GET /faqs` | List prompt chips |
| FAQ | `POST /faqs` | Add user FAQ |
| FAQ | `DELETE /faqs/{id}` | Delete user FAQ |
| Satisfaction | `POST /satisfaction/analyze` | Generate satisfaction card |
| Segment AI | `GET /business-function/{name}/explain` | Generate segment explanation |
| CEO Actions | `POST /ceo-actions/generate` | Generate dashboard action items |
| Compare | `POST /compare/attach` | Attach private session document |
| Compare | `POST /compare/chat` | Public vs public+private answers |
| Compare | `DELETE /compare/session/{id}` | Clear private session |
| Logs | `GET /sessions` | Trace summaries |
| Logs | `GET /sessions/{id}` | Trace detail |
| Voice | `WS /ws` | Voice streaming |
| Voice | `GET /voice/health` | Voice status |
| MCP | `GET /rag/mcp-neon/status` | Neon MCP status |

---

## 24. Data Sources

Local data lives in:

```text
backend/data/
```

Key source examples:

- Microsoft annual reports
- Microsoft quarterly press releases
- Microsoft earnings presentations
- Microsoft prepared remarks and transcripts
- FY2025 earnings intelligence workbook
- Mock CFO comments and events
- Dashboard seed/cache data

Dashboard `sample_data.json` uses:

- Current quarter: Q4 2025
- QoQ baseline: Q3 2025
- YoY baseline: Q4 2024
- Currency: USD
- Units: millions unless otherwise stated

---

## 25. Designer Notes

### Product Feel

This should feel like an executive operating system, not a landing page.

Keywords:

- Dense
- Calm
- Fast
- Financial
- Trustworthy
- Inspectable
- Action-oriented

### Visual Language

Primary identity:

- Microsoft Blue: `#0078D4`
- Dark command-center palette by default
- Light theme derived from Microsoft web colors
- Compact typography
- Tabular numeric presentation
- Small uppercase labels for operational metadata

### Layout System

The app uses a three-column operating layout:

```text
left rail | active workspace | right agent chat
```

The chat can collapse so compare mode and wide analysis views get more room.

### Component Principles

- Use cards for repeated dashboard items and agent outputs.
- Keep charts compact and labeled.
- Avoid marketing hero sections.
- Use action rows for decisions.
- Use chips for agents, workflows, FAQs, and status indicators.
- Keep controls visible and close to the task.
- Show AI reasoning and citations where trust matters.

### What Makes the UI Demo-Friendly

- A viewer can understand the dashboard within seconds.
- The agent panel shows the product is not static.
- Compare mode shows a strong "before vs after private context" story.
- Logs prove the AI workflow is observable.
- Workflow presets make complex multi-agent behavior easy to trigger.

---

## 26. Developer Notes

### Adding a New Agent

1. Create a folder under `backend/agents/`.
2. Add `__init__.py`, `agent.py`, `prompts.py`, and `README.md`.
3. Define `META` and a `BaseAgent` subclass.
4. Add the module to `_AGENT_MODULES` in `backend/agents/registry.py`.
5. The UI auto-discovers it through `/agents`.

### Adding a New Workflow

Edit:

```text
backend/agents/workflows.py
```

Add:

- `id`
- `name`
- `description`
- `agents`
- `default_prompt`
- optional UI color/emoji metadata

The UI auto-discovers it through `/workflows`.

### Adding a New Dashboard AI Card

Recommended pattern:

1. Store base data in `sample_data.json`.
2. Create an endpoint in `main.py`.
3. Build a compact prompt from current dashboard signals.
4. Ask the LLM for strict JSON.
5. Parse defensively.
6. Cache the result back into `sample_data.json`.
7. Serve cached data unless `refresh=1`.

### Adding a New Persistent Knowledge Source

Use:

```text
POST /upload
```

or extend the data loader scripts:

```text
backend/scripts/dataloader.py
backend/scripts/init_Microsoft_cfobuddy.py
```

### Adding New Private Compare Behavior

Extend:

```text
backend/compare/session_store.py
backend/main.py /compare routes
ms-cfobuddy-ui/src/pages/microsoft/components/CompareResponseView.tsx
```

Keep the rule: private files must not be persisted into the shared public knowledge base.

---

## 27. Local Development Checklist

### Backend

```bash
cd Microsoft_cfobuddy_agent/backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python main.py
```

### Frontend

```bash
cd Microsoft_cfobuddy_agent/ms-cfobuddy-ui
npm install
npm run dev
```

### Basic Smoke Test

1. Open the Vite URL.
2. Confirm the backend status says online.
3. Ask: "Pulse the Microsoft group - top risks today".
4. Select Board Prep workflow and run its default prompt.
5. Open Logs and inspect the trace.
6. Upload a public report and check `/rag/status`.
7. Open Compare Response and attach a private file.

---

## 28. Environment Variables

Common backend variables:

```text
HOST
PORT
DATABASE_URL
LLM_PROVIDER
AWS_REGION
AWS_ACCESS_KEY_ID
AWS_SECRET_ACCESS_KEY
AWS_SESSION_TOKEN
BEDROCK_MODEL_ID
BEDROCK_DEEPSEEK_MODEL_ID
BEDROCK_MAX_TOKENS
OLLAMA_HOST
OLLAMA_MODEL
OLLAMA_FALLBACK_MODEL
RAG_TOP_K
NEON_API_KEY
NEON_PROJECT_ID
NEON_MCP_URL
VOICE_AWS_REGION
VOICE_FAISS_INDEX_PATH
VOICE_KNOWLEDGE_DOCS_DIR
```

Do not commit real `.env` secrets.

---

## 29. Pitch Deck Structure

A strong PPT can follow this flow:

1. Problem: CFOs and CEOs cannot act quickly from scattered finance reports.
2. Product: Microsoft CFO Buddy is an AI finance command center.
3. Dashboard: executive KPIs, segment performance, action items.
4. AI Agents: finance specialists for strategy, risk, growth, unit economics, cash, and allocation.
5. RAG: grounded answers from Microsoft reports and uploaded documents.
6. Compare Mode: public answer vs public+private answer.
7. Simulation: sliders for CAC, ARPU, churn, margin, LTV, payback.
8. Trust Layer: citations, logs, tools used, traces.
9. Voice: hands-free CFO conversation.
10. Architecture: React + FastAPI + RAG + pgvector + Bedrock/Ollama + LangGraph.
11. Demo Flow: ask a board-prep question, inspect logs, compare private memo impact.
12. Roadmap: live financial systems, permissions, approvals, forecasting, Slack/Teams integration.

---

## 30. Suggested Demo Script

### Step 1: Open Command Center

Show the executive dashboard and explain:

"This is the operating cockpit for Microsoft's CFO and CEO. It combines group financial health, segment performance, AI-generated action items, and satisfaction signals."

### Step 2: Ask the AI Finance Agent

Prompt:

```text
Pulse the Microsoft group - top risks today
```

Explain:

"The assistant retrieves relevant Microsoft context, answers with finance reasoning, and can update charts or cards."

### Step 3: Run Board Prep Workflow

Select Board Prep workflow.

Prompt:

```text
Pull together a board-ready snapshot of our financial position.
```

Explain:

"This is not one generic assistant. It chains Financial Strategist, Risk Manager, and Cashflow Sentinel so each specialist contributes a different lens."

### Step 4: Show Compare Response

Attach a private internal memo.

Ask:

```text
Should we accelerate Azure AI datacenter capex?
```

Explain:

"The left side answers from public knowledge. The right side includes private session-only context. The private file is never written to the shared RAG database."

### Step 5: Show Financial Simulation

Move CAC, churn, ARPU, and margin sliders.

Explain:

"This gives the finance team instant scenario math before asking an agent for recommendation."

### Step 6: Show Logs

Open the Logs view.

Explain:

"Every AI answer is inspectable. We can see retrieval, LLM calls, tools, timing, and failures."

---

## 31. Current Limitations

- Some dashboard data is seeded or cached in `sample_data.json`.
- RAG requires a configured `DATABASE_URL` and embedding provider.
- Voice requires AWS credentials and Nova Sonic availability.
- Frontend API base URL is currently hardcoded to `http://127.0.0.1:8000` in several components.
- In-memory conversation and trace state resets on backend restart.
- Compare private sessions are intentionally process-local and temporary.
- Authentication exists in UI folders, but the command center code path is primarily local/demo oriented.

---

## 32. Roadmap Ideas

Product:

- Real-time ERP / data warehouse integration.
- Approval workflows for CEO/CFO signoff.
- Scenario versioning and board-pack export.
- Slack, Teams, or email delivery of daily pulse.
- Role-based access for public vs private knowledge.
- Forecasting for revenue, Microsoft Cloud revenue, cash, and segment margins.

Design:

- More polished responsive layout for tablets.
- Stronger empty states for unconfigured RAG/voice.
- Permission-aware upload flows.
- Dedicated citation inspector.
- Board deck export mode.

Engineering:

- Centralize frontend API base URL.
- Add typed API client.
- Add tests for agent contracts and RAG ingestion.
- Persist traces to a database.
- Move dashboard generation into smaller routers/services.
- Add background job queue for large uploads.
- Add streaming chat responses.

---

## 33. Final Mental Model

Microsoft CFO Buddy is best understood as:

```text
An executive finance command center
  + a grounded document intelligence layer
  + a multi-agent CFO council
  + scenario and comparison tools
  + inspectable AI operations
```

For a designer, the key is to preserve the feel of a serious operating tool: compact, fast, numerical, and action-oriented.

For a developer, the key is to preserve the contracts: grounded RAG context, structured agent replies, workflow orchestration, private-vs-public document separation, and observable execution traces.

