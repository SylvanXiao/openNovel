# -*- coding: utf-8 -*-
"""HTML 设计稿 v1.3 → v1.4：同步多任务/多对话 + 五视图 + 底部账号设置"""
import io

P = r"C:\Users\Administrator\AppData\Local\Doubao\User Data\Default\.doubao\agent_mode\workspace\.sessions\38443662126714114\agents\m_0cwpbtiRGRp\opennovel_ai_platform_design.html"
html = io.open(P, encoding='utf-8').read()
orig = html

def rep(old, new):
    global html
    assert old in html, 'NOT FOUND: ' + old[:80]
    html = html.replace(old, new, 1)

# P1 hero
rep('v1.3（五轮走查回写 · 模型调度闭环）', 'v1.4（五视图 · 多任务/多对话 · 底部账号设置）')
rep('状态：<b>已评审 · 五轮走查回写（2026-09-24）</b>', '状态：<b>已评审 · 六轮走查回写（2026-09-27）</b>')

# P2 s4 工作台布局整体替换
rep('<div class="sec-head"><span class="sec-no">四</span><h2>工作台布局：豆包工作式三栏</h2></div>\n  <p class="sec-desc">目标工作台 = 顶栏（全局入口）+ 左栏（活动栏 + 任务/会话列表）+ 主区（对话流 / 任务执行 / 编辑器切换）+ 右栏（上下文面板）+ 状态栏。现有 ActivityBar、StatusBar 与纸张编辑器全部保留并重新组合。</p>',
    '<div class="sec-head"><span class="sec-no">四</span><h2>工作台布局：五视图 + 任务/对话多实例管理</h2></div>\n  <p class="sec-desc">目标工作台 = 顶栏（项目信息 + 自动调度 + 主题快捷 + 新任务主按钮）+ 左栏（功能入口 + 项目资源 + 底部账号设置展开）+ 主区（五视图 Tab 切换）+ 右栏（任务详情 / 上下文面板）+ 状态栏。现有 ActivityBar、StatusBar 与纸张编辑器全部保留并重新组合。</p>')

