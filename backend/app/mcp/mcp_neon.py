"""
Neon-specific helpers over the generic MCP client.

Three responsibilities:

1. **Discovery** — `list_tools_summary()` returns what the Neon MCP server
   exposes (handy for `GET /rag/mcp-neon/tools` and for agents that want to
   see what they can call).

2. **Bulk ingest** — `sync_overview()` calls a curated set of Neon MCP
   tools, wraps each response with a source header, and feeds it into
   `rag_engine.ingest_text(...)`. Used by `POST /rag/sync/mcp-neon`.

3. **Live queries** — `describe_tables()` and `run_select()` are async
   functions called by the sync agent-tool wrappers in
   `tools/neon_mcp.py`.

We deliberately don't parse MCP tool output. The tools return text already
formatted for an LLM; we wrap it with a source line ("Source:
mcp://neon/...") and let embedding + retrieval do the rest. This keeps us
robust against the Neon MCP server changing its response shape.
"""

import os
import json
import logging

from . import mcp_client

logger = logging.getLogger("rag_engine.mcp")


def project_id_default() -> str:
    return os.getenv("NEON_PROJECT_ID", "").strip()


async def list_tools_summary() -> list[dict]:
    """All tools the live Neon MCP server exposes."""
    async with mcp_client.session() as sess:
        return await mcp_client.list_tools(sess)


# ─── Bulk ingest ──────────────────────────────────────────────────────────

def _wrap(source: str, tool: str, args: dict, body: str) -> str:
    """Prefix the MCP response with a source / tool header so retrieved
    chunks self-cite when the LLM quotes them back."""
    head = (
        f"Source: {source}\n"
        f"Neon MCP tool: {tool}\n"
        f"Arguments: {json.dumps(args, sort_keys=True)}\n"
    )
    return head + "\n" + body.strip()


async def sync_overview(project_id: str = "") -> dict:
    """Pull a curated set of Neon MCP tool calls and ingest each as one
    document in pgvector. Returns a summary of what was ingested.

    Strategy: best-effort. If a particular tool isn't available on this
    Neon MCP build, we log and skip — we never fail the whole sync because
    one tool is named differently.
    """
    # Import inside the function to avoid a circular import at module load
    # (rag_engine.__init__ pulls in everything).
    from app.rag_engine import ingest_text  # noqa: WPS433

    project_id = (project_id or project_id_default()).strip()

    # (tool_name, args, source_uri) — order matters: projects first so a
    # later tool can be configured to use the project_id we discover.
    plan = [
        ("list_projects", {}, "mcp://neon/projects"),
    ]
    if project_id:
        plan.extend([
            ("describe_project", {"projectId": project_id},
                f"mcp://neon/{project_id}"),
            ("get_database_tables", {"projectId": project_id},
                f"mcp://neon/{project_id}/tables"),
            ("list_branches", {"projectId": project_id},
                f"mcp://neon/{project_id}/branches"),
        ])

    summary: dict = {
        "project_id": project_id,
        "calls": [],
        "ingested_chunks": 0,
        "errors": [],
    }

    async with mcp_client.session() as sess:
        available = {t["name"] for t in await mcp_client.list_tools(sess)}
        for tool_name, args, source in plan:
            if tool_name not in available:
                logger.info(f"[mcp_neon] skip {tool_name!r} (not exposed by server)")
                summary["calls"].append({"tool": tool_name, "status": "not_available"})
                continue
            try:
                text = await mcp_client.call_tool_text(sess, tool_name, args)
            except Exception as exc:
                logger.error(f"[mcp_neon] tool {tool_name!r} failed: {exc}")
                summary["errors"].append(f"{tool_name}: {exc}")
                continue

            if not text:
                summary["calls"].append({"tool": tool_name, "status": "empty"})
                continue

            wrapped = _wrap(source, tool_name, args, text)
            try:
                inserted = await ingest_text(
                    wrapped,
                    source=source,
                    metadata={"mcp_tool": tool_name, "mcp_args": args},
                    agent_type="mcp_neon",
                )
            except Exception as exc:
                logger.error(f"[mcp_neon] ingest failed for {source!r}: {exc}")
                summary["errors"].append(f"ingest {source}: {exc}")
                continue

            summary["ingested_chunks"] += inserted
            summary["calls"].append({"tool": tool_name, "source": source, "chunks": inserted})

    logger.info(
        f"[mcp_neon] sync complete — {summary['ingested_chunks']} chunks "
        f"across {len([c for c in summary['calls'] if c.get('chunks')])} sources"
    )
    return summary


# ─── Live queries (used by sync agent tools) ──────────────────────────────

async def describe_tables(project_id: str = "") -> str:
    """Return a text description of tables in the given Neon project."""
    project_id = (project_id or project_id_default()).strip()
    if not project_id:
        return "[mcp_neon] no project_id available (set NEON_PROJECT_ID or pass it)"
    async with mcp_client.session() as sess:
        return await mcp_client.call_tool_text(
            sess, "get_database_tables", {"projectId": project_id}
        )


async def run_select(sql: str, project_id: str = "") -> str:
    """Run a read-only SQL query via the Neon MCP `run_sql` tool. Caller is
    responsible for validating the SQL is SELECT-only before invoking."""
    project_id = (project_id or project_id_default()).strip()
    if not project_id:
        return "[mcp_neon] no project_id available"
    args = {"projectId": project_id, "sql": sql}
    async with mcp_client.session() as sess:
        return await mcp_client.call_tool_text(sess, "run_sql", args)
