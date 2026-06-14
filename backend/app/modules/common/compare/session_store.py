"""
In-memory session store for the Compare Response tab.

Files uploaded here are NEVER persisted to pgvector. They live in a
process-local dict keyed by session_id; dropping a file (or the whole
session) makes it vanish from future context immediately. An LRU cap
plus a TTL keep the dict bounded if the operator forgets to clean up.

Context is built in a hybrid way:
  • If the total attached-file size is below INLINE_CHAR_LIMIT, we just
    concatenate the raw extracted text — small memos read cleaner inline
    than as retrieval hits.
  • Otherwise we lazily chunk + Titan-embed the files in memory (no DB)
    and pick top-K cosine-similar chunks for the user's current query.
"""

from __future__ import annotations

import math
import time
import asyncio
import logging
from dataclasses import dataclass, field
from threading import Lock

from app.rag_engine.chunker import chunk_text
from app.rag_engine.embeddings import default_service

logger = logging.getLogger("compare")


# ─── Tunables ────────────────────────────────────────────────────────────────

INLINE_CHAR_LIMIT = 6_000          # below this, inject raw text
MAX_SESSIONS      = 16             # LRU cap
TTL_SECONDS       = 7_200          # 2h; eviction is lazy (on access)
TOP_K             = 5              # retrieved private chunks per query


# ─── Data ───────────────────────────────────────────────────────────────────

@dataclass
class AttachedFile:
    filename: str
    raw_text: str
    size_chars: int
    chunks: list[str] | None = None
    vectors: list[list[float]] | None = None  # populated lazily for retrieval


@dataclass
class SessionState:
    files: dict[str, AttachedFile] = field(default_factory=dict)
    history: list[dict] = field(default_factory=list)
    last_touched: float = field(default_factory=time.time)


# ─── Process-local registry ─────────────────────────────────────────────────

_SESSIONS: dict[str, SessionState] = {}
_LOCK = Lock()


def _touch(session_id: str) -> SessionState:
    """Get-or-create a session, refresh its LRU timestamp, and evict
    stale or surplus sessions. Holds the lock briefly."""
    now = time.time()
    with _LOCK:
        # TTL eviction (lazy)
        stale = [sid for sid, s in _SESSIONS.items() if now - s.last_touched > TTL_SECONDS]
        for sid in stale:
            _SESSIONS.pop(sid, None)
            logger.info(f"[compare] evicted stale session {sid[:8]}…")

        state = _SESSIONS.get(session_id)
        if state is None:
            # LRU eviction when over cap
            while len(_SESSIONS) >= MAX_SESSIONS:
                oldest = min(_SESSIONS.items(), key=lambda kv: kv[1].last_touched)[0]
                _SESSIONS.pop(oldest, None)
                logger.info(f"[compare] LRU-evicted session {oldest[:8]}…")
            state = SessionState()
            _SESSIONS[session_id] = state

        state.last_touched = now
        return state


# ─── Public surface ─────────────────────────────────────────────────────────

def attach(session_id: str, filename: str, text: str) -> dict:
    """Store `text` against `filename` for this session. Chunking and
    embedding is deferred until `build_context` needs them, so small
    sessions never hit Bedrock at all."""
    state = _touch(session_id)
    af = AttachedFile(
        filename=filename,
        raw_text=text,
        size_chars=len(text),
    )
    state.files[filename] = af
    logger.info(
        f"[compare] attach {filename!r} ({len(text)} chars) "
        f"→ session={session_id[:8]}… ({len(state.files)} files)"
    )
    return {"filename": filename, "chars": len(text), "files": list_files(session_id)}


def detach(session_id: str, filename: str) -> list[dict]:
    state = _touch(session_id)
    if state.files.pop(filename, None):
        logger.info(f"[compare] detach {filename!r} from session {session_id[:8]}…")
    return list_files(session_id)


def clear(session_id: str) -> bool:
    with _LOCK:
        existed = _SESSIONS.pop(session_id, None) is not None
    if existed:
        logger.info(f"[compare] cleared session {session_id[:8]}…")
    return existed


def refresh(session_id: str) -> dict:
    """Drop cached chunks/vectors and conversation history but keep the
    attached files themselves, so the next query re-embeds the same docs
    from scratch. Useful for re-running a comparison on the same file
    without re-uploading it."""
    state = _touch(session_id)
    dropped_vectors = 0
    for f in state.files.values():
        if f.vectors:
            dropped_vectors += len(f.vectors)
        f.chunks = None
        f.vectors = None
    history_len = len(state.history)
    state.history.clear()
    logger.info(
        f"[compare] refreshed session {session_id[:8]}… "
        f"(kept {len(state.files)} file(s); dropped {dropped_vectors} vectors, "
        f"{history_len} history turns)"
    )
    return {
        "files":           list_files(session_id),
        "dropped_vectors": dropped_vectors,
        "dropped_history": history_len,
    }


