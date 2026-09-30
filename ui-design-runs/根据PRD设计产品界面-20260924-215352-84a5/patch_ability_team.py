# -*- coding: utf-8 -*-
import io
p = r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\console\index.html"
s = io.open(p, encoding='utf-8').read()

# ── 1. CSS：团队列表样式（ab-card CSS 后）──
old_css = '.ab-card .mk2{width:32px;height:32px;border-radius:7px;display:flex;align-items:center;justify-content:center;font-size:12px;color:#fff;flex:none}'
new_css = old_css + """
.tlist{border:1px solid var(--line);border-radius:10px;overflow:hidden;margin-bottom:18px}
.trow{display:flex;align-items:center;gap:12px;padding:11px 14px;border-bottom:1px solid var(--line);background:var(--panel-2);font-size:13px}
.trow:last-child{border-bottom:0}
.trow .av{width:34px;height:34px;border-radius:50%}
.trow .tinfo{flex:1;min-width:0}
.trow .tinfo b{font-size:13px;color:var(--ink)}
.trow .tinfo span{font-size:11.5px;color:var(--ink-2);display:block;margin-top:1px}
.trow .trole{font-size:11.5px;color:var(--ink-2);border:1px solid var(--line);border-radius:20px;padding:2px 10px;background:var(--bg);white-space:nowrap}
.trow .tmodel{display:flex;align-items:center;gap:6px;font-size:11.5px;color:var(--ink-2);white-space:nowrap}
.trow .tmodel i{width:22px;height:22px;border-radius:5px;display:flex;align-items:center;justify-content:center;font-size:9.5px;color:#fff;font-style:normal;flex:none}
.trow .tag{margin:0}"""
assert old_css in s
s = s.replace(old_css, new_css, 1)

# ── 2. ab-tabs 加第 4 个 Tab：团队 ──
old_tabs = '''            <span class="ab-tab" data-pane="mcp">MCP <b>6</b></span>
          </div>'''
new_tabs = '''            <span class="ab-tab" data-pane="mcp">MCP <b>6</b></span>
            <span class="ab-tab" data-pane="team">团队 <b>7</b></span>
          </div>'''
assert old_tabs in s
s = s.replace(old_tabs, new_tabs, 1)

# ── 3. 副标题文案加入团队 ──
old_cnt = '<span class="cnt">技能 / 插件 / MCP 统一管理：伙伴与任务按需调用，扩展创作能力（含 GitHub 开源能力）</span>'
new_cnt = '<span class="cnt">技能 / 插件 / MCP / 团队统一管理：伙伴与任务按需调用，扩展创作能力（含 GitHub 开源能力）</span>'
assert old_cnt in s
s = s.replace(old_cnt, new_cnt, 1)

# ── 4. #ab-mcp pane 之后插入 #ab-team pane（列表展示）──
mcp_end = '''            <button class="btn" id="mcp-add" data-toast="添加 MCP：选择类型（本地命令 / 远程 URL / SSE）并填写连接信息">＋ 添加 MCP 服务器</button>
          </div>
        </div>'''
team_pane = '''            <button class="btn" id="mcp-add" data-toast="添加 MCP：选择类型（本地命令 / 远程 URL / SSE）并填写连接信息">＋ 添加 MCP 服务器</button>
          </div>

          <div class="ab-pane" id="ab-team" style="display:none">
            <div class="grp-h"><b>平台级创作团队</b><span>7 位伙伴 · 归属平台，各项目按需调用 · 默认即为小说创作团队</span></div>
            <div class="tlist">
              <div class="trow"><span class="mk2 av" style="background:#C4633F">青</span><div class="tinfo"><b>青鸾</b><span>主笔 · 章节写作与结构把控</span></div><span class="trole">主笔</span><span class="tmodel"><i style="background:#3A4A63">R1</i>DeepSeek-R1 · 极致档</span><span class="tag ok">在线</span><span class="sp"></span><button class="btn sm" data-toast="配置伙伴：青鸾（演示）">配置</button></div>
              <div class="trow"><span class="mk2 av" style="background:#2E6B63">墨</span><div class="tinfo"><b>墨渊</b><span>设定 · 世界观 / 人物卡 / 大纲</span></div><span class="trole">设定</span><span class="tmodel"><i style="background:#7C7262">G</i>GPT-4o · 均衡档</span><span class="tag ok">在线</span><span class="sp"></span><button class="btn sm" data-toast="配置伙伴：墨渊（演示）">配置</button></div>
              <div class="trow"><span class="mk2 av" style="background:#5B4BD1">拾</span><div class="tinfo"><b>拾光</b><span>审校 · 一致性 / 逻辑 / 连贯</span></div><span class="trole">审校</span><span class="tmodel"><i style="background:#176C6B">调</i>自动调度 · 均衡档</span><span class="tag ok">在线</span><span class="sp"></span><button class="btn sm" data-toast="配置伙伴：拾光（演示）">配置</button></div>
              <div class="trow"><span class="mk2 av" style="background:#B77A16">流</span><div class="tinfo"><b>流萤</b><span>文风 · 风格仿写与语感一致</span></div><span class="trole">文风</span><span class="tmodel"><i style="background:#3A4A63">GM</i>Gemini-2.5 Flash · 快速档</span><span class="tag warn">阻塞</span><span class="sp"></span><button class="btn sm" data-toast="配置伙伴：流萤（演示）">配置</button></div>
              <div class="trow"><span class="mk2 av" style="background:#7C7262">夜</span><div class="tinfo"><b>夜枭</b><span>伏笔 · 埋设 / 回收 / 图谱</span></div><span class="trole">伏笔</span><span class="tmodel"><i style="background:#176C6B">调</i>自动调度 · 快速档</span><span class="tag ok">在线</span><span class="sp"></span><button class="btn sm" data-toast="配置伙伴：夜枭（演示）">配置</button></div>
              <div class="trow"><span class="mk2 av" style="background:#B4485E">白</span><div class="tinfo"><b>白泽</b><span>查重 · 内容去重与雷同检测</span></div><span class="trole">查重</span><span class="tmodel"><i style="background:#3A4A63">V3</i>DeepSeek-V3 · 快速档</span><span class="tag">离线</span><span class="sp"></span><button class="btn sm" data-toast="配置伙伴：白泽（演示）">配置</button></div>
              <div class="trow"><span class="mk2 av" style="background:#C4633F">星</span><div class="tinfo"><b>星尘</b><span>灵感 · 卡片生成 / 金句收藏</span></div><span class="trole">灵感</span><span class="tmodel"><i style="background:#5B4BD1">GM</i>Gemini-2.5 · 均衡档</span><span class="tag ok">在线</span><span class="sp"></span><button class="btn sm" data-toast="配置伙伴：星尘（演示）">配置</button></div>
            </div>
            <div class="grp-h"><b>团队协作</b><span>小队模式：队长统筹分派，成员按角色承接任务（参考豆包小队）</span></div>
            <div class="tlist">
              <div class="trow"><span class="mk2 av" style="background:#176C6B">队</span><div class="tinfo"><b>默认创作小队</b><span>队长：青鸾 · 成员 6 位 · 覆盖 写作 / 设定 / 审校 / 文风 / 伏笔 / 灵感</span></div><span class="trole">小队</span><span class="tmodel"><i style="background:#176C6B">调</i>自动调度 · 按角色</span><span class="tag ok">启用中</span><span class="sp"></span><button class="btn sm" data-toast="管理小队：默认创作小队（演示）">管理</button></div>
            </div>
          </div>
        </div>'''
assert mcp_end in s
s = s.replace(mcp_end, team_pane, 1)

io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('ability team tab added')
