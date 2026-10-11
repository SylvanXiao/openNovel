# -*- coding: utf-8 -*-
"""本地邮件通道验证（v1.59）：
① 邮件渠道开启 + 未配置 SMTP → 新事件投递本地收件箱（email_delivered=local）
② GET /mails 本地收件箱可见（subject/body/time）
③ 标已读 / 删除生效
④ 清理通知与定时任务，还原邮件渠道默认关闭
触发链路：创建定时任务 → run_now 立即执行 → execute_action 推送「定时」通知 → 邮件本地投递
"""
import urllib.request, json

BASE = "http://127.0.0.1:8003"

def login():
    data = json.dumps({'username': 'demo', 'password': 'demo123456'}).encode()
    r = urllib.request.Request(BASE + '/auth/login', data=data, headers={'Content-Type': 'application/json'})
    return json.load(urllib.request.urlopen(r, timeout=15))['token']

def call(tok, method, path, body=None, timeout=30):
    data = json.dumps(body).encode() if body is not None else None
    r = urllib.request.Request(BASE + path, data=data, method=method,
                               headers={'Content-Type': 'application/json', 'Authorization': 'Bearer ' + tok})
    return json.loads(urllib.request.urlopen(r, timeout=timeout).read().decode())

tok = login()

# 1. 开启邮件渠道
s = call(tok, 'PUT', '/settings/notifications', {'email': True})
assert s.get('email') is True
print('EMAIL_ON: True')

# 2. 创建定时任务并立即执行 → 触发「定时」通知（邮件渠道开启）
sched = call(tok, 'POST', '/schedules', {
    'title': '本地邮件链路验证任务', 'action': '发布检查', 'freq': '自定义周期',
    'cron': '* * * * *', 'phase': '章节', 'project_id': '34c603d4',
})
sid = sched['id']
call(tok, 'POST', f'/schedules/{sid}/run')
print('SCHEDULE_RUN:', sid)

# 3. 找到刚生成的「定时」通知，验证 email_delivered=local
notifs = call(tok, 'GET', '/notifications')
hit = [n for n in notifs if '本地邮件链路验证任务' in n['body']]
assert hit, '未找到触发通知'
n = hit[0]
print('NOTIF:', n['title'], '| delivered:', n['email_delivered'])
assert n['email_delivered'] == 'local', f"期望 local，实际 {n['email_delivered']}"

# 4. 本地收件箱可见
mails = call(tok, 'GET', '/mails')
assert mails, '本地收件箱为空'
m = mails[0]
print('MAIL:', m['subject'], '| read:', m['read'], '| time:', m['time'])
assert m['subject'].startswith('[OpenNovel]') and m['body']
assert m['body'] == n['body']

# 5. 标已读
r = call(tok, 'POST', f"/mails/{m['id']}/read")
mails2 = call(tok, 'GET', '/mails')
m2 = next((x for x in mails2 if x['id'] == m['id']), None)
print('MARK_READ:', r['ok'], '| now read:', m2['read'] if m2 else None)
assert m2 and m2['read'] is True

# 6. 删除本地邮件
call(tok, 'DELETE', f"/mails/{m['id']}")
mails3 = call(tok, 'GET', '/mails')
print('AFTER_DELETE_COUNT:', len(mails3))
assert all(x['id'] != m['id'] for x in mails3)

# 7. 清理通知 + 定时任务，还原邮件渠道
call(tok, 'DELETE', f"/notifications/{n['id']}")
call(tok, 'DELETE', f'/schedules/{sid}')
call(tok, 'PUT', '/settings/notifications', {'email': False})
print('DONE')
