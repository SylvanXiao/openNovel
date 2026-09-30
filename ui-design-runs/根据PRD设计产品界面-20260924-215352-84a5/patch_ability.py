# -*- coding: utf-8 -*-
import io
p = r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\console\index.html"
s = io.open(p, encoding='utf-8').read()

# ── 1. 侧栏：技能 + 插件 → 合并为「能力」入口 ──
old_skill = '''    <a href="#" data-toast="技能市场：大纲拆解、文风复刻、伏笔追踪等 24 个技能"><svg class="ic ic-squares-four" viewBox="0 0 256 256" fill="currentColor"><path d="M104,40H56A16,16,0,0,0,40,56v48a16,16,0,0,0,16,16h48a16,16,0,0,0,16-16V56A16,16,0,0,0,104,40Zm0,64H56V56h48v48Zm96-64H152a16,16,0,0,0-16,16v48a16,16,0,0,0,16,16h48a16,16,0,0,0,16-16V56A16,16,0,0,0,200,40Zm0,64H152V56h48v48Zm-96,32H56a16,16,0,0,0-16,16v48a16,16,0,0,0,16,16h48a16,16,0,0,0,16-16V152A16,16,0,0,0,104,136Zm0,64H56V152h48v48Zm96-64H152a16,16,0,0,0-16,16v48a16,16,0,0,0,16,16h48a16,16,0,0,0,16-16V152A16,16,0,0,0,200,136Zm0,64H152V152h48v48Z"/></svg><span>技能</span></a>
    <a href="#" data-toast="插件：一键排版、封面生成、错别字扫描等 9 个插件"><svg class="ic ic-puzzle-piece" viewBox="0 0 256 256" fill="currentColor"><path d="M220.27,158.54a8,8,0,0,0-7.7-.46,20,20,0,1,1,0-36.16A8,8,0,0,0,224,114.69V72a16,16,0,0,0-16-16H171.78a35.36,35.36,0,0,0,.22-4,36.11,36.11,0,0,0-11.36-26.24,36,36,0,0,0-60.55,23.62,36.56,36.56,0,0,0,.14,6.62H64A16,16,0,0,0,48,72v32.22a35.36,35.36,0,0,0-4-.22,36.12,36.12,0,0,0-26.24,11.36,35.7,35.7,0,0,0-9.69,27,36.08,36.08,0,0,0,33.31,33.6,35.68,35.68,0,0,0,6.62-.14V208a16,16,0,0,0,16,16H208a16,16,0,0,0,16-16V165.31A8,8,0,0,0,220.27,158.54ZM208,208H64V165.31a8,8,0,0,0-11.43-7.23,20,20,0,1,1,0-36.16A8,8,0,0,0,64,114.69V72h46.69a8,8,0,0,0,7.23-11.43,20,20,0,1,1,36.16,0A8,8,0,0,0,161.31,72H208v32.23a35.68,35.68,0,0,0-6.62-.14A36,36,0,0,0,204,176a35.36,35.36,0,0,0,4-.22Z"/></svg><span>插件</span></a>'''
new_ability = '''    <a href="#" data-go-view="ability" title="能力：技能 / 插件 / MCP"><svg class="ic ic-squares-four" viewBox="0 0 256 256" fill="currentColor"><path d="M104,40H56A16,16,0,0,0,40,56v48a16,16,0,0,0,16,16h48a16,16,0,0,0,16-16V56A16,16,0,0,0,104,40Zm0,64H56V56h48v48Zm96-64H152a16,16,0,0,0-16,16v48a16,16,0,0,0,16,16h48a16,16,0,0,0,16-16V56A16,16,0,0,0,200,40Zm0,64H152V56h48v48Zm-96,32H56a16,16,0,0,0-16,16v48a16,16,0,0,0,16,16h48a16,16,0,0,0,16-16V152A16,16,0,0,0,104,136Zm0,64H56V152h48v48Zm96-64H152a16,16,0,0,0-16,16v48a16,16,0,0,0,16,16h48a16,16,0,0,0,16-16V152A16,16,0,0,0,200,136Zm0,64H152V152h48v48Z"/></svg><span>能力</span></a>'''
assert old_skill in s
s = s.replace(old_skill, new_ability, 1)

