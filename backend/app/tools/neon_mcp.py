"""
Synchronous Neon MCP tools — exposed to agents via the tool registry.

Why sync wrappers exist:
  Agent `plan()` methods are synchronous and run inside an already-running
  asyncio loop (FastAPI's). The MCP Python SDK is async-only and uses
  stateful sessions (subprocess for stdio, long-lived stream for http), so
  we can't reuse the running loop without cross-loop pool issues. The
  cleanest workaround is to spawn a fresh worker thread per call and run
  the coroutine there with a fresh event loop.

Per-call overhead: roughly ~250-500ms for stdio (npx subprocess spawn) and
~100ms for http. That's fine for the demo where these tools are called
sparingly. If they become hot, optimize by holding a persistent session
in a dedicated worker thread and using `asyncio.run_coroutine_threadsafe`.

The three exposed tools are conservative by design:
- `neon_list_tools`         — pure discovery, no side effects
- `neon_describe_schema`    — read-only schema dump
- `neon_run_sql`            — SELECT-only, capped, with explicit validation

All three return strings. The agent runtime (`_safe_call` in
`agents/runtime.py`) wraps string returns into `{"text": ...}` so they land
cleanly in the agent's system prompt.
"""

import asyncio
import concurrent.futures
import logging
import re

from app.mcp import mcp_client
from app.mcp import mcp_neon

logger = logging.getLogger("rag_engine.mcp")


_SELECT_RE = re.compile(r"^\s*(WITH\b.*?\s)?SELECT\b", re.IGNORECASE | re.DOTALL)
_FORBIDDEN_RE = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|TRUNCATE|GRANT|REVOKE|CREATE)\b",
    re.IGNORECASE,
)
_SQL_MAX_LEN = 4000


def _run_async(coro):
    """Run an async coroutine from sync code under a running event loop.

    Spawns a fresh thread so `asyncio.run` can install its own loop without
    fighting the FastAPI loop. The MCP session is created and torn down
    inside that thread — no cross-loop state is reused."""
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        return pool.submit(asyncio.run, coro).result()


def _guard_available() -> str | None:
    """Return an error string if MCP is unreachable, else None."""
    if not mcp_client.is_available():
        return (
            "[neon_mcp] mcp SDK not installed. Run "
            "`pip install -r backend/requirements.txt` to enable Neon MCP."
        )
    t = mcp_client.transport()
    if t == "stdio":
        import os
        if not os.getenv("NEON_API_KEY"):
            return "[neon_mcp] NEON_API_KEY not set in backend env."
    if t == "http":
        import os
        if not os.getenv("NEON_MCP_URL"):
            return "[neon_mcp] NEON_MCP_URL not set in backend env."
    return None


# ─── Agent-callable tools ─────────────────────────────────────────────────

def neon_list_tools(*_, **__) -> str:
    """List every tool the Neon MCP server exposes. Useful when an agent
    needs to discover what queries it can run."""
    err = _guard_available()
    if err:
        return err
    try:
        info = _run_async(mcp_neon.list_tools_summary())
    except Exception as exc:
        logger.error(f"[neon_mcp] list_tools failed: {exc}")
        return f"[neon_mcp] error: {exc}"
    if not info:
        return "[neon_mcp] no tools exposed"
    return "\n".join(f"- {t['name']}: {t['description']}" for t in info)


def neon_describe_schema(project_id: str = "", **__) -> str:
    """Return a text description of tables in the given Neon project.
    Falls back to NEON_PROJECT_ID env var when no argument is supplied."""
    err = _guard_available()
    if err:
        return err
    try:
        return _run_async(mcp_neon.describe_tables(project_id))
    except Exception as exc:
        logger.error(f"[neon_mcp] describe_schema failed: {exc}")
        return f"[neon_mcp] error: {exc}"


def neon_run_sql(sql: str = "", project_id: str = "", **__) -> str:
    """Run a read-only SELECT against the Neon database via MCP.

    Safety:
    - Statement must start with SELECT (or `WITH … SELECT`)
    - No INSERT/UPDATE/DELETE/DROP/ALTER/TRUNCATE/GRANT/REVOKE/CREATE
    - Length-capped to avoid massive queries

    Use this only when prefetched RAG context isn't enough — e.g. for a
    live row count or "what's today's value" type question."""
    err = _guard_available()
    if err:
        return err
    if not sql or not sql.strip():
        return "[neon_mcp] sql is required"
    if len(sql) > _SQL_MAX_LEN:
        return f"[neon_mcp] sql too long (max {_SQL_MAX_LEN} chars)"
    if not _SELECT_RE.match(sql):
        return "[neon_mcp] only SELECT (or WITH … SELECT) statements are allowed"
    if _FORBIDDEN_RE.search(sql):
        return "[neon_mcp] write/DDL keywords are not allowed in this tool"
    try:
        return _run_async(mcp_neon.run_select(sql, project_id))
    except Exception as exc:
        logger.error(f"[neon_mcp] run_sql failed: {exc}")
        return f"[neon_mcp] error: {exc}"