# frame 线框替换
rep('<div class="frame">\n    <div class="f-top">\n      <span class="logo">OpenNovel</span>\n      <span>《萧远行传奇》</span><span class="sp"></span>\n      <span>搜索 对话/任务/技能</span><span>定时任务: 2 进行中</span><span>smoke_user</span>\n    </div>\n    <div class="f-body">\n      <div class="f-left">\n        <div class="item b">＋ 新工作任务</div>\n        <div class="item b" style="background:var(--accent);color:#fff">＋ 新对话</div>\n        <div class="item">定时任务</div>\n        <div class="item">技能</div>\n        <div class="item">插件</div>\n        <div class="item">伙伴 · 创作团队(7)</div>\n        <div class="item" style="border-top:2px solid var(--ink)">目录</div>\n        <div class="item">角色档案</div>\n        <div class="item">世界观</div>\n        <div class="item">大纲</div>\n        <div class="item">设置</div>\n      </div>\n      <div class="f-main">\n        <div class="f-tabs"><span class="on">对话</span><span>任务</span><span>编辑器</span><span>看板</span></div>\n        <div class="f-stage">\n          <div class="f-step done"><b>任务：写第 3 章「夜探」</b> — 指派 笔墨 · 已交付 2,486 字</div>\n          <div class="f-step done"><b>步骤 1/4</b> 分析上一章伏笔 → 续写</div>\n          <div class="f-step"><b>步骤 2/4</b> 润色对话节奏 <span style="color:var(--muted)">（执行中…）</span></div>\n          <div class="f-step"><b>步骤 3/4</b> 自动插入章节标题</div>\n          <div class="f-step"><b>步骤 4/4</b> 交付产物 · 待你验收</div>\n        </div>\n      </div>\n      <div class="f-right">\n        <div class="t">上下文</div>\n        <div class="i"><b>当前任务</b><br>写第 3 章 · 指派 笔墨</div>\n        <div class="i"><b>引用资源</b><br>世界观·江南水乡 / 角色·萧远行 / 大纲·第 3 章</div>\n        <div class="i"><b>参与伙伴</b><br>笔墨 · 情策（提供伏笔线索）</div>\n        <div class="i"><b>产物</b><br>第3章.md · 4,982 字</div>\n      </div>\n    </div>\n    <div class="f-bot">\n      <span><span class="dot"></span>阶段：写作</span><span>章节 4,982 字</span><span>总字数 32,150 / 500,000</span>\n      <span class="sp"></span><span>模型 glm-5</span><span>伙伴：7 人在线</span>\n    </div>\n  </div>',
    '<div class="frame">\n    <div class="f-top">\n      <span class="logo">OpenNovel</span>\n      <span>《萧远行传奇》</span><span class="sp"></span>\n      <span>自动调度</span><span>搜索 任务/对话</span><span>肖辉 · 作者</span>\n    </div>\n    <div class="f-body">\n      <div class="f-left">\n        <div class="item b">＋ 新工作任务</div>\n        <div class="item b" style="background:var(--accent);color:#fff">＋ 新对话</div>\n        <div class="item">定时任务</div>\n        <div class="item">技能</div>\n        <div class="item">插件</div>\n        <div class="item">伙伴 · 创作团队(7)</div>\n        <div class="item" style="border-top:2px solid var(--ink)">目录</div>\n        <div class="item">角色档案</div>\n        <div class="item">世界观</div>\n        <div class="item">大纲</div>\n        <div class="item" style="border-top:2px solid var(--ink);background:var(--primary-soft);color:var(--primary);font-weight:600">▼ 肖辉 · 作者 · 设置展开</div>\n      </div>\n      <div class="f-main">\n        <div class="f-tabs"><span>工作台</span><span class="on">任务</span><span>对话</span><span>定时任务</span><span>伙伴</span></div>\n        <div class="f-stage">\n          <div style="display:flex;gap:6px;font-size:11px;margin-bottom:6px;flex-wrap:wrap">\n            <span style="background:var(--accent-soft);color:var(--accent);border-radius:999px;padding:2px 10px">全部</span><span style="border:1px solid var(--border);border-radius:999px;padding:2px 10px">进行中</span><span style="border:1px solid var(--border);border-radius:999px;padding:2px 10px">排队</span><span style="border:1px solid var(--border);border-radius:999px;padding:2px 10px">已完成</span><span style="border:1px solid var(--border);border-radius:999px;padding:2px 10px">阻塞</span><span style="border:1px solid var(--border);border-radius:999px;padding:2px 10px">＋ 新建任务</span>\n          </div>\n          <div class="f-step done"><b>第5章 · 星际快递风波</b> — 章节 · 青鸾 · 极致 · DeepSeek-R1 <span style="color:var(--muted)">62% · 工作对话 3 条</span></div>\n          <div class="f-step"><b>章节标题润色</b> — 章节 · 流萤 · 快速 · 自动调度 <span style="color:var(--muted)">排队 · 流萤离线</span></div>\n          <div class="f-step"><b>第4章伏笔核对</b> — 审核 · 夜枭 · 快速 · 自动调度 <span style="color:var(--muted)">与夜枭对话 2 条</span></div>\n          <div class="f-step"><b>灵感卡片接线（二期）</b> — 设定 · 星尘 · 均衡 · Gemini-2.5 <span style="color:var(--muted)">接口已就绪</span></div>\n          <div style="font-size:11px;color:var(--muted);margin-top:4px">共 14 个任务 · 进行中 6 · 排队 2 · 已完成 5 · 阻塞 1　——任务多开并行互不阻塞</div>\n        </div>\n      </div>\n      <div class="f-right">\n        <div class="t">任务详情 · 第5章</div>\n        <div class="i"><b>阶段 / 伙伴</b><br>章节 · 主笔 青鸾</div>\n        <div class="i"><b>档位 / 模型</b><br>极致 · DeepSeek-R1</div>\n        <div class="i"><b>进度</b><br>62% · 目标 2,800 字</div>\n        <div class="i"><b>产物</b><br>第5章初稿（待审）</div>\n        <div class="i"><b>工作对话</b><br>与青鸾 · 3 条 · 可打开完整对话</div>\n        <div class="i"><b>操作</b><br>暂停 / 改派 / 归档</div>\n      </div>\n    </div>\n    <div class="f-bot">\n      <span><span class="dot"></span>阶段：写作</span><span>章节 4,982 字</span><span>总字数 32,150 / 500,000</span>\n      <span class="sp"></span><span>模型 自动调度</span><span>伙伴：7 人在线</span>\n    </div>\n  </div>')

rep('<span><b style="color:var(--primary)">■ 左栏</b>＝功能入口（活动栏演进）+ 项目内资源</span>\n    <span><b style="color:var(--accent)">■ 主区</b>＝对话 / 任务步骤 / 编辑器 三视图</span>\n    <span><b style="color:var(--muted)">■ 右栏</b>＝上下文面板（任务/引用/伙伴/产物）</span>',
    '<span><b style="color:var(--primary)">■ 左栏</b>＝功能入口（活动栏演进）+ 项目资源 + 底部账号设置展开</span>\n    <span><b style="color:var(--accent)">■ 主区</b>＝五视图：工作台 / 任务中心 / 对话（会话列表+聊天窗）/ 定时任务 / 伙伴</span>\n    <span><b style="color:var(--muted)">■ 右栏</b>＝任务详情 + 上下文（工作对话 / 产物 / 操作）</span>')

