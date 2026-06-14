"""
CFO Buddy Backend — single-file server.

Run:
    python main.py

LLM provider is controlled by the config block below.
Set values directly here, or override via .env / shell env vars.
"""

from dotenv import load_dotenv
load_dotenv()

from app.mcp import mcp_client

import os
import sys

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')

import re
import json
import hashlib
import logging
import traceback
from datetime import datetime
from contextlib import asynccontextmanager

from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import uvicorn

from app.agents import list_agents, build_registry, get_agent, list_workflows
from app.agents.langgraph_workflows import (
    has_workflow as _has_workflow,
    run_workflow as _run_workflow,
)
from app import rag_engine
from app.modules.common.compare import session_store as compare_store
from app.observability import (
    start_trace,
    end_trace,
    emit as trace_emit,
    span as trace_span,
    get_store as get_trace_store,
    init_otel,
    get_tracer as get_otel_tracer,
    get_meter as get_otel_meter,
    otel_initialized,
    log_agent_plan,
    log_workflow_summary,
    log_critique,
)
from app.observability.tracer import current_trace as _current_trace_var
from app.guardrails import (
    get_engine as get_guardrail_engine,
    scan_input as guardrail_scan_input,
    scan_output as guardrail_scan_output,
    record_decision as guardrail_record_decision,
    take_last_decision as guardrail_take_last_decision,
)
from app.modules.common.feedback import (
    init_db as init_feedback_db,
    record_vote as feedback_record_vote,
    record_critique as feedback_record_critique,
    list_feedback as feedback_list,
    list_critiques as feedback_list_critiques,
    aggregate_stats as feedback_stats,
)

# ─── Logging setup ──────────────────────────────────────────────────────────
# Configure the root logger here so our `cfo_buddy` and `rag_engine`
# loggers actually reach stdout. Without this, `logger.info(...)` calls
# (including the per-request `[llm] → bedrock/...` breadcrumb) are
# silently dropped because uvicorn only wires up its own access/error
# loggers, not arbitrary child loggers. `force=True` ensures we still
# win if a transitive import (e.g. boto3/ollama) configured the root
# logger first with a higher level.
logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s %(levelname)-7s [%(name)s] %(message)s",
    datefmt="%H:%M:%S",
    force=True,
)
logger = logging.getLogger("cfo_buddy")


# =========================================================
# LLM PROVIDER CONFIG
# =========================================================
# Edit these defaults, or override with env vars in .env.
#   LLM_PROVIDER = "bedrock_deepseek"  -> Bedrock DeepSeek v3.2 primary,
#                                         Ollama Qwen 2.5 fallback (DEFAULT)
#   LLM_PROVIDER = "ollama"            -> local testing via Ollama only
#   LLM_PROVIDER = "bedrock"           -> AWS Bedrock Claude (legacy)

LLM_PROVIDER = os.getenv("LLM_PROVIDER", "bedrock_deepseek").lower()

# --- Ollama (local) ---
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5")
OLLAMA_HOST  = os.getenv("OLLAMA_HOST", "http://localhost:11434")

# --- AWS Bedrock (production) ---
BEDROCK_MODEL_ID    = os.getenv(
    "BEDROCK_MODEL_ID",
    "anthropic.claude-3-5-sonnet-20240620-v1:0",
)
BEDROCK_REGION      = os.getenv("AWS_REGION", "us-east-1")
BEDROCK_MAX_TOKENS  = int(os.getenv("BEDROCK_MAX_TOKENS", "8192"))


# =========================================================
# LLM CLIENT INIT
# =========================================================

if LLM_PROVIDER == "ollama":
    import ollama
    _ollama_client = ollama.Client(host=OLLAMA_HOST)
elif LLM_PROVIDER == "bedrock":
    import boto3
    _bedrock_client = boto3.client(
        "bedrock-runtime",
        region_name=BEDROCK_REGION,
    )
elif LLM_PROVIDER == "bedrock_deepseek":
    # Lazy: actual Bedrock + Ollama clients are built inside rag_engine.llm
    # on first chat() call. Nothing to construct eagerly here.
    pass
elif LLM_PROVIDER == "deepseek":
    pass
else:
    raise ValueError(
        f"Unknown LLM_PROVIDER={LLM_PROVIDER!r}. "
        "Use 'ollama', 'bedrock', 'bedrock_deepseek', or 'deepseek'."
    )


def _llm_chat_raw(messages: list[dict]) -> str:
    """Provider dispatch — no guardrails, no OTel wrapping. Use llm_chat()
    from the rest of the codebase; this exists so guardrail/tracing logic
    can wrap a single point."""
    msg_count = len(messages)
    if LLM_PROVIDER == "ollama":
        logger.info(f"[llm] → ollama/{OLLAMA_MODEL} ({msg_count} msgs)")
        resp = _ollama_client.chat(model=OLLAMA_MODEL, messages=messages)
        return resp["message"]["content"]

    if LLM_PROVIDER == "bedrock":
        logger.info(f"[llm] → bedrock/{BEDROCK_MODEL_ID} ({msg_count} msgs)")
        system_chunks = [m["content"] for m in messages if m["role"] == "system"]
        non_system = [m for m in messages if m["role"] != "system"]

        body = {
            "anthropic_version": "bedrock-2023-05-31",
            "max_tokens": BEDROCK_MAX_TOKENS,
            "messages": [
                {"role": m["role"], "content": m["content"]}
                for m in non_system
            ],
        }
        if system_chunks:
            body["system"] = "\n\n".join(system_chunks)

        resp = _bedrock_client.invoke_model(
            modelId=BEDROCK_MODEL_ID,
            body=json.dumps(body),
        )
        payload = json.loads(resp["body"].read())
        return payload["content"][0]["text"]

    if LLM_PROVIDER == "bedrock_deepseek":
        logger.info(
            f"[llm] → bedrock_deepseek primary={rag_engine.BEDROCK_DEEPSEEK_MODEL_ID} "
            f"fallback=ollama/{rag_engine.OLLAMA_FALLBACK_MODEL} ({msg_count} msgs)"
        )
        return rag_engine.default_rag_llm().chat(messages)

    if LLM_PROVIDER == "deepseek":
        logger.info(
            f"[llm] → deepseek ({msg_count} msgs)"
        )
        return rag_engine.default_rag_llm().chat(messages)

    raise ValueError(f"Unknown LLM_PROVIDER={LLM_PROVIDER!r}")


# ── Guardrails + OTel wrapper around the provider dispatch ─────────────
# Metric instruments are created lazily after lifespan startup so the
# meter provider is set when we touch it.
_llm_metrics: dict | None = None


def _ensure_llm_metrics() -> dict:
    global _llm_metrics
    if _llm_metrics is not None:
        return _llm_metrics
    meter = get_otel_meter()
    _llm_metrics = {
        "calls":       meter.create_counter("cfobuddy.llm.calls",
                                            description="LLM calls by provider"),
        "errors":      meter.create_counter("cfobuddy.llm.errors",
                                            description="LLM call errors"),
        "blocked_in":  meter.create_counter("cfobuddy.guardrails.blocked_input",
                                            description="Inputs blocked by guardrails"),
        "blocked_out": meter.create_counter("cfobuddy.guardrails.blocked_output",
                                            description="Outputs blocked by guardrails"),
        "latency":     meter.create_histogram("cfobuddy.llm.latency_ms",
                                              description="LLM call latency (ms)"),
        "in_chars":    meter.create_histogram("cfobuddy.llm.input_chars",
                                              description="Total input chars per call"),
        "out_chars":   meter.create_histogram("cfobuddy.llm.output_chars",
                                              description="Output chars per call"),
    }
    return _llm_metrics


def llm_chat(messages: list[dict]) -> str:
    """
    Send a list of {role, content} messages to the configured LLM and
    return the assistant's text response. Wraps `_llm_chat_raw` with:

    - Open-source guardrails on the last user message (block on prompt
      injection / leaked secrets; redact PII before it reaches the LLM).
    - Open-source guardrails on the LLM's response (redact PII, flag
      refusal phrasing, redact leaked secrets).
    - OpenTelemetry span + counters/histograms for latency and errors.
    """
    import time as _time
    tracer = get_otel_tracer()
    metrics_ = _ensure_llm_metrics()

    provider_label = LLM_PROVIDER
    attrs = {
        "llm.provider": provider_label,
        "llm.model": _active_model_name(),
        "llm.message_count": len(messages),
    }

    with tracer.start_as_current_span("llm.chat", attributes=attrs) as span:
        # ── Input guardrails ──────────────────────────────────────────
        engine = get_guardrail_engine()
        last_user = next(
            (m["content"] for m in reversed(messages) if m.get("role") == "user"),
            "",
        )
        gr_in = engine.scan_input(last_user or "")
        span.set_attribute("guardrails.input.ok", gr_in.ok)
        span.set_attribute("guardrails.input.risk", gr_in.risk_score)
        if gr_in.violations:
            span.add_event(
                "guardrails.input.violations",
                attributes={
                    "count": len(gr_in.violations),
                    "scanners": ",".join({v.scanner for v in gr_in.violations}),
                },
            )
            trace_emit(
                "note", f"guardrails: input flagged ({len(gr_in.violations)})",
                detail={
                    "risk": gr_in.risk_score,
                    "violations": [v.to_dict() for v in gr_in.violations],
                },
                ok=gr_in.ok,
            )
        if not gr_in.ok:
            metrics_["blocked_in"].add(1, {"provider": provider_label})
            logger.warning(
                f"[guardrails] BLOCKED input — risk={gr_in.risk_score} "
                f"violations={[v.scanner for v in gr_in.violations]}"
            )
            block_detail = {
                "stage": "input",
                "blocked": True,
                "risk_score": gr_in.risk_score,
                "violations": [v.to_dict() for v in gr_in.violations],
                "message": "Request blocked by input guardrails",
            }
            # OTel: a named event with status=ERROR makes the span pop in
            # Jaeger/Tempo/console output.
            try:
                from opentelemetry.trace import Status, StatusCode
                span.set_status(Status(StatusCode.ERROR, "guardrail blocked input"))
            except Exception:
                pass
            span.add_event(
                "guardrails.blocked",
                attributes={
                    "stage": "input",
                    "risk_score": gr_in.risk_score,
                    "scanners": ",".join({v.scanner for v in gr_in.violations}),
                },
            )
            trace_emit(
                "error", "guardrails: input BLOCKED",
                detail=block_detail, ok=False,
            )
            guardrail_record_decision(block_detail)
            scanners_hit = {v.scanner for v in gr_in.violations}
            if "off_topic" in scanners_hit and not (scanners_hit - {"off_topic", "pii", "refusal"}):
                return (
                    "👋 I'm a financial co-pilot for Microsoft — I focus on things "
                    "like runway, unit economics, cashflow, growth and capital "
                    "allocation. I can't help with that question, but ask me "
                    "anything about the business and I'll dig in."
                )
            return (
                "⚠️ Your request was blocked by the input guardrails "
                f"(risk {gr_in.risk_score:.2f}). Reasons: "
                + "; ".join(v.message for v in gr_in.violations)
                + "."
            )

        # Swap sanitized (redacted) text back into the last user msg so
        # PII / partial-secret text never reaches the LLM untouched.
        if gr_in.text != (last_user or ""):
            for i in range(len(messages) - 1, -1, -1):
                if messages[i].get("role") == "user":
                    messages = list(messages)
                    messages[i] = {**messages[i], "content": gr_in.text}
                    break

        # ── Provider call ─────────────────────────────────────────────
        t0 = _time.monotonic()
        total_in = sum(len(m.get("content", "")) for m in messages)
        metrics_["in_chars"].record(total_in, {"provider": provider_label})
        try:
            response = _llm_chat_raw(messages)
        except Exception as exc:
            metrics_["errors"].add(1, {"provider": provider_label,
                                       "error": exc.__class__.__name__})
            try:
                span.record_exception(exc)
            except Exception:
                pass
            raise
        finally:
            elapsed_ms = int((_time.monotonic() - t0) * 1000)
            metrics_["latency"].record(elapsed_ms, {"provider": provider_label})
            metrics_["calls"].add(1, {"provider": provider_label})
            try:
                span.set_attribute("llm.latency_ms", elapsed_ms)
            except Exception:
                pass

        # ── Output guardrails ─────────────────────────────────────────
        gr_out = engine.scan_output(response or "")
        span.set_attribute("guardrails.output.ok", gr_out.ok)
        span.set_attribute("guardrails.output.risk", gr_out.risk_score)
        metrics_["out_chars"].record(len(response or ""), {"provider": provider_label})
        if gr_out.violations:
            span.add_event(
                "guardrails.output.violations",
                attributes={
                    "count": len(gr_out.violations),
                    "scanners": ",".join({v.scanner for v in gr_out.violations}),
                },
            )
            trace_emit(
                "note", f"guardrails: output flagged ({len(gr_out.violations)})",
                detail={
                    "risk": gr_out.risk_score,
                    "violations": [v.to_dict() for v in gr_out.violations],
                },
                ok=gr_out.ok,
            )
        if not gr_out.ok:
            metrics_["blocked_out"].add(1, {"provider": provider_label})
            logger.warning(
                f"[guardrails] BLOCKED output — risk={gr_out.risk_score} "
                f"violations={[v.scanner for v in gr_out.violations]}"
            )
            block_detail = {
                "stage": "output",
                "blocked": True,
                "risk_score": gr_out.risk_score,
                "violations": [v.to_dict() for v in gr_out.violations],
                "message": "Response blocked by output guardrails",
            }
            try:
                from opentelemetry.trace import Status, StatusCode
                span.set_status(Status(StatusCode.ERROR, "guardrail blocked output"))
            except Exception:
                pass
            span.add_event(
                "guardrails.blocked",
                attributes={
                    "stage": "output",
                    "risk_score": gr_out.risk_score,
                    "scanners": ",".join({v.scanner for v in gr_out.violations}),
                },
            )
            trace_emit(
                "error", "guardrails: output BLOCKED",
                detail=block_detail, ok=False,
            )
            guardrail_record_decision(block_detail)
            return (
                "⚠️ The assistant's response was blocked by the output guardrails "
                f"(risk {gr_out.risk_score:.2f}). Please rephrase your request."
            )

        # If non-blocking redactions or warnings happened, still record
        # them so the FE can surface a soft-warning chip.
        if gr_in.violations or gr_out.violations:
            guardrail_record_decision({
                "stage": "redacted" if (gr_in.text != (last_user or "")
                                        or gr_out.text != (response or "")) else "warned",
                "blocked": False,
                "risk_score": max(gr_in.risk_score, gr_out.risk_score),
                "violations": (
                    [v.to_dict() for v in gr_in.violations]
                    + [v.to_dict() for v in gr_out.violations]
                ),
                "message": "Guardrails redacted or flagged content",
            })

        # Return the *sanitized* output (PII / secrets redacted).
        return gr_out.text