# ── 2. v-ability 视图（技能 / 插件 / MCP 三 Tab，插在 外观视图 注释前）──
anchor = '        <!-- ══ 设置 · 外观视图 ══ -->'
ability_html = '''        <div class="view" id="v-ability">
          <div class="pt-top">
            <div><h2>能力 · 平台级</h2><span class="cnt">技能 / 插件 / MCP 统一管理：伙伴与任务按需调用，扩展创作能力</span></div>
            <span class="sp"></span>
            <button class="btn primary" id="ab-add" data-toast="能力市场：浏览并安装技能 / 插件 / MCP 服务器">＋ 浏览能力市场</button>
          </div>
          <div class="ab-tabs">
            <span class="ab-tab on" data-pane="skill">技能 <b>16</b></span>
            <span class="ab-tab" data-pane="plugin">插件 <b>8</b></span>
            <span class="ab-tab" data-pane="mcp">MCP <b>3</b></span>
          </div>

          <div class="ab-pane" id="ab-skill">
            <div class="grp-h"><b>已安装技能</b><span>创建任务时可选，限定智能体执行能力</span></div>
            <div class="ab-grid">
              <div class="ab-card"><span class="mk2" style="background:#C4633F">三</span><div><b>黄金三章打磨</b><span>章节 · 开篇三章节奏与钩子打磨</span><em>本周 9 次</em></div><span class="sp"></span><span class="tag ok">已启用</span></div>
              <div class="ab-card"><span class="mk2" style="background:#B77A16">爽</span><div><b>爽点节奏</b><span>章节 · 爽点密度与情绪曲线控制</span><em>本周 6 次</em></div><span class="sp"></span><span class="tag ok">已启用</span></div>
              <div class="ab-card"><span class="mk2" style="background:#2E6B63">世</span><div><b>世界观构建</b><span>设定 · 世界规则 / 力量体系设计</span><em>本周 7 次</em></div><span class="sp"></span><span class="tag ok">已启用</span></div>
              <div class="ab-card"><span class="mk2" style="background:#3A4A63">人</span><div><b>人物卡生成</b><span>设定 · 角色档案 / 关系网</span><em>本周 5 次</em></div><span class="sp"></span><span class="tag ok">已启用</span></div>
              <div class="ab-card"><span class="mk2" style="background:#5B4BD1">核</span><div><b>设定一致性核查</b><span>审校 · 前后设定矛盾扫描</span><em>本周 5 次</em></div><span class="sp"></span><span class="tag ok">已启用</span></div>
              <div class="ab-card"><span class="mk2" style="background:#7C7262">逻</span><div><b>逻辑漏洞扫描</b><span>审校 · 剧情因果与逻辑校验</span><em>本周 4 次</em></div><span class="sp"></span><span class="tag ok">已启用</span></div>
              <div class="ab-card"><span class="mk2" style="background:#C4633F">文</span><div><b>文风仿写</b><span>文风 · 风格迁移与仿写</span><em>本周 4 次</em></div><span class="sp"></span><span class="tag ok">已启用</span></div>
              <div class="ab-card"><span class="mk2" style="background:#3A4A63">连</span><div><b>连贯性检查</b><span>文风 · 章节衔接与语感一致</span><em>本周 3 次</em></div><span class="sp"></span><span class="tag ok">已启用</span></div>
              <div class="ab-card"><span class="mk2" style="background:#2E6B63">伏</span><div><b>伏笔管理</b><span>伏笔 · 埋设 / 回收清单</span><em>本周 3 次</em></div><span class="sp"></span><span class="tag ok">已启用</span></div>
              <div class="ab-card"><span class="mk2" style="background:#5B4BD1">图</span><div><b>伏笔图谱</b><span>伏笔 · 关联可视化图谱</span><em>本周 2 次</em></div><span class="sp"></span><span class="tag ok">已启用</span></div>
              <div class="ab-card"><span class="mk2" style="background:#7C7262">查</span><div><b>查重扫描</b><span>审校 · 内容去重与雷同检测</span><em>本周 2 次</em></div><span class="sp"></span><span class="tag ok">已启用</span></div>
              <div class="ab-card"><span class="mk2" style="background:#B77A16">灵</span><div><b>灵感卡片</b><span>灵感 · 剧情点卡片生成</span><em>本周 6 次</em></div><span class="sp"></span><span class="tag ok">已启用</span></div>
              <div class="ab-card"><span class="mk2" style="background:#C4633F">金</span><div><b>金句收藏</b><span>灵感 · 亮点句子自动收藏</span><em>本周 4 次</em></div><span class="sp"></span><span class="tag ok">已启用</span></div>
              <div class="ab-card"><span class="mk2" style="background:#3A4A63">纲</span><div><b>大纲拆解</b><span>大纲 · 卷 / 章级拆解</span><em>本周 3 次</em></div><span class="sp"></span><span class="tag ok">已启用</span></div>
              <div class="ab-card"><span class="mk2" style="background:#2E6B63">钩</span><div><b>开篇钩子</b><span>章节 · 首句与开篇张力</span><em>本周 2 次</em></div><span class="sp"></span><span class="tag ok">已启用</span></div>
              <div class="ab-card"><span class="mk2" style="background:#5B4BD1">过</span><div><b>章节过渡</b><span>章节 · 衔接与转场设计</span><em>本周 1 次</em></div><span class="sp"></span><span class="tag ok">已启用</span></div>
            </div>
            <div class="grp-h"><b>技能市场</b><span>更多创作技能 · 一键安装即用</span></div>
            <div class="ab-grid">
              <div class="ab-card"><span class="mk2" style="background:#7C7262">标</span><div><b>标题生成</b><span>发布 · 高点击标题与备选库</span><em>未安装</em></div><span class="sp"></span><button class="btn sm" data-abinstall="标题生成">安装</button></div>
              <div class="ab-card"><span class="mk2" style="background:#B77A16">对</span><div><b>对话润色</b><span>章节 · 台词个性化与口语化</span><em>未安装</em></div><span class="sp"></span><button class="btn sm" data-abinstall="对话润色">安装</button></div>
              <div class="ab-card"><span class="mk2" style="background:#C4633F">情</span><div><b>情绪张力</b><span>章节 · 情感渲染与爆点</span><em>未安装</em></div><span class="sp"></span><button class="btn sm" data-abinstall="情绪张力">安装</button></div>
              <div class="ab-card"><span class="mk2" style="background:#3A4A63">节</span><div><b>节奏控制</b><span>章节 · 张弛节奏编排</span><em>未安装</em></div><span class="sp"></span><button class="btn sm" data-abinstall="节奏控制">安装</button></div>
              <div class="ab-card"><span class="mk2" style="background:#2E6B63">简</span><div><b>简介包装</b><span>发布 · 作品简介与卖点提炼</span><em>未安装</em></div><span class="sp"></span><button class="btn sm" data-abinstall="简介包装">安装</button></div>
              <div class="ab-card"><span class="mk2" style="background:#5B4BD1">连</span><div><b>连载规划</b><span>复盘 · 更新节奏与卷规划</span><em>未安装</em></div><span class="sp"></span><button class="btn sm" data-abinstall="连载规划">安装</button></div>
            </div>
          </div>

          <div class="ab-pane" id="ab-plugin" style="display:none">
            <div class="grp-h"><b>已启用插件</b><span>创作流水线上的扩展工具 · 随任务自动生效</span></div>
            <div class="ab-grid">
              <div class="ab-card"><span class="mk2" style="background:#2E6B63">灵</span><div><b>灵感卡片</b><span>生成与沉淀剧情灵感卡片，供任务引用</span><em>v1.4 · 本周 18 次</em></div><span class="sp"></span><span class="tag ok">已启用</span></div>
              <div class="ab-card"><span class="mk2" style="background:#C4633F">金</span><div><b>金句收藏</b><span>自动收藏亮点句子，汇入素材库</span><em>v1.2 · 本周 12 次</em></div><span class="sp"></span><span class="tag ok">已启用</span></div>
              <div class="ab-card"><span class="mk2" style="background:#3A4A63">数</span><div><b>数据统计</b><span>字数 / 进度 / 产出趋势仪表</span><em>v2.0 · 常驻</em></div><span class="sp"></span><span class="tag ok">已启用</span></div>
              <div class="ab-card"><span class="mk2" style="background:#5B4BD1">排</span><div><b>导出排版</b><span>一键导出 Word / Markdown / 排版稿</span><em>v1.3 · 本周 5 次</em></div><span class="sp"></span><span class="tag ok">已启用</span></div>
              <div class="ab-card"><span class="mk2" style="background:#B77A16">发</span><div><b>发布助手</b><span>投稿草稿箱：起点 / 番茄 / 晋江模板</span><em>v1.0 · 本周 2 次</em></div><span class="sp"></span><span class="tag ok">已启用</span></div>
              <div class="ab-card"><span class="mk2" style="background:#7C7262">图</span><div><b>配图生成</b><span>封面 / 章节配图，风格跟随文风</span><em>v1.1 · 本周 3 次</em></div><span class="sp"></span><span class="tag ok">已启用</span></div>
              <div class="ab-card"><span class="mk2" style="background:#C4633F">录</span><div><b>录音转写</b><span>口述灵感 / 会议纪要转文字</span><em>v1.0 · 本周 1 次</em></div><span class="sp"></span><span class="tag ok">已启用</span></div>
              <div class="ab-card"><span class="mk2" style="background:#3A4A63">读</span><div><b>读者反馈聚合</b><span>聚合平台评论 / 追读数据洞察</span><em>v0.9 · 本周 4 次</em></div><span class="sp"></span><span class="tag ok">已启用</span></div>
            </div>
          </div>

          <div class="ab-pane" id="ab-mcp" style="display:none">
            <div class="grp-h"><b>已接入 MCP 服务器</b><span>模型上下文协议：让智能体连接外部数据源与工具</span></div>
            <div class="ab-grid">
              <div class="ab-card"><span class="mk2" style="background:#2E6B63">库</span><div><b>本地素材库</b><span>文件系统 · 草稿 / 素材 / 参考资料目录</span><em>12 个工具 · 只读</em></div><span class="sp"></span><span class="tag ok">已连接</span></div>
              <div class="ab-card"><span class="mk2" style="background:#5B4BD1">库</span><div><b>创作数据库</b><span>Postgres · 章节 / 人物 / 伏笔结构化存取</span><em>8 个工具</em></div><span class="sp"></span><span class="tag ok">已连接</span></div>
              <div class="ab-card"><span class="mk2" style="background:#7C7262">网</span><div><b>网页搜索</b><span>HTTP · 素材检索与资料核实</span><em>3 个工具</em></div><span class="sp"></span><span class="tag neu">未启用</span></div>
            </div>
            <div class="grp-h"><b>添加 MCP 服务器</b><span>支持本地命令 / 远程 URL / SSE 三种方式</span></div>
            <button class="btn" id="mcp-add" data-toast="添加 MCP：选择类型（本地命令 / 远程 URL / SSE）并填写连接信息">＋ 添加 MCP 服务器</button>
          </div>
        </div>

'''
assert anchor in s
s = s.replace(anchor, ability_html + anchor, 1)