def list_files(session_id: str) -> list[dict]:
    state = _touch(session_id)
    return [
        {"filename": f.filename, "chars": f.size_chars}
        for f in state.files.values()
    ]


def get_history(session_id: str) -> list[dict]:
    state = _touch(session_id)
    return list(state.history)


def append_history(session_id: str, role: str, content: str) -> None:
    state = _touch(session_id)
    state.history.append({"role": role, "content": content})


def reset_history(session_id: str) -> None:
    state = _touch(session_id)
    state.history.clear()


# ─── Context building (hybrid) ──────────────────────────────────────────────

def _format_inline(files: list[AttachedFile]) -> str:
    parts = [
        "--- Private session documents (NOT in the persistent knowledge base) ---",
        "These files were attached by the user just for this comparison and",
        "will be discarded when the session ends. Treat them as authoritative",
        "private context that may contradict or extend the public KB.",
        "",
    ]
    for f in files:
        parts.append(f"### {f.filename}")
        parts.append(f.raw_text.strip())
        parts.append("")
    parts.append("--- End of private session documents ---")
    return "\n".join(parts)


def _format_hits(hits: list[tuple[str, str, float]]) -> str:
    lines = [
        "--- Private session documents (retrieved excerpts) ---",
        "These excerpts come from files the user attached just for this",
        "comparison. They are NOT in the public knowledge base.",
        "",
    ]
    for i, (filename, content, distance) in enumerate(hits, start=1):
        lines.append(f"[{i}] (private: {filename})")
        lines.append(content.strip())
        lines.append("")
    lines.append("--- End of private excerpts ---")
    return "\n".join(lines)


def _ensure_embedded(files: list[AttachedFile]) -> None:
    """Chunk + embed any file that hasn't been processed yet. Sync
    Bedrock calls; the caller wraps this in asyncio.to_thread."""
    svc = default_service()
    for f in files:
        if f.chunks is not None and f.vectors is not None:
            continue
        chunks = chunk_text(f.raw_text)
        if not chunks:
            f.chunks = []
            f.vectors = []
            continue
        f.chunks = chunks
        f.vectors = svc.generate_embeddings(chunks)
        logger.info(f"[compare] embedded {f.filename!r} → {len(chunks)} chunks")


def _cosine_top_k(query_vec: list[float], files: list[AttachedFile], k: int) -> list[tuple[str, str, float]]:
    """Tiny in-memory cosine search. Returns [(filename, chunk_text, distance)]
    sorted ascending by distance (1 - cos_sim)."""
    candidates: list[tuple[str, str, float]] = []
    qn = math.sqrt(sum(x * x for x in query_vec)) or 1.0
    for f in files:
        if not f.chunks or not f.vectors:
            continue
        for chunk, vec in zip(f.chunks, f.vectors):
            vn = math.sqrt(sum(x * x for x in vec)) or 1.0
            dot = sum(a * b for a, b in zip(query_vec, vec))
            cos = dot / (qn * vn)
            distance = 1.0 - cos
            candidates.append((f.filename, chunk, distance))
    candidates.sort(key=lambda t: t[2])
    return candidates[:k]


async def build_context(session_id: str, query: str) -> str:
    """Render attached files as a context block for the LLM. Returns ""
    when nothing is attached."""
    state = _touch(session_id)
    files = list(state.files.values())
    if not files:
        return ""

    total = sum(f.size_chars for f in files)
    if total <= INLINE_CHAR_LIMIT:
        logger.info(
            f"[compare] inline context ({total} chars across {len(files)} file(s))"
        )
        return _format_inline(files)

    # Lazy embedding: only the big-session branch pays this cost.
    await asyncio.to_thread(_ensure_embedded, files)

    svc = default_service()
    query_vec = await asyncio.to_thread(svc.generate_embedding, query)
    hits = _cosine_top_k(query_vec, files, TOP_K)
    if not hits:
        logger.info("[compare] retrieval branch returned no hits — falling back to inline tail")
        return _format_inline(files)
    logger.info(
        f"[compare] retrieved {len(hits)} private chunks "
        f"(top dist {hits[0][2]:.4f}) from {total} chars total"
    )
    return _format_hits(hits)