# =========================================================
# FILE EXTRACTION HELPERS
# =========================================================
# Bytes → text dispatch lives in rag_engine.extract so CLI loaders
# (scripts/dataloader.py, scripts/init_microsoft_cfobuddy.py) can reuse it
# without dragging in FastAPI.

from app.rag_engine.extract import extract_file_text as _extract_file_text


def extract_file_text(filename: str, data: bytes, content_type: str) -> str:
    """Thin shim: lets unsupported-file errors surface as HTTP 400."""
    try:
        return _extract_file_text(filename, data, content_type)
    except ValueError as e:
        raise HTTPException(400, str(e))


# =========================================================
# FASTAPI APP & LIFESPAN
# =========================================================

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    FastAPI lifespan context manager.
    Handles startup and cleanup for voice engine and other services.
    """
    # ─── OpenTelemetry startup ─────────────────────────────────────────────
    # Initializes tracer + meter providers, attaches FastAPI request
    # instrumentation, and (if OTEL_EXPORTER_OTLP_ENDPOINT is set) pushes
    # spans/metrics to an OTLP/HTTP collector. Defaults to console
    # exporter so local dev sees traces immediately.
    try:
        init_otel(app)
        if otel_initialized():
            logger.info("[otel] ready (console exporter + optional OTLP)")
    except Exception as exc:
        logger.warning(f"[otel] init failed: {exc!s} — continuing without OTel")

    # ─── Guardrails warmup ─────────────────────────────────────────────────
    # Forces the singleton engine to construct so any optional llm-guard
    # bridge logs its availability on startup instead of on first request.
    try:
        engine = get_guardrail_engine()
        logger.info(
            f"[guardrails] ready — llm_guard={'on' if engine.use_llm_guard else 'off'}, "
            f"fail_closed={engine.fail_closed}"
        )
    except Exception as exc:
        logger.warning(f"[guardrails] init failed: {exc!s}")

    # ─── Startup ────────────────────────────────────────────────────────────
    if _voice_engine_available and _voice_init_fn:
        try:
            logger.info("[voice] Initializing on startup…")
            _voice_init_fn()
            logger.info("[voice] ✓ Engine ready (embeddings, memory, doc processor)")
        except Exception as exc:
            logger.error(
                f"[voice] Init failed — voice features offline: {exc!s}",
                exc_info=True
            )
            # Explicitly do NOT re-raise — backend continues normally
    else:
        logger.info("[voice] Engine not available — skipping startup init")

    # ─── RAG engine: pgvector schema bootstrap ──────────────────────────────
    # Idempotent. Loud-warns (not raises) if DATABASE_URL is missing or the
    # table's vector dimension doesn't match our embedding model — the rest
    # of the backend still boots so non-RAG features keep working.
    if rag_engine.is_configured():
        try:
            await rag_engine.init_schema()
        except Exception as exc:
            logger.error(f"[rag] schema init failed — RAG features offline: {exc!s}", exc_info=True)
    else:
        logger.warning("[rag] DATABASE_URL not set — RAG features disabled")

    yield  # App is running

    # ─── Shutdown ──────────────────────────────────────────────────────────
    try:
        await rag_engine.close_pool()
    except Exception:
        pass


app = FastAPI(lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─── Voice engine (AWS Nova Sonic via WebSocket) ──────────────────────────
# Mounts:
#   /ws                  – bidirectional voice streaming
#   /voice/health        – engine status (model id, region, memory)
#   /voice/memory/status – memory inspection
#
# Import is best-effort: if the AWS Bedrock SDK isn't installed (e.g. in CI
# or local dev without `pip install -r requirements-voice.txt`), the rest of
# the backend still boots. Voice features just won't be reachable until the
# extras are installed and AWS credentials are present.
_voice_engine_available = False
_voice_init_fn = None

try:
    from app.voice_engine.ws_endpoint import router as voice_router, _init_engine
    _voice_engine_available = True
    _voice_init_fn = _init_engine
    app.include_router(voice_router)
    logger.info("[voice] Router mounted — /ws, /voice/health")
except Exception as exc:
    logger.warning(f"[voice] Import failed: {exc!s} — voice features disabled")
    logger.debug(f"[voice] To enable: pip install -r requirements-voice.txt")




conversation_history: list[dict] = []

SYSTEM_PROMPT = """You are Microsoft Copilot, the AI assistant for **Microsoft**.

LANGUAGE: Respond ONLY in English. Even if the user writes in another
language or the retrieved context contains another language, your
entire reply — including chart titles, axis labels, and the <metrics>
block — must be in English.

You may receive a system message titled "Retrieved knowledge-base
context" containing excerpts from Microsoft's filings, earnings reports,
and investor updates. Treat those excerpts as the authoritative
source for any figures, dates, or quotes. Cite the source filename
in parentheses, e.g. `(Annual-Report-2024.pdf)`.

If a question requires numbers that aren't in the retrieved context,
say so plainly and ask one clarifying question — do not invent figures.

When the answer is quantitative, end with a `<metrics>...</metrics>`
JSON block the UI parses to refresh charts. Use any subset of these
keys, including ONLY the arrays you have grounded data for:
  months, margin, churn, net_ltv, cash, burn, revenue, ebitda, gmv

Schema reference:
<metrics>
{
  "months": ["Q1","Q2","Q3","Q4"],
  "revenue": [...],
  "ebitda":  [...]
}
</metrics>

Omit any array you don't have real numbers for. Never pad with fake
values, never repeat hardcoded placeholder series.
"""


class ToolExecuteRequest(BaseModel):
    tool_id: str
    kwargs: dict = {}

class ChatRequest(BaseModel):
    message: str
    reset: bool = False
    stateless: bool = False  # If true, don't append to global conversation history
    agents: list[str] | None = None  # optional list of agent ids to fan out to
    # When set, the request is routed through a LangGraph StateGraph
    # (one node per agent in the workflow definition). Each node sees
    # the previous nodes' replies, so the agents can actually build on
    # each other instead of producing parallel monologues.
    workflow_id: str | None = None


# Shared per-turn context appended to every agent's system prompt. We
# deliberately do NOT hardcode any company metrics here — the retrieved
# knowledge-base context (prepended as a system turn) and the tool
# outputs are the single source of truth.
SHARED_AGENT_CONTEXT = """

## Language
Respond ONLY in English. Even if the user writes in another language
or the retrieved knowledge-base context contains another language
(e.g. Chinese in regional filings), your entire reply — narrative,
chart titles, axis labels, and the <metrics> block — must be English.

## Metrics block (UI dashboard contract)
When the answer is quantitative, end with a `<metrics>...</metrics>`
JSON block. Include ONLY the arrays you have grounded data for. Valid
keys: months, margin, churn, net_ltv, cash, burn, revenue, ebitda, gmv.
Never pad with fabricated values.

Example shape (omit any key you don't have real numbers for):
<metrics>
{ "months": ["Q1","Q2","Q3","Q4"], "revenue": [...], "ebitda": [...] }
</metrics>
""".strip()


# Built once at import; every agent shares the same llm_chat callable.
AGENT_REGISTRY = build_registry(llm_chat)
for _aid, _agent in AGENT_REGISTRY.items():
    _agent.system_prompt = _agent.system_prompt + "\n\n" + SHARED_AGENT_CONTEXT


def _active_model_name() -> str:
    if LLM_PROVIDER == "ollama":
        return OLLAMA_MODEL
    if LLM_PROVIDER == "bedrock_deepseek":
        return (
            f"{rag_engine.BEDROCK_DEEPSEEK_MODEL_ID} "
            f"(fallback: ollama/{rag_engine.OLLAMA_FALLBACK_MODEL})"
        )
    return BEDROCK_MODEL_ID


# =========================================================
# FAQ STORE  (SQLite)
# =========================================================
# Persisted to backend/data/faqs.sqlite. Built-in entries are seeded on first
# run and flagged read-only; user-added entries can be deleted via the UI.

import uuid
import sqlite3
from pathlib import Path
from threading import Lock

_FAQ_DB = Path(__file__).parent / "data" / "faqs.sqlite"
_FAQ_LOCK = Lock()

_DEFAULT_FAQS = [
    "Pulse the Microsoft group — top risks today",
    "Test a 15% discount on Microsoft 365",
    "Show CAC payback by vertical",
    "Where should I cut burn first?",
    "Walk me through Q4 runway scenarios",
]


def _faq_conn() -> sqlite3.Connection:
    """Open a connection with row-dict access. Cheap enough to open per-call
    given the FAQ traffic volume; avoids cross-thread connection issues."""
    _FAQ_DB.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(_FAQ_DB)
    conn.row_factory = sqlite3.Row
    return conn


def _init_faq_db() -> None:
    """Create the table on first run and seed the built-in questions exactly
    once. Idempotent — safe to call on every boot."""
    with _faq_conn() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS faqs (
                id         TEXT PRIMARY KEY,
                text       TEXT NOT NULL,
                builtin    INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            )
            """
        )
        # Case-insensitive uniqueness so users don't end up with near-duplicates
        # like "Show CAC payback" vs "show cac payback".
        conn.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS faqs_text_nocase ON faqs (text COLLATE NOCASE)"
        )
        existing = conn.execute("SELECT COUNT(*) FROM faqs WHERE builtin = 1").fetchone()[0]
        if existing == 0:
            conn.executemany(
                "INSERT OR IGNORE INTO faqs (id, text, builtin) VALUES (?, ?, 1)",
                [(f"builtin-{i}", t) for i, t in enumerate(_DEFAULT_FAQS)],
            )
        conn.commit()


def _row_to_faq(row: sqlite3.Row) -> dict:
    return {"id": row["id"], "text": row["text"], "builtin": bool(row["builtin"])}


def _list_faqs() -> list[dict]:
    with _faq_conn() as conn:
        rows = conn.execute(
            "SELECT id, text, builtin FROM faqs "
            "ORDER BY builtin DESC, created_at ASC, id ASC"
        ).fetchall()
    return [_row_to_faq(r) for r in rows]


_init_faq_db()
init_feedback_db()


class FaqCreate(BaseModel):
    text: str


@app.get("/faqs")
async def list_faqs():
    with _FAQ_LOCK:
        return {"faqs": _list_faqs()}


@app.post("/faqs")
async def add_faq(req: FaqCreate):
    text = (req.text or "").strip()
    if not text:
        raise HTTPException(400, "FAQ text cannot be empty")
    if len(text) > 200:
        raise HTTPException(400, "FAQ text too long (max 200 chars)")
    new_id = f"user-{uuid.uuid4().hex[:8]}"
    with _FAQ_LOCK:
        try:
            with _faq_conn() as conn:
                conn.execute(
                    "INSERT INTO faqs (id, text, builtin) VALUES (?, ?, 0)",
                    (new_id, text),
                )
                conn.commit()
        except sqlite3.IntegrityError:
            raise HTTPException(409, "FAQ already exists")
        items = _list_faqs()
    new_item = next((i for i in items if i["id"] == new_id), None)
    return {"faq": new_item, "faqs": items}


