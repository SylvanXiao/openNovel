# -*- coding: utf-8 -*-
"""定时任务执行记录 → 通知中心 打通验证：
创建「发布检查」定时任务 → 手动立即执行 → 断言 schedule_runs 落库 + 通知中心出现对应「定时」通知（含结果）→ 清理"""
import urllib.request, json, time
from urllib.parse import quote

BASE = "http://localhost:8003"

def login():
    data = json.dumps({'username': 'demo', 'password': 'demo123456'}).encode()
    r = urllib.request.Request(BASE + '/auth/login', data=data, headers={'Content-Type': 'application/json'})
    return json.load(urllib.request.urlopen(r, timeout=15))['token']

def call(tok, method, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    r = urllib.request.Request(BASE + path, data=data, method=method,
                               headers={'Content-Type': 'application/json', 'Authorization': 'Bearer ' + tok})
    return json.loads(urllib.request.urlopen(r, timeout=30).read().decode())

tok = login()

# 1. 创建定时任务（发布检查，不依赖模型）
s = call(tok, 'POST', '/schedules', {
    'title': '通知链路验证任务', 'action': '发布检查', 'freq': '自定义周期',
    'cron': '* * * * *', 'phase': '章节', 'project_id': '34c603d4',
})
sid = s['id']
print('SCHEDULE:', sid, s['title'], s['action'])

# 2. 立即执行（run_now → execute_action → schedule_runs + 通知）
r = call(tok, 'POST', f'/schedules/{sid}/run')
print('RUN_OK:', r['ok'], r['message'][:40])

# 3. 执行记录已落库
runs = call(tok, 'GET', f'/schedules/runs?schedule_id={sid}')
print('RUNS_LOGGED:', len(runs) > 0, runs[0]['action'] if runs else '')

# 4. 通知中心出现「定时」通知（含任务标题）
notifs = call(tok, 'GET', '/notifications?type=' + quote('定时'))
hit = [n for n in notifs if n['target'] and sid in (n['target'] or '') or '通知链路验证任务' in n['body']]
print('NOTIF_HIT:', len(hit) > 0)
if hit:
    n = hit[0]
    print('NOTIF_TITLE:', n['title'])
    print('NOTIF_BODY:', n['body'][:80])
    print('NOTIF_TYPE:', n['type'], '| read:', n['read'])
    # 清理通知
    call(tok, 'DELETE', f"/notifications/{n['id']}")

# 5. 清理定时任务
call(tok, 'DELETE', f'/schedules/{sid}')
print('CLEANUP_DONE')
