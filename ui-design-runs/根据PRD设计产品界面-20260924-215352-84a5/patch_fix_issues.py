# -*- coding: utf-8 -*-
import io
p = r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\console\index.html"
s = io.open(p, encoding='utf-8').read()

# ── 修复1：侧栏「创作工具」区加「定时任务」入口（平台级视图可进）──
old_newconv = '''    <a href="#" data-newconv="1"><svg class="ic ic-chat-text" viewBox="0 0 256 256" fill="currentColor"><path d="M216,48H40A16,16,0,0,0,24,64V224a15.85,15.85,0,0,0,9.24,14.5A16.13,16.13,0,0,0,40,240a15.89,15.89,0,0,0,10.25-3.78l.09-.07L83,208H216a16,16,0,0,0,16-16V64A16,16,0,0,0,216,48ZM40,224h0ZM216,192H80a8,8,0,0,0-5.23,1.95L40,224V64H216ZM88,112a8,8,0,0,1,8-8h64a8,8,0,0,1,0,16H96A8,8,0,0,1,88,112Zm0,32a8,8,0,0,1,8-8h64a8,8,0,1,1,0,16H96A8,8,0,0,1,88,144Z"/></svg><span>新对话</span></a>'''
new_newconv = '''    <a href="#" data-newconv="1"><svg class="ic ic-chat-text" viewBox="0 0 256 256" fill="currentColor"><path d="M216,48H40A16,16,0,0,0,24,64V224a15.85,15.85,0,0,0,9.24,14.5A16.13,16.13,0,0,0,40,240a15.89,15.89,0,0,0,10.25-3.78l.09-.07L83,208H216a16,16,0,0,0,16-16V64A16,16,0,0,0,216,48ZM40,224h0ZM216,192H80a8,8,0,0,0-5.23,1.95L40,224V64H216ZM88,112a8,8,0,0,1,8-8h64a8,8,0,0,1,0,16H96A8,8,0,0,1,88,112Zm0,32a8,8,0,0,1,8-8h64a8,8,0,1,1,0,16H96A8,8,0,0,1,88,144Z"/></svg><span>新对话</span></a>
    <a href="#" data-go-view="sched" title="定时任务：平台级中心，可创建项目级定时任务"><svg class="ic ic-clock" viewBox="0 0 256 256" fill="currentColor"><path d="M128,24A104,104,0,1,0,232,128,104.11,104.11,0,0,0,128,24Zm0,192a88,88,0,1,1,88-88A88.1,88.1,0,0,1,128,216Zm64-88a8,8,0,0,1-8,8H128a8,8,0,0,1-8-8V72a8,8,0,0,1,16,0v48h48A8,8,0,0,1,192,128Z"/></svg><span>定时任务</span></a>'''
assert old_newconv in s
s = s.replace(old_newconv, new_newconv, 1)

# 底部账号菜单也加「定时任务」（平台级设置区，模型管理前）
old_acct_model = '''      <a href="#" data-go-view="model" class="acct-item"><span class="ac-ic" style="background:#2E6B63">机</span><span>模型管理</span><span class="badge" style="background:var(--up)">调度</span></a>'''
new_acct_model = '''      <a href="#" data-go-view="sched" class="acct-item"><span class="ac-ic" style="background:#B77A16">时</span><span>定时任务</span><span class="badge" style="background:var(--up)">3 运行</span></a>
      <a href="#" data-go-view="model" class="acct-item"><span class="ac-ic" style="background:#2E6B63">机</span><span>模型管理</span><span class="badge" style="background:var(--up)">调度</span></a>'''
assert old_acct_model in s
s = s.replace(old_acct_model, new_acct_model, 1)

# ── 修复2：pmodal 取消按钮 data-close3 → data-close5（避免与 mmodal 冲突）──
old_pcancel = '<div class="acts"><button class="btn" data-close3>取消</button>\n    <button class="btn primary" id="psave">保存配置</button></div>'
new_pcancel = '<div class="acts"><button class="btn" data-close5>取消</button>\n    <button class="btn primary" id="psave">保存配置</button></div>'
assert old_pcancel in s, 'pcancel anchor'
s = s.replace(old_pcancel, new_pcancel, 1)

old_pjs = "document.querySelectorAll('[data-close3]').forEach(b=>b.onclick=()=>openPModal(false));"
new_pjs = "document.querySelectorAll('[data-close5]').forEach(b=>b.onclick=()=>openPModal(false));"
assert old_pjs in s, 'pjs anchor'
s = s.replace(old_pjs, new_pjs, 1)

io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('fixed: sched entry + pmodal close conflict')
