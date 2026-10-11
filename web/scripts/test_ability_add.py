# -*- coding: utf-8 -*-
"""能力市场本地新增验证：POST /abilities（技能/插件/MCP 自定义登记）→ 已安装列表可见 → 可卸载"""
import urllib.request, json

BASE = "http://localhost:8003"

def login():
    data = json.dumps({'username': 'demo', 'password': 'demo123456'}).encode()
    r = urllib.request.Request(BASE + '/auth/login', data=data, headers={'Content-Type': 'application/json'})
    return json.load(urllib.request.urlopen(r, timeout=15))['token']

def call(tok, method, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    r = urllib.request.Request(BASE + path, data=data, method=method,
                               headers={'Content-Type': 'application/json', 'Authorization': 'Bearer ' + tok})
    return json.loads(urllib.request.urlopen(r, timeout=15).read().decode())

tok = login()

# 1. 新增技能
skill = call(tok, 'POST', '/abilities', {'name': '分镜脚本生成', 'type': 'skill', 'description': '场景分镜/运镜提示词生成', 'source': 'GitHub 示例/novel-storyboard'})
print('ADD_SKILL:', skill['id'], skill['name'], skill['type'], 'enabled=', skill['enabled'])

# 2. 新增插件
pl = call(tok, 'POST', '/abilities', {'name': '术语一致性检查', 'type': 'plugin', 'description': '全书术语/称呼一致性扫描'})
print('ADD_PLUGIN:', pl['id'], pl['name'], pl['type'])

# 3. 新增 MCP
mc = call(tok, 'POST', '/abilities', {'name': '本地图片素材库', 'type': 'mcp', 'description': 'MCP：封面/插画素材目录读写'})
print('ADD_MCP:', mc['id'], mc['name'], mc['type'])

# 4. 已安装列表可见（按类型分组）
inst = call(tok, 'GET', '/abilities')
print('LIST_SKILL_HAS:', any(a['id'] == skill['id'] for a in inst['skill']))
print('LIST_PLUGIN_HAS:', any(a['id'] == pl['id'] for a in inst['plugin']))
print('LIST_MCP_HAS:', any(a['id'] == mc['id'] for a in inst['mcp']))

# 5. 停用 / 卸载
call(tok, 'POST', f"/abilities/{pl['id']}/enable?enabled=false")
inst2 = call(tok, 'GET', '/abilities')
print('DISABLED:', not any(a['id'] == pl['id'] and a['enabled'] for a in inst2['plugin']))

call(tok, 'DELETE', f"/abilities/{skill['id']}")
call(tok, 'DELETE', f"/abilities/{pl['id']}")
call(tok, 'DELETE', f"/abilities/{mc['id']}")
inst3 = call(tok, 'GET', '/abilities')
print('CLEANUP_SKILL:', not any(a['id'] == skill['id'] for a in inst3['skill']))
print('CLEANUP_PLUGIN:', not any(a['id'] == pl['id'] for a in inst3['plugin']))
print('CLEANUP_MCP:', not any(a['id'] == mc['id'] for a in inst3['mcp']))