@app.delete("/faqs/{faq_id}")
async def delete_faq(faq_id: str):
    with _FAQ_LOCK:
        with _faq_conn() as conn:
            row = conn.execute(
                "SELECT id, builtin FROM faqs WHERE id = ?", (faq_id,)
            ).fetchone()
            if not row:
                raise HTTPException(404, "FAQ not found")
            if row["builtin"]:
                raise HTTPException(403, "Cannot delete built-in FAQ")
            conn.execute("DELETE FROM faqs WHERE id = ?", (faq_id,))
            conn.commit()
        items = _list_faqs()
    return {"faqs": items}


@app.get("/rag/status")
async def rag_status():
    """Health + capacity probe for the RAG layer. Returns the current row
    count tagged by this backend (so it doesn't double-count starva-be
    rows in the shared `CFOBuddy` table), the embedding model in use, and
    the vector dimension actually present on the column."""
    if not rag_engine.is_configured():
        return {
            "configured": False,
            "reason": "DATABASE_URL not set",
        }
    try:
        rows_own = await rag_engine.count_rows(rag_engine.CFO_BUDDY_AGENT_TAG)
        rows_total = await rag_engine.count_rows()
    except Exception as exc:
        return {"configured": True, "ok": False, "error": str(exc)}
    return {
        "configured": True,
        "ok": True,
        "rows_total": rows_total,
        "rows_own": rows_own,
        "model": rag_engine.EMBEDDING_MODEL_ID,
        "dim_configured": rag_engine.EMBEDDING_DIM,
        "dim_actual": rag_engine.schema_dim(),
        "table": rag_engine.TABLE_NAME,
    }


@app.delete("/rag/clear")
async def rag_clear():
    """Wipe ONLY rows this backend created (agent_type='cfo_buddy_upload').
    Starva-be's data in the same table is untouched."""
    if not rag_engine.is_configured():
        raise HTTPException(503, "RAG not configured (DATABASE_URL missing)")
    try:
        deleted = await rag_engine.clear_by_agent()
    except Exception as exc:
        raise HTTPException(500, f"Clear failed: {exc}")
    return {"deleted": deleted}


# ─── Observability / Logger feed ─────────────────────────────────────────
# Powers the "Logger" tab in the UI. Sessions are kept in-memory only —
# they're meant for live debugging within a backend lifetime, not as an
# audit log. Restart the backend → the list is empty again.


@app.get("/sessions")
async def list_sessions():
    """Return a newest-first summary list of recent chat turns. Each entry
    is enough to render the collapsed Logger row (date-time, question,
    agents involved, status, total duration). Full event timelines are
    fetched on demand via /sessions/{id}."""
    return {"sessions": get_trace_store().list_summaries()}


@app.get("/sessions/{trace_id}")
async def get_session(trace_id: str):
    """Return the full event timeline for one trace (used when the user
    expands a session row in the Logger UI)."""
    payload = get_trace_store().get(trace_id)
    if payload is None:
        raise HTTPException(404, f"session {trace_id} not found")
    return payload


@app.delete("/sessions")
async def clear_sessions():
    """Wipe the in-memory trace buffer AND truncate the on-disk
    agent-data-log JSONL. The Logger UI's CLEAR button calls this, and
    users expect both feeds to reset together — leaving stale plan /
    critique rows behind is confusing."""
    n = get_trace_store().clear()
    try:
        from app.observability.agent_data_log import clear as _adl_clear
        adl_bytes = _adl_clear()
    except Exception as exc:
        logger.warning(f"[agent-data-log] clear failed: {exc!s}")
        adl_bytes = 0
    return {"cleared": n, "agent_data_log_bytes_cleared": adl_bytes}


@app.get("/agent-data-log")
async def get_agent_data_log(limit: int = 200, kind: str | None = None):
    """Stream the supervisor-plan / critique JSONL log to the Logger UI.

    Each line in backend/agent-data-log.json is one event:
        {"kind": "plan"|"workflow_plan"|"critique", ...}
    We tail the last `limit` lines (cheap and bounded) and optionally
    filter by `kind` so the UI can show just critiques on demand."""
    from app.observability.agent_data_log import _path as _adl_path  # local import
    path = _adl_path()
    items: list[dict] = []
    try:
        if os.path.exists(path):
            # `open` + readlines is fine — the file is JSONL and the UI
            # caps `limit` at a few hundred. If this ever grows past a
            # few MB, swap in a reverse-tail implementation.
            with open(path, "r", encoding="utf-8") as f:
                lines = f.readlines()
            for line in lines:
                line = line.strip()
                if not line:
                    continue
                try:
                    obj = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if kind and obj.get("kind") != kind:
                    continue
                items.append(obj)
            # Newest first, then bound.
            items.reverse()
            if limit and limit > 0:
                items = items[:limit]
    except Exception as exc:
        logger.error(f"[agent-data-log] read failed: {exc!s}", exc_info=True)
        raise HTTPException(500, f"Could not read agent-data-log: {exc}")
    return {"items": items, "count": len(items)}


# ─── Customer-satisfaction AI agent ──────────────────────────────────────
# Powers the CustomerSatisfactionCard on the dashboard. The card calls
# this endpoint on its refresh button; we run RAG over the Microsoft knowledge
# base (CFO commentary, event reports) and ask the LLM to score the
# current satisfaction posture as poor / satisfactory / good.


_SATISFACTION_QUERY = (
    "What is the current Customer Satisfaction and Partner Satisfaction trend? "
    "What recent events, Copilot adoption changes, seat adjustments, or CFO "
    "action items are affecting Customer Satisfaction and Partner Satisfaction in "
    "the latest quarter?"
)


_SATISFACTION_PROMPT = """You are a satisfaction-health analyst for Microsoft.
Read the retrieved CFO / CEO commentary and event reports in the system
context above, then return JSON with this exact shape — no extra prose,
no markdown fences:

{
  "status":    "poor" | "satisfactory" | "good",
  "score":     integer 0..100,
  "headline":  "single line summary (<= 100 chars)",
  "drivers":   ["bullet 1", "bullet 2", "bullet 3"],
  "reasoning": "2-4 sentence narrative explaining HOW you arrived at the
                verdict — which retrieved excerpts you weighted, which
                metrics (Partner Satisfaction, Customer Satisfaction, seats,
                Copilot adoption, Azure consumption, events) drove the score, and any
                mitigations you saw.",
  "recommendations": [
    {
      "title":  "Short imperative title for the action (<= 60 chars)",
      "why":    "1-2 sentences on the root cause this addresses — quote
                 the retrieved figures (Partner Satisfaction delta, seat pp,
                 Copilot adoption index, Azure consumption, etc).",
      "action": "1-2 sentences on the concrete step + projected impact,
                 verbatim from the retrieved CFO action items where
                 possible (e.g. Copilot adoption pilot, event playbook, dynamic
                 seat + loyalty rebate)."
    }
  ]
}

The `recommendations` array MUST contain 2 to 4 items. Each item must be
grounded in the retrieved CFO action items / commentary — do not invent
actions the doc does not mention. If the retrieved context contains the
CFO's own "recommended actions" section, prefer those verbatim.

Terminology note: the indexed Microsoft documents use the terms
"Customer Satisfaction" (the end-of-engagement satisfaction score, rolling 14-day,
1.0–5.0) and "Partner Satisfaction" (the partner-experience satisfaction score, same
window). Do NOT use the older acronyms CSAT/DSAT in your output —
quote the rolling-14-day satisfaction values directly.

Scoring rubric (use only the retrieved excerpts, not your prior knowledge):
  good          (75-100): both Customer Satisfaction and Partner Satisfaction
                          >= 4.4, no major down-trend.
  satisfactory  (45-74):  one side softening, mitigation actions identified.
  poor          (0-44):   multi-side decline with no active mitigation, OR
                          Partner Satisfaction below 4.1 in current quarter.

If the retrieved excerpts contain no satisfaction signal at all, return
status = "satisfactory", score = 60, headline = "No fresh signal",
drivers = ["No recent CFO commentary indexed"], and reasoning explaining
that the knowledge base is cold.

Respond in English only. Return ONLY the JSON object.
"""


@app.post("/satisfaction/analyze")
async def satisfaction_analyze(refresh: int = 0):
    """Dashboard satisfaction card endpoint. On first call (or whenever
    `?refresh=1` is passed) the AI agent runs end-to-end: RAG prefetch
    over the Microsoft KB → LLM scoring → result is persisted to
    `sample_data.json` under `dashboard_data.customer_satisfaction`.

    Subsequent calls with `refresh=0` (the default) return the cached
    payload immediately — the LLM is NOT invoked. The frontend card hits
    the cache path on mount and only sets `refresh=1` when the user
    clicks the ↻ button. This keeps the dashboard load instant and
    avoids repeated Bedrock spend on a metric that only updates when
    new CFO commentary lands."""
    # Read cache first.
    sample = _load_sample_data()
    cached = sample.get("dashboard_data", {}).get("customer_satisfaction")
    if cached and not refresh and _satisfaction_cache_is_usable(cached):
        # Return the cached payload as-is, but tag it as cached so the UI
        # can show a small chip indicating no fresh LLM call was made.
        return {**cached, "cached": True}

    trace = start_trace(_SATISFACTION_QUERY, request_type="satisfaction")
    trace_ok = True
    trace_err: str | None = None
    try:
        try:
            kb_block, sources = await _prefetch_kb_block(_SATISFACTION_QUERY)
        except Exception as rag_exc:
            logger.warning(f"[satisfaction] RAG prefetch failed ({rag_exc!s}); using empty context")
            kb_block, sources = "", []

        messages: list[dict] = [{"role": "system", "content": _SATISFACTION_PROMPT}]
        if kb_block:
            messages.append({"role": "system", "content": kb_block})
        messages.append({"role": "user", "content": _SATISFACTION_QUERY})

        raw = ""
        try:
            with trace_span(
                "llm_start", "llm_end", "satisfaction LLM call",
                detail={"messages": len(messages)},
            ) as llm_detail:
                raw = llm_chat(messages)
                llm_detail["output_chars"] = len(raw or "")
        except Exception as llm_exc:
            logger.warning(f"[satisfaction] LLM call failed ({llm_exc!s})")
            raw = ""

        data = _parse_satisfaction_json(raw)
        status   = (data.get("status") or "satisfactory").lower()
        if status not in ("poor", "satisfactory", "good"):
            status = "satisfactory"

        payload = {
            "status":          status,
            "score":           int(data.get("score") or 60),
            "headline":        str(data.get("headline") or "Status updated"),
            "drivers":         [str(x) for x in (data.get("drivers") or [])][:5],
            "reasoning":       str(data.get("reasoning") or "").strip(),
            "recommendations": _normalize_recommendations(data.get("recommendations")),
            "sources":         sources,
            "as_of":           datetime.now().isoformat(timespec="seconds"),
        }

        # If the new run is unusable (LLM down, empty RAG, malformed JSON),
        # silently serve the previous cached payload — same shape, same
        # fields, no "stale" badge. The card looks exactly like it did
        # last time the AI ran successfully. We never overwrite a good
        # cache with a hollow new one.
        if not _satisfaction_cache_is_usable(payload):
            logger.warning(
                "[satisfaction] LLM returned empty payload — "
                "falling back to last-good cache"
            )
            if cached:
                return {**cached, "cached": True}
            # No prior cache to fall back to — return what we got. The
            # frontend renders a minimal card from the defaults.
            return {**payload, "cached": False, "trace_id": trace.id}

        # New payload is usable. We DELIBERATELY do not write it back to
        # sample_data.json — the JSON is the canonical pre-seeded cache
        # the page loads with, and a refresh ↻ should only update the
        # frontend's in-memory state for this session. Next page load
        # reverts to the seeded JSON snapshot.
        return {**payload, "cached": False, "trace_id": trace.id}
    except Exception as exc:
        trace_ok = False
        trace_err = str(exc)
        trace_emit("error", "satisfaction analysis failed",
                   detail={"error": trace_err}, ok=False)
        # Last-resort fallback: if any cached payload exists at all,
        # serve it instead of bubbling a 500 to the frontend.
        if cached:
            return {**cached, "cached": True}
        raise HTTPException(500, f"satisfaction analysis failed: {exc}")
    finally:
        end_trace(ok=trace_ok, error=trace_err)


# ─── Business-function AI explanation ────────────────────────────────────
# Each segment tab (Intelligent Cloud / Productivity & Business Processes / More Personal Computing) shows a
# "AI Explanation" card. First call generates a natural-language read of
# the segment's KPIs, persists it back into sample_data.json under
# `business_functions.{name}.ai_explanation`, and returns it. Subsequent
# calls return the cached value unless `?refresh=1` is passed.


_SAMPLE_DATA_PATH = Path(__file__).parent / "app" / "data" / "sample_data.json"
_SAMPLE_DATA_LOCK = Lock()

_VALID_FUNCTIONS = {"productivity", "intelligent_cloud", "personal_computing"}


