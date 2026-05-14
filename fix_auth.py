import re

with open(r'src\api\main.py', 'r', encoding='utf-8') as f:
    content = f.read()

exempt_paths = {
    '/',
    '/auth/register',
    '/auth/login',
    '/auth/me',
    '/health',
    '/models/config',
}

pattern = r'(@app\.(?:get|post|put|delete)\(["\']([^"\']+)["\']\)\s*\n\s*async def \w+\()([^)]*)(\):)'

def add_auth(match):
    prefix = match.group(1)
    path = match.group(2)
    params = match.group(3)
    suffix = match.group(4)
    
    if path in exempt_paths:
        return match.group(0)
    
    if 'Depends(' in params:
        return match.group(0)
    
    if params.strip():
        new_params = params.rstrip() + ', user: dict = Depends(require_auth)'
    else:
        new_params = 'user: dict = Depends(require_auth)'
    
    return prefix + new_params + suffix

new_content = re.sub(pattern, add_auth, content)

with open(r'src\api\main.py', 'w', encoding='utf-8') as f:
    f.write(new_content)

count = new_content.count('Depends(require_auth)')
print(f'Total endpoints with auth: {count}')
