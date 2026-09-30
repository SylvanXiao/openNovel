# -*- coding: utf-8 -*-
import io
p = r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\console\index.html"
s = io.open(p, encoding='utf-8').read()

# ── 1. 删除侧栏「团队」组（组标题 + 团队·伙伴（全局）入口）──
old_team_grp = '''    <div class="grp act" data-go-view="partners" title="伙伴 · 团队管理">团队</div>
    <a href="#" data-go-view="partners"><svg class="ic ic-users" viewBox="0 0 256 256" fill="currentColor"><path d="M117.25,157.92a60,60,0,1,0-66.5,0A95.83,95.83,0,0,0,3.53,195.63a8,8,0,1,0,13.4,8.74,80,80,0,0,1,134.14,0,8,8,0,0,0,13.4-8.74A95.83,95.83,0,0,0,117.25,157.92ZM40,108a44,44,0,1,1,44,44A44.05,44.05,0,0,1,40,108Zm210.14,98.7a8,8,0,0,1-11.07-2.33A79.83,79.83,0,0,0,172,168a8,8,0,0,1,0-16,44,44,0,1,0-16.34-84.87,8,8,0,1,1-5.94-14.85,60,60,0,0,1,55.53,105.64,95.83,95.83,0,0,1,47.22,37.71A8,8,0,0,1,250.14,206.7Z"/></svg><span>团队 · 伙伴（全局）</span></a>
'''
assert old_team_grp in s
s = s.replace(old_team_grp, '', 1)

# ── 2. 能力 Tab：团队 → 伙伴 ──
old_tab = '            <span class="ab-tab" data-pane="team">团队 <b>7</b></span>'
new_tab = '            <span class="ab-tab" data-pane="team">伙伴 <b>7</b></span>'
assert old_tab in s
s = s.replace(old_tab, new_tab, 1)

# ── 3. #ab-team pane 改造：伙伴 + 新增伙伴；小队 + 新增小队 + 组织架构 ──
old_pane = '''          <div class="ab-pane" id="ab-team" style="display:none">
            <div class="grp-h"><b>平台级创作团队</b><span>7 位伙伴 · 归属平台，各项目按需调用 · 默认即为小说创作团队</span></div>'''
new_pane = '''          <div class="ab-pane" id="ab-team" style="display:none">
            <div class="grp-h"><b>伙伴</b><span>归属平台 · 各项目按需调用 · 默认即为小说创作团队</span><span class="sp"></span><button class="btn sm" data-toast="新增伙伴：从模板创建或自定义智能体（演示）">＋ 新增伙伴</button></div>'''
assert old_pane in s
s = s.replace(old_pane, new_pane, 1)

old_squad = '''            <div class="grp-h"><b>团队协作</b><span>小队模式：队长统筹分派，成员按角色承接任务（参考豆包小队）</span></div>
            <div class="tlist">
              <div class="trow"><span class="mk2 av" style="background:#176C6B">队</span><div class="tinfo"><b>默认创作小队</b><span>队长：青鸾 · 成员 6 位 · 覆盖 写作 / 设定 / 审校 / 文风 / 伏笔 / 灵感</span></div><span class="trole">小队</span><span class="tmodel"><i style="background:#176C6B">调</i>自动调度 · 按角色</span><span class="tag ok">启用中</span><span class="sp"></span><button class="btn sm" data-toast="管理小队：默认创作小队（演示）">管理</button></div>
            </div>'''
new_squad = '''            <div class="grp-h"><b>小队</b><span>成员从伙伴中选择 · 支持组织架构配置 · 优先级较低，后续完善</span><span class="sp"></span><button class="btn sm" data-toast="新增小队：命名并从伙伴中选择成员（演示）">＋ 新增小队</button></div>
            <div class="tlist">
              <div class="trow"><span class="mk2 av" style="background:#176C6B">队</span><div class="tinfo"><b>默认创作小队</b><span>7 位伙伴全员 · 队长：青鸾 · 覆盖 写作 / 设定 / 审校 / 文风 / 伏笔 / 灵感 / 查重</span></div><span class="trole">小队</span><span class="tmodel"><i style="background:#176C6B">调</i>自动调度 · 按角色</span><span class="tag ok">启用中</span><span class="sp"></span><button class="btn sm" data-toast="配置小队组织架构：队长 / 成员 / 汇报线（演示）">组织架构</button></div>
            </div>'''
assert old_squad in s
s = s.replace(old_squad, new_squad, 1)

