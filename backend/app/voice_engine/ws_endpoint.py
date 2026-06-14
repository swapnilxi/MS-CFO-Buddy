"""
WebSocket Endpoint — Voice Streaming Router (Microsoft CFO Buddy)
=============================================================

Exposes /ws as a FastAPI WebSocket endpoint.
Creates a BedrockSession per connection and routes messages.

Message Types (JSON from browser):
  - session_start  → Start a new Bedrock voice session
  - session_stop   → Stop the current session
  - interrupt      → Barge-in (silence current output)
  - turn_complete  → Frontend VAD reports end-of-speech (informational)

Binary messages from browser → forwarded as audio input to Bedrock.
"""

import os
import json
import asyncio
import logging
import traceback

# ─── VOICE-ONLY AWS REGION OVERRIDE ─────────────────────────────────────────
#
# Nova Sonic v1 (amazon.nova-sonic-v1:0) is only served from us-east-1;
# the rest of the app may run in another region (e.g. us-west-2 for Titan).
# Set VOICE_AWS_REGION in .env to override per-deployment.
#
# We DO NOT clobber AWS_ACCESS_KEY_ID / AWS_SECRET_ACCESS_KEY / AWS_SESSION_TOKEN
# here — those come from the main .env and must include the session token
# when STS (ASIA*) credentials are in use.

_VOICE_REGION = os.getenv("VOICE_AWS_REGION", "us-east-1")
os.environ["AWS_REGION"] = _VOICE_REGION
os.environ["AWS_DEFAULT_REGION"] = _VOICE_REGION

# ── Imports that resolve AWS_REGION / credentials at load time ──────────────
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from .bedrock_session import BedrockSession
from .agent_core import AgentCore
from .memory_short_term import ShortTermMemory
from .memory_long_term import LongTermMemory
from .document_processor import EmbeddingService, DocumentProcessor

logger = logging.getLogger("voice-engine")

# ─── Configuration ────────────────────────────────────────────────────────────

AWS_REGION = os.getenv("AWS_REGION") or os.getenv("AWS_DEFAULT_REGION") or "us-east-1"

VOICE_DIR = os.path.dirname(os.path.abspath(__file__))

FAISS_INDEX_PATH = os.getenv(
    "VOICE_FAISS_INDEX_PATH",
    os.path.join(VOICE_DIR, "faiss_data"),
)
KNOWLEDGE_DOCS_DIR = os.getenv(
    "VOICE_KNOWLEDGE_DOCS_DIR",
    os.path.join(VOICE_DIR, "knowledge_docs"),
)
SUPPORTED_EXTENSIONS = {".pdf", ".txt", ".docx", ".csv", ".md", ".json"}

# Voice engine starts lazily on first connection so the rest of the CFO Buddy
# backend can boot without AWS credentials.
_engine = {"ready": False, "agent_core": None, "doc_processor": None}


def _init_engine():
    """Initialise embeddings + memory + doc processor (idempotent)."""
    if _engine["ready"]:
        return

    from app.rag_engine.embeddings import default_service
    embedding_service = default_service()
    short_term_memory = ShortTermMemory(max_entries=50, ttl_minutes=30)
    long_term_memory  = LongTermMemory(dimension=1024, index_path=FAISS_INDEX_PATH)
    agent_core = AgentCore(
        short_term=short_term_memory,
        long_term=long_term_memory,
        embedding_service=embedding_service,
    )
    doc_processor = DocumentProcessor(
        long_term_memory=long_term_memory,
        embedding_service=embedding_service,
    )
    _engine.update(
        ready=True, agent_core=agent_core, doc_processor=doc_processor,
    )
    logger.info("[voice-engine] AgentCore initialised (dual memory)")
    _auto_ingest_documents(doc_processor)


