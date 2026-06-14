"""
LangGraph-based workflow orchestration.

Why this exists
---------------
A "workflow" used to be a plain list of agent ids that the FastAPI handler
ran in a `for` loop. Each agent saw the same prompt but never saw what the
peer agents had answered, so a "Board Prep" workflow that combined
Financial Strategist + Risk Manager + Cashflow Sentinel produced three
parallel monologues that didn't reference each other.

This module replaces that loop with a `langgraph.StateGraph` per workflow:

    START → agent_A → agent_B → agent_C → END

Each node is one agent. State accumulates the replies as the graph
executes, so each subsequent node sees a `## Peer agents' reads so far`
system block and can build on what came before.

We deliberately do NOT rewrite the individual agents. They keep their
`BaseAgent.respond(message, history)` contract; the graph node is just a
thin wrapper. This means tracing/tool/card logic from `runtime.py` still
flows through unchanged.

Public surface
--------------
    has_workflow(workflow_id)               — does this id exist?
    run_workflow(workflow_id, ...) -> dict  — execute and return replies

"""

from __future__ import annotations

import operator
from typing import Annotated, Any, Callable, TypedDict

from langgraph.graph import StateGraph, START, END

from app.observability.tracer import emit as trace_emit, current_trace as _current_trace_var
from app.observability.agent_data_log import log_workflow_summary
from .registry import get_agent
from .workflows import get_workflow


# ─── State definition ───────────────────────────────────────────────────
# `replies` uses operator.add so each node can return {"replies": [r]}
# and the framework appends instead of overwriting. `sources` is set
# once before the graph runs (from the auto-prefetch) and never changes.


class WorkflowState(TypedDict, total=False):
    message: str
    history: list[dict]
    sources: list[dict]
    workflow_id: str
    replies: Annotated[list[dict], operator.add]


# ─── Node factory ───────────────────────────────────────────────────────


def _format_peer_block(replies: list[dict]) -> str:
    """Render previously-completed agent replies as a system message
    so the next node in the chain sees them. Keep it compact — only
    the agent name, role hint, and reply text — so we don't blow the
    LLM's context window when a workflow chains 4+ agents."""
    if not replies:
        return ""
    lines = [
        "## Peer agents' reads so far (in execution order)",
        "Treat these as additional context, not authoritative. You may",
        "build on, dissent from, or stay silent on any of them — but do",
        "not contradict the retrieved knowledge-base figures.",
        "",
    ]
    for r in replies:
        name = r.get("agent_name") or r.get("agent_id") or "agent"
        emoji = r.get("emoji") or ""
        body = (r.get("response") or "").strip()
        lines.append(f"### {emoji} {name}")
        lines.append(body)
        lines.append("")
    return "\n".join(lines).strip()


def _make_agent_node(
    agent: Any,
    runner: Callable[[Any, str, list[dict], list[dict]], dict],
) -> Callable[[WorkflowState], dict]:
    """Build a graph node that runs `agent` against the workflow state
    plus a synthetic peer-summary system message."""

    agent_id = agent.meta.id

    def node(state: WorkflowState) -> dict:
        peers = state.get("replies") or []
        history = list(state.get("history") or [])
        peer_block = _format_peer_block(peers)
        if peer_block:
            history = history + [{"role": "system", "content": peer_block}]
        trace_emit("note", f"langgraph node → {agent_id}",
                   detail={"peers_seen": len(peers)})
        reply = runner(
            agent,
            state["message"],
            history,
            state.get("sources") or [],
        )
        return {"replies": [reply]}

    node.__name__ = f"agent_{agent_id}"
    return node


# ─── Graph compilation ──────────────────────────────────────────────────


_compiled_cache: dict[str, Any] = {}


# Specialized graph builders, keyed by workflow_id. Each takes the same
# (agent_registry, runner, llm_chat) kwargs and returns a compiled
# langgraph.StateGraph. Workflows NOT in this dict get the linear chain
# builder below — the common case.
def _lazy_specialized_builders() -> dict[str, Callable[..., Any]]:
    """Imported lazily so the specialized module's `from langgraph...`
    cost isn't paid until someone actually runs a specialized graph."""
    from .specialized import build_growth_review_graph
    return {
        "growth_review": build_growth_review_graph,
    }


# Materialise once at import; the modules behind it are cheap to import.
_SPECIALIZED_BUILDERS: dict[str, Callable[..., Any]] = _lazy_specialized_builders()


def has_workflow(workflow_id: str) -> bool:
    return get_workflow(workflow_id) is not None


