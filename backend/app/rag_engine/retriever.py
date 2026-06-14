"""
Retrieval side: embed the user's question, run a top-K similarity search,
and format the hits as a system-injectable context block.

`format_context_block` returns "" when there are no hits so the prompt
stays clean for cold knowledge bases.
"""

import asyncio
import logging

from .db import _TRANSIENT_DB_ERRORS, reset_pool
from .embeddings import default_service
from .store import similarity_search

logger = logging.getLogger("rag_engine")


async def retrieve(query: str, top_k: int = 5) -> list[dict]:
    """Return top-K nearest chunks for `query`. Empty list on empty input.

    Resilient to transient DB failures (Neon cold-start auth timeouts,
    network blips): on the first transient error we reset the connection
    pool and retry once. After that, the exception bubbles up so the
    caller (typically `_prefetch_kb_block`) can log + return empty hits."""
    query = (query or "").strip()
    if not query:
        return []
    svc = default_service()
    embedding = await asyncio.to_thread(svc.generate_embedding, query)
    try:
        hits = await similarity_search(embedding, limit=top_k)
    except _TRANSIENT_DB_ERRORS as exc:
        logger.warning(
            f"[rag] transient DB error ({exc.__class__.__name__}: {exc!s}); "
            f"resetting pool and retrying once"
        )
        await reset_pool()
        hits = await similarity_search(embedding, limit=top_k)
    if hits:
        top = hits[0]["distance"]
        logger.info(f"[rag] retrieved {len(hits)} chunks, top distance {top:.4f}")
    else:
        logger.info("[rag] retrieved 0 chunks (cold KB or no match)")
    return hits


async def retrieve_text_only(query: str, top_k: int = 5) -> list[str]:
    """Convenience wrapper that returns only the text content of each chunk.
    Matches the interface of the legacy rag.retriever."""
    hits = await retrieve(query, top_k=top_k)
    return [h["content"] for h in hits]


def format_context_block(hits: list[dict]) -> str:
    """Render hits as a string suitable for prepending to a system prompt.
    Each hit shows source + content; the model is told this is reference
    material it can quote from. Returns "" when `hits` is empty."""
    if not hits:
        return ""
    lines = [
        "--- Retrieved knowledge-base context ---",
        "The following excerpts were retrieved from uploaded documents and may",
        "be relevant to the user's question. Quote them when useful and cite",
        "the source filename in your reply.",
        "",
    ]
    for i, h in enumerate(hits, start=1):
        src = h.get("source") or "unknown"
        body = (h.get("content") or "").strip()
        lines.append(f"[{i}] (source: {src})")
        lines.append(body)
        lines.append("")
    lines.append("--- End of retrieved context ---")
    return "\n".join(lines)
