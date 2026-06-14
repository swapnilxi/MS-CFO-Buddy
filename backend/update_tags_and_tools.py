import os
import re

# 1. Update agents.js tags
agents_js_path = '../grab-cfobuddy-ui/src/components/agents/agents.js'
with open(agents_js_path, 'r', encoding='utf-8') as f:
    content = f.read()

ms_ids = [
    'windows_os_agent', 'productivity_agent', 'azure_cloud_agent', 
    'ai_capabilities_agent', 'dynamics_365_agent', 'cybersecurity_agent', 
    'xbox_gaming_agent', 'devtools_agent', 'teams_collab_agent', 'data_services_agent'
]

for ms_id in ms_ids:
    pattern = r'(id:\s*\"' + ms_id + r'\",.*?tags:\s*)\[.*?\]'
    content = re.sub(pattern, r'\g<1>["Microsoft", "Core"]', content, flags=re.DOTALL)

legacy_ids = [
    'ai_finance_agent', 'financial_strategist', 'capital_allocator', 
    'risk_manager', 'growth_analyst', 'unit_economics', 'cashflow_sentinel'
]

for leg_id in legacy_ids:
    pattern = r'(id:\s*\"' + leg_id + r'\",.*?tags:\s*)\[.*?\]'
    content = re.sub(pattern, r'\g<1>["Grab", "Legacy"]', content, flags=re.DOTALL)

with open(agents_js_path, 'w', encoding='utf-8') as f:
    f.write(content)


# 2. Update backend Microsoft agents
base_dir = 'app/agents'
for ms_id in ms_ids:
    agent_py_path = os.path.join(base_dir, ms_id, 'agent.py')
    if os.path.exists(agent_py_path):
        with open(agent_py_path, 'r', encoding='utf-8') as f:
            agent_content = f.read()
            
        if 'calculate_cloud_margin' not in agent_content:
            agent_content = agent_content.replace(
                'from app.tools.neon_mcp import neon_list_tools, neon_describe_schema, neon_run_sql',
                '''from app.tools.neon_mcp import neon_list_tools, neon_describe_schema, neon_run_sql
from app.tools.cloud_metrics import calculate_cloud_margin
from app.tools.subscription_metrics import calculate_saas_metrics
from app.tools.hardware_metrics import calculate_xbox_economics'''
            )
            
            agent_content = agent_content.replace(
                '"neon_run_sql": neon_run_sql,',
                '''"neon_run_sql": neon_run_sql,
        "calculate_cloud_margin": calculate_cloud_margin,
        "calculate_saas_metrics": calculate_saas_metrics,
        "calculate_xbox_economics": calculate_xbox_economics,'''
            )
            
            with open(agent_py_path, 'w', encoding='utf-8') as f:
                f.write(agent_content)