# ── 3. platTitles 加 ability ──
old_pt = "sched:['定时任务 · 平台级','平台级 · 支持项目级定时任务'],model:['模型管理','平台级 · 供应商 / Key / 调度链'],appearance:['外观','平台级 · 主题与阅读风格']};"
new_pt = "sched:['定时任务 · 平台级','平台级 · 支持项目级定时任务'],ability:['能力 · 平台级','平台级 · 技能 / 插件 / MCP'],model:['模型管理','平台级 · 供应商 / Key / 调度链'],appearance:['外观','平台级 · 主题与阅读风格']};"
assert old_pt in s
s = s.replace(old_pt, new_pt, 1)

# ── 4. CSS ──
css_anchor = '/* ── 模型设置（ZCode 风格） ── */'
css_block = '''/* ── 能力视图（技能 / 插件 / MCP） ── */
.ab-tabs{display:flex;gap:2px;border-bottom:1px solid var(--line);margin-bottom:16px}
.ab-tab{padding:8px 16px;font-size:13px;color:var(--ink-2);border-bottom:2px solid transparent;cursor:pointer}
.ab-tab b{color:var(--accent)}
.ab-tab.on{color:var(--accent);font-weight:600;border-bottom-color:var(--accent)}
.ab-grid{display:grid;grid-template-columns:repeat(2,1fr);gap:8px;margin-bottom:18px}
.ab-card{border:1px solid var(--line);border-radius:10px;padding:11px 12px;display:flex;gap:10px;align-items:center;background:var(--panel-2)}
.ab-card b{font-size:13px;color:var(--ink)}
.ab-card div span{font-size:11.5px;color:var(--ink-2);display:block}
.ab-card em{font-size:10.5px;color:var(--ink-3);font-style:normal;display:block;margin-top:2px}
.ab-card .mk2{width:32px;height:32px;border-radius:7px;display:flex;align-items:center;justify-content:center;font-size:12px;color:#fff;flex:none}
/* ── 模型设置（ZCode 风格） ── */'''
assert css_anchor in s
s = s.replace(css_anchor, css_block, 1)

# ── 5. JS：能力 Tab 切换 / 安装 ──
js_anchor = '/* ── 模型设置 · 添加供应商弹窗 ── */'
js_block = '''/* ── 能力视图：Tab 切换 / 安装 ── */
document.querySelectorAll('.ab-tab').forEach(t=>t.onclick=()=>{
  document.querySelectorAll('.ab-tab').forEach(x=>x.classList.remove('on'));
  t.classList.add('on');
  document.querySelectorAll('.ab-pane').forEach(p=>p.style.display='none');
  document.getElementById('ab-'+t.dataset.pane).style.display='';
});
document.querySelectorAll('[data-abinstall]').forEach(b=>b.onclick=()=>{toast('已安装技能「'+b.dataset.abinstall+'」');b.textContent='已安装';b.disabled=true;});
document.getElementById('ab-add').onclick=()=>toast(document.getElementById('ab-add').dataset.toast);
document.getElementById('mcp-add').onclick=()=>toast(document.getElementById('mcp-add').dataset.toast);
/* ── 模型设置 · 添加供应商弹窗 ── */'''
assert js_anchor in s
s = s.replace(js_anchor, js_block, 1)

io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('ability (skill/plugin/mcp) done')
