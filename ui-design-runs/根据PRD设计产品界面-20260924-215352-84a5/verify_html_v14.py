# -*- coding: utf-8 -*-
import io, re
P = r"C:\Users\Administrator\AppData\Local\Doubao\User Data\Default\.doubao\agent_mode\workspace\.sessions\38443662126714114\agents\m_0cwpbtiRGRp\opennovel_ai_platform_design.html"
html = io.open(P, encoding='utf-8').read()

bad = ['豆包工作式三栏','glm-5','<span>编辑器</span><span>看板</span>','<div class="item">设置</div>','四 Tab']
for b in bad:
    print('RESIDUAL' if b in html else 'clean   ', repr(b[:36]))

good = ['v1.4','五视图：工作台 / 任务中心 / 对话（会话列表+聊天窗）/ 定时任务 / 伙伴','共 14 个任务','工作对话','底部账号','f-tabs"><span>工作台</span><span class="on">任务</span>','六轮走查回写（2026-09-27）','任务中心一屏管理全部任务']
for g in good:
    print('present ' if g in html else 'MISSING ', repr(g[:40]))

for tag in ['div','section','table','span']:
    o = len(re.findall(r'<%s[\s>]'%tag, html)); c = html.count('</%s>'%tag)
    print(tag, o, c, 'OK' if o==c else 'IMBALANCE')

for m in re.finditer(r'<section id="(s\d+)"', html):
    print('sec', m.group(1), end=' ')
print()
print('total', len(html))
