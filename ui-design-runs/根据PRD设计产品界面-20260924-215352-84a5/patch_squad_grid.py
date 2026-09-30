# -*- coding: utf-8 -*-
import io, re
p = r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\console\index.html"
s = io.open(p, encoding='utf-8').read()

# ═══ 1. 任务表瘦身：删「模式档」「模型」两列（与任务 Tab 重复）═══
old_head = '<thead><tr><th style="width:26%">任务</th><th>负责伙伴</th><th>模式档</th><th>模型</th><th>状态</th><th style="width:13%">进度</th><th style="width:44px"></th></tr></thead>'
new_head = '<thead><tr><th style="width:34%">任务</th><th>负责伙伴</th><th>状态</th><th style="width:16%">进度</th><th style="width:44px"></th></tr></thead>'
assert old_head in s
s = s.replace(old_head, new_head, 1)

# 删每行的「模式档」「模型」td（匹配 <td><span class="tag ...">…</span></td><td>…模型…</td>）
# 第5章行
s = s.replace('<td><span class="tag ac">极致</span></td>\n                      <td>DeepSeek-R1</td>\n', '', 1)
# 章节标题润色行
s = s.replace('<td><span class="tag neu">快速</span></td>\n                      <td>自动调度</td>\n', '', 1)
# 第4章伏笔行
s = s.replace('<td><span class="tag neu">快速</span></td>\n                      <td>自动调度</td>\n', '', 1)

# ═══ 2. 创作小队卡：7 个单字色块 → 带头像+名字+角色的网格 ═══
old_squad = """            <div class="panel">
              <header><h2 class="serif">创作小队</h2><span class="sp"></span><span class="cnt">7 位伙伴 · 全员就绪</span></header>
              <div class="squad">
                <span class="av2" style="background:#176C6B" data-toast="主笔 · 青鸾：章节初稿与剧情主线">青<span class="stt" style="background:var(--up)"></span></span>
                <span class="av2" style="background:#2F2B26" data-toast="设定 · 墨渊：世界观与设定库">墨<span class="stt" style="background:var(--up)"></span></span>
                <span class="av2" style="background:#B77A16" data-toast="审校 · 拾光：全文审校与语病修复">拾<span class="stt" style="background:var(--up)"></span></span>
                <span class="av2" style="background:#C4633F" data-toast="文风 · 流萤：文风一致性检测">流<span class="stt" style="background:var(--up)"></span></span>
                <span class="av2" style="background:#4B4561" data-toast="伏笔 · 夜枭：伏笔与暗线">夜<span class="stt" style="background:var(--up)"></span></span>
                <span class="av2" style="background:#8A6FA0" data-toast="查重 · 白泽：内容查重">白<span class="stt" style="background:var(--up)"></span></span>
                <span class="av2" style="background:#5B7A99" data-toast="灵感 · 星尘：灵感与金句">星<span class="stt" style="background:var(--up)"></span></span>
                <span class="sp"></span>
                <button class="btn" data-go-view="ability">配置伙伴</button>
              </div>
            </div>"""
new_squad = """            <div class="panel">
              <header><h2 class="serif">创作小队</h2><span class="sp"></span><span class="cnt">7 位伙伴 · 全员就绪</span>
                <button class="btn sm" data-go-view="ability">配置伙伴</button></header>
              <div class="squad">
                <div class="sqitem" data-toast="主笔 · 青鸾：章节初稿与剧情主线"><span class="av2" style="background:#176C6B">青<span class="stt" style="background:var(--up)"></span></span><div class="sqmeta"><b>青鸾</b><span>主笔 · 章节初稿</span></div></div>
                <div class="sqitem" data-toast="设定 · 墨渊：世界观与设定库"><span class="av2" style="background:#2F2B26">墨<span class="stt" style="background:var(--up)"></span></span><div class="sqmeta"><b>墨渊</b><span>设定 · 世界观</span></div></div>
                <div class="sqitem" data-toast="审校 · 拾光：全文审校与语病修复"><span class="av2" style="background:#B77A16">拾<span class="stt" style="background:var(--up)"></span></span><div class="sqmeta"><b>拾光</b><span>审校 · 全文</span></div></div>
                <div class="sqitem" data-toast="文风 · 流萤：文风一致性检测"><span class="av2" style="background:#C4633F">流<span class="stt" style="background:var(--up)"></span></span><div class="sqmeta"><b>流萤</b><span>文风 · 一致性</span></div></div>
                <div class="sqitem" data-toast="伏笔 · 夜枭：伏笔与暗线"><span class="av2" style="background:#4B4561">夜<span class="stt" style="background:var(--up)"></span></span><div class="sqmeta"><b>夜枭</b><span>伏笔 · 暗线</span></div></div>
                <div class="sqitem" data-toast="查重 · 白泽：内容查重"><span class="av2" style="background:#8A6FA0">白<span class="stt" style="background:var(--up)"></span></span><div class="sqmeta"><b>白泽</b><span>查重 · 版权</span></div></div>
                <div class="sqitem" data-toast="灵感 · 星尘：灵感与金句"><span class="av2" style="background:#5B7A99">星<span class="stt" style="background:var(--up)"></span></span><div class="sqmeta"><b>星尘</b><span>灵感 · 金句</span></div></div>
              </div>
            </div>"""
assert old_squad in s
s = s.replace(old_squad, new_squad, 1)

# ═══ 3. CSS：squad 网格 + sqitem + pad 防溢出 ═══
old_css = """.resume{display:flex;flex-direction:column;gap:4px}
.res-line{font-size:13.5px;color:var(--ink-2);line-height:1.7}
.res-line b{color:var(--ink-1);font-weight:600}
.res-meta{font-size:11.5px;color:var(--ink-3)}
.tmore{display:flex;align-items:center;gap:10px;padding:10px 14px 4px}
.tmore .hint{font-size:11.5px;color:var(--ink-3)}
.squad{display:flex;align-items:center;gap:10px;padding:10px 2px}
.squad .av2{position:relative}"""
new_css = """.resume{display:flex;flex-direction:column;gap:4px}
.res-line{font-size:13.5px;color:var(--ink-2);line-height:1.7}
.res-line b{color:var(--ink-1);font-weight:600}
.res-meta{font-size:11.5px;color:var(--ink-3)}
.tmore{display:flex;align-items:center;gap:10px;padding:10px 14px 4px}
.tmore .hint{font-size:11.5px;color:var(--ink-3)}
.duo .panel .pad{overflow-x:auto}
.squad{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;padding:4px 2px}
@media (max-width:1280px){.squad{grid-template-columns:repeat(3,1fr)}}
@media (max-width:900px){.squad{grid-template-columns:repeat(2,1fr)}}
.sqitem{display:flex;align-items:center;gap:8px;padding:8px 10px;border:1px solid var(--line);border-radius:10px;cursor:pointer;min-width:0}
.sqitem:hover{background:var(--panel-2)}
.sqitem .av2{position:relative;flex:none}
.sqmeta{display:flex;flex-direction:column;gap:1px;min-width:0}
.sqmeta b{font-size:12.5px;color:var(--ink-1)}
.sqmeta span{font-size:11px;color:var(--ink-3);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}"""
assert old_css in s
s = s.replace(old_css, new_css, 1)

io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('squad & task table fixed')