def _load_sample_data() -> dict:
    """Read the sample_data.json file. Cheap enough to read per-call given
    the card's traffic volume; avoids stale in-memory state when the
    file is edited by hand. Returns `{}` if the file is missing/corrupt."""
    try:
        with _SAMPLE_DATA_LOCK:
            with open(_SAMPLE_DATA_PATH, "r") as f:
                return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError) as exc:
        logger.warning(f"[sample-data] read failed: {exc!s}")
        return {}


def _save_sample_data(data: dict) -> None:
    """Atomic write: serialise to a sibling .tmp then os.replace. Avoids
    leaving the file half-written if the process dies mid-write."""
    tmp = _SAMPLE_DATA_PATH.with_suffix(".json.tmp")
    with _SAMPLE_DATA_LOCK:
        with open(tmp, "w") as f:
            json.dump(data, f, indent=2)
            f.write("\n")
        os.replace(tmp, _SAMPLE_DATA_PATH)


def _format_kpis_for_prompt(kpis: dict) -> str:
    """Render the segment's KPI block as a short bulleted summary the LLM
    can read. Compact intentionally — we want the model to focus on the
    handful of figures that matter, not paste the whole JSON."""
    lines: list[str] = []
    for key, val in (kpis or {}).items():
        if not isinstance(val, dict):
            continue
        label = val.get("label") or key
        value = val.get("value")
        unit  = val.get("unit", "")
        qoq   = val.get("qoq_growth_pct")
        yoy   = val.get("yoy_growth_pct")
        deltas = []
        if isinstance(qoq, (int, float)):
            deltas.append(f"QoQ {qoq:+.1f}%")
        if isinstance(yoy, (int, float)):
            deltas.append(f"YoY {yoy:+.1f}%")
        delta_str = f" ({' · '.join(deltas)})" if deltas else ""
        lines.append(f"- {label}: {value} {unit}{delta_str}".rstrip())
    return "\n".join(lines)


_EXPLAIN_PROMPT_TEMPLATE = """You are a financial analyst for Microsoft. Read the
Q4 2025 KPIs for the **{display_name}** business function below and produce
a CFO-grade explanation. Return JSON with this exact shape — no extra
prose, no markdown fences:

{{
  "explanation": "3-5 sentence narrative: what the numbers say, what's
                 driving them, where the risk or strength is. Quote the
                 figures verbatim. Plain English, no jargon.",
  "drivers":    ["bullet 1", "bullet 2", "bullet 3"],
  "outlook":    "1-2 sentence forward-looking read for next quarter.",
  "action_items": [
    {{
      "title":  "Short imperative title (<= 60 chars) — e.g. 'Defend Productivity & Business Processes margin'.",
      "why":    "1-2 sentences on the root cause / opportunity this addresses,
                 quoting the verbatim KPI values that motivate it.",
      "action": "1-2 sentences on the concrete step + projected impact
                 (volume, margin, cost). Be specific to the {display_name}
                 business — generic CFO platitudes are not acceptable."
    }}
  ]
}}

The `action_items` array MUST contain 2 or 3 items, each tightly scoped to
this segment's actual KPI movement. Do NOT recycle the same action across
segments. Ground every "why" in a real number from the segment KPIs below.

Segment KPIs (Q4 2025):
{kpi_block}

Respond in English only. Return ONLY the JSON object.
"""


class _ExplainResponseShape(BaseModel):
    """Just here to document the response — FastAPI returns the dict directly."""
    name:         str
    display_name: str
    explanation:  str
    drivers:      list[str]
    outlook:      str
    action_items: list[dict]
    generated_at: str
    cached:       bool


@app.get("/business-function/{name}/explain")
async def business_function_explain(name: str, refresh: int = 0):
    """Generate (or return cached) AI explanation of a business segment's
    Q4 2025 KPIs. On first run we hit the LLM, persist the result under
    `business_functions.{name}.ai_explanation` in sample_data.json, and
    return it. Subsequent calls return the cached payload unless
    `?refresh=1` is passed."""
    key = name.lower()
    if key not in _VALID_FUNCTIONS:
        raise HTTPException(404, f"Unknown function {name!r}. Valid: {sorted(_VALID_FUNCTIONS)}")

    data = _load_sample_data()
    section = (
        data.get("dashboard_data", {})
            .get("business_functions", {})
            .get(key, {})
    )
    if not section:
        raise HTTPException(
            404,
            f"sample_data.json has no business_functions.{key} block",
        )

    cached = section.get("ai_explanation")
    if cached and not refresh and _bf_cache_is_usable(cached):
        return {
            "name":         key,
            "display_name": section.get("display_name", key.title()),
            "cached":       True,
            **cached,
        }

    # Generate fresh.
    trace = start_trace(f"explain:{key}", request_type="bf-explain")
    trace_ok = True
    trace_err: str | None = None
    display_name = section.get("display_name", key.title())

    def _serve_cache(c: dict) -> dict:
        """Same shape as the fresh-generation return — used by the
        silent-fallback branches below."""
        return {
            "name":         key,
            "display_name": display_name,
            "cached":       True,
            **c,
        }

    try:
        kpi_block = _format_kpis_for_prompt(section.get("kpis") or {})
        prompt = _EXPLAIN_PROMPT_TEMPLATE.format(
            display_name=display_name,
            kpi_block=kpi_block,
        )

        messages: list[dict] = [{"role": "system", "content": prompt}]
        messages.append({
            "role": "user",
            "content": f"Explain the {display_name} segment's Q4 2025 results.",
        })

        raw = ""
        try:
            with trace_span(
                "llm_start", "llm_end", "bf-explain LLM call",
                detail={"function": key, "kpi_count": len(section.get("kpis") or {})},
            ) as llm_detail:
                raw = llm_chat(messages)
                llm_detail["output_chars"] = len(raw or "")
        except Exception as llm_exc:
            logger.warning(f"[bf-explain] {key} LLM call failed ({llm_exc!s})")
            raw = ""

        parsed      = _parse_satisfaction_json(raw)
        explanation = str(parsed.get("explanation") or "").strip()
        drivers     = [str(x) for x in (parsed.get("drivers") or [])][:5]
        outlook     = str(parsed.get("outlook") or "").strip()
        action_items = _normalize_recommendations(parsed.get("action_items"))
        if not explanation:
            explanation = (raw or "").strip() or "No explanation available."

        payload = {
            "explanation":   explanation,
            "drivers":       drivers,
            "outlook":       outlook,
            "action_items":  action_items,
            "generated_at":  datetime.now().isoformat(timespec="seconds"),
        }

        # If the new run is unusable, silently serve the previous cached
        # payload (no "stale" badge). Keeps the card looking exactly as
        # it did last successful run.
        if not _bf_cache_is_usable(payload):
            logger.warning(
                f"[bf-explain] {key} LLM returned incomplete payload — "
                f"falling back to last-good cache"
            )
            if cached:
                return _serve_cache(cached)
            return {
                "name":         key,
                "display_name": display_name,
                "cached":       False,
                **payload,
            }

        # New payload is usable. We DELIBERATELY do not write it back to
        # sample_data.json — the JSON is the canonical pre-seeded cache
        # the page loads with, and a refresh ↻ only updates the
        # frontend's in-memory state. Next page load reverts to the
        # seeded JSON snapshot.
        return {
            "name":         key,
            "display_name": display_name,
            "cached":       False,
            **payload,
        }
    except Exception as exc:
        trace_ok = False
        trace_err = str(exc)
        trace_emit("error", "bf-explain failed",
                   detail={"function": key, "error": trace_err}, ok=False)
        # Last-resort fallback: serve whatever cache existed before the
        # crash rather than 500-ing the dashboard.
        if cached:
            return _serve_cache(cached)
        raise HTTPException(500, f"explain failed: {exc}")
    finally:
        end_trace(ok=trace_ok, error=trace_err)


# ─── CEO Action Items (dynamic, top-2) ───────────────────────────────────
# The dashboard's "CEO Action Items · Today" card shows three rows. The
# first two are generated by the LLM from the current dashboard signals
# (customer-satisfaction verdict + segment KPI swings + CFO commentary
# excerpts already cached on the page) and persisted to sample_data.json
# under `dashboard_data.ceo_action_items`. The third row stays hardcoded
# in the frontend. Cache hits skip the LLM; `?refresh=1` regenerates.


_CEO_ACTIONS_PROMPT_TEMPLATE = """You are the CFO Buddy at Microsoft, drafting
**two** CEO-level action items for today's command-center dashboard. The
items must be grounded in the SIGNALS block below — real problems or
risks visible in the data, not generic advice.

Return JSON with this exact shape — no extra prose, no markdown fences:

{{
  "items": [
    {{
      "priority": "high" | "medium" | "low",
      "text":     "Imperative one-liner the CEO would see on the dashboard.
                   Include a concrete number where relevant — dollar amount,
                   percentage, headcount, days. <= 110 chars.",
      "kind":     "approval" | "recommendation",
      "cfoComment":      "Only when kind = approval: 2-3 sentences in the
                          CFO's voice recommending approve / hold / reject,
                          referencing the verbatim figure that motivates
                          it. Omit (set to null) when kind = recommendation.",
      "aiAnalysis":      "Only when kind = approval: 3-5 sentences on ROI,
                          risks, KPIs to watch, and a 30-day checkpoint.
                          Omit (set to null) when kind = recommendation.",
      "aiRecommendation": "Only when kind = recommendation: 3-5 sentences
                           proposing the action + projected impact + a
                           specific pilot or guardrail. Omit (null) when
                           kind = approval."
    }}
  ]
}}

Rules:
- Exactly TWO items. The FIRST item must be `kind = approval` (has
  `cfoComment` and `aiAnalysis`, `aiRecommendation = null`). The SECOND
  item must be `kind = recommendation` (has `aiRecommendation`,
  `cfoComment = null`, `aiAnalysis = null`).
- Each item must reference a verbatim number from the SIGNALS block
  (a KPI value, QoQ %, YoY %, score, dollar figure, or quoted CFO/CEO
  commentary excerpt). Do NOT invent numbers.
- Choose the two MOST URGENT issues across all signals. Prefer items
  where action this quarter materially changes the trajectory: margin
  compression, satisfaction softening, loss-narrowing segments,
  concentration risk, or commentary calling out a specific concern.
- Pick distinct themes — do not surface two items about the same
  segment unless that segment has two clearly separate issues.
- `text` should read like the example tones below but be tailored to
  THIS quarter's data:
    "Approve Q4 marketing reallocation — $2.4M from More Personal Computing to Intelligent Cloud"
    "Sign off on East US Copilot adoption incentive program — $1.8M / 60 days"

SIGNALS (the current state of the dashboard the CEO is looking at):
{signals_block}

Respond in English only. Return ONLY the JSON object.
"""


def _ceo_actions_cache_is_usable(cached: dict) -> bool:
    """The cached CEO actions payload is usable only when it has two
    well-formed items. If the LLM call partially failed (empty text, no
    analysis, etc.) we drop the cache and regenerate so the dashboard
    never renders a half-built row."""
    if not isinstance(cached, dict):
        return False
    items = cached.get("items") or []
    if not isinstance(items, list) or len(items) < 2:
        return False
    for it in items[:2]:
        if not isinstance(it, dict):
            return False
        if not (it.get("text") or "").strip():
            return False
        has_cfo = bool((it.get("cfoComment") or "").strip())
        has_rec = bool((it.get("aiRecommendation") or "").strip())
        if not (has_cfo or has_rec):
            return False
    return True


def _build_ceo_actions_signals_block(data: dict) -> str:
    """Render the dashboard state into a compact text block the LLM can
    read. Pulls the satisfaction verdict, each segment's KPIs, the
    cached AI explanations (which already summarise where each segment
    hurts), and the top satisfaction-source snippets so the model can
    quote real CFO commentary."""
    dash = (data or {}).get("dashboard_data", {}) or {}
    lines: list[str] = []

    overall = dash.get("overall", {}) or {}
    if overall:
        lines.append("## Group P&L (Q4 2025)")
        lines.append(_format_kpis_for_prompt(overall.get("kpis") or {}))
        lines.append("")

    sat = dash.get("customer_satisfaction", {}) or {}
    if sat:
        lines.append("## Customer / Partner Satisfaction")
        lines.append(
            f"- status: {sat.get('status')} | score: {sat.get('score')}/100"
            f" | headline: {sat.get('headline')}"
        )
        for d in (sat.get("drivers") or [])[:4]:
            lines.append(f"- driver: {d}")
        reasoning = (sat.get("reasoning") or "").strip()
        if reasoning:
            lines.append(f"- reasoning: {reasoning}")
        for src in (sat.get("sources") or [])[:3]:
            snippet = (src.get("snippet") or "").replace("\n", " ").strip()
            if snippet:
                lines.append(f"- commentary excerpt ({src.get('source')}): \"{snippet[:240]}\"")
        lines.append("")

    bfs = dash.get("business_functions", {}) or {}
    for key, section in bfs.items():
        display = section.get("display_name", key.title())
        lines.append(f"## Segment: {display}")
        lines.append(_format_kpis_for_prompt(section.get("kpis") or {}))
        ai = section.get("ai_explanation") or {}
        if ai.get("explanation"):
            lines.append(f"- ai_explanation: {ai['explanation']}")
        for d in (ai.get("drivers") or [])[:3]:
            lines.append(f"- ai_driver: {d}")
        if ai.get("outlook"):
            lines.append(f"- ai_outlook: {ai['outlook']}")
        lines.append("")

    return "\n".join(lines).strip()


