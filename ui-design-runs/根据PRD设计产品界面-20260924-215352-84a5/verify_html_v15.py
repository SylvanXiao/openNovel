# -*- coding: utf-8 -*-
import io, re
P = r"C:\Users\Administrator\AppData\Local\Doubao\User Data\Default\.doubao\agent_mode\workspace\.sessions\38443662126714114\agents\m_0cwpbtiRGRp\opennovel_ai_platform_design.html"
html = io.open(P, encoding='utf-8').read()

bad = ['v1.4','六轮走查回写','<div class="item">定时任务</div>','伙伴 <span class="dot">新</span></b><small>团队管理</small>','场景模型 → 任务类型映射','操作：暂停/改派/归档</dd>','四要素表单']
for b in bad:
    print('RESIDUAL' if b in html else 'clean   ', repr(b[:36]))

good = ['v1.5','七轮走查回写','技能 · 插件（平台级能力）','团队 · 伙伴（全局管理）','验收 / 驳回重做','待验收','设为定时','任务类型 × 场景映射','导航分层','打开产物']
for g in good:
    print('present ' if g in html else 'MISSING ', repr(g[:40]))

for tag in ['div','section','table','span','li']:
    o = len(re.findall(r'<%s[\s>]'%tag, html)); c = html.count('</%s>'%tag)
    print(tag, o, c, 'OK' if o==c else 'IMBALANCE')
print('total', len(html))
