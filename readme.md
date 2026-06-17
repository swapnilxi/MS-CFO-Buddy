# Microsoft CFO Buddy

An AI finance command center for **Microsoft Corporation** — a live executive workspace that combines a CEO/CFO dashboard, a multi-agent finance copilot, RAG over Microsoft financial reports, public vs. private document comparison, unit-economics simulation, observability logs, and optional voice interaction.Buddy turns scattered finance reports into an interactive command center that helps leadership move from *"what happened?"* to *"what should we do next?"*.

Demo video: CFO Buddy Demo Youtube ( https://youtu.be/vs-ATVoJKZw?si=pcAlibMrYBBxdc7x )  
live link: https://ms-finance-grh2c7dcd7ekaydh.centralus-01.azurewebsites.net/

---

## What it does

Microsoft reports across three segments — **Productivity & Business Processes** (Microsoft 365, LinkedIn, Dynamics), **Intelligent Cloud** (Azure, Server products), and **More Personal Computing** (Windows, Gaming, Devices, Search). A CEO or CFO needs fast answers to questions like:

- Are we growing profitably across all three segments?
- Is Azure consumption keeping pace with AI datacenter capex?
- What changed versus last quarter, and what should leadership act on today?
- What happens if we change Copilot pricing, accelerate GPU capacity, or reallocate investment between segments?
- Can a confidential internal memo change the recommendation versus the public investor view?

The product answers these through four layers:

1. **Dashboard** — group + segment KPIs (Total Revenue, Microsoft Cloud Revenue, Operating Income, Operating Margin, Free Cash Flow), CEO action items, and satisfaction signals.
2. **Knowledge layer** — Microsoft reports, earnings decks, and uploads, retrieved with RAG over Postgres/pgvector.
3. **Agent layer** — specialist finance agents (strategy, risk, growth, unit economics, cash, capital allocation) with tools and structured output cards.
4. **Decision layer** — preset workflows, public-vs-private compare mode, scenario simulation, citations, and inspectable execution traces.

---

## Architecture

```
React / Vite UI  ──REST + WebSocket──▶  FastAPI Backend  ──▶  Agent Runtime  ──▶  RAG + Tools + LLM
                                              │                                       │
                                  Dashboard · Chat/Multi-agent ·            Microsoft reports · uploads
                                  Compare · FAQ · Logger · Voice            Neon Postgres / pgvector
                                                                            AWS Bedrock (LLM + embeddings)
                                                                            Ollama fallback · Neon MCP
```

- **Backend:** FastAPI (`backend/main.py`) — LLM selection, RAG lifecycle, agent registry, LangGraph workflows, dashboard AI generation, compare sessions, observability, voice router.
- **Frontend:** React + Vite (`ms-cfobuddy-ui/`) — three-column command center: left rail · active workspace · right agent chat.
- **Segments** are keyed `productivity`, `intelligent_cloud`, and `personal_computing` in `backend/app/data/sample_data.json`, the dashboard seed/cache.
- **Brand color:** Microsoft Blue `#0078D4`.

---

## Repository layout

```
backend/
  main.py                       FastAPI app and API routes
  app/
    data/sample_data.json       Dashboard seed/cache (Q4 2025 Microsoft data)
    data/Microsoft report/      Public reports, transcripts, mock CFO commentary
    rag_engine/                 Extraction, chunking, embeddings, retrieval, pgvector store
    agents/                     Multi-agent runtime + specialist agents
    compare/                    Session-only private document store
    voice_engine/               AWS Nova Sonic voice streaming
    observability/              In-memory traces for the Logger tab
    tools/                      Agent tools (finance, risk, RAG, metrics)
    mcp/                        Neon MCP integration

ms-cfobuddy-ui/
  src/pages/microsoft/          Command center pages + components
    components/MicrosoftCommandCenter.tsx   Executive dashboard
    components/AgentChatPanel.tsx           AI interaction surface
    components/CompareResponseView.tsx      Public vs public+private answers
  src/components/agents/        Agent picker and reply cards
  src/components/unit_economics/ Financial simulation tool
  src/components/voice/         Browser audio capture/playback hooks
```

---

## Quick start

### Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python main.py            # serves http://127.0.0.1:8000
```

### Frontend

```bash
cd ms-cfobuddy-ui
npm install
npm run dev               # expects the backend at http://127.0.0.1:8000
```

Set the API base with `VITE_API_URL` (defaults to `http://127.0.0.1:8000`).

### Smoke test

1. Open the Vite URL and confirm the backend status shows online.
2. Ask: *"Pulse the Microsoft group — top risks today."*
3. Select the **Board Prep** workflow and run its default prompt.
4. Open **Logs** and inspect the trace.
5. Upload a public report and check `GET /rag/status`.
6. Open **Compare Response** and attach a private file.

---

## Agents

| Agent | Role |
|---|---|
| AI Finance Agent | Default CFO copilot |
| Financial Strategist | Long-term scenarios and board-ready planning |
| Capital Allocator | Spend allocation and budget optimization |
| Risk Manager | Risk, downside, mitigation, tripwires |
| Growth Analyst | Funnel, CAC, LTV, payback, growth efficiency |
| Unit Economics Agent | Per-seat / per-workload margin and pricing impact |
| Cashflow Sentinel | Cash watch, free cash flow, capex, liquidity |

Each agent runs a deterministic tool plan → safe tool execution → LLM narrative → structured UI cards, with every step traced. **Workflows** (Board Prep, Growth Review, Pricing Decision, Daily Pulse, Fundraise Prep, Full CFO Council) chain agents via LangGraph so each specialist builds on the previous one's reply.

---

## Key API endpoints

| Area | Endpoint | Purpose |
|---|---|---|
| Health | `GET /health` | Backend status and active model |
| Chat | `POST /chat` | Default, multi-agent, or workflow chat |
| Agents | `GET /agents` | Agent roster |
| Workflows | `GET /workflows` | Preset agent bundles |
| Upload | `POST /upload` | Persistent public KB upload (pgvector) |
| RAG | `GET /rag/status` · `DELETE /rag/clear` | RAG health / reset |
| Segment AI | `GET /business-function/{name}/explain` | `productivity` · `intelligent_cloud` · `personal_computing` |
| Satisfaction | `POST /satisfaction/analyze` | Enterprise satisfaction card |
| CEO Actions | `POST /ceo-actions/generate` | Dashboard action items |
| Compare | `POST /compare/attach` · `POST /compare/chat` | Private session doc / public-vs-private answer |
| Logs | `GET /sessions` · `GET /sessions/{id}` | Trace summaries / detail |
| Voice | `WS /ws` · `GET /voice/health` | Voice streaming / status |

---

## Public vs. private knowledge

- `POST /upload` ingests investor reports and earnings material into the **persistent** public knowledge base (pgvector), version-checked by filename and content hash.
- `POST /compare/attach` stores a document **in memory only**, under a session id, for Compare mode. It is never written to pgvector and expires when the session is cleared — so confidential internal memos can change a recommendation without polluting shared knowledge.

---

## LLM providers

Selected via `LLM_PROVIDER`:

- `bedrock_deepseek` *(default)* — AWS Bedrock DeepSeek primary, Ollama fallback.
- `ollama` — local-only testing.
- `bedrock` — legacy AWS Bedrock Claude path.

If RAG isn't configured or retrieval fails, chat still works — answers are less grounded but the product does not crash. Common env vars: `DATABASE_URL`, `LLM_PROVIDER`, `AWS_REGION`, `BEDROCK_DEEPSEEK_MODEL_ID`, `RAG_TOP_K`, `OLLAMA_HOST`, `NEON_API_KEY`. Do not commit real `.env` secrets.

---

## Notes & limitations

- Dashboard data is seeded/cached in `backend/app/data/sample_data.json` (Q4 2025, USD millions; figures are illustrative).
- Conversation and trace state is in-memory and resets on backend restart.
- Voice requires AWS credentials and Nova Sonic availability; it initializes lazily and fails gracefully.
- The deeper financial roadmap (ERP/data-warehouse integration, approval workflows, forecasting, Teams/Slack delivery, role-based access) is described in `ms_cfobuddy_readme_explain.md`, the full end-to-end product explainer.

---

*For the complete product walkthrough, screen-by-screen guide, agent contracts, and pitch/demo scripts, see [`ms_cfobuddy_readme_explain.md`](ms_cfobuddy_readme_explain.md).*
