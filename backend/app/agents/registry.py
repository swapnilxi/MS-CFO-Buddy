from typing import Callable
from . import windows_os_agent
from . import productivity_agent
from . import azure_cloud_agent
from . import ai_capabilities_agent
from . import dynamics_365_agent
from . import cybersecurity_agent
from . import xbox_gaming_agent
from . import devtools_agent
from . import teams_collab_agent
from . import data_services_agent
from . import AI_Finance_agent
from . import Cashflow_sentinel_agent
from . import Financial_Strategist
from . import Growth_analyst_agent
from . import Risk_manager_agent
from . import Unit_economics_agent
from . import capital_allocator_agent

_AGENT_MODULES = [
    windows_os_agent,
    productivity_agent,
    azure_cloud_agent,
    ai_capabilities_agent,
    dynamics_365_agent,
    cybersecurity_agent,
    xbox_gaming_agent,
    devtools_agent,
    teams_collab_agent,
    data_services_agent,
    AI_Finance_agent,
    Cashflow_sentinel_agent,
    Financial_Strategist,
    Growth_analyst_agent,
    Risk_manager_agent,
    Unit_economics_agent,
    capital_allocator_agent,
]

AGENT_IDS: list[str] = [m.META.id for m in _AGENT_MODULES]

def list_agents() -> list[dict]:
    return [m.META.to_dict() for m in _AGENT_MODULES]

def build_registry(llm_fn: Callable[[list[dict]], str]) -> dict:
    return {m.META.id: m.build(llm_fn) for m in _AGENT_MODULES}

def get_agent(registry: dict, agent_id: str):
    if agent_id not in registry:
        known = ", ".join(registry.keys())
        raise KeyError(f"Unknown agent_id={agent_id!r}. Known: {known}")
    return registry[agent_id]
