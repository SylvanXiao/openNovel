# -*- coding: utf-8 -*-
import io
p = r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\console\index.html"
s = io.open(p, encoding='utf-8').read()

vstart = '<div class="view" id="v-ability">'
vend = '        <!-- ══ 设置 · 外观视图 ══ -->'
i0 = s.index(vstart)
i1 = s.index(vend)
new_ab = '''        <div class="view" id="v-ability">
          <div class="pt-top">
            <div><h2>能力 · 平台级</h2><span class="cnt">技能 / 插件 / MCP 统一管理：伙伴与任务按需调用，扩展创作能力（含 GitHub 开源能力）</span></div>
            <span class="sp"></span>
            <button class="btn primary" id="ab-add" data-toast="能力市场：浏览并安装技能 / 插件 / MCP 服务器">＋ 浏览能力市场</button>
          </div>
          <div class="ab-tabs">
            <span class="ab-tab on" data-pane="skill">技能 <b>16</b></span>
            <span class="ab-tab" data-pane="plugin">插件 <b>8</b></span>
            <span class="ab-tab" data-pane="mcp">MCP <b>6</b></span>
          </div>

          <div class="ab-pane" id="ab-skill">
            <div class="grp-h"><b>已安装技能</b><span>创建任务时可选，限定智能体执行能力 · ★=GitHub 开源</span></div>
            <div class="ab-grid">
              <div class="ab-card"><span class="mk2" style="background:#C4633F">三</span><div><b>黄金三章打磨</b><span>章节 · 开篇三章节奏与钩子打磨</span><em>平台自研 · 本周 9 次</em></div><span class="sp"></span><span class="tag ok">已启用</span></div>
              <div class="ab-card"><span class="mk2" style="background:#B77A16">爽</span><div><b>爽点节奏</b><span>章节 · 爽点密度与情绪曲线控制</span><em>平台自研 · 本周 6 次</em></div><span class="sp"></span><span class="tag ok">已启用</span></div>
              <div class="ab-card"><span class="mk2" style="background:#2E6B63">世</span><div><b>世界观构建</b><span>设定 · 世界规则 / 力量体系设计</span><em>平台自研 · 本周 7 次</em></div><span class="sp"></span><span class="tag ok">已启用</span></div>
              <div class="ab-card"><span class="mk2" style="background:#3A4A63">人</span><div><b>人物卡生成</b><span>设定 · 角色档案 / 关系网</span><em>平台自研 · 本周 5 次</em></div><span class="sp"></span><span class="tag ok">已启用</span></div>
              <div class="ab-card"><span class="mk2" style="background:#5B4BD1">核</span><div><b>设定一致性核查</b><span>审校 · 前后设定矛盾扫描</span><em>平台自研 · 本周 5 次</em></div><span class="sp"></span><span class="tag ok">已启用</span></div>
              <div class="ab-card"><span class="mk2" style="background:#7C7262">逻</span><div><b>逻辑漏洞扫描</b><span>审校 · 剧情因果与逻辑校验</span><em>平台自研 · 本周 4 次</em></div><span class="sp"></span><span class="tag ok">已启用</span></div>
              <div class="ab-card"><span class="mk2" style="background:#C4633F">文</span><div><b>文风仿写</b><span>文风 · 风格迁移与仿写</span><em>平台自研 · 本周 4 次</em></div><span class="sp"></span><span class="tag ok">已启用</span></div>
              <div class="ab-card"><span class="mk2" style="background:#3A4A63">连</span><div><b>连贯性检查</b><span>文风 · 章节衔接与语感一致</span><em>平台自研 · 本周 3 次</em></div><span class="sp"></span><span class="tag ok">已启用</span></div>
              <div class="ab-card"><span class="mk2" style="background:#2E6B63">伏</span><div><b>伏笔管理</b><span>伏笔 · 埋设 / 回收清单</span><em>平台自研 · 本周 3 次</em></div><span class="sp"></span><span class="tag ok">已启用</span></div>
              <div class="ab-card"><span class="mk2" style="background:#5B4BD1">图</span><div><b>伏笔图谱</b><span>伏笔 · 关联可视化图谱</span><em>平台自研 · 本周 2 次</em></div><span class="sp"></span><span class="tag ok">已启用</span></div>
              <div class="ab-card"><span class="mk2" style="background:#7C7262">查</span><div><b>查重扫描</b><span>审校 · 内容去重与雷同检测</span><em>平台自研 · 本周 2 次</em></div><span class="sp"></span><span class="tag ok">已启用</span></div>
              <div class="ab-card"><span class="mk2" style="background:#B77A16">灵</span><div><b>灵感卡片</b><span>灵感 · 剧情点卡片生成</span><em>平台自研 · 本周 6 次</em></div><span class="sp"></span><span class="tag ok">已启用</span></div>
              <div class="ab-card"><span class="mk2" style="background:#C4633F">续</span><div><b>网文续写</b><span>章节 · 开头+设定自动续写生成</span><em>GitHub · AI-Writer（BlinkDL）· 3.6K★ · 本周 8 次</em></div><span class="sp"></span><span class="tag ok">已启用</span></div>
              <div class="ab-card"><span class="mk2" style="background:#2E6B63">结</span><div><b>结构化创作</b><span>流程 · 选题到成稿的结构化创作支撑</span><em>GitHub · MuMuAINovel · 本周 5 次</em></div><span class="sp"></span><span class="tag ok">已启用</span></div>
              <div class="ab-card"><span class="mk2" style="background:#5B4BD1">协</span><div><b>多智能体写作</b><span>流程 · 8 Agent 接力：设定→大纲→章节→归档</span><em>GitHub · awesome-novel-skill · 本周 4 次</em></div><span class="sp"></span><span class="tag ok">已启用</span></div>
              <div class="ab-card"><span class="mk2" style="background:#3A4A63">忆</span><div><b>角色记忆保持</b><span>创作 · 持久角色记忆与情感质量保证</span><em>GitHub · NARINTEL · 本周 3 次</em></div><span class="sp"></span><span class="tag ok">已启用</span></div>
            </div>
            <div class="grp-h"><b>技能市场</b><span>更多创作技能 · 一键安装即用</span></div>
            <div class="ab-grid">
              <div class="ab-card"><span class="mk2" style="background:#C4633F">叙</span><div><b>叙事引擎</b><span>流程 · 规划→编排→写作→审计→修订全链路，33 维质检</span><em>GitHub · InkOS · 未安装</em></div><span class="sp"></span><button class="btn sm" data-abinstall="叙事引擎（InkOS）">安装</button></div>
              <div class="ab-card"><span class="mk2" style="background:#2E6B63">书</span><div><b>书籍规划与润色</b><span>大纲 · 作者主导：规划→草稿→打磨模板</span><em>GitHub · Grimoire · 未安装</em></div><span class="sp"></span><button class="btn sm" data-abinstall="书籍规划与润色（Grimoire）">安装</button></div>
              <div class="ab-card"><span class="mk2" style="background:#B77A16">批</span><div><b>批量续写</b><span>章节 · 批量生成与续写多种题材</span><em>GitHub · BatchScribe · 未安装</em></div><span class="sp"></span><button class="btn sm" data-abinstall="批量续写（BatchScribe）">安装</button></div>
              <div class="ab-card"><span class="mk2" style="background:#7C7262">标</span><div><b>标题生成</b><span>发布 · 高点击标题与备选库</span><em>平台自研 · 未安装</em></div><span class="sp"></span><button class="btn sm" data-abinstall="标题生成">安装</button></div>
              <div class="ab-card"><span class="mk2" style="background:#5B4BD1">对</span><div><b>对话润色</b><span>章节 · 台词个性化与口语化</span><em>平台自研 · 未安装</em></div><span class="sp"></span><button class="btn sm" data-abinstall="对话润色">安装</button></div>
              <div class="ab-card"><span class="mk2" style="background:#3A4A63">情</span><div><b>情绪张力</b><span>章节 · 情感渲染与爆点</span><em>平台自研 · 未安装</em></div><span class="sp"></span><button class="btn sm" data-abinstall="情绪张力">安装</button></div>
            </div>
          </div>

          <div class="ab-pane" id="ab-plugin" style="display:none">
            <div class="grp-h"><b>已启用插件</b><span>创作流水线上的扩展工具 · ★=GitHub 开源</span></div>
            <div class="ab-grid">
              <div class="ab-card"><span class="mk2" style="background:#2E6B63">灵</span><div><b>灵感卡片</b><span>生成与沉淀剧情灵感卡片，供任务引用</span><em>平台自研 v1.4 · 本周 18 次</em></div><span class="sp"></span><span class="tag ok">已启用</span></div>
              <div class="ab-card"><span class="mk2" style="background:#C4633F">金</span><div><b>金句收藏</b><span>自动收藏亮点句子，汇入素材库</span><em>平台自研 v1.2 · 本周 12 次</em></div><span class="sp"></span><span class="tag ok">已启用</span></div>
              <div class="ab-card"><span class="mk2" style="background:#3A4A63">数</span><div><b>数据统计</b><span>字数 / 进度 / 产出趋势仪表</span><em>平台自研 v2.0 · 常驻</em></div><span class="sp"></span><span class="tag ok">已启用</span></div>
              <div class="ab-card"><span class="mk2" style="background:#5B4BD1">排</span><div><b>导出排版</b><span>一键导出 Word / Markdown / 排版稿</span><em>平台自研 v1.3 · 本周 5 次</em></div><span class="sp"></span><span class="tag ok">已启用</span></div>
              <div class="ab-card"><span class="mk2" style="background:#B77A16">拼</span><div><b>语法拼写检查</b><span>审校 · 实时拼写与语法分析（本地运行）</span><em>GitHub · harper（Automattic）· 本周 9 次</em></div><span class="sp"></span><span class="tag ok">已启用</span></div>
              <div class="ab-card"><span class="mk2" style="background:#2E6B63">校</span><div><b>中英混排校正</b><span>审校 · CJK 空格 / 标点 / 排版规范自动校正</span><em>GitHub · autocorrect（Rust）· 本周 7 次</em></div><span class="sp"></span><span class="tag ok">已启用</span></div>
              <div class="ab-card"><span class="mk2" style="background:#C4633F">风</span><div><b>行文风格检查</b><span>审校 · 被动语态 / 赘词 / 复杂句检测</span><em>GitHub · write-good · 本周 4 次</em></div><span class="sp"></span><span class="tag ok">已启用</span></div>
              <div class="ab-card"><span class="mk2" style="background:#7C7262">规</span><div><b>Markdown 规范校验</b><span>排版 · Markdown lint 与格式统一</span><em>GitHub · markdownlint · 本周 3 次</em></div><span class="sp"></span><span class="tag ok">已启用</span></div>
            </div>
          </div>

          <div class="ab-pane" id="ab-mcp" style="display:none">
            <div class="grp-h"><b>已接入 MCP 服务器</b><span>模型上下文协议：让智能体连接外部数据源与工具 · 均来自 MCP 官方与社区</span></div>
            <div class="ab-grid">
              <div class="ab-card"><span class="mk2" style="background:#2E6B63">库</span><div><b>本地素材库</b><span>文件系统 · 草稿 / 素材 / 参考资料目录安全读写</span><em>MCP 官方 · filesystem · 12 工具</em></div><span class="sp"></span><span class="tag ok">已连接</span></div>
              <div class="ab-card"><span class="mk2" style="background:#5B4BD1">忆</span><div><b>创作记忆</b><span>知识图谱 · 角色 / 设定 / 伏笔持久记忆</span><em>MCP 官方 · memory · 9 工具</em></div><span class="sp"></span><span class="tag ok">已连接</span></div>
              <div class="ab-card"><span class="mk2" style="background:#3A4A63">搜</span><div><b>资料检索</b><span>网页 · 内容抓取与转换，素材调研</span><em>MCP 官方 · fetch · 4 工具</em></div><span class="sp"></span><span class="tag ok">已连接</span></div>
              <div class="ab-card"><span class="mk2" style="background:#7C7262">版</span><div><b>版本管理</b><span>Git · 章节版本历史 / 分支与回滚</span><em>MCP 官方 · git · 11 工具</em></div><span class="sp"></span><span class="tag ok">已连接</span></div>
              <div class="ab-card"><span class="mk2" style="background:#B77A16">推</span><div><b>深度推演</b><span>推理 · 剧情走向逐步推演与规划</span><em>MCP 官方 · sequential-thinking · 1 工具</em></div><span class="sp"></span><span class="tag ok">已连接</span></div>
              <div class="ab-card"><span class="mk2" style="background:#C4633F">库</span><div><b>创作数据库</b><span>Postgres · 章节 / 人物 / 伏笔结构化存取</span><em>自建 · 8 工具</em></div><span class="sp"></span><span class="tag neu">未启用</span></div>
            </div>
            <div class="grp-h"><b>添加 MCP 服务器</b><span>支持本地命令 / 远程 URL / SSE 三种方式 · 可搜索 MCP 官方目录</span></div>
            <button class="btn" id="mcp-add" data-toast="添加 MCP：选择类型（本地命令 / 远程 URL / SSE）并填写连接信息">＋ 添加 MCP 服务器</button>
          </div>
        </div>

'''
s = s[:i0] + new_ab + s[i1:]

# Tab 计数更新（插件 8→8 不变，MCP 3→6）
old_tab = '<span class="ab-tab" data-pane="mcp">MCP <b>3</b></span>'
new_tab = '<span class="ab-tab" data-pane="mcp">MCP <b>6</b></span>'
assert old_tab in s
s = s.replace(old_tab, new_tab, 1)

io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('ability with real github sources done')
