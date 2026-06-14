"""
One-shot bootstrap for the Microsoft_CFOBuddy pgvector table.

What this does:
    1. Loads .env (DATABASE_URL, AWS creds, RAG_TABLE_NAME=Microsoft_CFOBuddy).
    2. Creates the vector extension + the Microsoft_CFOBuddy table if missing.
    3. Wipes any prior rows tagged `cfo_buddy_upload` so re-running is idempotent.
    4. Walks backend/data/, extracts text from each supported file, embeds
       chunks via Bedrock Titan Embed v2, and inserts rows.

Re-run safely whenever you drop new files into backend/data/.

Run:
    cd Microsoft_cfobuddy_agent/backend
    python scripts/init_Microsoft_cfobuddy.py
"""

from __future__ import annotations

import os
import sys
import asyncio
import logging
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))
load_dotenv(BACKEND_DIR / ".env")



import rag_engine  # noqa: E402
from rag_engine.store import CFO_BUDDY_AGENT_TAG  # noqa: E402

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-7s  %(name)s  %(message)s",
)
log = logging.getLogger("init_Microsoft_cfobuddy")

DATA_DIR = BACKEND_DIR / "data"
SKIP_FILES = {"faqs.sqlite", ".DS_Store"}
SUPPORTED_EXT = {
    ".pdf", ".txt", ".docx", ".csv", ".md", ".json",
    ".xlsx", ".png", ".jpg", ".jpeg", ".webp",
}


def _extract_text(path: Path) -> str:
    """Reuse rag_engine.extract so we extract identical text for every
    code path (web /upload, this init script, scripts/dataloader.py)."""
    return rag_engine.extract_file_text(path.name, path.read_bytes())


def _iter_data_files():
    for p in sorted(DATA_DIR.rglob("*")):
        if not p.is_file():
            continue
        if p.name in SKIP_FILES:
            continue
        if p.suffix.lower() not in SUPPORTED_EXT:
            log.info(f"skip {p.relative_to(DATA_DIR)} (extension {p.suffix!r} not supported)")
            continue
        yield p


async def _table_has_full_schema(pool, table: str) -> tuple[bool, set[str]]:
    """The user may have pre-created a stub table (e.g. just `id integer`).
    Return (matches_full_schema, present_columns) so we can decide whether to
    DROP and rebuild via init_schema() or trust what's already there."""
    expected = {"id", "content", "source", "metadata", "agent_type", "created_at", "embedding"}
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """
            SELECT attname
            FROM pg_attribute
            WHERE attrelid = $1::regclass
              AND attnum > 0 AND NOT attisdropped
            """,
            f'"{table}"',
        )
    present = {r["attname"] for r in rows}
    return expected.issubset(present), present


async def main() -> int:
    if not rag_engine.is_configured():
        log.error("DATABASE_URL is not set in .env — aborting.")
        return 2

    log.info(f"Target table : {rag_engine.TABLE_NAME!r}")
    log.info(f"Embed model  : {rag_engine.EMBEDDING_MODEL_ID}  (dim={rag_engine.EMBEDDING_DIM})")
    log.info(f"Data folder  : {DATA_DIR}")

    # If the table exists but is a stub (e.g. just an `id` column from a
    # prior CREATE TABLE Microsoft_CFOBuddy(id int)), drop it so init_schema can
    # build the full RAG layout. Empty stubs are safe to discard; non-empty
    # tables we leave alone and ask the operator to fix manually.
    pool = await rag_engine.db.get_pool()
    async with pool.acquire() as conn:
        exists = await conn.fetchval(
            "SELECT to_regclass($1)", f'"{rag_engine.TABLE_NAME}"'
        )
    if exists:
        full, present = await _table_has_full_schema(pool, rag_engine.TABLE_NAME)
        if not full:
            async with pool.acquire() as conn:
                row_count = await conn.fetchval(
                    f'SELECT count(*) FROM "{rag_engine.TABLE_NAME}"'
                )
            if row_count == 0:
                log.warning(
                    f"Stub table found (cols={sorted(present)}). Dropping and rebuilding."
                )
                async with pool.acquire() as conn:
                    await conn.execute(f'DROP TABLE "{rag_engine.TABLE_NAME}"')
                # Reset the cached "already-bootstrapped" flag so init_schema runs again.
                rag_engine.db._schema_ready = False
            else:
                log.error(
                    f"Existing table has rows ({row_count}) but missing columns "
                    f"{sorted({'content','source','metadata','agent_type','created_at','embedding'} - present)}. "
                    f"Migrate manually before re-running."
                )
                await rag_engine.close_pool()
                return 4

    await rag_engine.init_schema()
    actual_dim = rag_engine.schema_dim()
    if actual_dim is not None and actual_dim != rag_engine.EMBEDDING_DIM:
        log.error(
            f"Column dim={actual_dim} ≠ embed dim={rag_engine.EMBEDDING_DIM}. "
            f"Drop the table or migrate before re-running."
        )
        await rag_engine.close_pool()
        return 3

    # Idempotent: blow away rows we previously inserted so re-running this
    # script doesn't pile up duplicate chunks.
    wiped = await rag_engine.clear_by_agent(CFO_BUDDY_AGENT_TAG)
    log.info(f"Cleared {wiped} prior rows tagged {CFO_BUDDY_AGENT_TAG!r}")

    total_chunks = 0
    file_count = 0
    for path in _iter_data_files():
        rel = path.relative_to(DATA_DIR)
        try:
            text = _extract_text(path)
        except Exception as exc:
            log.error(f"extract failed for {rel}: {exc}")
            continue
        text = (text or "").strip()
        if not text:
            log.warning(f"empty extraction: {rel}")
            continue

        try:
            meta = rag_engine.parse_source(rel)
            meta["size_bytes"] = path.stat().st_size
            n = await rag_engine.ingest_text(
                text,
                source=str(rel),
                metadata=meta,
            )
        except Exception as exc:
            log.error(f"ingest failed for {rel}: {exc}")
            continue

        log.info(f"  → {rel} → {n} chunks")
        total_chunks += n
        file_count += 1

    rows_total = await rag_engine.count_rows()
    rows_own   = await rag_engine.count_rows(CFO_BUDDY_AGENT_TAG)
    log.info(f"DONE: {file_count} files, {total_chunks} chunks embedded.")
    log.info(f"Table {rag_engine.TABLE_NAME!r}: total={rows_total}, ours={rows_own}")

    await rag_engine.close_pool()
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
