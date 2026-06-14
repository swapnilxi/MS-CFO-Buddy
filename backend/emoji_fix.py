import os

path = '../grab-cfobuddy-ui/src/pages/grab/components/GrabCommandCenter.tsx'
with open(path, 'r', encoding='utf-8') as f:
    content = f.read()

# Replace emojis
content = content.replace('🍔', '☁️')
content = content.replace('🚗', '💼')
content = content.replace('💳', '💻')

# Replace the Quarters array
content = content.replace('const QUARTERS = ["Q1 2025", "Q2 2025", "Q3 2025", "Q4 2025"];', 'const QUARTERS = ["Q4 2025", "Q1 2026", "Q2 2026", "Q3 2026"];')

# Replace specific headers
content = content.replace('Q4 2025 RESULTS', 'Q3 2026 RESULTS')
content = content.replace('Q4 2025 Snapshot', 'Q3 2026 Snapshot')
content = content.replace('Q4 2025', 'Q3 2026')

with open(path, 'w', encoding='utf-8') as f:
    f.write(content)

print("Emoji and quarters fixed!")