@app.post("/ceo-actions/generate")
async def ceo_actions_generate(refresh: int = 0):
    """Generate (or return cached) two dynamic CEO action items for the
    dashboard. Pulls signals from the already-cached dashboard data
    (satisfaction verdict, segment KPIs + AI explanations, CFO
    commentary excerpts), asks the LLM for two grounded action items,
    and persists the result under `dashboard_data.ceo_action_items`.
    Subsequent calls return the cached payload unless `?refresh=1`."""
    data = _load_sample_data()
    cached = (data.get("dashboard_data", {}) or {}).get("ceo_action_items")
    if cached and not refresh and _ceo_actions_cache_is_usable(cached):
        return {**cached, "cached": True}

    trace = start_trace("ceo-actions", request_type="ceo-actions")
    trace_ok = True
    trace_err: str | None = None
    try:
        signals = _build_ceo_actions_signals_block(data)
        if not signals:
            raise HTTPException(
                424,
                "sample_data.json has no dashboard_data signals to ground "
                "action items on — populate it before calling this endpoint.",
            )

        prompt = _CEO_ACTIONS_PROMPT_TEMPLATE.format(signals_block=signals)
        messages: list[dict] = [
            {"role": "system", "content": prompt},
            {"role": "user", "content":
                "Draft today's two CEO action items from the SIGNALS above."},
        ]

        with trace_span(
            "llm_start", "llm_end", "ceo-actions LLM call",
            detail={"signals_chars": len(signals)},
        ) as llm_detail:
            raw = llm_chat(messages)
            llm_detail["output_chars"] = len(raw or "")

        parsed = _parse_satisfaction_json(raw)
        raw_items = parsed.get("items") if isinstance(parsed, dict) else None
        if not isinstance(raw_items, list) or len(raw_items) < 2:
            raise HTTPException(
                502,
                "LLM did not return two action items — refusing to cache "
                "a half-built payload.",
            )

        items: list[dict] = []
        for idx, it in enumerate(raw_items[:2]):
            if not isinstance(it, dict):
                continue
            priority = (it.get("priority") or "").lower().strip()
            if priority not in ("high", "medium", "low"):
                # Default the first item to high, second to medium so the
                # frontend's accent color is sensible even on a sloppy LLM.
                priority = "high" if idx == 0 else "medium"
            text = (it.get("text") or "").strip()
            cfo_comment      = (it.get("cfoComment")      or "").strip() or None
            ai_analysis      = (it.get("aiAnalysis")      or "").strip() or None
            ai_recommendation = (it.get("aiRecommendation") or "").strip() or None
            kind = (it.get("kind") or "").lower().strip()
            # Enforce the approval / recommendation split so the modal
            # renders the right CFO-vs-AI branch even when the LLM
            # supplied conflicting fields.
            if kind == "recommendation" or (idx == 1 and not cfo_comment):
                cfo_comment = None
                ai_analysis = None
                if not ai_recommendation:
                    ai_recommendation = ai_analysis or ""
            else:
                ai_recommendation = None

            items.append({
                "id":               f"ceo-{idx + 1}",
                "priority":         priority,
                "text":             text,
                "cfoComment":       cfo_comment,
                "aiAnalysis":       ai_analysis,
                "aiRecommendation": ai_recommendation,
            })

        payload = {
            "items":        items,
            "generated_at": datetime.now().isoformat(timespec="seconds"),
        }

        # New payload is generated. We DELIBERATELY do not write it back
        # to sample_data.json — the JSON is the canonical pre-seeded
        # cache the page loads with, and a refresh ↻ only updates the
        # frontend's in-memory state. Next page load reverts to the
        # seeded JSON snapshot. The cache_is_usable check above is now
        # purely diagnostic.
        if not _ceo_actions_cache_is_usable(payload):
            logger.warning(
                "[ceo-actions] LLM returned incomplete payload — frontend "
                "may render a partial card until the next refresh."
            )

        return {**payload, "cached": False, "trace_id": trace.id}
    except HTTPException:
        raise
    except Exception as exc:
        trace_ok = False
        trace_err = str(exc)
        trace_emit("error", "ceo-actions failed",
                   detail={"error": trace_err}, ok=False)
        raise HTTPException(500, f"ceo-actions failed: {exc}")
    finally:
        end_trace(ok=trace_ok, error=trace_err)


def _satisfaction_cache_is_usable(cached: dict) -> bool:
    """A cached satisfaction payload is "usable" only if it has the
    fields the UI cares about. Empty drivers / fallback headline means
    the LLM call failed at write time — we want to regenerate instead
    of showing a hollow card forever."""
    if not isinstance(cached, dict):
        return False
    drivers  = cached.get("drivers") or []
    headline = (cached.get("headline") or "").strip()
    # "Status updated" is the fallback string used when the LLM didn't
    # return a headline. Treat it as a tombstone — definitely re-run.
    if not drivers or headline in ("", "Status updated"):
        return False
    return True


def _bf_cache_is_usable(cached: dict) -> bool:
    """Business-function explanation cache is "usable" when it has an
    explanation, drivers, AND action_items. Older caches (generated
    before the action_items field was added to the prompt) auto-
    invalidate so they regenerate on the next page load."""
    if not isinstance(cached, dict):
        return False
    if not (cached.get("explanation") or "").strip():
        return False
    if not (cached.get("drivers") or []):
        return False
    if not (cached.get("action_items") or []):
        return False
    return True


def _normalize_recommendations(value) -> list[dict]:
    """Project whatever the LLM emitted into a uniform `[{title,why,action}]`
    shape. Accepts:
      - list of dicts: passes through (with defaulted keys + str coercion)
      - list of strings: each string becomes the `action`, with empty
        title/why so the UI still has a row to render
      - anything else: empty list (the modal hides the section).
    Caps the list at 4 to keep the modal short."""
    if not isinstance(value, list):
        return []
    out: list[dict] = []
    for item in value[:4]:
        if isinstance(item, dict):
            out.append({
                "title":  str(item.get("title")  or "").strip(),
                "why":    str(item.get("why")    or "").strip(),
                "action": str(item.get("action") or "").strip(),
            })
        elif isinstance(item, str):
            out.append({"title": "", "why": "", "action": item.strip()})
    # Drop entries that ended up completely empty after coercion.
    return [r for r in out if r["title"] or r["why"] or r["action"]]


def _parse_satisfaction_json(raw: str) -> dict:
    """Be forgiving: the LLM may wrap its JSON in markdown fences or add
    a stray prefix. Pull the first {...} block and try to parse it; on
    any failure, return a neutral default so the dashboard card still
    renders something instead of erroring out."""
    if not raw:
        return {}
    # Strip markdown code fences if present.
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip(), flags=re.MULTILINE)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        match = re.search(r"\{[\s\S]*\}", cleaned)
        if not match:
            return {}
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError:
            return {}


# ─── Compare Response (session-only private docs) ────────────────────────
# Files uploaded through /compare/attach live in memory only — they do NOT
# write to Microsoft_CFOBuddy, and disappear when the session is cleared.


class CompareChatRequest(BaseModel):
    message: str
    session_id: str
    agents: list[str]
    reset: bool = False


@app.post("/compare/attach")
async def compare_attach(
    file: UploadFile = File(...),
    session_id: str = Form(...),
):
    """Extract text from `file` and stash it in the session_id-keyed
    in-memory store. Same file-type set as /upload (reuses the same
    extractor). Returns the updated file list for this session."""
    import uuid as _uuid
    sid = (session_id or "").strip() or _uuid.uuid4().hex

    MAX_BYTES = 10 * 1024 * 1024
    data = await file.read()
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "File too large (max 10 MB)")
    try:
        text = extract_file_text(file.filename or "", data, file.content_type or "")
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(422, f"Extraction failed: {exc}")
    if not (text or "").strip():
        raise HTTPException(422, "No readable text found in the file.")

    compare_store.attach(sid, file.filename or "untitled", text)
    return {
        "session_id": sid,
        "filename": file.filename,
        "chars": len(text),
        "files": compare_store.list_files(sid),
    }


@app.delete("/compare/attach/{session_id}/{filename:path}")
async def compare_detach(session_id: str, filename: str):
    """Remove a single file from the session. Detaching a file the model
    has already 'seen' in a prior turn means subsequent turns no longer
    include it — exactly the behaviour the user asked for."""
    files = compare_store.detach(session_id, filename)
    return {"files": files}


@app.delete("/compare/session/{session_id}")
async def compare_clear(session_id: str):
    cleared = compare_store.clear(session_id)
    return {"cleared": cleared}


@app.get("/compare/session/{session_id}")
async def compare_session_info(session_id: str):
    return {
        "files":        compare_store.list_files(session_id),
        "history_len":  len(compare_store.get_history(session_id)),
    }


@app.post("/compare/session/{session_id}/refresh")
async def compare_refresh(session_id: str):
    """Drop cached embeddings + chat history for the session but keep the
    attached files, so the next query re-embeds them. Lets the user re-run
    a comparison on the same file (or ask a new question) without having
    to re-upload."""
    sid = (session_id or "").strip()
    if not sid:
        raise HTTPException(400, "session_id is required")
    return compare_store.refresh(sid)


@app.post("/compare/chat")
async def compare_chat(req: CompareChatRequest):
    """Run the picked agents twice per turn — once against the public KB
    only, once with the session's private docs merged in — and return
    both reply lists for side-by-side rendering."""
    sid = (req.session_id or "").strip()
    if not sid:
        raise HTTPException(400, "session_id is required")
    if req.reset:
        compare_store.reset_history(sid)
        return {
            "responses_public":  [],
            "responses_private": [],
            "metrics_public":    None,
            "metrics_private":   None,
        }
    if not (req.message or "").strip():
        raise HTTPException(400, "message cannot be empty")
    if not req.agents:
        raise HTTPException(400, "at least one agent must be selected")

    session_history = compare_store.get_history(sid)

    public_block, public_sources = await _prefetch_kb_block(req.message)
    try:
        private_block = await compare_store.build_context(sid, req.message)
    except Exception as exc:
        logger.error(f"[compare] private context build failed: {exc!s}", exc_info=True)
        private_block = ""

    left_history:  list[dict] = list(session_history)
    right_history: list[dict] = list(session_history)
    if public_block:
        sys_msg = {"role": "system", "content": public_block}
        left_history  = [sys_msg] + left_history
        right_history = [sys_msg] + right_history
    if private_block:
        right_history = [{"role": "system", "content": private_block}] + right_history

    def _run_or_error(aid: str, history: list[dict], sources: list[dict]) -> dict:
        try:
            return _run_agent(aid, req.message, history, sources=sources)
        except KeyError as ke:
            return {
                "agent_id":   aid,
                "agent_name": aid,
                "emoji":      "⚠️",
                "color":      "#ff3d5a",
                "response":   str(ke),
                "metrics":    None,
                "cards":      [],
                "tools_used": [],
                "sources":    list(sources),
            }

    replies_public:  list[dict] = []
    replies_private: list[dict] = []
    for aid in req.agents:
        replies_public.append(_run_or_error(aid, left_history,  public_sources))
        replies_private.append(_run_or_error(aid, right_history, public_sources))

    metrics_public  = next((r["metrics"] for r in replies_public  if r["metrics"]), None)
    metrics_private = next((r["metrics"] for r in replies_private if r["metrics"]), None)

    # Persist the public-side reply as the canonical history entry. The
    # private reply is the *delta* to inspect, not the new conversational
    # state — keeping history clean lets the user re-ask without the
    # private chatter polluting subsequent left-column answers.
    canonical_text = "\n\n".join(
        f"### {r['emoji']} {r['agent_name']}\n{r['response']}" for r in replies_public
    )
    compare_store.append_history(sid, "user", req.message)
    if canonical_text:
        compare_store.append_history(sid, "assistant", canonical_text)

    return {
        "responses_public":  replies_public,
        "responses_private": replies_private,
        "metrics_public":    metrics_public,
        "metrics_private":   metrics_private,
        "files":             compare_store.list_files(sid),
    }


# ─── Neon MCP integration ─────────────────────────────────────────────────


class McpSyncRequest(BaseModel):
    """Body for POST /rag/sync/mcp-neon. project_id is optional; if unset
    we fall back to NEON_PROJECT_ID env var."""
    project_id: str | None = None


