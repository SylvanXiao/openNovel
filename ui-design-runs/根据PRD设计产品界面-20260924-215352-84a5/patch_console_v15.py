# -*- coding: utf-8 -*-
"""原型 v1.5 同步（完整版）：导航收敛 / 验收收口 / 弹窗六要素 / 判定规则 / 会话标签"""
import io

P = r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\console\index.html"
html = io.open(P, encoding='utf-8').read()
orig = html

def rep(old, new):
    global html
    assert old in html, 'NOT FOUND: ' + old[:70]
    html = html.replace(old, new, 1)

# 1 CSS：会话类型标签样式
rep('.conv .meta span{font-size:11px;color:var(--ink-3);display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}',
    '.conv .meta span{font-size:11px;color:var(--ink-3);display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}\n.conv .meta b .ttag{display:inline-block;margin-left:6px;font-size:10px;font-weight:600;color:var(--accent);background:var(--accent-soft);border-radius:999px;padding:0 7px;vertical-align:1px}')

# 2 侧栏：删除「定时任务」重复入口
rep('    <a href="#" data-go-view="sched"><svg class="ic ic-clock" viewBox="0 0 256 256" fill="currentColor"><path d="M128,24A104,104,0,1,0,232,128,104.11,104.11,0,0,0,128,24Zm0,192a88,88,0,1,1,88-88A88.1,88.1,0,0,1,128,216Zm64-88a8,8,0,0,1-8,8H128a8,8,0,0,1-8-8V72a8,8,0,0,1,16,0v48h48A8,8,0,0,1,192,128Z"/></svg><span>定时任务</span></a>\n', '')

# 3 侧栏：伙伴 → 团队 · 伙伴（全局管理）
rep('<span>伙伴</span></a>', '<span>团队 · 伙伴（全局）</span></a>')

# 4 任务中心筛选：待验收 / 暂停 独立维度
rep('<span class="seg" id="tseg2"><span class="on">全部</span><span>进行中</span><span>排队</span><span>已完成</span><span>阻塞</span></span>',
    '<span class="seg" id="tseg2"><span class="on">全部</span><span>待验收</span><span>进行中</span><span>排队</span><span>暂停</span><span>已完成</span><span>阻塞</span></span>')

# 5 t2（流萤）状态：阻塞·能力不符 → 排队（判定规则：能力不符=排队）
rep('<td><span class="av" style="background:#C4633F">流</span>流萤</td>\n                    <td><span class="tag neu">快速</span></td>\n                    <td>自动调度</td>\n                    <td><span class="tag bad">阻塞 · 能力不符</span></td>',
    '<td><span class="av" style="background:#C4633F">流</span>流萤</td>\n                    <td><span class="tag neu">快速</span></td>\n                    <td>自动调度</td>\n                    <td><span class="tag warn">排队</span></td>')

# 6 t3（夜枭伏笔核对）状态：进行中 → 待验收（验收收口）
rep('<td><span class="av" style="background:#4B4561">夜</span>夜枭</td>\n                    <td><span class="tag neu">快速</span></td>\n                    <td>自动调度</td>\n                    <td><span class="tag ok">进行中</span></td>',
    '<td><span class="av" style="background:#4B4561">夜</span>夜枭</td>\n                    <td><span class="tag neu">快速</span></td>\n                    <td>自动调度</td>\n                    <td><span class="tag warn">待验收</span></td>')
rep('<span class="ttl">第 4 章伏笔核对<em class="sub2">3 处伏笔待确认 · 与夜枭的对话 2 条</em></span>',
    '<span class="ttl">第 4 章伏笔核对<em class="sub2">3 处伏笔已核对 · 产物待验收 · 与夜枭的对话 2 条</em></span>')

# 7 t4（星尘灵感卡片）状态：进行中 → 暂停（示例：等待联调）
rep('<td><span class="av" style="background:#B77A16">星</span>星尘</td>\n                    <td><span class="tag ac">均衡</span></td>\n                    <td>Gemini-2.5</td>\n                    <td><span class="tag ok">进行中</span></td>',
    '<td><span class="av" style="background:#B77A16">星</span>星尘</td>\n                    <td><span class="tag ac">均衡</span></td>\n                    <td>Gemini-2.5</td>\n                    <td><span class="tag warn">暂停</span></td>')
rep('<span class="ttl">灵感卡片接线（二期）<em class="sub2">金句收藏 · 接口已就绪</em></span>',
    '<span class="ttl">灵感卡片接线（二期）<em class="sub2">金句收藏 · 等待产品联调，已暂停</em></span>')

