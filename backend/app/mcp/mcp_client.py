"""
Generic MCP (Model Context Protocol) client wrapper.

One async context manager (`session()`) opens an MCP session against the
configured server, regardless of transport. Helpers (`list_tools`,
`call_tool_text`) translate the SDK's typed responses into plain Python /
text so the rest of the backend doesn't depend on `mcp.types`.

Transports:
- `stdio`  — spawns the MCP server as a subprocess (default for Neon: runs
             `npx -y @neondatabase/mcp-server-neon start <API_KEY>`).
- `http`   — talks to a hosted MCP server via streamable HTTP / SSE.

Env vars:
- `NEON_MCP_TRANSPORT`  : "stdio" (default) | "http"
- `NEON_API_KEY`        : required for stdio
- `NEON_MCP_URL`        : required for http (e.g. https://mcp.neon.tech/sse)
- `NEON_MCP_TOKEN`      : Bearer for http (if the server requires one)

The mcp SDK is imported lazily so importing this module never fails — the
import only happens when you actually open a session. That lets us boot the
backend cleanly when mcp isn't installed (RAG ingest/retrieve continues to
work, MCP endpoints return a 503).
"""

import os
import logging
from contextlib import asynccontextmanager
from typing import Any, AsyncIterator

logger = logging.getLogger("rag_engine.mcp")


def is_available() -> bool:
    """True if the mcp SDK is importable. Cheap probe — no subprocess spawn."""
    try:
        import mcp  # noqa: F401
        return True
    except Exception:
        return False


def transport() -> str:
    return os.getenv("NEON_MCP_TRANSPORT", "stdio").lower().strip()


@asynccontextmanager
async def session() -> AsyncIterator[Any]:
    """Open an MCP `ClientSession` against the configured Neon server.

    Usage:
        async with mcp_client.session() as sess:
            tools = await sess.list_tools()
            result = await sess.call_tool("list_projects", arguments={})

    Raises RuntimeError on missing config; raises whatever the SDK raises on
    transport failure. Callers should be defensive — the demo endpoints
    catch and return 503/500.
    """
    if not is_available():
        raise RuntimeError(
            "mcp SDK not installed. Run `pip install -r requirements.txt`."
        )

    # Lazy imports — only loaded when a session is actually requested.
    from mcp import ClientSession
    from mcp.client.stdio import stdio_client, StdioServerParameters

    t = transport()

    if t == "stdio":
        api_key = os.getenv("NEON_API_KEY", "").strip()
        if not api_key:
            raise RuntimeError(
                "NEON_API_KEY is required for stdio transport. "
                "Set it in your backend .env."
            )
        params = StdioServerParameters(
            command=os.getenv("NEON_MCP_COMMAND", "npx"),
            args=[
                "-y",
                os.getenv("NEON_MCP_PACKAGE", "@neondatabase/mcp-server-neon"),
                "start",
                api_key,
            ],
            env={**os.environ, "NEON_API_KEY": api_key},
        )
        logger.info("[mcp] opening stdio session (npx @neondatabase/mcp-server-neon)")
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as sess:
                await sess.initialize()
                yield sess
        return

    if t == "http":
        url = os.getenv("NEON_MCP_URL", "").strip()
        if not url:
            raise RuntimeError("NEON_MCP_URL is required for http transport")
        token = os.getenv("NEON_MCP_TOKEN", "").strip()
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        # The streamable-HTTP client lives at different paths across SDK
        # versions; try the newest first then fall back to SSE.
        try:
            from mcp.client.streamable_http import streamablehttp_client as _http_client
        except ImportError:
            from mcp.client.sse import sse_client as _http_client  # type: ignore
        logger.info(f"[mcp] opening http session to {url}")
        async with _http_client(url, headers=headers) as channels:
            read, write = channels[0], channels[1]
            async with ClientSession(read, write) as sess:
                await sess.initialize()
                yield sess
        return

    raise RuntimeError(f"Unknown NEON_MCP_TRANSPORT={t!r}")


async def list_tools(sess) -> list[dict]:
    """Return [{name, description, input_schema}] for the live MCP server."""
    result = await sess.list_tools()
    out = []
    for t in result.tools:
        out.append({
            "name": t.name,
            "description": (t.description or "").strip(),
            "input_schema": getattr(t, "inputSchema", None),
        })
    return out


async def call_tool_text(sess, name: str, args: dict | None = None) -> str:
    """Call an MCP tool and join its text-content parts into one string.

    Image/binary content is replaced with a placeholder so the embedding
    pipeline doesn't choke on non-text bytes."""
    result = await sess.call_tool(name, arguments=args or {})
    parts: list[str] = []
    for content in getattr(result, "content", []) or []:
        text = getattr(content, "text", None)
        if isinstance(text, str):
            parts.append(text)
            continue
        mime = getattr(content, "mimeType", None) or "binary"
        parts.append(f"[non-text content omitted: {mime}]")
    return "\n".join(parts).strip()
