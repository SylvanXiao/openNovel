# -*- coding: utf-8 -*-
"""本地能力 / 伙伴运行时挂载验证：
① 伙伴：新增（persona）→ 列表可见 → prompt 注入含伙伴人设 → 清理
② 本地能力命令式：登记带 command 的技能 → execute_intent 真实执行（subprocess）→ 断言输出 → 清理
③ 本地能力注入式：登记无 command 的能力 → execute_intent 走注入式通道（LLM 或明确降级说明）→ 清理"""
import urllib.request, json, sys, os
from urllib.parse import quote

BASE = "http://localhost:8003"
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))

def login():
    data = json.dumps({'username': 'demo', 'password': 'demo123456'}).encode()
    r = urllib.request.Request(BASE + '/auth/login', data=data, headers={'Content-Type': 'application/json'})
    return json.load(urllib.request.urlopen(r, timeout=15))['token']

def call(tok, method, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    r = urllib.request.Request(BASE + path, data=data, method=method,
                               headers={'Content-Type': 'application/json', 'Authorization': 'Bearer ' + tok})
    return json.loads(urllib.request.urlopen(r, timeout=60).read().decode())

tok = login()
PID = "34c603d4"  # 真实项目《萧远行传奇》
ok_all = True

# 防御性清理上次失败运行残留
try:
    call(tok, 'DELETE', '/partners/' + quote('编辑助手'))
except Exception:
    pass

# ── ① 伙伴运行时：新增（persona）→ 可见 → prompt 注入 ──
partners0 = call(tok, 'GET', '/partners')
print('PARTNERS_DEFAULT:', len(partners0), '位')

call(tok, 'POST', '/partners?' + quote('name=编辑助手&role=润色&persona=擅长逐段打磨文笔、控制节奏与爽点密度，给出可落地的修改建议', safe='&='))
partners1 = call(tok, 'GET', '/partners')
p_ok = '编辑助手' in partners1 and partners1['编辑助手'].get('persona', '').startswith('擅长逐段')
print('PARTNER_ADDED:', p_ok)

sys.path.insert(0, ROOT)
from src.api.routers.extras import _build_chapter_chat_prompt, _partner_persona
persona = _partner_persona('编辑助手')
prompt = _build_chapter_chat_prompt('第1章 正文占位', '请润色这段', partner='编辑助手')
inject_ok = ('编辑助手' in persona and '润色' in persona) and ('## 当前伙伴' in prompt and '编辑助手' in prompt)
print('PARTNER_PROMPT_INJECT:', inject_ok)
ok_all = ok_all and p_ok and inject_ok

# ── ② 本地能力 · 命令式：登记 → execute_intent 真实执行 ──
cmd_script = os.path.join(ROOT, 'web', 'scripts', 'demo_capability.py').replace('\\', '/')
cmd_ability = call(tok, 'POST', '/abilities', {
    'name': '章节字数统计', 'type': 'skill',
    'description': '本地命令式能力：统计项目已写章节数与总字数',
    'source': '本地示例/运行时挂载', 'config': {'command': f'py {cmd_script}'},
})
print('CMD_ABILITY_ID:', cmd_ability['id'])

r1 = call(tok, 'POST', '/intent/execute', {
    'project_id': PID,
    'intent': {'action': '章节字数统计', 'intent': '章节字数统计', 'params': {'instruction': '统计章节数与字数'}, 'reply': '统计本项目章节'},
})
cmd_ok = r1.get('success') is True and r1.get('runtime') == 'command' and ('章节' in r1.get('result_text', ''))
print('CMD_EXECUTE:', cmd_ok, '|', r1.get('result_text', '')[:90])

# ── ③ 本地能力 · 注入式：无 command → LLM 按能力说明产出（或明确降级说明）──
inj_ability = call(tok, 'POST', '/abilities', {
    'name': '灵感发散', 'type': 'mcp',
    'description': '注入式能力：围绕当前剧情走向发散 3 个冲突可能性',
    'source': '本地示例/运行时挂载',
})
print('INJ_ABILITY_ID:', inj_ability['id'])

r2 = call(tok, 'POST', '/intent/execute', {
    'project_id': PID,
    'intent': {'action': '灵感发散', 'intent': '灵感发散', 'params': {'instruction': '围绕当前章节发散灵感'}, 'reply': '发散灵感'},
})
inj_ok = r2.get('runtime') == 'inject' and ('注入式' in r2.get('result_text', ''))
print('INJ_EXECUTE:', inj_ok, '|', r2.get('result_text', '')[:100])
ok_all = ok_all and cmd_ok and inj_ok

# ── 清理：删除能力 / 伙伴 ──
call(tok, 'DELETE', f"/abilities/{cmd_ability['id']}")
call(tok, 'DELETE', f"/abilities/{inj_ability['id']}")
call(tok, 'DELETE', '/partners/' + quote('编辑助手'))
inst3 = call(tok, 'GET', '/abilities')
p3 = call(tok, 'GET', '/partners')
clean = (not any(a['id'] == cmd_ability['id'] for a in inst3['skill'])) and \
        (not any(a['id'] == inj_ability['id'] for a in inst3['mcp'])) and ('编辑助手' not in p3)
print('CLEANUP:', clean)
ok_all = ok_all and clean

print('RESULT:', 'ALL_PASS' if ok_all else 'HAS_FAIL')
sys.exit(0 if ok_all else 1)
