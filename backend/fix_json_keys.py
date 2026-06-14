import os
import json

path = 'app/data/sample_data.json'
with open(path, 'r', encoding='utf-8') as f:
    content = f.read()

# Replace the broken JSON keys
content = content.replace('"developers": [', '"drivers": [')

with open(path, 'w', encoding='utf-8') as f:
    f.write(content)

print("JSON keys fixed!")
