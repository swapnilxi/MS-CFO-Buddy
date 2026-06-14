import os

path = '../grab-cfobuddy-ui/src/pages/grab/components/GrabCommandCenter.tsx'

with open(path, 'r', encoding='utf-8') as f:
    content = f.read()

replacements = {
    # Fix icons in the TabBar
    'icon: "utensils"': 'icon: "trendingUp"',
    'icon: "car"': 'icon: "briefcase"',
    'icon: "creditCard"': 'icon: "gear"',

    # Fix icons in the Tab headers
    'name="utensils"': 'name="trendingUp"',
    'name="car"': 'name="briefcase"',
    'name="creditCard"': 'name="gear"',

    # Fix metric labels inside the tabs
    'label: "GMV"': 'label: "REVENUE"',
    'label: "Adj. EBITDA"': 'label: "OP INCOME"',
    'label: "EBITDA"': 'label: "OP INCOME"',
    'label: "EBITDA MARGIN"': 'label: "OP MARGIN"',

    # Fix chart titles inside the tabs
    'GMV TREND': 'REVENUE TREND',
    'REVENUE VS EBITDA': 'REVENUE VS OP INCOME',
    'EBITDA $M': 'OP INCOME $B',
    'Revenue $M': 'Revenue $B',
    'GMV $M': 'Revenue $B',
    'EBITDA Loss': 'Op Loss',
    
    # Fix metric card headers
    '>GMV<': '>REVENUE<',
    '>EBITDA<': '>OP INCOME<',
    '>EBITDA MARGIN<': '>OP MARGIN<',
    
    # Scale changes inside the tabs
    'Mprofit': 'B Op Income',
    'Mrevenue': 'B Revenue',
}

for old, new in replacements.items():
    content = content.replace(old, new)

with open(path, 'w', encoding='utf-8') as f:
    f.write(content)
print("Internal metrics and icons refactored!")
