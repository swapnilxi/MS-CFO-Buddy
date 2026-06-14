"""
Async Postgres + pgvector pool for CFO Buddy RAG.

Schema is shared with `starva-be` (same Neon DB, same `CFOBuddy` table).
Init is idempotent: `CREATE EXTENSION IF NOT EXISTS vector`, `CREATE TABLE
IF NOT EXISTS`, and column / index backfills. We never `ALTER` an existing
vector column dimension — if a 384-dim table is present we log loudly and
skip inserts, leaving migration as an explicit operator decision (the plan
file calls this out).

The connection URL comes from `DATABASE_URL` (lifted from starva-be/.env).
"""

import os
import json
import asyncio
import logging

import asyncpg

logger = logging.getLogger("rag_engine")


DATABASE_URL = os.getenv("DATABASE_URL", "")
DB_POOL_MIN = int(os.getenv("DB_POOL_MIN", "1"))
DB_POOL_MAX = int(os.getenv("DB_POOL_MAX", "5"))

TABLE_NAME = os.getenv("RAG_TABLE_NAME", "Microsoft_CFOBuddy")
EMBEDDING_DIM = int(os.getenv("EMBEDDING_DIM", "1024"))

_pool: asyncpg.Pool | None = None
_pool_lock = asyncio.Lock()
_schema_ready = False
_schema_dim: int | None = None


# Errors we treat as "Neon cold-started, retry the connection". The
# protocol-violation auth-timeout happens when Neon's compute scales from
# zero and the TLS/auth handshake stalls past the server's deadline; a
# second attempt almost always succeeds after the wake-up completes.
# OSError / ConnectionRefusedError covers transient network blips.
_TRANSIENT_DB_ERRORS: tuple[type[BaseException], ...] = (
    asyncpg.exceptions.ProtocolViolationError,
    asyncpg.exceptions.ConnectionFailureError,
    asyncpg.exceptions.CannotConnectNowError,
    OSError,
    asyncio.TimeoutError,
)


async def _create_pool() -> asyncpg.Pool:
    """Build the pool with sane timeouts. `command_timeout` caps a single
    query; the no-arg `create_pool` connect path uses asyncpg defaults
    for the initial handshake, which we wrap with our own retry logic
    rather than relying on asyncpg's internal timer."""
    return await asyncpg.create_pool(
        DATABASE_URL,
        min_size=DB_POOL_MIN,
        max_size=DB_POOL_MAX,
        command_timeout=30,
    )


async def get_pool() -> asyncpg.Pool:
    """Lazy double-checked pool init with retry-on-transient-error.

    Raises if `DATABASE_URL` is unset (caller fails loudly). On a
    transient failure (auth timeout from a cold Neon compute, network
    blip), the broken pool is closed and a second attempt is made with
    a short backoff. After two failures we re-raise so the caller can
    fall back gracefully (the RAG prefetch logs and returns "" hits,
    the AI cards keep their last-good payload)."""
    global _pool
    if _pool is not None:
        return _pool
    if not DATABASE_URL:
        raise RuntimeError("DATABASE_URL is not set — RAG features disabled")
    async with _pool_lock:
        if _pool is not None:
            return _pool
        try:
            _pool = await _create_pool()
            return _pool
        except _TRANSIENT_DB_ERRORS as exc:
            logger.warning(
                f"[rag] DB pool init failed ({exc.__class__.__name__}: {exc!s}); "
                f"retrying once after 1.5s — likely a Neon cold-start"
            )
            # Tear down any half-built pool so the retry starts clean.
            if _pool is not None:
                try:
                    await _pool.close()
                except Exception:
                    pass
                _pool = None
            await asyncio.sleep(1.5)
            _pool = await _create_pool()
            return _pool


async def close_pool() -> None:
    global _pool
    if _pool:
        await _pool.close()
        _pool = None


async def reset_pool() -> None:
    """Force the next get_pool() to rebuild from scratch. Used by
    callers that hit a transient DB error mid-query — closing the
    poisoned pool means the retry path picks up a fresh handshake."""
    global _pool
    if _pool is not None:
        try:
            await _pool.close()
        except Exception:
            pass
        _pool = None


def to_pgvector(embedding) -> str:
    """Render a Python float sequence as a pgvector literal: `[0.1,0.2,...]`."""
    return "[" + ",".join(str(x) for x in embedding) + "]"


_CREATE_EXTENSION = "CREATE EXTENSION IF NOT EXISTS vector;"

_CREATE_TABLE = f"""
CREATE TABLE IF NOT EXISTS "{TABLE_NAME}" (
    id SERIAL PRIMARY KEY,
    content TEXT NOT NULL,
    source TEXT,
    metadata JSONB,
    agent_type TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    embedding VECTOR({EMBEDDING_DIM})
);
"""

_CREATE_INDEX = f"""
CREATE INDEX IF NOT EXISTS "idx_{TABLE_NAME}_embedding"
ON "{TABLE_NAME}"
USING ivfflat (embedding vector_cosine_ops);
"""

_INSPECT_EMBED_COL = f"""
SELECT format_type(atttypid, atttypmod) AS type
FROM pg_attribute
WHERE attrelid = '"{TABLE_NAME}"'::regclass
  AND attname = 'embedding';
"""


async def init_schema() -> None:
    """Idempotent schema bootstrap. Logs the actual embedding dim found so
    operators can spot a 384/1024 mismatch on first boot."""
    global _schema_ready, _schema_dim
    if _schema_ready:
        return
    if not DATABASE_URL:
        logger.warning("[rag] DATABASE_URL not set — skipping schema init")
        return

    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute(_CREATE_EXTENSION)
        await conn.execute(_CREATE_TABLE)
        await conn.execute(_CREATE_INDEX)
        row = await conn.fetchrow(_INSPECT_EMBED_COL)

    if row:
        col_type = row["type"]  # e.g. "vector(1024)"
        try:
            _schema_dim = int(col_type.split("(")[1].rstrip(")"))
        except (IndexError, ValueError):
            _schema_dim = None
        if _schema_dim is not None and _schema_dim != EMBEDDING_DIM:
            logger.warning(
                f"[rag] schema ready, but column type is {col_type} "
                f"and we embed at dim={EMBEDDING_DIM}. "
                f"Inserts will fail until the table is migrated. "
                f"See the plan's pre-flight check."
            )
        else:
            logger.info(f"[rag] schema ready, dim={_schema_dim or EMBEDDING_DIM}, table={TABLE_NAME!r}")
    _schema_ready = True


def schema_dim() -> int | None:
    """Most recently observed vector dimension on the column (None until init)."""
    return _schema_dim


def is_configured() -> bool:
    return bool(DATABASE_URL)
