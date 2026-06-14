import os

# Map agent IDs to their respective tools
tool_mappings = {
    'ai_capabilities_agent': ('ai_metrics', 'calculate_ai_adoption_metrics'),
    'devtools_agent': ('devtools_metrics', 'calculate_devtools_metrics'),
    'cybersecurity_agent': ('security_metrics', 'calculate_security_growth'),
    'teams_collab_agent': ('collab_metrics', 'calculate_collab_metrics')
}

base_dir = 'app/agents'

for ms_id, (module_name, func_name) in tool_mappings.items():
    agent_py_path = os.path.join(base_dir, ms_id, 'agent.py')
    if os.path.exists(agent_py_path):
        with open(agent_py_path, 'r', encoding='utf-8') as f:
            content = f.read()
            
        if func_name not in content:
            # Add import
            content = content.replace(
                'from app.tools.neon_mcp import neon_list_tools, neon_describe_schema, neon_run_sql',
                f'from app.tools.neon_mcp import neon_list_tools, neon_describe_schema, neon_run_sql\nfrom app.tools.{module_name} import {func_name}'
            )
            
            # Add to tools dict
            content = content.replace(
                '"neon_run_sql": neon_run_sql,',
                f'"neon_run_sql": neon_run_sql,\n        "{func_name}": {func_name},'
            )
            
            with open(agent_py_path, 'w', encoding='utf-8') as f:
                f.write(content)
        print(f"Updated {ms_id}")
    else:
        print(f"Not found: {agent_py_path}")
