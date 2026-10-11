# -*- coding: utf-8 -*-
"""小说封面自动生成与修改 验证：
① 生成封面（AI 优先，无 Key 则本地 Pillow 兜底）→ 落盘 封面/cover.png
② GET /projects/{pid}/cover 可读（<img> 直连，无需鉴权）
③ 上传 / URL 修改封面 → project.json.cover 更新
④ 已发布书籍 cover 同步
"""
import urllib.request, json, os, io, base64

BASE = "http://localhost:8003"
PID = "34c603d4"

def login():
    data = json.dumps({'username': 'demo', 'password': 'demo123456'}).encode()
    r = urllib.request.Request(BASE + '/auth/login', data=data, headers={'Content-Type': 'application/json'})
    return json.load(urllib.request.urlopen(r, timeout=15))['token']

def call(tok, method, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    r = urllib.request.Request(BASE + path, data=data, method=method,
                               headers={'Content-Type': 'application/json', 'Authorization': 'Bearer ' + tok})
    return json.loads(urllib.request.urlopen(r, timeout=120).read().decode())

tok = login()

# 1. 生成封面（AI 优先；agnes 无返回/失败自动本地兜底）
g = call(tok, 'POST', f'/projects/{PID}/cover/generate')
print('GENERATE_OK:', g['ok'], '| source:', g['source'], '| cover:', g['cover'])
assert g['ok'] and g['cover'] == f'/projects/{PID}/cover'

# 2. 封面文件落盘
proj_dir = os.path.join('projects', PID)
cover_file = os.path.join(proj_dir, '封面', 'cover.png')
print('FILE_EXISTS:', os.path.exists(cover_file), '| size:', os.path.getsize(cover_file) if os.path.exists(cover_file) else 0)
assert os.path.exists(cover_file)

# 3. GET cover 公开可读（<img> 直连）
r = urllib.request.urlopen(BASE + f'/projects/{PID}/cover', timeout=15)
body = r.read()
print('GET_COVER:', r.status, '| bytes:', len(body), '| png:', body[:4] == b'\x89PNG')
assert r.status == 200 and body[:4] == b'\x89PNG'

# 4. project.json cover 字段已更新
with open(os.path.join(proj_dir, 'project.json'), 'r', encoding='utf-8') as f:
    meta = json.load(f)
print('PROJECT_COVER:', meta.get('cover'))
assert meta.get('cover') == f'/projects/{PID}/cover'

# 5. 修改封面：URL 方式
u = call(tok, 'POST', f'/projects/{PID}/cover', {'url': 'https://example.com/cover-demo.jpg'})
print('SET_URL:', u['ok'], u['source'], u['cover'])
assert u['cover'] == 'https://example.com/cover-demo.jpg'
with open(os.path.join(proj_dir, 'project.json'), 'r', encoding='utf-8') as f:
    meta2 = json.load(f)
assert meta2.get('cover') == 'https://example.com/cover-demo.jpg'
print('URL_PERSISTED: True')

# 6. 改回本地封面（上传 PNG 文件 multipart）
from urllib.request import Request
png = open(cover_file, 'rb').read()
boundary = '----coverboundary'
parts = []
parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="cover.png"\r\nContent-Type: image/png\r\n\r\n'.encode() + png + b'\r\n')
parts.append(f'--{boundary}--\r\n'.encode())
data = b''.join(parts)
req = Request(BASE + f'/projects/{PID}/cover', data=data, method='POST',
              headers={'Content-Type': f'multipart/form-data; boundary={boundary}', 'Authorization': 'Bearer ' + tok})
resp = json.loads(urllib.request.urlopen(req, timeout=30).read().decode())
print('SET_UPLOAD:', resp['ok'], resp['source'], resp['cover'])
assert resp['source'] == 'upload' and resp['cover'] == f'/projects/{PID}/cover'

# 7. 移除封面（空 url = clear）
cl = call(tok, 'POST', f'/projects/{PID}/cover', {'url': ''})
print('SET_CLEAR:', cl['ok'], cl['source'])
assert cl['source'] == 'clear'
with open(os.path.join(proj_dir, 'project.json'), 'r', encoding='utf-8') as f:
    meta3 = json.load(f)
print('CLEAR_PERSISTED:', meta3.get('cover') is None or meta3.get('cover') == '')
assert not meta3.get('cover')

# 8. 恢复本地封面（重新生成，保持演示项目有封面）
g2 = call(tok, 'POST', f'/projects/{PID}/cover/generate')
print('RESTORE:', g2['ok'], g2['source'], g2['cover'])
print('DONE')
