WORKFLOWS = [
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