@app.get("/rag/mcp-neon/status")
async def rag_mcp_neon_status():
    """Report MCP transport + auth presence without leaking secrets. Use
    this to verify env wiring before running a sync."""
    from mcp import mcp_client
    transport_name = mcp_client.transport()
    return {
        "mcp_sdk_installed": mcp_client.is_available(),
        "transport": transport_name,
        "neon_api_key_set": bool(os.getenv("NEON_API_KEY")),
        "neon_project_id_set": bool(os.getenv("NEON_PROJECT_ID")),
        "neon_mcp_url": (os.getenv("NEON_MCP_URL") or None) if transport_name == "http" else None,
    }


@app.get("/rag/mcp-neon/tools")
async def rag_mcp_neon_tools():
    """List the tools the live Neon MCP server exposes. Useful for picking
    which tools to add to the agent's plan, or for confirming auth works."""
    from mcp import mcp_neon
    if not mcp_client.is_available():
        raise HTTPException(503, "mcp SDK not installed")
    try:
        tools_list = await mcp_neon.list_tools_summary()
    except Exception as exc:
        logger.error(f"[mcp_neon] tools probe failed: {exc!s}", exc_info=True)
        raise HTTPException(502, f"MCP unreachable: {exc}")
    return {"tools": tools_list, "count": len(tools_list)}


@app.post("/rag/sync/mcp-neon")
async def rag_sync_mcp_neon(req: McpSyncRequest):
    """Pull Neon project + table + branch info via MCP, render each
    response as a document with a source URI, and embed into pgvector.

    Idempotent: wipes existing `agent_type='mcp_neon'` rows first so
    re-running the sync doesn't accumulate duplicates."""
    if not rag_engine.is_configured():
        raise HTTPException(503, "RAG not configured (DATABASE_URL missing)")

    from mcp import mcp_neon
    if not mcp_client.is_available():
        raise HTTPException(503, "mcp SDK not installed — run pip install -r requirements.txt")

    # Wipe stale rows first so the sync is idempotent.
    try:
        wiped = await rag_engine.clear_by_agent("mcp_neon")
    except Exception as exc:
        logger.error(f"[mcp_neon] pre-wipe failed: {exc}")
        wiped = 0

    try:
        summary = await mcp_neon.sync_overview(req.project_id or "")
    except Exception as exc:
        logger.error(f"[mcp_neon] sync failed: {exc!s}", exc_info=True)
        raise HTTPException(502, f"MCP sync failed: {exc}")

    return {
        "wiped_existing": wiped,
        **summary,
    }


@app.get("/health")
async def health():
    return {
        "status": "online",
        "provider": LLM_PROVIDER,
        "model": _active_model_name(),
        "otel": otel_initialized(),
        "guardrails": True,
    }


# ─── Guardrails inspection / ad-hoc scan ──────────────────────────────
# Read-only endpoints so the UI (or an SRE) can introspect what's on
# without hitting the chat path.

class GuardrailScanRequest(BaseModel):
    text: str
    direction: str = "input"  # "input" | "output"


@app.get("/guardrails/status")
async def guardrails_status():
    engine = get_guardrail_engine()
    return {
        "enabled": True,
        "engine": "builtin",
        "llm_guard": engine.use_llm_guard,
        "fail_closed": engine.fail_closed,
        "limits": {
            "max_input_chars":  engine.max_input_chars,
            "max_output_chars": engine.max_output_chars,
        },
        "scanners": {
            "input":  ["token_limit", "secrets", "prompt_injection",
                       "banned_substrings", "pii"]
                      + (["llm_guard"] if engine.use_llm_guard else []),
            "output": ["token_limit", "secrets", "pii", "refusal"]
                      + (["llm_guard"] if engine.use_llm_guard else []),
        },
    }


@app.post("/guardrails/scan")
async def guardrails_scan(req: GuardrailScanRequest):
    direction = (req.direction or "input").lower()
    if direction not in ("input", "output"):
        raise HTTPException(400, "direction must be 'input' or 'output'")
    fn = guardrail_scan_input if direction == "input" else guardrail_scan_output
    result = fn(req.text or "")
    return result.to_dict()


@app.get("/observability/status")
async def observability_status():
    """Where OTel is exporting to, and whether the in-memory tracer is on."""
    return {
        "otel": {
            "initialized": otel_initialized(),
            "service_name": os.getenv("OTEL_SERVICE_NAME", "cfo-buddy-backend"),
            "console_exporter": os.getenv("OTEL_CONSOLE_EXPORTER", "1") == "1",
            "otlp_endpoint": os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT") or None,
            "disabled": os.getenv("OTEL_DISABLED", "0") == "1",
        },
        "in_memory_tracer": {
            "enabled": True,
            "sessions": len(get_trace_store()._traces),  # type: ignore[attr-defined]
        },
    }


# ─── Feedback (👍 / 👎) + Critique summaries ──────────────────────────
# Both endpoints back onto backend/data/feedback.sqlite. The vote
# request itself is cheap (single insert); the critique generation
# spawns a background task that calls the LLM and writes a separate
# row to critique_summary so the user doesn't wait for it.

class FeedbackRequest(BaseModel):
    vote: str                         # "up" | "down"
    trace_id: str | None = None
    agent_id: str | None = None       # multi-agent path: which agent's reply
    question: str | None = None
    response: str | None = None
    user_note: str | None = None      # optional free-text from the user


_CRITIQUE_PROMPT = (
    "You are the Critique agent for CFO Buddy. The user just voted "
    "{vote_emoji} on an assistant response. Write a SHORT structured "
    "critique that captures lessons for future runs.\n\n"
    "Return ONLY this JSON, no prose, no markdown fences:\n"
    "{{\n"
    "  \"what_worked\": \"one sentence; '' if nothing worked\",\n"
    "  \"what_missed\": \"one sentence on what was wrong / missing\",\n"
    "  \"lesson\":      \"one sentence — a rule for next time\"\n"
    "}}\n\n"
    "User question:\n{question}\n\n"
    "Assistant response:\n{response}\n\n"
    "User note (may be blank):\n{user_note}\n"
)


def _generate_and_store_critique(
    *,
    feedback_id: str,
    trace_id: str | None,
    agent_id: str | None,
    vote: str,
    question: str,
    response: str,
    user_note: str,
) -> None:
    """Call the LLM with a tight critique prompt, parse the JSON, and
    persist a critique_summary row. Best-effort: any failure is logged
    and swallowed so vote acceptance is never blocked."""
    try:
        # Truncate to keep the critique call cheap and avoid blowing the
        # context — the lesson doesn't need the entire 8k-token reply.
        prompt = _CRITIQUE_PROMPT.format(
            vote_emoji="👍" if vote == "up" else "👎",
            question=(question or "")[:1500],
            response=(response or "")[:4000],
            user_note=(user_note or "(none)")[:800],
        )
        raw = llm_chat([
            {"role": "system",
             "content": "You write terse JSON critiques. No prose outside JSON."},
            {"role": "user", "content": prompt},
        ]) or ""

        # Strip code fences if the model added them despite instructions.
        cleaned = raw.strip()
        if cleaned.startswith("```"):
            cleaned = re.sub(r"^```(?:json)?", "", cleaned).rstrip("`").strip()

        parsed: dict = {}
        try:
            # Find the first {...} object — guards against any leading prose.
            m = re.search(r"\{[\s\S]*\}", cleaned)
            if m:
                parsed = json.loads(m.group(0))
        except Exception as exc:
            logger.warning(f"[feedback] critique JSON parse failed: {exc!s}")

        _what_worked = (parsed.get("what_worked") or "")[:2000]
        _what_missed = (parsed.get("what_missed") or "")[:2000]
        _lesson      = (parsed.get("lesson") or "")[:2000]
        _model       = _active_model_name()

        feedback_record_critique(
            feedback_id=feedback_id,
            trace_id=trace_id,
            agent_id=agent_id,
            vote=vote,
            what_worked=_what_worked,
            what_missed=_what_missed,
            lesson=_lesson,
            raw_summary=raw[:8000],
            model=_model,
        )

        # Mirror the critique to agent-data-log.json so the JSONL trail
        # has both the supervisor plan and the critic feedback for the
        # turn. Best-effort — DB row above is the source of truth.
        try:
            log_critique(
                feedback_id = feedback_id,
                trace_id    = trace_id,
                agent_id    = agent_id,
                vote        = vote,
                what_worked = _what_worked,
                what_missed = _what_missed,
                lesson      = _lesson,
                model       = _model,
            )
        except Exception as _exc:
            logger.debug(f"[agent-data-log] critique log skipped: {_exc!s}")

        logger.info(
            f"[feedback] critique saved for {feedback_id} "
            f"(vote={vote}, agent={agent_id or '-'})"
        )
    except Exception as exc:
        logger.error(f"[feedback] critique generation failed: {exc!s}", exc_info=True)


_SESSION_CRITIQUE_PROMPT = (
    "You are the Critique agent for CFO Buddy. The user just ended a "
    "chat session. Review the full transcript and write a structured "
    "session-level critique that captures lessons for future runs.\n\n"
    "Return ONLY this JSON, no prose, no markdown fences:\n"
    "{{\n"
    "  \"what_worked\":     \"one sentence; '' if nothing worked\",\n"
    "  \"what_missed\":     \"one sentence on what was wrong or missing\",\n"
    "  \"could_do_better\": \"one or two sentences naming concrete improvements for the chat responses next time\",\n"
    "  \"lesson\":          \"one sentence — a rule for next time\"\n"
    "}}\n\n"
    "Session transcript ({turn_count} turn(s)):\n{transcript}\n\n"
    "User note (may be blank):\n{user_note}\n"
)


class EndSessionTurn(BaseModel):
    trace_id: str | None = None
    agent_id: str | None = None
    question: str | None = None
    response: str | None = None


class EndSessionRequest(BaseModel):
    turns: list[EndSessionTurn]
    user_note: str | None = None