def _build_graph(
    workflow_id: str,
    agent_registry: dict,
    runner: Callable[[Any, str, list[dict], list[dict]], dict],
    llm_chat: Callable[[list[dict]], str] | None = None,
):
    """Compile a StateGraph for `workflow_id`.

    Most workflows compile to a simple linear chain (built inline below).
    A workflow id can opt into a specialized graph by registering a
    factory in `_SPECIALIZED_BUILDERS` — used today by `growth_review`
    to express parallel-fanout + critique + synthesis phases."""

    # ── Specialized graphs (parallel fan-out, synthesis nodes, etc.) ──
    builder_fn = _SPECIALIZED_BUILDERS.get(workflow_id)
    if builder_fn is not None:
        if llm_chat is None:
            raise ValueError(
                f"Workflow {workflow_id!r} needs llm_chat; pass it to run_workflow()"
            )
        # Specialized graphs are cheap to compile and capture the
        # callables by closure, so we skip the cache to keep things
        # simple (and avoid stale-closure bugs if llm_chat changes).
        return builder_fn(agent_registry=agent_registry, runner=runner, llm_chat=llm_chat)

    # ── Linear chain (default for every other workflow) ───────────────
    cache_key = f"{workflow_id}::{id(agent_registry)}::{id(runner)}"
    cached = _compiled_cache.get(cache_key)
    if cached is not None:
        return cached

    wf = get_workflow(workflow_id)
    if wf is None:
        raise KeyError(f"Unknown workflow_id={workflow_id!r}")

    builder = StateGraph(WorkflowState)
    previous = START
    node_count = 0
    for aid in wf["agents"]:
        try:
            agent = get_agent(agent_registry, aid)
        except KeyError:
            # The workflow lists an unregistered agent — skip it and
            # keep the graph valid. workflows.list_workflows() already
            # filters these in the API surface, but defending here lets
            # /chat keep working if the registry drifts at runtime.
            trace_emit("note", f"workflow {workflow_id}: skip unknown agent {aid}",
                       ok=False)
            continue
        node_name = f"agent_{aid}"
        builder.add_node(node_name, _make_agent_node(agent, runner))
        builder.add_edge(previous, node_name)
        previous = node_name
        node_count += 1

    if node_count == 0:
        raise ValueError(f"Workflow {workflow_id!r} has no runnable agents")

    builder.add_edge(previous, END)
    compiled = builder.compile()
    _compiled_cache[cache_key] = compiled
    return compiled


def run_workflow(
    workflow_id: str,
    message: str,
    history: list[dict],
    sources: list[dict],
    agent_registry: dict,
    runner: Callable[[Any, str, list[dict], list[dict]], dict],
    llm_chat: Callable[[list[dict]], str] | None = None,
) -> dict:
    """Run the workflow graph and return a payload identical in shape
    to the multi-agent path so the /chat handler can swap in this code
    without touching the response contract.

    Returns:
        {
            "responses":  [reply_dict, ...],   # in workflow order
            "agents":     ["agent_id", ...],   # for trace metadata
            "workflow":   {id, name, ...},      # echo of the workflow def
        }
    """
    graph = _build_graph(workflow_id, agent_registry, runner, llm_chat=llm_chat)
    wf = get_workflow(workflow_id)

    trace_emit(
        "note", f"workflow start: {workflow_id}",
        detail={
            "workflow_id": workflow_id,
            "agents":      wf.get("agents", []),
            "name":        wf.get("name"),
        },
    )

    # Persist a "workflow start" supervisor row. Per-agent rows are
    # written inside `_run_agent_instance` as each node fires; the
    # end-row below closes the bracket with the actually-executed
    # agent order (which can differ from the declared list if the
    # registry skipped any unknown agents).
    _trace = _current_trace_var.get()
    _trace_id = _trace.id if _trace is not None else None
    try:
        log_workflow_summary(
            workflow_id   = workflow_id,
            workflow_name = wf.get("name"),
            agents        = wf.get("agents", []),
            trace_id      = _trace_id,
            message       = message,
            phase         = "start",
        )
    except Exception:
        pass

    final_state = graph.invoke({
        "message":     message,
        "history":     list(history or []),
        "sources":     list(sources or []),
        "workflow_id": workflow_id,
        "replies":     [],
    })

    replies = final_state.get("replies", [])
    trace_emit(
        "note", f"workflow end: {workflow_id}",
        detail={"replies": len(replies)}, ok=True,
    )

    try:
        log_workflow_summary(
            workflow_id   = workflow_id,
            workflow_name = wf.get("name"),
            agents        = [r.get("agent_id") for r in replies],
            trace_id      = _trace_id,
            message       = message,
            phase         = "end",
        )
    except Exception:
        pass

    return {
        "responses": replies,
        "agents":    [r.get("agent_id") for r in replies],
        "workflow":  {k: wf.get(k) for k in ("id", "name", "emoji", "color")},
    }
