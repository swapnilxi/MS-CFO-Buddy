import os

path = '../grab-cfobuddy-ui/src/pages/grab/components/GrabCommandCenter.tsx'

with open(path, 'r', encoding='utf-8') as f:
    content = f.read()

replacements = {
    "Business Health Quick View": "Microsoft Overall Financials",
    "BUSINESS HEALTH QUICK VIEW": "MICROSOFT OVERALL FINANCIALS",
    "Deliveries": "Intelligent Cloud",
    "DELIVERIES": "INTELLIGENT CLOUD",
    "Mobility": "Productivity",
    "MOBILITY": "PRODUCTIVITY",
    "Financial Services": "Personal Computing",
    "FINANCIAL SERVICES": "PERSONAL COMPUTING",
    "GRAB · ALL VERTICALS": "MICROSOFT · ALL SEGMENTS",
    "TOTAL GMV": "TOTAL REVENUE",
    "NET REVENUE": "OPERATING INCOME",
    "PROFIT / LOSS %": "GROSS MARGIN %",
    "MTU": "COMMERCIAL CLOUD",
    "GROUP GMV TREND": "QUARTERLY REVENUE TREND",
    "REVENUE BY VERTICAL": "REVENUE BY SEGMENT",
    "FOOD_DATA": "CLOUD_DATA",
    "CAR_DATA": "PRODUCTIVITY_DATA",
    "PAY_DATA": "COMPUTING_DATA"
}

for old, new in replacements.items():
    content = content.replace(old, new)

# Special overrides for the hardcoded values so they look like Microsoft scale
content = content.replace("$6077.0M", "$61.9B")
content = content.replace("$906.0M", "$26.9B")
content = content.replace("16.9%", "69.8%")
content = content.replace("$153M profit / $906M revenue", "$43.2B Gross Profit / $61.9B Revenue")
content = content.replace("50.5M", "$35.1B")

with open(path, 'w', encoding='utf-8') as f:
    f.write(content)
print("Dashboard refactored!")
