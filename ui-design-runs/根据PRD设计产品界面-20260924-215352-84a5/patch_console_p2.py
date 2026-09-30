# -*- coding: utf-8 -*-
"""原型：onboarding 引导条 + 产物审阅区 + 窄屏适配 + 迁移入口"""
import io

P = r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\console\index.html"
html = io.open(P, encoding='utf-8').read()
orig = html

def rep(old, new):
    global html
    assert old in html, 'NOT FOUND: ' + old[:70]
    html = html.replace(old, new, 1)

# 1 CSS：onboard / art / 窄屏
rep('</style>',
    '/* ── onboarding 引导条 ── */\n.onboard{display:flex;align-items:center;gap:12px;background:linear-gradient(90deg,var(--accent-soft),transparent);border:1px solid var(--line);border-radius:var(--r-ctl);padding:12px 14px;margin-bottom:16px}\n.onboard b{font-size:14px}\n.onboard span{color:var(--ink-3);font-size:12px}\n.btn.sm.ghost{background:transparent;border-color:var(--line)}\n/* ── 产物审阅 ── */\n.art{border:1px dashed var(--line);border-radius:var(--r-ctl);padding:12px;background:var(--panel-2);margin:8px 0}\n.art p{font-size:13px;line-height:1.7;color:var(--ink-2);font-family:var(--font-serif)}\n.art-ops{display:flex;gap:8px;margin-top:10px}\n.art-ops .inp{flex:1;font-size:12px}\n/* ── 窄屏适配 ── */\n@media (max-width:1180px){.side{width:56px}.side .lbl,.side .nm,.side .st,.side .badge,.side .cov{display:none}.side .prj{justify-content:center}.main{padding-left:56px}}\n@media (max-width:960px){.kpis{grid-template-columns:1fr 1fr}.dlg{grid-template-columns:1fr}.convs{border-right:0;border-bottom:1px solid var(--line)}.tdetail{position:static;border-left:0;border-top:1px solid var(--line)}}\n@media (max-width:640px){.kpis{grid-template-columns:1fr}}\n</style>')

# 2 onboarding 引导条（工作台顶部）
rep('          <!-- KPI：一屏之内回答"这个项目现在怎么样" -->',
    '          <!-- onboarding：首次进入引导 -->\n          <div class="onboard" id="onboard">\n            <div><b>欢迎来到 OpenNovel · 3 步开始创作</b>\n            <span>① 创建 / 选择项目 → ② 指派伙伴（默认创作团队）→ ③ 发起第一个任务；已有数据可从「设置 · 通用 → 导入数据」迁移。</span></div>\n            <span class="sp"></span>\n            <button class="btn primary sm" id="ob-go">开始创作</button>\n            <button class="btn sm ghost" id="ob-close">跳过</button>\n          </div>\n          <!-- KPI：一屏之内回答"这个项目现在怎么样" -->')

# 3 产物审阅区（任务详情 kv 后）
rep('            <div class="tsec"><b>任务工作对话</b><span class="cnt">与青鸾 · 3 条</span></div>',
    '            <div class="tsec"><b>产物审阅</b><span class="cnt">第 5 章初稿 · 待验收</span></div>\n            <div class="art">\n              <p>「星际快递」延误了。萧远行盯着舱门外那片雾状星尘，货运单号在手套屏上闪着红光——包裹里是什么，他比谁都清楚，也比谁都害怕知道。</p>\n              <div class="art-ops">\n                <textarea class="inp" rows="1" placeholder="批注 / 修改意见…"></textarea>\n                <button class="btn primary sm" data-toast="审阅通过：产物入库，任务完成">通过</button>\n                <button class="btn sm" data-toast="驳回：意见已附，任务回执行中">驳回</button>\n              </div>\n            </div>\n            <div class="tsec"><b>任务工作对话</b><span class="cnt">与青鸾 · 3 条</span></div>')

# 4 迁移入口（账号菜单加「导入数据」）
rep('      <a href="#" data-toast="通用：账号、快捷键、数据与隐私" class="acct-item"><span class="ac-ic" style="background:#7C7262">•••</span><span>通用</span></a>',
    '      <a href="#" data-toast="通用：账号、快捷键、数据与隐私" class="acct-item"><span class="ac-ic" style="background:#7C7262">•••</span><span>通用</span></a>\n      <a href="#" data-toast="导入：从现有 OpenNovel 数据 / Markdown / 文档迁移项目与章节" class="acct-item"><span class="ac-ic" style="background:#2E6B63">⇧</span><span>导入数据</span></a>')

# 5 JS：onboarding 关闭
rep('document.getElementById(\'new\').onclick=()=>openModal(true);',
    'document.getElementById(\'new\').onclick=()=>openModal(true);\ndocument.getElementById(\'ob-close\').onclick=()=>{document.getElementById(\'onboard\').style.display=\'none\';toast(\'已跳过引导；可在 设置 · 通用 随时查看\');};\ndocument.getElementById(\'ob-go\').onclick=()=>{document.getElementById(\'onboard\').style.display=\'none\';toast(\'开始创作：先创建或选择项目，再指派伙伴发起任务\');};')

io.open(P, 'w', encoding='utf-8').write(html)
print('patched:', len(html), 'bytes (was', len(orig), ')')
