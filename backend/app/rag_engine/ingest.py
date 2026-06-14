"""
High-level ingestion: text -> chunks -> embeddings -> pgvector rows.

The embedding step is sync (Bedrock invoke_model is blocking) so we run it
in a threadpool to avoid stalling the FastAPI event loop. Chunking + DB
inserts are cheap and stay on the loop.
"""

import asyncio
import logging

from .chunker import chunk_text
from .embeddings import default_service, EMBEDDING_MODEL_ID
from .store import insert_chunks, CFO_BUDDY_AGENT_TAG

logger = logging.getLogger("rag_engine")


async def ingest_text(
    text: str,
    *,
    source: str,
    metadata: dict | None = None,
    agent_type: str = CFO_BUDDY_AGENT_TAG,
) -> int:
    """Chunk + embed + persist `text`. Returns the number of chunks indexed.
    Returns 0 (silently) when the input is empty."""
    text = (text or "").strip()
    if not text:
        return 0

    chunks = chunk_text(text)
    if not chunks:
        return 0

    svc = default_service()
    period = (metadata or {}).get("period_key") or "unspecified"
    doc_type = (metadata or {}).get("doc_type") or "unspecified"
    logger.info(
        f"[rag] embedding {len(chunks)} chunks | source={source!r} "
        f"| period={period} | type={doc_type} | model={EMBEDDING_MODEL_ID}"
    )
    # Bedrock invoke is blocking; offload to a thread so the loop keeps moving.
    embeddings = await asyncio.to_thread(svc.generate_embeddings, chunks)

    rows = []
    for i, (content, vec) in enumerate(zip(chunks, embeddings)):
        per_chunk_meta = dict(metadata or {})
        per_chunk_meta["chunk_index"] = i
        per_chunk_meta["chunk_total"] = len(chunks)
        rows.append({
            "content": content,
            "embedding": vec,
            "metadata": per_chunk_meta,
            "source": source,
            "agent_type": agent_type,
        })

    inserted = await insert_chunks(rows)
    logger.info(f"[rag] ingested {inserted} chunks from {source!r}")
    return inserted
