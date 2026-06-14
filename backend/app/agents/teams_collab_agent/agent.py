from __future__ import annotations
from ..runtime import AgentCard, AgentMeta, BaseAgent, ToolResult
from app.tools.rag_search import search_knowledge_base
from app.tools.neon_mcp import neon_list_tools, neon_describe_schema, neon_run_sql
from app.tools.collab_metrics import calculate_collab_metrics
from app.tools.cloud_metrics import calculate_cloud_margin
from app.tools.subscription_metrics import calculate_saas_metrics
from app.tools.hardware_metrics import calculate_xbox_economics
from .prompts import SYSTEM_PROMPT

META = AgentMeta(
    id="teams_collab_agent",
    name="Teams Collab Agent",
    emoji="🤖",
    color="#464eb8",
    role="Communication tools expert",
    one_liner="Answers questions about Microsoft Teams and collaboration platforms.",
    tags=["microsoft", "teams"],
)

class MicrosoftAgent(BaseAgent):
    meta = META
    system_prompt = SYSTEM_PROMPT
    tools = {
        "search_knowledge_base": search_knowledge_base,
        "neon_list_tools": neon_list_tools,
        "neon_describe_schema": neon_describe_schema,
        "neon_run_sql": neon_run_sql,
        "calculate_collab_metrics": calculate_collab_metrics,
        "calculate_cloud_margin": calculate_cloud_margin,
        "calculate_saas_metrics": calculate_saas_metrics,
        "calculate_xbox_economics": calculate_xbox_economics,
    }

    def plan(self, message: str, history: list[dict], context: dict) -> list[tuple[str, dict]]:
        return [("search_knowledge_base", {"query": message, "top_k": 5})]

    def build_cards(self, tool_results: list[ToolResult]) -> list[AgentCard]:
        return []

    def derive_metrics(self, tool_results, default_metrics):
        return default_metrics

def build(llm_fn):
    return MicrosoftAgent(llm_fn)
