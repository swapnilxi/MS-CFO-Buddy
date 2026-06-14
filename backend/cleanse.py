import os

for root, dirs, files in os.walk('app'):
    for f in files:
        if f.endswith('.py'):
            p = os.path.join(root, f)
            with open(p, 'r', encoding='utf-8') as file:
                content = file.read()
            if 'Grab Holdings' in content or "Grab's" in content or 'Grab' in content:
                content = content.replace('Grab Holdings', 'Microsoft')
                content = content.replace("Grab's", "Microsoft's")
                content = content.replace('Grab', 'Microsoft')
                with open(p, 'w', encoding='utf-8') as file:
                    file.write(content)
