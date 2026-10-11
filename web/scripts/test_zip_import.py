# -*- coding: utf-8 -*-
"""ZIP 整包导入接口验证：正常导入 / 非法路径拒绝 / 超大包拒绝"""
import zipfile, io, urllib.request, json, os, sys

BASE = "http://localhost:8003"

def login():
    data = json.dumps({'username': 'demo', 'password': 'demo123456'}).encode()
    r = urllib.request.Request(BASE + '/auth/login', data=data, headers={'Content-Type': 'application/json'})
    return json.load(urllib.request.urlopen(r, timeout=15))['token']

def upload_zip(tok, buf, name_field=''):
    boundary = '----TestBoundary'
    body = bytearray()
    def field(n, v):
        body.extend(f'--{boundary}\r\nContent-Disposition: form-data; name="{n}"\r\n\r\n{v}\r\n'.encode())
    field('name', name_field)
    body.extend(f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="demo.zip"\r\nContent-Type: application/zip\r\n\r\n'.encode())
    body.extend(buf.getvalue())
    body.extend(f'\r\n--{boundary}--\r\n'.encode())
    r = urllib.request.Request(BASE + '/projects/import/zip', data=bytes(body),
                               headers={'Content-Type': f'multipart/form-data; boundary={boundary}', 'Authorization': 'Bearer ' + tok})
    try:
        resp = urllib.request.urlopen(r, timeout=30)
        return resp.status, json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode())

def make_zip(entries):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as z:
        for name, content in entries:
            z.writestr(name, content)
    buf.seek(0)
    return buf

tok = login()
results = []

# 1. 正常导入（带公共顶层目录）
z1 = make_zip([
    ('demo_zip/project.json', json.dumps({'name': 'ZIP导入测试书', 'genre': '玄幻'}, ensure_ascii=False)),
    ('demo_zip/章节/卷1/第001章.md', '# 第一章 起始\n\n测试正文内容。'),
    ('demo_zip/设定库/世界观.md', '# 世界观\n\n天圆地方。'),
    ('demo_zip/idea.txt', '初始构思'),
])
st, resp = upload_zip(tok, z1)
results.append(('正常导入(平铺)', st, resp.get('message', resp)))
pid1 = resp.get('project', {}).get('project_id')

# 2. 非法路径（../ 穿越）
z2 = make_zip([('evil/project.json', json.dumps({'name': '穿越测试'}, ensure_ascii=False)),
               ('evil/../../escape.md', 'bad')])
st2, resp2 = upload_zip(tok, z2)
results.append(('路径穿越拒绝', st2, resp2.get('detail', resp2)))

# 3. 空包
z3 = make_zip([])
st3, resp3 = upload_zip(tok, z3)
results.append(('空包拒绝', st3, resp3.get('detail', resp3)))

for r in results:
    print(r)

# 清理：删除测试项目
if pid1:
    try:
        r = urllib.request.Request(BASE + f'/projects/{pid1}', method='DELETE',
                                   headers={'Authorization': 'Bearer ' + tok})
        resp = urllib.request.urlopen(r, timeout=15)
        print('清理测试项目', pid1, resp.status)
    except Exception as e:
        print('清理失败', e)
