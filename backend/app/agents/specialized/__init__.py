"""
Specialized LangGraph workflows.

Each module here exports a `build_graph(...)` factory that returns a
compiled `langgraph.StateGraph`. They sit alongside the linear chain
builder in `langgraph_workflows.py` and are picked by workflow id —
giving us room to express richer multi-phase collaboration
(fan-out / convergence / synthesis nodes) without breaking the simple
"agent_A → agent_B → ..." workflows everyone else uses.
"""

from .growth_review_graph import build_graph as build_growth_review_graph

__all__ = ["build_growth_review_graph"]