# 8 tfootbar 统计（待验收 2 · 进行中 4 · 排队 3 · 暂停 1 · 已完成 4 = 14）
rep('<div class="tfootbar"><span>共 14 个任务 · 进行中 6 · 排队 2 · 已完成 5 · 阻塞 1</span><span class="sp"></span><span class="cnt">已完成自动折叠，归档区保留 30 天 · 任务多开并行互不阻塞</span></div>',
    '<div class="tfootbar"><span>共 14 个任务 · 待验收 2 · 进行中 4 · 排队 3 · 暂停 1 · 已完成 4</span><span class="sp"></span><span class="cnt">已完成自动折叠，归档区保留 30 天 · 任务多开并行互不阻塞</span></div>')

# 9 详情面板：产物改待验收 + 操作 6 按钮（验收收口）
rep('<div class="row"><span>产物</span><b>第 5 章初稿（待审）</b></div>',
    '<div class="row"><span>产物</span><b>第 5 章初稿（待验收）</b></div>')
rep('            <div class="tbtns">\n              <button class="btn" data-toast="任务暂停：保留进度与对话">暂停</button>\n              <button class="btn" data-toast="改派：选择其他伙伴接手">改派</button>\n              <button class="btn" data-toast="归档：移入已完成区">归档</button>\n            </div>',
    '            <div class="tbtns">\n              <button class="btn primary" data-toast="打开产物：进入编辑器审阅第 5 章初稿">打开产物</button>\n              <button class="btn" data-toast="验收通过：任务完成，产物入项目资源库">验收</button>\n              <button class="btn" data-toast="驳回重做：附修改意见回执行中">驳回重做</button>\n              <button class="btn" data-toast="任务暂停：保留进度与对话">暂停</button>\n              <button class="btn" data-toast="改派：选择其他伙伴接手">改派</button>\n              <button class="btn" data-toast="归档：移入已完成区">归档</button>\n            </div>')

# 10 弹窗：加 挂素材 / 技能 / 设为定时（六要素）
rep('<div class="sub">指派给伙伴，选好模式档 —— 模型由自动调度接管。</div>',
    '<div class="sub">指派给伙伴，选好模式档与素材 —— 模型由自动调度接管，可设为定时。</div>')
rep('    <div><label>模型</label>\n      <select class="inp" id="f-model">\n        <option>自动调度（推荐）</option><option>DeepSeek-V3</option><option>DeepSeek-R1</option>\n        <option>GPT-4o</option><option>Gemini-2.5 Flash</option>\n      </select></div>\n  </div>',
    '    <div><label>模型</label>\n      <select class="inp" id="f-model">\n        <option>自动调度（推荐）</option><option>DeepSeek-V3</option><option>DeepSeek-R1</option>\n        <option>GPT-4o</option><option>Gemini-2.5 Flash</option>\n      </select></div>\n    <div class="full"><label>挂素材（可选）</label><input class="inp" id="f-asset" placeholder="选择章节 / 资源 / 图片…"></div>\n    <div class="full"><label>技能（可选）</label>\n      <select class="inp" id="f-skill">\n        <option>不使用技能</option><option>黄金三章打磨</option><option>爽点节奏</option><option>伏笔管理</option><option>文风仿写</option>\n      </select></div>\n    <div class="full"><label>设为定时</label>\n      <select class="inp" id="f-sched">\n        <option>仅执行一次</option><option>每日</option><option>每周</option><option>自定义周期</option>\n      </select></div>\n  </div>')

# 11 会话列表：任务工作标签（青鸾第5章 / 夜枭伏笔核对）
rep('<div class="conv on" data-toast="切换到该会话"><span class="av" style="background:#176C6B">青</span><div class="meta"><b>与主笔 · 青鸾</b><span>第 5 章开头切入 · 3 条新消息</span></div><span class="tm num">现在</span></div>',
    '<div class="conv on" data-toast="切换到该会话"><span class="av" style="background:#176C6B">青</span><div class="meta"><b>与主笔 · 青鸾 <em class="ttag">任务工作</em></b><span>第 5 章开头切入 · 3 条新消息</span></div><span class="tm num">现在</span></div>')
rep('<div class="conv" data-toast="切换到该会话"><span class="av" style="background:#4B4561">夜</span><div class="meta"><b>伏笔核对 · 夜枭</b><span>3 处伏笔待确认</span></div><span class="tm num">13:52</span></div>',
    '<div class="conv" data-toast="切换到该会话"><span class="av" style="background:#4B4561">夜</span><div class="meta"><b>伏笔核对 · 夜枭 <em class="ttag">任务工作</em></b><span>3 处伏笔已核对 · 待验收</span></div><span class="tm num">13:52</span></div>')

io.open(P, 'w', encoding='utf-8').write(html)
print('patched:', len(html), 'bytes (was', len(orig), ')')
