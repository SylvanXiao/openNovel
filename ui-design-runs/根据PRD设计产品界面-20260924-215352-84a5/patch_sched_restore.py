# -*- coding: utf-8 -*-
import io
p = r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\console\index.html"
s = io.open(p, encoding='utf-8').read()

# ── 1. 恢复侧栏「创作工具」区定时任务入口（新对话之后、能力之前）──
sched_a = '''    <a href="#" data-go-view="sched" title="定时任务：平台级中心，可创建项目级定时任务"><svg class="ic ic-clock" viewBox="0 0 256 256" fill="currentColor"><path d="M128,24A104,104,0,1,0,232,128,104.11,104.11,0,0,0,128,24Zm0,192a88,88,0,1,1,88-88A88.1,88.1,0,0,1,128,216Zm64-88a8,8,0,0,1-8,8H128a8,8,0,0,1-8-8V72a8,8,0,0,1,16,0v48h48A8,8,0,0,1,192,128Z"/></svg><span>定时任务</span></a>
'''
old_after_newconv = '''    <a href="#" data-newconv="1"><svg class="ic ic-msg" viewBox="0 0 256 256" fill="currentColor"><path d="M128,24A104,104,0,1,0,232,128,104.11,104.11,0,0,0,128,24Zm0,192a88,88,0,1,1,88-88A88.1,88.1,0,0,1,128,216Zm64-88a8,8,0,0,1-8,8H128a8,8,0,0,1-8-8V72a8,8,0,0,1,16,0v48h48A8,8,0,0,1,192,128Z"/></svg><span>新对话</span></a>
'''
# 能力入口前插入
old_cap = '''    <a href="#" data-go-view="ability"'''
assert old_cap in s
s = s.replace(old_cap, sched_a + old_cap, 1)

# ── 2. 删除账号菜单「定时任务」acct-item ──
old_acct = '      <a href="#" data-go-view="sched" class="acct-item"><span class="ac-ic" style="background:#B77A16">时</span><span>定时任务</span><span class="badge" style="background:var(--up)">3 运行</span></a>\n'
assert old_acct in s
s = s.replace(old_acct, '', 1)

io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('sched restored in sidebar, removed from acct menu')
