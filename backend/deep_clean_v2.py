import os

# Clean the React UI File
tsx_path = '../grab-cfobuddy-ui/src/pages/grab/components/GrabCommandCenter.tsx'
with open(tsx_path, 'r', encoding='utf-8') as f:
    tsx_content = f.read()

tsx_replacements = {
    'GMV · YoY': 'REVENUE · YoY',
    'REV · QoQ': 'OP INCOME · QoQ',
    'EBITDA · QoQ': 'OP MARGIN · QoQ',
    'EBITDA Margin': 'Op Margin',
    'GMV Trend ($M)': 'Revenue Trend ($B)',
    'Productivity GMV Trend ($M)': 'Productivity Revenue Trend ($B)',
    'Revenue vs EBITDA': 'Revenue vs Op Income',
    'Snapshot ($M)': 'Snapshot ($B)',
    'Adj. EBITDA': 'Op Income',
    'EBITDA': 'OP INCOME',
    'MARGIN · EBITDA': 'MARGIN · OP INCOME',
    'Group GMV Trend': 'Microsoft Revenue Trend'
}

for old, new in tsx_replacements.items():
    tsx_content = tsx_content.replace(old, new)

with open(tsx_path, 'w', encoding='utf-8') as f:
    f.write(tsx_content)

# Clean the backend sample data
json_path = 'app/data/sample_data.json'
if os.path.exists(json_path):
    with open(json_path, 'r', encoding='utf-8') as f:
        json_content = f.read()
    
    json_replacements = {
        'The Mobility segment': 'The Productivity segment',
        'Deliveries segment': 'Intelligent Cloud segment',
        'Financial Services segment': 'Personal Computing segment',
        'GMV': 'Revenue',
        'Adjusted EBITDA': 'Operating Income',
        'EBITDA': 'Operating Income',
        'MTU': 'Copilot Adoption',
        'driver-bonus': 'AI compute',
        'driver': 'developer',
        'Driver Rating': 'Developer Satisfaction',
        'Customer Rating': 'Enterprise Retention',
        'dark-store and rider capacity': 'Azure AI infrastructure capacity',
        'Indonesia': 'North America',
        'MY and SG': 'Europe and Asia'
    }

    for old, new in json_replacements.items():
        json_content = json_content.replace(old, new)

    with open(json_path, 'w', encoding='utf-8') as f:
        f.write(json_content)

print("Deep cleaning V2 complete!")