@app.post("/critique/end-session")
async def end_session_critique(req: EndSessionRequest):
    """Generate a one-shot session-level critique on demand — bypasses
    the 👍/👎 vote loop. The frontend calls this from the chat panel's
    "End Session" button. We feed the full transcript (capped) to the
    LLM with the structured-JSON critique prompt, persist the result
    into the critique_summary table (under a synthetic feedback id so
    it doesn't conflate with per-message votes), mirror to
    agent-data-log.json, and return the critique to the UI so it can
    render inline."""
    turns = [t for t in (req.turns or []) if (t.question or t.response)]
    if not turns:
        raise HTTPException(400, "turns must contain at least one Q/A pair")

    # Stitch the transcript. Keep individual turns short so the critique
    # call stays cheap and stays under the LLM's context window. The
    # newest turns are the most representative of the session so we
    # take the last 12 turns (~24 messages), each capped at 800 chars.
    recent = turns[-12:]
    transcript_lines: list[str] = []
    for i, t in enumerate(recent, 1):
        q = (t.question or "").strip().replace("\n", " ")[:800]
        r = (t.response or "").strip().replace("\n", " ")[:800]
        agent = f" ({t.agent_id})" if t.agent_id else ""
        transcript_lines.append(f"Turn {i} — User: {q}")
        transcript_lines.append(f"Turn {i} — Assistant{agent}: {r}")
    transcript = "\n".join(transcript_lines)

    prompt = _SESSION_CRITIQUE_PROMPT.format(
        turn_count=len(turns),
        transcript=transcript,
        user_note=(req.user_note or "(none)")[:800],
    )

    try:
        raw = llm_chat([
            {"role": "system",
             "content": "You write terse JSON critiques. No prose outside JSON."},
            {"role": "user", "content": prompt},
        ]) or ""
    except Exception as exc:
        logger.error(f"[end-session] LLM critique call failed: {exc!s}", exc_info=True)
        raise HTTPException(502, f"Critique generation failed: {exc}")

    # Strip code fences if the model added them despite instructions,
    # then pull out the first {...} object. Fall back to empty dict on
    # any parse failure so we still record a row.
    cleaned = (raw or "").strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?", "", cleaned).rstrip("`").strip()
    parsed: dict = {}
    try:
        m = re.search(r"\{[\s\S]*\}", cleaned)
        if m:
            parsed = json.loads(m.group(0))
    except Exception as exc:
        logger.warning(f"[end-session] critique JSON parse failed: {exc!s}")

    what_worked     = (parsed.get("what_worked") or "")[:2000]
    what_missed     = (parsed.get("what_missed") or "")[:2000]
    could_do_better = (parsed.get("could_do_better") or "")[:2000]
    lesson          = (parsed.get("lesson") or "")[:2000]
    model           = _active_model_name()

    # Use the most recent turn's trace_id for the DB row so the
    # critique can be joined back to the trace timeline. We synthesise
    # a feedback_id ourselves (no vote row) since the user did not
    # explicitly thumbs-up/down — this is a separate code path from
    # /feedback.
    last_trace = next((t.trace_id for t in reversed(turns) if t.trace_id), None)
    last_agent = next((t.agent_id for t in reversed(turns) if t.agent_id), None)
    feedback_id = f"session:{uuid.uuid4()}"

    raw_summary = (
        f"could_do_better: {could_do_better}\n---\n{raw[:6000]}"
        if could_do_better else raw[:8000]
    )

    try:
        feedback_record_critique(
            feedback_id=feedback_id,
            trace_id=last_trace,
            agent_id=last_agent,
            vote=None,
            what_worked=what_worked,
            what_missed=what_missed,
            lesson=lesson,
            raw_summary=raw_summary,
            model=model,
        )
    except Exception as exc:
        logger.error(f"[end-session] critique DB insert failed: {exc!s}", exc_info=True)
        # Don't 500 the request — the LLM result is still useful to the
        # UI even if persistence fails. Surface a soft error in the body.

    try:
        log_critique(
            feedback_id = feedback_id,
            trace_id    = last_trace,
            agent_id    = last_agent,
            vote        = "session_end",
            what_worked = what_worked,
            what_missed = what_missed,
            lesson      = lesson,
            model       = model,
        )
    except Exception as _exc:
        logger.debug(f"[agent-data-log] session critique log skipped: {_exc!s}")

    logger.info(
        f"[end-session] critique saved {feedback_id} "
        f"(turns={len(turns)}, agent={last_agent or '-'})"
    )

    return {
        "ok": True,
        "id": feedback_id,
        "trace_id": last_trace,
        "agent_id": last_agent,
        "turn_count": len(turns),
        "summary": {
            "what_worked":     what_worked,
            "what_missed":     what_missed,
            "could_do_better": could_do_better,
            "lesson":          lesson,
        },
        "model": model,
    }


@app.post("/feedback")
async def submit_feedback(req: FeedbackRequest):
    vote = (req.vote or "").strip().lower()
    if vote not in ("up", "down"):
        raise HTTPException(400, "vote must be 'up' or 'down'")

    try:
        fid = feedback_record_vote(
            vote=vote,
            trace_id=req.trace_id,
            agent_id=req.agent_id,
            question=req.question,
            response=req.response,
            user_note=req.user_note,
        )
    except Exception as exc:
        logger.error(f"[feedback] insert failed: {exc!s}", exc_info=True)
        raise HTTPException(500, f"Could not save feedback: {exc}")

    # Critique generation runs as a fire-and-forget thread so the user's
    # vote click stays snappy. If you'd rather block until the critique
    # row is written (e.g. for tests), set FEEDBACK_SYNC_CRITIQUE=1.
    sync = os.getenv("FEEDBACK_SYNC_CRITIQUE", "0") == "1"
    args = dict(
        feedback_id=fid,
        trace_id=req.trace_id,
        agent_id=req.agent_id,
        vote=vote,
        question=req.question or "",
        response=req.response or "",
        user_note=req.user_note or "",
    )
    if sync:
        _generate_and_store_critique(**args)
    else:
        import threading
        threading.Thread(
            target=_generate_and_store_critique,
            kwargs=args,
            name=f"critique-{fid}",
            daemon=True,
        ).start()

    return {
        "ok": True,
        "id": fid,
        "vote": vote,
        "critique_status": "synced" if sync else "queued",
    }


@app.get("/feedback")
async def list_feedback_endpoint(limit: int = 100, vote: str | None = None):
    return {
        "items": feedback_list(limit=limit, vote=vote),
        "stats": feedback_stats(),
    }


@app.get("/critique")
async def list_critiques_endpoint(limit: int = 100):
    return {"items": feedback_list_critiques(limit=limit)}


@app.get("/feedback/stats")
async def feedback_stats_endpoint():
    return feedback_stats()


@app.get("/agents")
async def agents():
    """Return the agent roster the UI picker should render."""
    return {"agents": list_agents()}


@app.get("/workflows")
async def workflows():
    """Return the preset workflows (named bundles of agents)."""
    return {"workflows": list_workflows()}


@app.get("/signals")
async def signals():
    return {
        "margin": {"status": "GREEN",  "label": "Healthy"},
        "ltv":    {"status": "GREEN",  "label": "Growing"},
        "cac":    {"status": "YELLOW", "label": "Monitor"},
        "burn":   {"status": "RED",    "label": "High"},
        "runway": {"status": "GREEN",  "label": "14 months"},
    }


@app.post("/upload")
async def upload_file(file: UploadFile = File(...)):
    """
    Accept a file, extract its text, then summarise it with the LLM
    using a finance-aware prompt. Returns the same shape as /chat so
    the frontend can treat it identically.
    """
    MAX_BYTES = 10 * 1024 * 1024  # 10 MB
    data = await file.read()
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "File too large (max 10 MB)")

    try:
        raw_text = extract_file_text(file.filename or "", data, file.content_type or "")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(422, f"Extraction failed: {e}")

    if not raw_text.strip():
        raise HTTPException(422, "No readable text found in the file.")

    # ─── RAG ingest (versioned) ─────────────────────────────────────────
    # We treat the upload as an EDIT when a file of the same name has
    # already been ingested. Behaviour:
    #   * unchanged content (same sha256)  → no-op, return existing version
    #   * changed content                  → wipe all chunks for that
    #                                         source, re-embed, bump version
    #   * new source                       → ingest fresh as version 1
    # Metadata on every chunk carries: quarter, year, doc_type (from the
    # filename parser), plus content_type, size_bytes, sha256, version
    # and uploaded_at — so retrieval can filter by recency or version.
    indexed_chunks   = 0
    replaced_chunks  = 0
    version          = 1
    rag_action       = "skipped"      # skipped | inserted | replaced | unchanged
    source_name      = file.filename or "uploaded"
    new_sha256       = hashlib.sha256(data).hexdigest()[:16]

    if rag_engine.is_configured():
        try:
            file_meta = rag_engine.parse_source(source_name)
            existing  = await rag_engine.existing_source_meta(source_name)

            if existing and existing.get("sha256") == new_sha256:
                # Same bytes — keep the old chunks, do not re-embed.
                rag_action = "unchanged"
                version    = int(existing.get("version") or 1)
                indexed_chunks = 0
            else:
                if existing:
                    # Content changed: wipe old chunks before re-ingest so
                    # retrieval never returns a mix of versions.
                    replaced_chunks = await rag_engine.delete_by_source(source_name)
                    version = int(existing.get("version") or 1) + 1
                    rag_action = "replaced"
                else:
                    version = 1
                    rag_action = "inserted"

                indexed_chunks = await rag_engine.ingest_text(
                    raw_text,
                    source=source_name,
                    metadata={
                        # Filename-derived (quarter / year / doc_type /
                        # period_key / doc_key — see source_meta.parse_source).
                        **file_meta,
                        # Versioning + fingerprint
                        "sha256":       new_sha256,
                        "version":      version,
                        "uploaded_at":  datetime.now().isoformat(timespec="seconds"),
                        # Mirror the dataloader.py shape
                        "content_type": file.content_type or "",
                        "size_bytes":   len(data),
                    },
                )
        except Exception as exc:
            logger.error(f"[rag] /upload ingest failed: {exc!s}", exc_info=True)
            rag_action = "failed"

    truncated = raw_text[:6000] + ("\n...[truncated]" if len(raw_text) > 6000 else "")

    analysis_prompt = f"""{SYSTEM_PROMPT}

The user has uploaded a file named "{file.filename}".
Here is the extracted content:

---
{truncated}
---

Analyse this document from a CFO / financial analyst perspective:
1. Summarise the key financial figures, metrics, or data points you see.
2. Flag anything that looks concerning or noteworthy for the business.
3. Where possible, map the numbers to the company's existing metrics (CAC, LTV, churn, margin, burn, runway).
4. End with the <metrics> JSON block updated with any new figures you identified (use defaults for metrics not present in the document).
"""

    try:
        full_response = llm_chat([{"role": "user", "content": analysis_prompt}])

        metrics = None
        metrics_match = re.search(r'<metrics>\s*([\s\S]*?)\s*</metrics>', full_response)
        if metrics_match:
            try:
                metrics = json.loads(metrics_match.group(1))
            except json.JSONDecodeError:
                metrics = None
            bot_response = re.sub(r'<metrics>[\s\S]*?</metrics>', '', full_response).strip()
        else:
            bot_response = full_response

        conversation_history.append({"role": "assistant", "content": bot_response})

        return {
            "response":        bot_response,
            "metrics":         metrics,
            "filename":        file.filename,
            "indexed_chunks":  indexed_chunks,
            "replaced_chunks": replaced_chunks,
            "version":         version,
            "rag_action":      rag_action,
            "sha256":          new_sha256,
        }

    except Exception as e:
        raise HTTPException(500, f"LLM error: {e}")


def _split_metrics_block(full_response: str):
    """Pull a `<metrics>...</metrics>` JSON block off the end of a reply."""
    metrics = None
    match = re.search(r'<metrics>\s*([\s\S]*?)\s*</metrics>', full_response)
    if match:
        try:
            metrics = json.loads(match.group(1))
        except json.JSONDecodeError:
            metrics = None
        text = re.sub(r'<metrics>[\s\S]*?</metrics>', '', full_response).strip()
    else:
        text = full_response
    return text, metrics


def _run_agent_instance(
    agent,
    message: str,
    history: list[dict],
    sources: list[dict] | None = None,
) -> dict:
    """Invoke an already-resolved agent instance and project its reply
    into the UI-ready dict shape. Shared by the by-id wrapper below
    and by the LangGraph workflow runner, so both paths produce the
    same payload contract.

    `sources` are the RAG hits the chat handler already retrieved for
    this turn. We forward them through `context["rag_hits"]` so any
    tool can read live KB excerpts (e.g. scenario_model derives its
    scenario notes from CFO-commentary chunks instead of static
    sample_data.json text)."""
    reply = agent.respond(
        message,
        history=history,
        context={"rag_hits": list(sources or [])},
    )
    meta = agent.meta.to_dict()

    # Persist the supervisor's plan summary for this agent call into
    # agent-data-log.json. Best-effort — never blocks the response.
    try:
        _trace = _current_trace_var.get()
        _trace_id = _trace.id if _trace is not None else None
        log_agent_plan(
            agent_id      = meta["id"],
            agent_name    = meta["name"],
            message       = message,
            tools_used    = reply.tools_used,
            trace_id      = _trace_id,
            sources_count = len(sources or []),
        )
    except Exception as _exc:
        logger.debug(f"[agent-data-log] plan log skipped: {_exc!s}")

    return {
        "agent_id":   meta["id"],
        "agent_name": meta["name"],
        "emoji":      meta["emoji"],
        "color":      meta["color"],
        "response":   reply.text,
        "metrics":    reply.metrics,
        "cards":      [c.to_dict() for c in reply.cards],
        "tools_used": [t.to_dict() for t in reply.tools_used],
        "sources":    list(sources or []),
    }


def _run_agent(
    agent_id: str,
    message: str,
    history: list[dict],
    sources: list[dict] | None = None,
) -> dict:
    """Resolve `agent_id` and return its reply. Thin wrapper around
    `_run_agent_instance` for the by-id call sites."""
    agent = get_agent(AGENT_REGISTRY, agent_id)
    return _run_agent_instance(agent, message, history, sources)


async def _prefetch_kb_block(query: str) -> tuple[str, list[dict]]:
    """Embed `query`, fetch top-K rows from the public Microsoft_CFOBuddy
    pgvector table, and return both the system-injectable context block
    AND a structured `sources` list the frontend uses for its citations
    accordion. Returns ("", []) when RAG is unconfigured, cold, or the
    call fails."""
    if not rag_engine.is_configured():
        trace_emit("rag_end", "rag prefetch skipped",
                   detail={"reason": "RAG not configured"}, ok=False)
        return "", []
    try:
        top_k = int(os.getenv("RAG_TOP_K", "5"))
    except ValueError:
        top_k = 5
    with trace_span("rag_start", "rag_end", "knowledge-base retrieve",
                    detail={"top_k": top_k}) as rag_detail:
        try:
            hits = await rag_engine.retrieve(query, top_k=top_k)
        except Exception as exc:
            logger.error(f"[rag] prefetch failed: {exc!s}", exc_info=True)
            rag_detail["error"] = str(exc)
            rag_detail["hits"] = 0
            return "", []
        rag_detail["hits"] = len(hits)
        if hits:
            rag_detail["top_distance"] = round(hits[0].get("distance", 0.0), 4)
            rag_detail["sources"] = sorted({
                h.get("source", "?") for h in hits if h.get("source")
            })[:6]
        sources = _format_sources(hits)
        block = rag_engine.format_context_block(hits) or ""
        return block, sources


def _format_sources(hits: list[dict]) -> list[dict]:
    """Project the raw retrieval hits into the lean shape the UI's
    citations accordion needs: filename, a one-paragraph snippet, and
    the cosine distance (so the UI can sort/color by relevance)."""
    out: list[dict] = []
    for h in hits or []:
        src = (h.get("source") or "").strip() or "unknown"
        content = (h.get("content") or "").strip()
        snippet = content[:240] + ("…" if len(content) > 240 else "")
        out.append({
            "source":   src,
            "snippet":  snippet,
            "distance": round(float(h.get("distance", 0.0)), 4),
        })
    return out


@app.post("/tools/execute")
async def execute_tool(req: ToolExecuteRequest):
    def _run_tool(tool_func, kwargs):
        if hasattr(tool_func, "invoke"):
            return tool_func.invoke(kwargs)
        return tool_func(**kwargs)

    try:
        if req.tool_id == "search_knowledge_base":
            from app.tools.rag_search import search_knowledge_base
            res = _run_tool(search_knowledge_base, req.kwargs)
        elif req.tool_id == "neon_list_tools":
            from app.tools.neon_mcp import neon_list_tools
            res = _run_tool(neon_list_tools, req.kwargs)
        elif req.tool_id == "neon_describe_schema":
            from app.tools.neon_mcp import neon_describe_schema
            res = _run_tool(neon_describe_schema, req.kwargs)
        elif req.tool_id == "neon_run_sql":
            from app.tools.neon_mcp import neon_run_sql
            res = _run_tool(neon_run_sql, req.kwargs)
        elif req.tool_id == "calculate_growth_metrics":
            from app.tools.growth_metrics import calculate_growth_metrics
            res = _run_tool(calculate_growth_metrics, req.kwargs)
        elif req.tool_id == "unit_economics_quality":
            from app.tools.unit_economics_quality import calculate_unit_economics
            res = _run_tool(calculate_unit_economics, req.kwargs)
        elif req.tool_id == "pulse_dashboard":
            from app.tools.pulse_dashboard import get_pulse_dashboard
            res = _run_tool(get_pulse_dashboard, req.kwargs)
        elif req.tool_id == "qoq_growth":
            from app.tools.qoq_growth import qoq_growth
            res = _run_tool(qoq_growth, req.kwargs)
        elif req.tool_id == "months_left_analysis":
            from app.tools.months_left_analysis import runway_analysis
            res = _run_tool(runway_analysis, req.kwargs)
        elif req.tool_id == "discount_impact_analysis":
            from app.tools.discount_impact_analysis import discount_impact_analysis
            res = _run_tool(discount_impact_analysis, req.kwargs)
        elif req.tool_id == "cash_usage":
            from app.tools.cash_usage import calculate_monthly_burn
            res = _run_tool(calculate_monthly_burn, req.kwargs)
        elif req.tool_id == "cv_engine":
            from app.tools.cv_engine import get_cv_operational_signals
            res = _run_tool(get_cv_operational_signals, req.kwargs)
        else:
            raise HTTPException(status_code=404, detail=f"Tool {req.tool_id} not found.")
            
        return {"output": str(res)}
    except Exception as exc:
        logging.getLogger(__name__).error(f"Error executing tool {req.tool_id}: {exc}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(exc))

@app.post("/chat")
async def chat(req: ChatRequest):
    global conversation_history

    if req.reset:
        conversation_history = []
        return {"response": "Conversation reset.", "metrics": None, "responses": []}

    if not req.message.strip():
        return {"response": "Please enter a message.", "metrics": None, "responses": []}

    # ── Upfront input guardrail check ────────────────────────────────
    # The same scan runs inside llm_chat() too, but doing it here means
    # we never spin up agents / RAG / workflows for a request that's
    # going to be blocked, and the /chat payload carries the decision
    # back to the FE even when the downstream code path never reaches
    # llm_chat (cached/short-circuit paths).
    upfront = guardrail_scan_input(req.message)
    if not upfront.ok:
        # OTel: high-visibility span event at the request boundary.
        try:
            from opentelemetry import trace as _ot
            cur = _ot.get_current_span()
            if cur and cur.is_recording():
                cur.add_event(
                    "guardrails.blocked",
                    attributes={
                        "stage": "input",
                        "phase": "pre-handler",
                        "risk_score": upfront.risk_score,
                        "scanners": ",".join({v.scanner for v in upfront.violations}),
                    },
                )
                from opentelemetry.trace import Status, StatusCode
                cur.set_status(Status(StatusCode.ERROR, "guardrail blocked input"))
        except Exception:
            pass
        decision = {
            "stage": "input",
            "blocked": True,
            "risk_score": upfront.risk_score,
            "violations": [v.to_dict() for v in upfront.violations],
            "message": "Request blocked by input guardrails",
        }
        # Briefly start a trace so the Logger tab gets a record of the block.
        t = start_trace(req.message, request_type="chat-blocked")
        trace_emit("error", "guardrails: input BLOCKED (pre-handler)",
                   detail=decision, ok=False)
        end_trace(ok=False, error="guardrail block")
        logger.warning(
            f"[guardrails] BLOCKED input (pre-handler) risk={upfront.risk_score} "
            f"scanners={[v.scanner for v in upfront.violations]}"
        )
        scanners_hit = {v.scanner for v in upfront.violations}
        if "off_topic" in scanners_hit and not (scanners_hit - {"off_topic", "pii", "refusal"}):
            friendly = (
                "👋 I'm a financial co-pilot for Microsoft — I focus on things "
                "like runway, unit economics, cashflow, growth and capital "
                "allocation. I can't help with that question, but ask me "
                "anything about the business and I'll dig in."
            )
        else:
            friendly = (
                "⚠️ Your request was blocked by the input guardrails. "
                + "Reasons: "
                + "; ".join(v.message for v in upfront.violations)
                + "."
            )
        return {
            "response":  friendly,
            "metrics":   None,
            "responses": [],
            "sources":   [],
            "trace_id":  t.id,
            "guardrail": decision,
        }

    # Begin a per-turn trace. Every downstream call (RAG prefetch, agent
    # dispatch, tool calls, LLM hop) emits events into this trace via the
    # ContextVar wiring in observability.tracer.
    if req.workflow_id and _has_workflow(req.workflow_id):
        request_type = f"workflow:{req.workflow_id}"
    elif req.agents:
        request_type = "chat-multi"
    else:
        request_type = "chat"
    trace = start_trace(req.message, request_type=request_type)
    trace_ok = True
    trace_err: str | None = None
    try:
        # ---- LangGraph workflow path ---------------------------------------
        # A workflow chains agents through a StateGraph so each node sees
        # earlier replies. The single-agent and parallel multi-agent paths
        # below are unchanged for backward-compatibility.
        if req.workflow_id and _has_workflow(req.workflow_id):
            try:
                history_snapshot = list(conversation_history)
                kb_block, sources = await _prefetch_kb_block(req.message)
                if kb_block:
                    history_snapshot = [
                        {"role": "system", "content": kb_block}
                    ] + history_snapshot
                if not req.stateless:
                    conversation_history.append({"role": "user", "content": req.message})

                wf_out = _run_workflow(
                    workflow_id  = req.workflow_id,
                    message      = req.message,
                    history      = history_snapshot,
                    sources      = sources,
                    agent_registry = AGENT_REGISTRY,
                    runner       = _run_agent_instance,
                    # Required by specialized graphs (e.g. growth_review's
                    # action-items synthesis node). Linear chains ignore it.
                    llm_chat     = llm_chat,
                )
                replies = wf_out["responses"]

                primary_metrics = next((r["metrics"] for r in replies if r["metrics"]), None)
                combined_text = "\n\n".join(
                    f"### {r['emoji']} {r['agent_name']}\n{r['response']}" for r in replies
                )
                if not req.stateless:
                    conversation_history.append({"role": "assistant", "content": combined_text})

                return {
                    "response":  combined_text,
                    "metrics":   primary_metrics,
                    "responses": replies,
                    "sources":   sources,
                    "workflow":  wf_out["workflow"],
                    "trace_id":  trace.id,
                    "guardrail": guardrail_take_last_decision(),
                }
            except Exception as e:
                trace_ok = False
                trace_err = str(e)
                trace_emit("error", "workflow path failed",
                           detail={"workflow_id": req.workflow_id, "error": trace_err},
                           ok=False)
                return {
                    "response": f"Workflow error: {str(e)}",
                    "metrics":  None,
                    "responses": [],
                    "trace_id": trace.id,
                }

        # ---- Multi-agent path ----------------------------------------------
        if req.agents:
            try:
                history_snapshot = list(conversation_history)

                # Embed the user's message, fetch top-K chunks from pgvector,
                # and prepend a synthetic system turn so every agent sees the
                # same retrieved context without changing agent code. Empty
                # hits (cold KB) = no system turn.
                kb_block, sources = await _prefetch_kb_block(req.message)
                if kb_block:
                    history_snapshot = [
                        {"role": "system", "content": kb_block}
                    ] + history_snapshot

                if not req.stateless:
                    conversation_history.append({"role": "user", "content": req.message})

                replies = []
                # Deduplicate agents while preserving order
                seen_agents = set()
                unique_agents = []
                for aid in req.agents:
                    if aid not in seen_agents:
                        seen_agents.add(aid)
                        unique_agents.append(aid)

                for aid in unique_agents:
                    try:
                        replies.append(_run_agent(
                            aid, req.message, history_snapshot, sources=sources,
                        ))
                    except KeyError as ke:
                        trace_emit("error", f"unknown agent: {aid}",
                                   detail={"agent_id": aid}, ok=False)
                        replies.append({
                            "agent_id": aid,
                            "agent_name": aid,
                            "emoji": "⚠️",
                            "color": "#ff3d5a",
                            "response": str(ke),
                            "metrics": None,
                            "sources": list(sources),
                        })

                # Pick the first non-null metrics block so charts still refresh.
                primary_metrics = next((r["metrics"] for r in replies if r["metrics"]), None)
                combined_text = "\n\n".join(
                    f"### {r['emoji']} {r['agent_name']}\n{r['response']}" for r in replies
                )
                if not req.stateless:
                    conversation_history.append({"role": "assistant", "content": combined_text})

                log_entry = {
                    "timestamp": datetime.now().isoformat(),
                    "user": req.message,
                    "agents": req.agents,
                    "assistant": combined_text,
                }
                with open("conversation.log", "a", encoding="utf-8") as f:
                    f.write(json.dumps(log_entry) + "\n")

                return {
                    "response":  combined_text,
                    "metrics":   primary_metrics,
                    "responses": replies,
                    "sources":   sources,
                    "trace_id":  trace.id,
                    "guardrail": guardrail_take_last_decision(),
                }
            except Exception as e:
                trace_ok = False
                trace_err = str(e)
                trace_emit("error", "multi-agent path failed",
                           detail={"error": trace_err}, ok=False)
                return {
                    "response": f"Backend error: {str(e)}",
                    "metrics":  None,
                    "responses": [],
                    "trace_id": trace.id,
                }

        # ---- Default single-prompt path ------------------------------------
        # Now also prefetches RAG context so queries without an explicit agent
        # pick still benefit from the Microsoft knowledge base.
        try:
            if not req.stateless:
                conversation_history.append({"role": "user", "content": req.message})

            kb_block, sources = await _prefetch_kb_block(req.message)
            prelude: list[dict] = [{"role": "system", "content": SYSTEM_PROMPT}]
            if kb_block:
                prelude.append({"role": "system", "content": kb_block})
            messages_with_system = prelude + conversation_history

            with trace_span(
                "llm_start", "llm_end", "LLM call (single-prompt path)",
                detail={"messages": len(messages_with_system)},
            ) as llm_detail:
                full_response = llm_chat(messages_with_system)
                llm_detail["output_chars"] = len(full_response or "")

            bot_response, metrics = _split_metrics_block(full_response)

            # If the LLM doesn't emit a <metrics> block, leave metrics as None.
            # The frontend handles null cleanly. We deliberately removed the
            # old fallback that fabricated metric arrays from any 6+ digits
            # in the user message — it produced false data on charts.

            if not req.stateless:
                conversation_history.append({"role": "assistant", "content": bot_response})

            log_entry = {
                "timestamp": datetime.now().isoformat(),
                "user": req.message,
                "assistant": bot_response,
            }
            with open("conversation.log", "a", encoding="utf-8") as f:
                f.write(json.dumps(log_entry) + "\n")

            return {
                "response":  bot_response,
                "metrics":   metrics,
                "responses": [],
                "sources":   sources,
                "trace_id":  trace.id,
                "guardrail": guardrail_take_last_decision(),
            }
        except Exception as e:
            trace_ok = False
            trace_err = str(e)
            trace_emit("error", "single-prompt path failed",
                       detail={"error": trace_err}, ok=False)
            return {
                "response": f"Backend error: {str(e)}",
                "metrics":  None,
                "responses": [],
                "sources":  [],
                "trace_id": trace.id,
            }
    finally:
        end_trace(ok=trace_ok, error=trace_err)


# =========================================================
# ENTRYPOINT
# =========================================================

if __name__ == "__main__":
    host = os.getenv("HOST", "0.0.0.0")
    port = int(os.getenv("PORT", "8000"))
    logger.info(f"Starting CFO Buddy backend on http://{host}:{port}")
    logger.info(f"  LLM_PROVIDER = {LLM_PROVIDER}")
    logger.info(f"  Model        = {_active_model_name()}")
    if _voice_engine_available:
        logger.info(f"  Voice engine = imported (will init on startup)")
    else:
        logger.info(f"  Voice engine = not available")
    uvicorn.run(app, host=host, port=port)