rep('<p class="note">布局改造要点：现有 ActivityBar（目录/角色/世界观/大纲/设置）扩为「功能入口 + 项目资源」两段；Sidebar 承载项目内任务与会话列表；主区新增顶部视图切换（对话/任务/编辑器/看板）；右栏从「AI 对话面板」泛化为「上下文面板」，AI 对话作为其中一个页签。</p>',
    '<p class="note">布局要点：顶栏五个 Tab 对应五视图；任务与对话都是可多开的实例视图——任务中心一屏管理全部任务（状态筛选 / 搜索 / 行点击右滑详情面板，含该任务工作对话，可一键打开完整对话；暂停 / 改派 / 归档），对话为「会话列表 + 聊天窗」双栏（新建 / 搜索 / 进行中·归档分组 / 多会话并行切换）；低频配置（模型 / 外观）收敛到底部账号信息点击展开，不占导航层级（与豆包工作 / TRAE Work 一致）。现有 ActivityBar 保留为「功能入口 + 项目资源」两段，纸张编辑器在任务执行区与对话 Tab 内可继续使用。</p>')

# P3 s6 f1 新工作任务
rep('<dt>关键交互</dt><dd>入口：左栏「＋新工作任务」与顶栏全局入口。输入目标（支持挂素材：章节/资源/图片）→ 展示拆解步骤让用户确认 → 执行中步骤逐个打勾、可随时打断改方向 → 完成后产物入项目资源库。</dd>',
    '<dt>关键交互</dt><dd>入口：左栏「＋新工作任务」、顶栏主按钮与任务中心「＋新建任务」。创建任务（输入目标 + 挂素材：章节/资源/图片）→ 展示拆解步骤让用户确认 → 执行中步骤逐个打勾、可随时打断改方向 → 完成后产物入项目资源库。任务中心一屏管理全部任务：状态筛选（全部/进行中/排队/已完成/阻塞）+ 搜索（任务/伙伴/阶段）+ 全量任务列表；点任务行右滑详情面板（阶段/伙伴/档位/模型/产物 + 该任务的工作对话，可一键打开完整对话；操作：暂停/改派/归档）。任务多开并行互不阻塞，一个任务可带自己的工作对话，任务与对话经「任务详情 ↔ 对话 Tab」闭环关联。</dd>')

# P4 s6 f2 新对话
rep('<dt>关键交互</dt><dd>项目级对话（上下文 = 全书资源 + 当前阶段）与章节级对话（上下文 = 当前章节，现有能力）。对话消息可「存为灵感卡」「转为任务」。</dd>',
    '<dt>关键交互</dt><dd>对话视图为「会话列表 + 聊天窗」双栏：左栏会话列表支持新建对话、搜索（对话/伙伴）、进行中/归档分组、多会话并行切换；右栏为当前会话，项目级对话（上下文 = 全书资源 + 当前阶段）与章节级对话（上下文 = 当前章节，现有能力）。对话消息可「存为灵感卡」「转为任务」。</dd>')

# P5 s6 f7 模型入口
rep('<dt>关键交互</dt><dd>模型设置页：供应商列表',
    '<dt>关键交互</dt><dd>入口：底部账号信息展开 → 模型管理（设置类低频操作不占导航层级，与豆包工作一致）。模型设置页：供应商列表')

# P6 s7 workspace 行
rep('<td>项目工作区</td><td>活动栏扩为功能入口段 + 项目资源段；侧栏承载任务/会话列表；主区加视图切换</td>',
    '<td>五视图工作区</td><td>活动栏扩为功能入口段 + 项目资源段 + 底部账号设置展开；主区五视图（工作台 / 任务中心 / 对话 / 定时任务 / 伙伴）Tab 切换；任务中心 + 会话列表双实例管理</td>')

# P7 s3 页面清单 /workspace 行
rep('<td>项目工作区：活动栏扩为功能入口，侧栏成为「任务/会话」列表，主区支持 对话 / 任务 / 编辑器 视图切换</td>',
    '<td>五视图工作区：顶栏 Tab（工作台 / 任务 / 对话 / 定时任务 / 伙伴）+ 任务中心 + 会话列表双栏 + 底部账号设置展开</td>')

io.open(P, 'w', encoding='utf-8').write(html)
print('patched:', len(html), 'bytes (was', len(orig), ')')
