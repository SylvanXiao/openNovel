# -*- coding: utf-8 -*-
"""ZIP 导入补充验证：导入后章节/设定库真实落盘且可被接口读取"""
import zipfile, io, urllib.request, json

BASE = "http://localhost:8003"

def login():
    data = json.dumps({'username': 'demo', 'password': 'demo123456'}).encode()
    r = urllib.request.Request(BASE + '/auth/login', data=data, headers={'Content-Type': 'application/json'})
    return json.load(urllib.request.urlopen(r, timeout=15))['token']

def upload_zip(tok, buf):
    boundary = '----TestBoundary2'
    body = bytearray()
    body.extend(f'--{boundary}\r\nContent-Disposition: form-data; name="name"\r\n\r\n\r\n'.encode())
    body.extend(f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="pkg.zip"\r\nContent-Type: application/zip\r\n\r\n'.encode())
    body.extend(buf.getvalue())
    body.extend(f'\r\n--{boundary}--\r\n'.encode())
    r = urllib.request.Request(BASE + '/projects/import/zip', data=bytes(body),
                               headers={'Content-Type': f'multipart/form-data; boundary={boundary}', 'Authorization': 'Bearer ' + tok})
    resp = urllib.request.urlopen(r, timeout=30)
    return json.loads(resp.read().decode())

def get(tok, path):
    r = urllib.request.Request(BASE + path, headers={'Authorization': 'Bearer ' + tok})
    return json.loads(urllib.request.urlopen(r, timeout=20).read().decode())

buf = io.BytesIO()
with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as z:
    z.writestr('pkg/project.json', json.dumps({'name': '章节可读验证书', 'genre': '仙侠'}, ensure_ascii=False))
    z.writestr('pkg/章节/卷1/第001章.md', '# 第一章\n\n第一章正文。')
    z.writestr('pkg/章节/卷1/第002章.md', '# 第二章\n\n第二章正文。')
    z.writestr('pkg/设定库/世界观.md', '# 世界观\n\n灵气复苏。')
buf.seek(0)

tok = login()
res = upload_zip(tok, buf)
pid = res['project']['project_id']
print('IMPORT_OK:', res['message'])

# 读取章节列表与设定
try:
    chapters = get(tok, f'/projects/{pid}/resources')
    keys = list(chapters.keys()) if isinstance(chapters, dict) else chapters
    print('RESOURCES_KEYS:', str(keys)[:200])
except Exception as e:
    print('RESOURCES_ERR', e)

try:
    wv = get(tok, f'/projects/{pid}/worldview')
    print('WORLDVIEW:', str(wv)[:120])
except Exception as e:
    print('WORLDVIEW_ERR', e)

# 清理
try:
    r = urllib.request.Request(BASE + f'/projects/{pid}', method='DELETE', headers={'Authorization': 'Bearer ' + tok})
    print('CLEANUP', urllib.request.urlopen(r, timeout=15).status)
except Exception as e:
    print('CLEANUP_ERR', e)