def _auto_ingest_documents(doc_processor: "DocumentProcessor"):
    """Scan knowledge_docs/ and ingest any new files into the voice FAISS
    store.

    Skipped entirely when the main pgvector RAG pipeline is configured
    (`DATABASE_URL` set) — in that case the voice tool routes every
    `search_knowledge_base` call through `tools.rag_search`, which queries
    the same pgvector store the /chat pipeline already uses. Keeping two
    stores in sync was duplicating ingest work and producing
    "knowledge_docs not found — skipping" noise on every boot, so we now
    treat pgvector as the single source of truth."""
    try:
        from app.rag_engine.db import is_configured as _rag_configured
        if _rag_configured():
            logger.info(
                "[AutoIngest] pgvector RAG configured (DATABASE_URL set) — "
                "voice will query the existing RAG pipeline (Bedrock "
                "embeddings + DeepSeek/Ollama) instead of the local FAISS "
                "store. Skipping FAISS auto-ingest."
            )
            return
    except Exception as exc:
        logger.debug(f"[AutoIngest] rag_engine check failed ({exc!s}); "
                     f"falling back to FAISS auto-ingest path")

    if not os.path.isdir(KNOWLEDGE_DOCS_DIR):
        logger.info(f"[AutoIngest] {KNOWLEDGE_DOCS_DIR} not found — skipping.")
        return

    indexed = {d["source"] for d in doc_processor.list_documents()}
    new_files = []
    for filename in os.listdir(KNOWLEDGE_DOCS_DIR):
        path = os.path.join(KNOWLEDGE_DOCS_DIR, filename)
        if not os.path.isfile(path) or filename.startswith("."):
            continue
        if os.path.splitext(filename)[1].lower() not in SUPPORTED_EXTENSIONS:
            continue
        if filename in indexed:
            continue
        new_files.append((filename, path))

    if not new_files:
        logger.info(f"[AutoIngest] No new documents. ({len(indexed)} already indexed)")
        return

    logger.info(f"[AutoIngest] Ingesting {len(new_files)} new document(s)…")
    for filename, path in new_files:
        try:
            with open(path, "rb") as f:
                file_bytes = f.read()
            if not file_bytes:
                continue
            result = doc_processor.ingest_document(file_bytes, filename)
            logger.info(f"[AutoIngest] ✓ {filename} → {result['chunks']} chunks")
        except Exception as e:
            logger.error(f"[AutoIngest] ✗ {filename}: {e}")
            traceback.print_exc()


# ─── Router ──────────────────────────────────────────────────────────────────

router = APIRouter()


@router.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await ws.accept()
    logger.info("[ws] Client connected")

    # Lazy init — surfaces AWS / FAISS errors only when voice is actually used.
    try:
        _init_engine()
    except Exception as e:
        logger.error(f"[ws] Voice engine init failed: {e}")
        traceback.print_exc()
        try:
            await ws.send_text(json.dumps({
                "type": "error",
                "message": f"Voice engine failed to initialise: {e}",
            }))
            await ws.close()
        except Exception:
            pass
        return

    session = BedrockSession(ws, agent=_engine["agent_core"])

    try:
        while True:
            message = await ws.receive()

            if message["type"] == "websocket.receive":
                if "bytes" in message and message["bytes"]:
                    await session.handle_audio_input(message["bytes"])
                elif "text" in message and message["text"]:
                    try:
                        data = json.loads(message["text"])
                        msg_type = data.get("type")

                        if msg_type == "session_start":
                            asyncio.create_task(session.start())
                        elif msg_type == "session_stop":
                            await session.stop()
                            session.send_json({"type": "state", "value": "idle"})
                        elif msg_type == "turn_complete":
                            await session.handle_turn_complete()
                        elif msg_type == "interrupt":
                            await session.handle_interrupt()
                        else:
                            logger.info(f"[ws] Unknown message type: {msg_type}")

                    except json.JSONDecodeError as e:
                        logger.error(f"[ws] Failed to parse message: {e}")

            elif message["type"] == "websocket.disconnect":
                break

    except WebSocketDisconnect:
        pass
    except Exception as e:
        logger.error(f"[ws] WebSocket error: {e}")
        traceback.print_exc()
    finally:
        logger.info("[ws] Client disconnected")
        await session.stop()
        if _engine["agent_core"]:
            _engine["agent_core"].clear_session(session.session_id)


@router.get("/voice/health")
async def voice_health():
    """Health check for the voice engine."""
    if not _engine["ready"]:
        return {
            "status": "cold",
            "service": "microsoft-cfobuddy-voice-engine",
            "model": "amazon.nova-sonic-v1:0",
            "region": AWS_REGION,
            "memory": None,
            "note": "Engine initialises lazily on first /ws connection.",
        }
    return {
        "status": "healthy",
        "service": "microsoft-cfobuddy-voice-engine",
        "model": "amazon.nova-sonic-v1:0",
        "region": AWS_REGION,
        "memory": _engine["agent_core"].get_stats(),
    }


@router.get("/voice/memory/status")
async def voice_memory_status():
    """Return the current status of both memory systems."""
    if not _engine["ready"]:
        return {"status": "cold"}
    return _engine["agent_core"].get_stats()
