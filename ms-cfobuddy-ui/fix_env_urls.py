import os
import glob
import re

# We will recursively find all .js, .jsx, .ts, .tsx files in the src directory
src_dir = 'src'

# Regex patterns to find and replace
patterns = [
    (r'const API = "http://127\.0\.0\.1:8000";', 
     'const API = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";'),
    (r'const BACKEND_URL = "http://localhost:8000/chat";', 
     'const BACKEND_URL = import.meta.env.VITE_API_URL ? `${import.meta.env.VITE_API_URL}/chat` : "http://localhost:8000/chat";'),
    (r'const CEO_ACTIONS_API = "http://127\.0\.0\.1:8000/ceo-actions/generate";',
     'const CEO_ACTIONS_API = import.meta.env.VITE_API_URL ? `${import.meta.env.VITE_API_URL}/ceo-actions/generate` : "http://127.0.0.1:8000/ceo-actions/generate";'),
    (r'const SATISFACTION_API = "http://127\.0\.0\.1:8000/satisfaction/analyze";',
     'const SATISFACTION_API = import.meta.env.VITE_API_URL ? `${import.meta.env.VITE_API_URL}/satisfaction/analyze` : "http://127.0.0.1:8000/satisfaction/analyze";'),
    (r'`http://127\.0\.0\.1:8000/business-function/\$\{name\}/explain`;',
     '`${import.meta.env.VITE_API_URL || "http://127.0.0.1:8000"}/business-function/${name}/explain`;'),
    (r'fetch\("http://127\.0\.0\.1:8000/chat"',
     'fetch(`${import.meta.env.VITE_API_URL || "http://127.0.0.1:8000"}/chat"'),
    (r'"ws://localhost:8000/ws"',
     'import.meta.env.VITE_VOICE_WS_URL || "ws://localhost:8000/ws"')
]

def process_file(filepath):
    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()
    
    new_content = content
    for pattern, replacement in patterns:
        new_content = re.sub(pattern, replacement, new_content)
        
    if new_content != content:
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(new_content)
        print(f"Updated {filepath}")

for root, _, files in os.walk(src_dir):
    for file in files:
        if file.endswith(('.js', '.jsx', '.ts', '.tsx')):
            process_file(os.path.join(root, file))

print("Done replacing hardcoded URLs!")
