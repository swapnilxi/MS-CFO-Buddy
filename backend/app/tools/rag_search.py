"""
Synchronous RAG retrieval — exposed to agents as `search_knowledge_base`.

Agent `plan()` methods are synchronous and run inside an already-running
asyncio loop, so we can't reuse the async `asyncpg` path here without
cross-loop pool issues. Instead we use psycopg2 for the brief query; the
embedding step is already sync (boto3.invoke_model). Per-call overhead is
small (one short-lived connection + one query) and the tool is invoked
sparingly — only when an agent's plan deliberately asks for KB context
beyond what /chat's auto-prefetch already provided.
"""

import logging

import psycopg2

from app.rag_engine.embeddings import default_service
# Single source of truth: re-use the same DATABASE_URL / TABLE_NAME the
# async engine reads from .env. Without this, the sync tool path was
# defaulting to "CFOBuddy" and querying an empty / nonexistent table.
from app.rag_engine.db import DATABASE_URL, TABLE_NAME

logger = logging.getLogger("rag_engine")


def _vec_literal(embedding) -> str:
    return "[" + ",".join(str(x) for x in embedding) + "]"


def search_knowledge_base(query: str = "", top_k: int = 5) -> str:
    """Top-K similarity search against the configured RAG table (defaults
    to `Microsoft_CFOBuddy`). Returns a formatted context block, or "" on any
    failure (empty query, missing DATABASE_URL, transient DB or Bedrock
    error). Empty is deliberately safe — the agent narrative continues
    without RAG context."""
    query = (query or "").strip()
    if not query:
        return ""
    if not DATABASE_URL:
        logger.warning("[rag-tool] DATABASE_URL not set — skipping search")
        return ""

    try:
        embedding = default_service().generate_embedding(query)
    except Exception as exc:
        logger.error(f"[rag-tool] embed failed: {exc}")
        return ""

    vec_lit = _vec_literal(embedding)
    sql = f'''
        SELECT content, source,
               embedding <-> %s::vector AS distance
        FROM "{TABLE_NAME}"
        ORDER BY embedding <-> %s::vector
        LIMIT %s
    '''
    try:
        with psycopg2.connect(DATABASE_URL) as conn:
            with conn.cursor() as cur:
                cur.execute(sql, (vec_lit, vec_lit, int(top_k)))
                rows = cur.fetchall()
    except Exception as exc:
        logger.error(f"[rag-tool] query failed: {exc}")
        return ""

    if not rows:
        return ""

    lines = [
        "--- Retrieved knowledge-base context ---",
        "The following excerpts were retrieved from uploaded documents.",
        "",
    ]
    for i, (content, source, _distance) in enumerate(rows, start=1):
        lines.append(f"[{i}] (source: {source or 'unknown'})")
        # Clean up excessive newlines caused by PDF column extraction artifacts
        import re
        cleaned_content = re.sub(r'\n+', ' ', (content or "").strip())
        lines.append(cleaned_content)
        lines.append("")
    lines.append("--- End of retrieved context ---")
    block = "\n".join(lines)
    logger.info(f"[rag-tool] returned {len(rows)} hits for query: {query[:60]!r}")
    return block