# ── 4. CSS：能力市场弹窗样式（trow CSS 后）──
old_css = '.trow .tag{margin:0}'
new_css = old_css + """
.mk-search{margin-bottom:10px}
.mk-search input{width:100%;box-sizing:border-box;padding:8px 12px;border:1px solid var(--line);border-radius:8px;background:var(--bg);color:var(--ink);font-size:13px}
.mk-tabs{display:flex;gap:2px;border-bottom:1px solid var(--line);margin-bottom:12px}
.mk-tab{padding:7px 14px;font-size:12.5px;color:var(--ink-2);border-bottom:2px solid transparent;cursor:pointer}
.mk-tab.on{color:var(--accent);font-weight:600;border-bottom-color:var(--accent)}
.mk-list{max-height:340px;overflow-y:auto;display:flex;flex-direction:column;gap:8px;padding-right:2px}
.mk-item{display:flex;align-items:center;gap:10px;padding:10px 12px;border:1px solid var(--line);border-radius:8px;background:var(--panel-2)}
.mk-item b{font-size:12.5px;color:var(--ink)}
.mk-item span{font-size:11px;color:var(--ink-2);display:block}
.mk-item .tag{margin:0}"""
assert old_css in s
s = s.replace(old_css, new_css, 1)

# ── 5. 插入 marketDlg（mmodal 之后）──
anchor = '''  <div class="acts"><button class="btn" data-close3>取消</button></div>
</div>

<div class="toast" id="toast"></div>'''
market = '''  <div class="acts"><button class="btn" data-close3>取消</button></div>
</div>

<div class="modal" id="marketDlg">
  <h3 class="serif">能力市场</h3>
  <div class="sub">浏览并安装技能 / 插件 / MCP 服务器与伙伴模板（精选 GitHub 开源能力，可搜索）。</div>
  <div class="mk-search"><input id="mk-q" placeholder="搜索名称或关键词（演示）"></div>
  <div class="mk-tabs">
    <span class="mk-tab on" data-mk="skill">技能</span>
    <span class="mk-tab" data-mk="plugin">插件</span>
    <span class="mk-tab" data-mk="mcp">MCP</span>
    <span class="mk-tab" data-mk="partner">伙伴</span>
  </div>
  <div class="mk-list">
    <div class="mk-item" data-mk="skill"><span class="mk2" style="background:#C4633F">叙</span><div><b>叙事引擎</b><span>流程 · 规划→编排→写作→审计→修订 · GitHub InkOS · ★</span></div><span class="sp"></span><button class="btn sm" data-mkadd="叙事引擎（InkOS）">安装</button></div>
    <div class="mk-item" data-mk="skill"><span class="mk2" style="background:#2E6B63">书</span><div><b>书籍规划与润色</b><span>大纲 · 作者主导写作模板 · GitHub Grimoire · ★</span></div><span class="sp"></span><button class="btn sm" data-mkadd="书籍规划与润色（Grimoire）">安装</button></div>
    <div class="mk-item" data-mk="skill"><span class="mk2" style="background:#B77A16">批</span><div><b>批量续写</b><span>章节 · 批量生成与续写 · GitHub BatchScribe · ★</span></div><span class="sp"></span><button class="btn sm" data-mkadd="批量续写（BatchScribe）">安装</button></div>
    <div class="mk-item" data-mk="skill"><span class="mk2" style="background:#C4633F">续</span><div><b>网文续写</b><span>章节 · 开头+设定自动续写 · GitHub AI-Writer（BlinkDL）· 3.6K★</span></div><span class="sp"></span><button class="btn sm" data-mkadd="网文续写（AI-Writer）">安装</button></div>
    <div class="mk-item" data-mk="skill"><span class="mk2" style="background:#2E6B63">结</span><div><b>结构化创作</b><span>流程 · 选题到成稿 · GitHub MuMuAINovel · ★</span></div><span class="sp"></span><button class="btn sm" data-mkadd="结构化创作（MuMuAINovel）">安装</button></div>
    <div class="mk-item" data-mk="skill"><span class="mk2" style="background:#5B4BD1">协</span><div><b>多智能体写作</b><span>流程 · 8 Agent 接力 · GitHub awesome-novel-skill · ★</span></div><span class="sp"></span><button class="btn sm" data-mkadd="多智能体写作（awesome-novel-skill）">安装</button></div>
    <div class="mk-item" data-mk="plugin"><span class="mk2" style="background:#2E6B63">拼</span><div><b>语法拼写检查</b><span>审校 · 实时拼写与语法 · GitHub harper（Automattic）· ★</span></div><span class="sp"></span><button class="btn sm" data-mkadd="语法拼写检查（harper）">安装</button></div>
    <div class="mk-item" data-mk="plugin"><span class="mk2" style="background:#C4633F">校</span><div><b>中英混排校正</b><span>审校 · CJK 排版规范 · GitHub autocorrect（Rust）· ★</span></div><span class="sp"></span><button class="btn sm" data-mkadd="中英混排校正（autocorrect）">安装</button></div>
    <div class="mk-item" data-mk="plugin"><span class="mk2" style="background:#B77A16">风</span><div><b>行文风格检查</b><span>审校 · 被动语态 / 赘词检测 · GitHub write-good · ★</span></div><span class="sp"></span><button class="btn sm" data-mkadd="行文风格检查（write-good）">安装</button></div>
    <div class="mk-item" data-mk="plugin"><span class="mk2" style="background:#7C7262">规</span><div><b>Markdown 规范校验</b><span>排版 · lint 与格式统一 · GitHub markdownlint · ★</span></div><span class="sp"></span><button class="btn sm" data-mkadd="Markdown 规范校验（markdownlint）">安装</button></div>
    <div class="mk-item" data-mk="mcp"><span class="mk2" style="background:#2E6B63">库</span><div><b>本地素材库</b><span>文件系统 · 草稿 / 素材目录读写 · MCP 官方 filesystem</span></div><span class="sp"></span><button class="btn sm" data-mkadd="本地素材库（filesystem）">连接</button></div>
    <div class="mk-item" data-mk="mcp"><span class="mk2" style="background:#5B4BD1">忆</span><div><b>创作记忆</b><span>知识图谱 · 角色 / 设定持久记忆 · MCP 官方 memory</span></div><span class="sp"></span><button class="btn sm" data-mkadd="创作记忆（memory）">连接</button></div>
    <div class="mk-item" data-mk="mcp"><span class="mk2" style="background:#3A4A63">搜</span><div><b>资料检索</b><span>网页 · 内容抓取与调研 · MCP 官方 fetch</span></div><span class="sp"></span><button class="btn sm" data-mkadd="资料检索（fetch）">连接</button></div>
    <div class="mk-item" data-mk="mcp"><span class="mk2" style="background:#7C7262">版</span><div><b>版本管理</b><span>Git · 章节版本历史与回滚 · MCP 官方 git</span></div><span class="sp"></span><button class="btn sm" data-mkadd="版本管理（git）">连接</button></div>
    <div class="mk-item" data-mk="mcp"><span class="mk2" style="background:#B77A16">推</span><div><b>深度推演</b><span>推理 · 剧情逐步推演 · MCP 官方 sequential-thinking</span></div><span class="sp"></span><button class="btn sm" data-mkadd="深度推演（sequential-thinking）">连接</button></div>
    <div class="mk-item" data-mk="partner"><span class="mk2" style="background:#C4633F">青</span><div><b>主笔 · 青鸾</b><span>章节写作与结构把控 · 推荐 DeepSeek-R1 · 极致档</span></div><span class="sp"></span><button class="btn sm" data-mkadd="主笔伙伴（青鸾）">添加</button></div>
    <div class="mk-item" data-mk="partner"><span class="mk2" style="background:#2E6B63">墨</span><div><b>设定 · 墨渊</b><span>世界观 / 人物卡 / 大纲 · 推荐 GPT-4o · 均衡档</span></div><span class="sp"></span><button class="btn sm" data-mkadd="设定伙伴（墨渊）">添加</button></div>
    <div class="mk-item" data-mk="partner"><span class="mk2" style="background:#5B4BD1">拾</span><div><b>审校 · 拾光</b><span>一致性 / 逻辑 / 连贯 · 自动调度 · 均衡档</span></div><span class="sp"></span><button class="btn sm" data-mkadd="审校伙伴（拾光）">添加</button></div>
    <div class="mk-item" data-mk="partner"><span class="mk2" style="background:#B77A16">流</span><div><b>文风 · 流萤</b><span>风格仿写与语感一致 · 推荐 Gemini-2.5 Flash</span></div><span class="sp"></span><button class="btn sm" data-mkadd="文风伙伴（流萤）">添加</button></div>
  </div>
  <div class="acts"><button class="btn" data-close6>关闭</button></div>
</div>

<div class="toast" id="toast"></div>'''
assert anchor in s
s = s.replace(anchor, market, 1)

