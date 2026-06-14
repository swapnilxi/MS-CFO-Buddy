"""
Additive, deduplicating loader for the CFO Buddy pgvector table.

Unlike `init_Microsoft_cfobuddy.py` — which wipes and re-ingests everything tagged
`cfo_buddy_upload` — this script only loads files we have NOT seen before. It
asks the DB which `source` values already exist and skips any walked file
whose relative path is in that set, so you can drop new reports into
`backend/data/Microsoft Reports/` and just re-run without producing duplicates.

Every ingested chunk carries:
    quarter, year, doc_type, period_key, doc_key  (from rag_engine.parse_source)
    sha256, size_bytes, content_type              (file fingerprint)

so retrieval can filter / sort by chronology. The per-document embedding log
emitted by rag_engine.ingest_text tells you which model was used for each file.

Usage:
    cd Microsoft_cfobuddy_agent/backend
    python scripts/dataloader.py                 # default: data/Microsoft Reports
    python scripts/dataloader.py --dir data      # whole data/ tree
    python scripts/dataloader.py --dry-run       # parse + dedupe report, no DB writes
    python scripts/dataloader.py --force         # also wipe + re-ingest existing rows

Exit codes:
    0 success (anything new ingested or fully up-to-date)
    1 errors during ingest (some files failed; details in log)
    2 misconfiguration (DATABASE_URL missing, target dir absent, …)
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import logging
import os
import sys
import time
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))
sys.path.insert(0, str(BACKEND_DIR / "app"))
load_dotenv(BACKEND_DIR / ".env")



import psycopg2  # noqa: E402
import rag_engine  # noqa: E402
from rag_engine.store import CFO_BUDDY_AGENT_TAG  # noqa: E402

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-7s  %(name)s  %(message)s",
)
log = logging.getLogger("dataloader")

DEFAULT_DATA_DIR = BACKEND_DIR / "data" / "Microsoft Reports"
SKIP_FILES = {"faqs.sqlite", ".DS_Store"}
SUPPORTED_EXT = {
    ".pdf", ".txt", ".docx", ".csv", ".md", ".json",
    ".xlsx", ".png", ".jpg", ".jpeg", ".webp",
}


def _existing_sources_sync(database_url: str, table: str) -> set[str]:
    """Use a brief psycopg2 connection to fetch the set of `source` values
    that already exist in the table. Sync because we run it before booting
    the async pool — and the result is just a set of strings, no scale issue."""
    sql = f'SELECT DISTINCT source FROM "{table}" WHERE source IS NOT NULL'
    with psycopg2.connect(database_url) as conn:
        with conn.cursor() as cur:
            cur.execute(sql)
            rows = cur.fetchall()
    return {r[0] for r in rows if r[0]}


def _iter_files(root: Path, sort_by_size: bool = False) -> list[Path]:
    """Return the list of supported files under `root`. Default sort is
    alphabetical; pass `sort_by_size=True` to process smallest files first
    so rows start landing in Neon within seconds instead of after the first
    big PDF finishes extracting."""
    files = [p for p in root.rglob("*") if p.is_file()]
    if sort_by_size:
        files.sort(key=lambda p: p.stat().st_size)
    else:
        files.sort()
    selected: list[Path] = []
    for p in files:
        if p.name in SKIP_FILES:
            continue
        if p.suffix.lower() not in SUPPORTED_EXT:
            log.info(f"skip {p.relative_to(root)} (ext {p.suffix!r} not supported)")
            continue
        selected.append(p)
    return selected


def _fmt_bytes(n: int) -> str:
    """Compact human-readable byte sizes for log lines."""
    size = float(n)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return f"{int(size)}B" if unit == "B" else f"{size:.1f}{unit}"
        size /= 1024
    return f"{size:.1f}GB"


def _source_has_rows_sync(database_url: str, table: str, source: str) -> bool:
    """Live per-file dedupe check. Cheap (1 indexed query) and safe to run
    just before ingest so a concurrent loader can't push duplicates.

    The race window remains the embed-then-insert duration of one file:
    if two processes both pass this check on the same file at the same
    time, both will insert. For sequential re-runs this is bulletproof."""
    sql = f'SELECT 1 FROM "{table}" WHERE source = %s LIMIT 1'
    try:
        with psycopg2.connect(database_url) as conn:
            with conn.cursor() as cur:
                cur.execute(sql, (source,))
                return cur.fetchone() is not None
    except Exception as exc:
        log.warning(f"per-file dedupe query failed for {source!r}: {exc}")
        return False


def _content_type_for(suffix: str) -> str:
    """Cheap suffix → MIME map. Only used as metadata, never for dispatch
    (the extractor reads the suffix directly)."""
    s = suffix.lower()
    return {
        ".pdf":  "application/pdf",
        ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        ".csv":  "text/csv",
        ".txt":  "text/plain",
        ".md":   "text/markdown",
        ".json": "application/json",
    }.get(s, "")


async def _delete_by_source(source: str, table: str) -> int:
    """Used by --force to wipe a single file's chunks before re-ingest.
    Goes through the rag_engine async pool to stay consistent with ingest."""
    pool = await rag_engine.db.get_pool()
    async with pool.acquire() as conn:
        result = await conn.execute(
            f'DELETE FROM "{table}" WHERE source = $1',
            source,
        )
    try:
        return int(result.split()[-1])
    except (ValueError, IndexError):
        return 0


async def run(args) -> int:
    if not rag_engine.is_configured():
        log.error("DATABASE_URL not set in .env — aborting.")
        return 2

    root = Path(args.dir).expanduser().resolve()
    if not root.is_dir():
        log.error(f"--dir {root} is not a directory.")
        return 2

    if args.source_base:
        source_base = Path(args.source_base).expanduser().resolve()
        if not source_base.is_dir():
            log.error(f"--source-base {source_base} is not a directory.")
            return 2
        try:
            root.relative_to(source_base)
        except ValueError:
            log.error(f"--dir {root} is not inside --source-base {source_base}")
            return 2
    else:
        source_base = root

    table = rag_engine.TABLE_NAME
    log.info(f"Target table : {table!r}")
    log.info(f"Embed model  : {rag_engine.EMBEDDING_MODEL_ID}  (dim={rag_engine.EMBEDDING_DIM})")
    log.info(f"Scanning     : {root}")
    log.info(f"Agent tag    : {args.agent_tag}")
    log.info(f"Force        : {args.force}")
    log.info(f"Dry run      : {args.dry_run}")

    # ─── Ensure schema exists ────────────────────────────────────────────
    if not args.dry_run:
        await rag_engine.init_schema()

    # ─── Build the already-loaded source set ─────────────────────────────
    database_url = os.environ["DATABASE_URL"]
    try:
        already = _existing_sources_sync(database_url, table)
    except Exception as exc:
        log.error(f"could not query existing sources: {exc}")
        return 2
    log.info(f"DB already has {len(already)} distinct source(s)")

    n_new = 0
    n_skipped = 0
    n_forced = 0
    n_failed = 0

    files = _iter_files(root, sort_by_size=args.sort_by_size)
    total = len(files)
    log.info(f"Discovered   : {total} supported file(s) to consider")
    if total == 0:
        log.warning("nothing to do — no supported files found under scan root")

    run_started = time.monotonic()

    for idx, path in enumerate(files, start=1):
        rel = path.relative_to(source_base)
        source = str(rel)
        meta_pre = rag_engine.parse_source(rel)
        prefix = f"[{idx}/{total}]"
        file_started = time.monotonic()

        # Startup cache is a hint; the live per-file check is the truth.
        # We do the live check too so a concurrent loader (or a previous
        # interrupted run) can't push duplicates.
        live_exists = (
            source in already
            or (not args.dry_run and _source_has_rows_sync(database_url, table, source))
        )
        if live_exists and not args.force:
            log.info(
                f"{prefix} skip existing: {source}  "
                f"[period={meta_pre.get('period_key')} type={meta_pre.get('doc_type')}]"
            )
            n_skipped += 1
            continue

        try:
            size_on_disk = path.stat().st_size
        except OSError:
            size_on_disk = 0
        log.info(
            f"{prefix} start: {source} ({_fmt_bytes(size_on_disk)}) "
            f"[period={meta_pre.get('period_key')} type={meta_pre.get('doc_type')}]"
        )

        try:
            data = path.read_bytes()
        except Exception as exc:
            log.error(f"{prefix} read failed for {source}: {exc}")
            n_failed += 1
            continue

        sha256 = hashlib.sha256(data).hexdigest()[:16]
        size_bytes = len(data)
        meta = {
            **meta_pre,
            "size_bytes": size_bytes,
            "content_type": _content_type_for(path.suffix),
            "sha256": sha256,
        }

        if args.dry_run:
            log.info(
                f"{prefix} plan: {source}  "
                f"[period={meta_pre.get('period_key')} type={meta_pre.get('doc_type')} "
                f"sha={sha256} size={size_bytes}]"
            )
            n_new += 1
            continue

        # Force path: wipe any existing rows for this exact source first.
        if args.force and source in already:
            deleted = await _delete_by_source(source, table)
            log.info(f"{prefix} force-wiped {deleted} row(s) for {source}")
            n_forced += 1

        extract_started = time.monotonic()
        try:
            text = rag_engine.extract_file_text(
                path.name, data, _content_type_for(path.suffix)
            )
        except Exception as exc:
            log.error(f"{prefix} extract failed for {source}: {exc}")
            n_failed += 1
            continue

        text = (text or "").strip()
        if not text:
            log.warning(f"{prefix} empty extraction: {source}")
            n_failed += 1
            continue
        extract_secs = time.monotonic() - extract_started
        log.info(
            f"{prefix} extracted {len(text):,} chars in {extract_secs:.1f}s → embedding…"
        )

        embed_started = time.monotonic()
        try:
            n_chunks = await rag_engine.ingest_text(
                text,
                source=source,
                metadata=meta,
                agent_type=args.agent_tag,
            )
        except Exception as exc:
            log.error(f"{prefix} ingest failed for {source}: {exc}")
            n_failed += 1
            continue

        embed_secs = time.monotonic() - embed_started
        total_secs = time.monotonic() - file_started
        log.info(
            f"{prefix} done: {source} → {n_chunks} chunks "
            f"(embed {embed_secs:.1f}s, total {total_secs:.1f}s)"
        )
        n_new += 1

    rows_total = None
    if not args.dry_run:
        rows_total = await rag_engine.count_rows()
        await rag_engine.close_pool()

    elapsed = time.monotonic() - run_started
    log.info("─" * 60)
    log.info(
        f"SUMMARY  new={n_new}  skipped={n_skipped}  "
        f"forced={n_forced}  failed={n_failed}  "
        f"elapsed={elapsed:.1f}s"
    )
    if rows_total is not None:
        log.info(f"Table {table!r} now has {rows_total} rows total")
    if args.dry_run:
        log.info("(dry-run: no DB writes)")

    return 1 if n_failed else 0


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument(
        "--dir",
        default=str(DEFAULT_DATA_DIR),
        help=f"directory to scan (default: {DEFAULT_DATA_DIR})",
    )
    p.add_argument(
        "--force",
        action="store_true",
        help="re-ingest files whose source already exists in the DB",
    )
    p.add_argument(
        "--dry-run",
        action="store_true",
        help="parse + report dedupe decisions without writing",
    )
    p.add_argument(
        "--agent-tag",
        default=CFO_BUDDY_AGENT_TAG,
        help=f"agent_type tag for inserted rows (default: {CFO_BUDDY_AGENT_TAG})",
    )
    p.add_argument(
        "--sort-by-size",
        action="store_true",
        help="process smallest files first so rows land in Neon within "
             "seconds instead of after the first big PDF extracts",
    )
    p.add_argument(
        "--source-base",
        default=None,
        help="root to compute the `source` field against (defaults to --dir). "
             "Use this when scanning a subdirectory but you want source paths "
             "to stay relative to the parent corpus root, e.g. "
             "`--dir data/Microsoft Reports/Earnings-Presentations --source-base data` "
             "produces source='Microsoft Reports/Earnings-Presentations/...'.",
    )
    return p.parse_args()


if __name__ == "__main__":
    sys.exit(asyncio.run(run(_parse_args())))
