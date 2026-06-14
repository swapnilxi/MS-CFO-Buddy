# CFO Buddy — Voice Mode (AWS Nova Sonic)

Real-time voice conversation with Microsoft's CFO Buddy, powered by
**Amazon Nova Sonic** (`amazon.nova-sonic-v1:0`) over Bedrock's bidirectional
streaming API.

Adapted from `starva-be/app/voice_engine/`. The same wire protocol + tool
calling pattern — re-pointed at Microsoft's CFO tool set and prompts.

---

## Architecture

```
 Browser mic ─16kHz LPCM─►  WebSocket  ─►  FastAPI /ws  ─►  BedrockSession
                                                                  │
                                                                  │  bidirectional
                                                                  ▼
                                                       amazon.nova-sonic-v1:0
                                                                  │
                                                                  │  toolUse
                                                                  ▼
                                                  ─ calculate_unit_economics
                                                  ─ calculate_cash_runway
                                                  ─ calculate_break_even
                                                  ─ calculate_discount_impact
                                                  ─ calculate_growth_metrics

 Browser speaker ◄─24kHz LPCM─  WebSocket  ◄─  audio chunks  ◄─  Nova Sonic
                                                  + transcript (text + trickle)
```

| Direction       | Format / channel                                       |
|-----------------|--------------------------------------------------------|
| Browser → BE    | Binary WebSocket frames, 16 kHz / 16-bit / mono LPCM   |
| Browser → BE    | JSON: `session_start`, `session_stop`, `interrupt`, `turn_complete` |
| BE → Browser    | Binary frames, 24 kHz / 16-bit / mono LPCM (Matthew voice) |
| BE → Browser    | JSON: `state`, `transcript`, `turn_end`, `error`       |

The frontend hooks already exist:
- [src/components/voice/useVoiceWebSocket.js](../ms-cfobuddy-ui/src/components/voice/useVoiceWebSocket.js)
- [src/components/voice/useVoiceAudioCapture.js](../ms-cfobuddy-ui/src/components/voice/useVoiceAudioCapture.js)
- [src/components/voice/useVoiceAudioPlayback.js](../ms-cfobuddy-ui/src/components/voice/useVoiceAudioPlayback.js)

They're wired into [AgentChatPanel.tsx](../ms-cfobuddy-ui/src/pages/microsoft/components/AgentChatPanel.tsx)
— the mic button in the chat input row toggles a voice session.

---

## Setup

### 1. Install voice extras

```bash
cd Microsoft_cfobuddy_agent/backend
pip install -r requirements-voice.txt
```

This pulls `aws-sdk-bedrock-runtime`, `smithy-aws-core`, `boto3`, `faiss-cpu`,
`websockets`, `pypdf2`, and `python-docx`.

### 2. AWS credentials

The voice engine uses the standard AWS credential chain via `boto3.Session()`.

Easiest: drop these into `Microsoft_cfobuddy_agent/backend/.env` (or export in your shell):

```bash
AWS_REGION=us-east-1
AWS_ACCESS_KEY_ID=AKIA...
AWS_SECRET_ACCESS_KEY=...
# AWS_SESSION_TOKEN=...     # only if using STS / temporary creds
```

### 3. Enable Nova Sonic in the Bedrock console

`amazon.nova-sonic-v1:0` requires explicit model access in the Bedrock console
under **Model access → Manage model access → Amazon → Nova Sonic**.

### 4. Run the backend

```bash
uvicorn main:app --reload --port 8000
```

On startup the log should contain:

```
[main] Voice engine mounted — /ws, /voice/health
```

If you see `[main] Voice engine NOT mounted: ...`, the extras aren't installed
— the rest of the backend still works, voice is just disabled.

### 5. Use voice from the UI

1. Open the CFO Buddy UI (`npm run dev` from `ms-cfobuddy-ui`).
2. Open the agent chat (right sidebar).
3. Click the 🎙 mic button in the input row.
4. Allow microphone access when prompted.
5. Start speaking — Nova Sonic VAD detects turns automatically.
6. Click the mic again to end the session.

The status pill at the top of the chat shows the current voice state:
`VOICE` (idle) · `LISTENING` · `PROCESSING` · `SPEAKING`.

---

## Knowledge base (optional)

Drop documents into `backend/voice_engine/knowledge_docs/` and they're
auto-ingested into a FAISS index on first `/ws` connection. Supported
extensions: `.pdf`, `.txt`, `.docx`, `.csv`, `.md`, `.json`.

Embeddings are generated via Bedrock (`amazon.titan-embed-text-v2:0` by
default — see `document_processor.py`).

The index is persisted to `backend/voice_engine/faiss_data/`. To rebuild
from scratch, delete that directory.

---

## Tools available to the voice model

| Tool name                    | Purpose                                          |
|------------------------------|--------------------------------------------------|
| `calculate_unit_economics`   | Contribution margin from price + variable cost   |
| `calculate_cash_runway`      | Burn rate + months runway                        |
| `calculate_break_even`       | Break-even units from fixed cost + CM            |
| `calculate_discount_impact`  | Margin compression under discount %              |
| `calculate_growth_metrics`   | LTV + CAC + payback + LTV:CAC health             |

Add or remove tools in [`bedrock_session.py`](./voice_engine/bedrock_session.py)
under `send_setup_events` (toolspec) and `_execute_tool` (executor branch).

---

## Endpoints

| Method | Path                   | Purpose                                |
|-------:|------------------------|----------------------------------------|
| WS     | `/ws`                  | Bidirectional voice stream             |
| GET    | `/voice/health`        | Engine status (model, region, memory)  |
| GET    | `/voice/memory/status` | Inspect short-term + long-term memory  |

The voice engine **lazily initialises on first `/ws` connection** — so the rest
of the CFO Buddy backend (`/chat`, `/health`, `/agents`, …) boots without
AWS credentials.

---

## Troubleshooting

| Symptom                                    | Likely cause                                                |
|--------------------------------------------|-------------------------------------------------------------|
| `Voice engine NOT mounted: No module named 'aws_sdk_bedrock_runtime'` | Run `pip install -r requirements-voice.txt` |
| `[bedrock] WARNING: No credentials found`  | Export `AWS_ACCESS_KEY_ID` + `AWS_SECRET_ACCESS_KEY`        |
| `AccessDeniedException` on stream open     | Enable Nova Sonic model access in Bedrock console           |
| `Microphone access requires HTTPS` (UI)    | Voice over plain HTTP only works from `localhost`           |
| Audio plays but no transcript              | Browser blocked the AudioWorklet — check console            |
| Frequent `VOICE CHANNEL OFFLINE` banner    | Backend not running, or `/ws` not reachable at port 8000    |

---

## Files

```
backend/voice_engine/
├── __init__.py
├── ws_endpoint.py          ← FastAPI router (mounted on main.py)
├── bedrock_session.py      ← Bidirectional Nova Sonic stream + 5 tools
├── agent_core.py           ← Microsoft CFO Buddy prompts (BASE / RAG / SESSION_RAG)
├── document_processor.py   ← PDF/DOCX/etc → chunks → Titan embeddings → FAISS
├── memory_short_term.py    ← 30-minute LRU per-session Q&A cache
├── memory_long_term.py     ← FAISS-backed knowledge base
└── telemetry.py            ← OpenTelemetry tracer (no-op by default)
```

Adapted from `starva-be/app/voice_engine/` — kept wire-compatible so the same
frontend hooks work without changes.