# ── 6. JS：ab-add 打开市场弹窗（替换原 toast 绑定）──
old_ab = "document.getElementById('ab-add').onclick=()=>toast(document.getElementById('ab-add').dataset.toast);"
new_ab = """document.getElementById('ab-add').onclick=()=>document.getElementById('marketDlg').style.display='block';
document.querySelectorAll('[data-close6]').forEach(b=>b.onclick=()=>document.getElementById('marketDlg').style.display='none');
document.querySelectorAll('.mk-tab').forEach(t=>t.onclick=()=>{
  document.querySelectorAll('.mk-tab').forEach(x=>x.classList.remove('on'));t.classList.add('on');
  const k=t.dataset.mk;
  document.querySelectorAll('.mk-item').forEach(it=>{it.style.display=(it.dataset.mk===k)?'':'none';});
});
document.querySelectorAll('[data-mkadd]').forEach(b=>b.onclick=()=>{toast('已安装「'+b.dataset.mkadd+'」');b.textContent='已安装';b.disabled=true;});
const mkq=document.getElementById('mk-q');
mkq.oninput=e=>{
  const q=e.target.value.trim().toLowerCase();
  const k=document.querySelector('.mk-tab.on').dataset.mk;
  document.querySelectorAll('.mk-item').forEach(it=>{
    const tabok=it.dataset.mk===k;
    const qok=!q||it.textContent.toLowerCase().includes(q);
    it.style.display=(tabok&&qok)?'':'none';
  });
};"""
assert old_ab in s
s = s.replace(old_ab, new_ab, 1)

io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('sidebar team removed + partner tab + squads + market dlg done')
