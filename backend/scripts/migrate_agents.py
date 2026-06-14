import os
import shutil

AGENTS = [
    ("windows_os_agent", "Windows OS Agent", "laptop", "#00a4ef", "Operating Systems expert", "Answers questions about Windows OS revenue, strategy, and market share."),
    ("productivity_agent", "Productivity Agent", "document", "#d83b01", "Office 365 expert", "Answers questions about Office productivity software and subscriptions."),
    ("azure_cloud_agent", "Azure Cloud Agent", "cloud", "#0078d4", "Cloud computing expert", "Answers questions about Microsoft Azure and cloud services."),
    ("ai_capabilities_agent", "AI Capabilities Agent", "sparkle", "#107c10", "Artificial Intelligence expert", "Answers questions about AI tools and assistants."),
    ("dynamics_365_agent", "Dynamics 365 Agent", "building", "#002050", "Business software expert", "Answers questions about Microsoft Dynamics 365 and enterprise solutions."),
    ("cybersecurity_agent", "Cybersecurity Agent", "shield", "#e81123", "Cybersecurity expert", "Answers questions about security products and networks."),
    ("xbox_gaming_agent", "Xbox Gaming Agent", "target", "#107c10", "Gaming services expert", "Answers questions about Xbox, gaming revenue, and studios."),
    ("devtools_agent", "DevTools Agent", "wrench", "#68217a", "Developer tools expert", "Answers questions about Visual Studio, GitHub, and developer ecosystem."),
    ("teams_collab_agent", "Teams Collab Agent", "people", "#464eb8", "Communication tools expert", "Answers questions about Microsoft Teams and collaboration platforms."),
    ("data_services_agent", "Data Services Agent", "database", "#00a4ef", "Database and Data expert", "Answers questions about data storage, analytics, and SQL Server."),
]

def make_agent(folder, id_str, name, icon, color, role, one_liner):
    os.makedirs(folder, exist_ok=True)
    
    agent_py = f'''from __future__ import annotations
from ..runtime import AgentCard, AgentMeta, BaseAgent, ToolResult
from app.tools.rag_search import search_knowledge_base
from app.tools.neon_mcp import neon_list_tools, neon_describe_schema, neon_run_sql
from .prompts import SYSTEM_PROMPT

META = AgentMeta(
    id="{id_str}",
    name="{name}",
    emoji="🤖",
    color="{color}",
    role="{role}",
    one_liner="{one_liner}",
    tags=["microsoft", "{id_str.split('_')[0]}"],
)

class MicrosoftAgent(BaseAgent):
    meta = META
    system_prompt = SYSTEM_PROMPT
    tools = {{
        "search_knowledge_base": search_knowledge_base,
        "neon_list_tools": neon_list_tools,
        "neon_describe_schema": neon_describe_schema,
        "neon_run_sql": neon_run_sql,
    }}

    def plan(self, message: str, history: list[dict], context: dict) -> list[tuple[str, dict]]:
        return [("search_knowledge_base", {{"query": message, "top_k": 5}})]

    def build_cards(self, tool_results: list[ToolResult]) -> list[AgentCard]:
        return []

    def derive_metrics(self, tool_results, default_metrics):
        return default_metrics

def build(llm_fn):
    return MicrosoftAgent(llm_fn)
'''
    with open(os.path.join(folder, "agent.py"), "w", encoding="utf-8") as f:
        f.write(agent_py)

    prompts_py = f'''SYSTEM_PROMPT = """
You are the **{name}** for Microsoft Copilot Command Center.
You are an expert on Microsoft's {role} division.
Always ground your answers in the retrieved knowledge base context.
If you don't know, ask the user.
Format your responses using Markdown.
"""
'''
    with open(os.path.join(folder, "prompts.py"), "w", encoding="utf-8") as f:
        f.write(prompts_py)

    init_py = f'''from .agent import META, build\n'''
    with open(os.path.join(folder, "__init__.py"), "w", encoding="utf-8") as f:
        f.write(init_py)

def run():
    base = "c:/Users/Lenovo/Desktop/MS_buddy/Project-Starva/backend/app/agents"
    old_agents = ["AI_Finance_agent", "Cashflow_sentinel_agent", "Financial_Strategist", "Growth_analyst_agent", "Risk_manager_agent", "Unit_economics_agent", "capital_allocator_agent"]
    
    for old in old_agents:
        p = os.path.join(base, old)
        if os.path.exists(p):
            shutil.rmtree(p)
            
    for agent in AGENTS:
        make_agent(os.path.join(base, agent[0]), *agent)
        
    registry_py = f'''from typing import Callable
{chr(10).join([f"from . import {a[0]}" for a in AGENTS])}

_AGENT_MODULES = [
{chr(10).join([f"    {a[0]}," for a in AGENTS])}
]

AGENT_IDS: list[str] = [m.META.id for m in _AGENT_MODULES]

def list_agents() -> list[dict]:
    return [m.META.to_dict() for m in _AGENT_MODULES]

def build_registry(llm_fn: Callable[[list[dict]], str]) -> dict:
    return {{m.META.id: m.build(llm_fn) for m in _AGENT_MODULES}}

def get_agent(registry: dict, agent_id: str):
    if agent_id not in registry:
        known = ", ".join(registry.keys())
        raise KeyError(f"Unknown agent_id={{agent_id!r}}. Known: {{known}}")
    return registry[agent_id]
'''
    with open(os.path.join(base, "registry.py"), "w", encoding="utf-8") as f:
        f.write(registry_py)

    workflows_py = '''WORKFLOWS = [
    {
        "id": "enterprise_cloud_strategy",
        "name": "Enterprise Cloud Strategy",
        "icon": "cloud",
        "color": "#0078D4",
        "description": "Analyzes Azure, AI, and Data Services for cloud enterprise.",
        "agents": ["azure_cloud_agent", "ai_capabilities_agent", "data_services_agent"],
        "default_prompt": "Provide a strategic overview of our Cloud, AI, and Data services.",
    },
    {
        "id": "modern_work_audit",
        "name": "Modern Work & Security Audit",
        "icon": "shield",
        "color": "#d83b01",
        "description": "Reviews Productivity, Teams, and Cybersecurity.",
        "agents": ["productivity_agent", "teams_collab_agent", "cybersecurity_agent"],
        "default_prompt": "Audit the performance of Modern Work (Office, Teams) and Security.",
    },
    {
        "id": "consumer_gaming_growth",
        "name": "Consumer & Gaming Growth",
        "icon": "trendingUp",
        "color": "#107c10",
        "description": "Deep dive into Xbox Gaming and Windows OS consumer segments.",
        "agents": ["xbox_gaming_agent", "windows_os_agent"],
        "default_prompt": "Analyze the growth in Xbox gaming and Windows OEM.",
    }
]

def list_workflows() -> list[dict]:
    return WORKFLOWS

def get_workflow(workflow_id: str) -> dict:
    for w in WORKFLOWS:
        if w["id"] == workflow_id:
            return w
    raise KeyError(f"Unknown workflow_id={workflow_id!r}")
'''
    with open(os.path.join(base, "workflows.py"), "w", encoding="utf-8") as f:
        f.write(workflows_py)

if __name__ == "__main__":
    run()
    print("Migration done")
