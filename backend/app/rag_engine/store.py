"""
CRUD against the shared `CFOBuddy` pgvector table.

Inserts are tagged with `agent_type = 'cfo_buddy_upload'` by default so
`/rag/clear` can wipe only what this backend produced without touching
starva-be's knowledge rows.
"""

import json
import logging

from .db import get_pool, to_pgvector, TABLE_NAME

logger = logging.getLogger("rag_engine")


CFO_BUDDY_AGENT_TAG = "cfo_buddy_upload"


async def insert_chunks(chunks: list[dict]) -> int:
    """Bulk-insert pre-embedded chunks. Each item: {content, source, metadata,
    agent_type, embedding}. Returns the number of rows inserted."""
    if not chunks:
        return 0
    pool = await get_pool()
    sql = f"""
        INSERT INTO "{TABLE_NAME}" (content, embedding, metadata, source, agent_type)
        VALUES ($1, $2::vector, $3::jsonb, $4, $5)
    """
    async with pool.acquire() as conn:
        async with conn.transaction():
            for c in chunks:
                meta = c.get("metadata")
                await conn.execute(
                    sql,
                    c["content"],
                    to_pgvector(c["embedding"]),
                    json.dumps(meta) if meta is not None else None,
                    c.get("source"),
                    c.get("agent_type") or CFO_BUDDY_AGENT_TAG,
                )
    logger.info(f"[rag] inserted {len(chunks)} chunks into {TABLE_NAME!r}")
    return len(chunks)


async def similarity_search(query_embedding: list[float], limit: int = 5) -> list[dict]:
    """Top-k cosine-distance lookup. Returns `{content, source, metadata, distance}`."""
    pool = await get_pool()
    sql = f"""
        SELECT content, metadata, source,
               embedding <-> $1::vector AS distance
        FROM "{TABLE_NAME}"
        ORDER BY embedding <-> $1::vector
        LIMIT {int(limit)}
    """
    async with pool.acquire() as conn:
        rows = await conn.fetch(sql, to_pgvector(query_embedding))
    return [
        {
            "content": r["content"],
            "source": r["source"],
            "metadata": _parse_meta(r["metadata"]),
            "distance": float(r["distance"]) if r["distance"] is not None else None,
        }
        for r in rows
    ]


async def count_rows(agent_type: str | None = None) -> int:
    """Row count, optionally filtered by `agent_type` (e.g. our own tag)."""
    pool = await get_pool()
    if agent_type is None:
        sql = f'SELECT count(*) AS n FROM "{TABLE_NAME}"'
        args: tuple = ()
    else:
        sql = f'SELECT count(*) AS n FROM "{TABLE_NAME}" WHERE agent_type = $1'
        args = (agent_type,)
    async with pool.acquire() as conn:
        row = await conn.fetchrow(sql, *args)
    return int(row["n"]) if row else 0


async def clear_by_agent(agent_type: str = CFO_BUDDY_AGENT_TAG) -> int:
    """Wipe rows tagged with `agent_type`. Defaults to this backend's tag so
    we never nuke starva-be's content by accident."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        result = await conn.execute(
            f'DELETE FROM "{TABLE_NAME}" WHERE agent_type = $1',
            agent_type,
        )
    # asyncpg returns "DELETE N" as the status string
    try:
        n = int(result.split()[-1])
    except (ValueError, IndexError):
        n = 0
    logger.info(f"[rag] cleared {n} rows (agent_type={agent_type!r})")
    return n


async def existing_source_meta(source: str) -> dict | None:
    """Return the metadata of any existing chunk for `source`, or None if
    the source has never been ingested. Used by /upload to detect whether
    a re-uploaded file's content has actually changed (by comparing
    `sha256` in metadata)."""
    if not source:
        return None
    pool = await get_pool()
    sql = f"""
        SELECT metadata
        FROM "{TABLE_NAME}"
        WHERE source = $1
        ORDER BY id DESC
        LIMIT 1
    """
    async with pool.acquire() as conn:
        row = await conn.fetchrow(sql, source)
    if not row:
        return None
    return _parse_meta(row["metadata"])


async def delete_by_source(source: str) -> int:
    """Wipe every chunk for a given `source` filename. Returns the number
    of rows deleted. Used by /upload when the user re-uploads a file
    whose content has changed — old chunks must go before new ones land
    so retrieval doesn't mix versions."""
    if not source:
        return 0
    pool = await get_pool()
    async with pool.acquire() as conn:
        result = await conn.execute(
            f'DELETE FROM "{TABLE_NAME}" WHERE source = $1',
            source,
        )
    try:
        n = int(result.split()[-1])
    except (ValueError, IndexError):
        n = 0
    logger.info(f"[rag] cleared {n} rows for source={source!r}")
    return n


def _parse_meta(value) -> dict | None:
    if value is None:
        return None
    if isinstance(value, dict):
        return value
    try:
        return json.loads(value)
    except (TypeError, ValueError):
        return None
