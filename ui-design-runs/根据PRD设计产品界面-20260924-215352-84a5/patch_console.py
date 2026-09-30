# -*- coding: utf-8 -*-
"""OpenNovel 原型改造：五视图 → 四视图 + 设置模块（模型管理/外观/通用）+ 暗场主题快捷切换"""
import io, re, sys

P = r'C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\console\index.html'
s = io.open(P, encoding='utf-8').read()
orig = s
cnt = {}

def rep(old, new, tag):
    global s
    n = s.count(old)
    s = s.replace(old, new)
    cnt[tag] = n

# ── A. 侧栏：团队与模型 → 团队 + 设置群 ──
rep('<div class="grp">团队与模型</div>', '<div class="grp">团队</div>', 'A1_grp')

model_a_old = ('<a href="#" data-go-view="model"><svg class="ic ic-cpu" viewBox="0 0 256 256" fill="currentColor">'
  '<path d="M152,96H104a8,8,0,0,0-8,8v48a8,8,0,0,0,8,8h48a8,8,0,0,0,8-8V104A8,8,0,0,0,152,96Zm-8,48H112V112h32Zm88,0H216V112h16a8,8,0,0,0,0-16H216V56a16,16,0,0,0-16-16H160V24a8,8,0,0,0-16,0V40H112V24a8,8,0,0,0-16,0V40H56A16,16,0,0,0,40,56V96H24a8,8,0,0,0,0,16H40v32H24a8,8,0,0,0,0,16H40v40a16,16,0,0,0,16,16H96v16a8,8,0,0,0,16,0V216h32v16a8,8,0,0,0,16,0V216h40a16,16,0,0,0,16-16V160h16a8,8,0,0,0,0-16Zm-32,56H56V56H200v95.87s0,.09,0,.13,0,.09,0,.13V200Z"/></svg>'
  '<span>模型配置</span><span class="badge" style="background:var(--up)">调度</span></a>')
model_a_new = ('<div class="grp">设置</div>\n'
  '<a href="#" data-go-view="model"><svg class="ic ic-cpu" viewBox="0 0 256 256" fill="currentColor">'
  '<path d="M152,96H104a8,8,0,0,0-8,8v48a8,8,0,0,0,8,8h48a8,8,0,0,0,8-8V104A8,8,0,0,0,152,96Zm-8,48H112V112h32Zm88,0H216V112h16a8,8,0,0,0,0-16H216V56a16,16,0,0,0-16-16H160V24a8,8,0,0,0-16,0V40H112V24a8,8,0,0,0-16,0V40H56A16,16,0,0,0,40,56V96H24a8,8,0,0,0,0,16H40v32H24a8,8,0,0,0,0,16H40v40a16,16,0,0,0,16,16H96v16a8,8,0,0,0,16,0V216h32v16a8,8,0,0,0,16,0V216h40a16,16,0,0,0,16-16V160h16a8,8,0,0,0,0-16Zm-32,56H56V56H200v95.87s0,.09,0,.13,0,.09,0,.13V200Z"/></svg>'
  '<span>模型管理</span><span class="badge" style="background:var(--up)">调度</span></a>\n'
  '<a href="#" data-go-view="appearance"><span style="font-weight:700;font-size:15px;width:17px;text-align:center;flex:none">Aa</span><span>外观</span></a>\n'
  '<a href="#" data-toast="通用：账号、快捷键、数据与隐私"><span style="font-weight:700;font-size:15px;width:17px;text-align:center;flex:none;letter-spacing:0">•••</span><span>通用</span></a>')
rep(model_a_old, model_a_new, 'A2_settings')

# ── B. 删除 Tab「模型配置」──
s2, n = re.subn(r'\n      <button data-v="model"><svg class="ic ic-cpu"[\s\S]*?模型配置</button>', '', s)
s, cnt['B_tab_del'] = s2, n

# ── C. 顶栏：主题快捷按钮 ──
theme_btn = ('<button class="iconbtn" id="themeBtn" title="切换深浅主题">'
  '<svg class="ic" viewBox="0 0 256 256" fill="currentColor">'
  '<path d="M233.54,142.23a8,8,0,0,0-8-2A88.08,88.08,0,0,1,115.79,30.45a8,8,0,0,0-10.06-9.8A104.08,104.08,0,0,0,24,128a104,104,0,0,0,208,0A104.2,104.2,0,0,0,233.54,142.23ZM128,216a88,88,0,0,1-85.23-66.43,104.13,104.13,0,0,0,143.66-143.66A88.08,88.08,0,0,1,128,216Z"/></svg></button>\n')
rep('      <button class="iconbtn" data-toast="暂无新通知">', theme_btn + '      <button class="iconbtn" data-toast="暂无新通知">', 'C_theme_btn')

# ── D. CSS：暗场变量 + 设置子页样式 ──
dark_css = '''
/* 暗场主题：变量整体覆盖 */
body.dark{--page:#171512;--bg:#201D18;--panel-2:#2B2721;--border:rgba(244,237,222,.10);
 --ink-1:#F2EDE1;--ink-2:#CCC4B5;--ink-3:#948B7B;
 --accent:#3FA8A5;--accent-soft:rgba(63,168,165,.15);--glow:rgba(63,168,165,.30);--on-accent:#0E1B1A;
 --up:#4CBF9A;--up-ink:#A6E8D2;--down:#E07286;--down-ink:#F0A9B6;--warn:#D99A3D;--warn-ink:#E8B763;
 --sh-card:0 1px 2px rgba(0,0,0,.45),0 8px 20px -8px rgba(0,0,0,.5),0 24px 56px -28px rgba(0,0,0,.55);
 --sh-float:0 2px 6px rgba(0,0,0,.5),0 16px 36px -12px rgba(0,0,0,.6),0 40px 90px -36px rgba(0,0,0,.65);}
/* 设置子页：面包屑 + 主题库 */
.crumb{display:flex;align-items:center;gap:8px;font-size:12px;color:var(--ink-3);margin-bottom:18px}
.crumb b{color:var(--ink-1)}
.setsec{background:var(--bg);border:1px solid var(--border);border-radius:var(--r-shell);padding:22px;margin-bottom:18px}
.setsec h3{font-size:15px;color:var(--ink-1);margin-bottom:4px}
.setsec .desc{font-size:12px;color:var(--ink-3);margin-bottom:16px}
.theme-grid{display:grid;grid-template-columns:repeat(3,1fr);gap:14px}
.tcard{border:1px solid var(--border);border-radius:var(--r-card);padding:14px;cursor:pointer;display:flex;flex-direction:column;gap:8px;background:var(--bg)}
.tcard.on{border-color:var(--accent);box-shadow:0 0 0 1px var(--accent)}
.tcard .pre{height:60px;border-radius:var(--r-ctl);border:1px solid var(--border)}
.tcard b{font-size:13.5px;color:var(--ink-1)}
.tcard span{font-size:11.5px;color:var(--ink-3)}
.swatch-row{display:flex;gap:12px;align-items:center}
.swatch{width:26px;height:26px;border-radius:50%;cursor:pointer;border:2px solid transparent;box-shadow:inset 0 0 0 1px rgba(0,0,0,.12)}
.swatch.on{border-color:var(--ink-1)}
'''
rep('\n</style>', dark_css + '\n</style>', 'D_css')

# ── E. 设置 · 外观视图 ──
appearance_view = '''
        <!-- ══ 设置 · 外观视图 ══ -->
        <div class="view" id="v-appearance">
          <div class="crumb"><span>设置</span><span>›</span><b>外观</b></div>
          <div class="setsec">
            <h3>主题</h3><div class="desc">亮场为默认设计基准；切换即时生效，顶栏快捷按钮只做深浅一键。</div>
            <div class="theme-grid">
              <div class="tcard on" data-toast="亮场（当前）：暖纸编辑部，默认基准"><div class="pre" style="background:linear-gradient(135deg,#FFFDF8 55%,#F3F0E8 55%)"></div><b>亮场 · 暖纸</b><span>默认 · 长时间创作</span></div>
              <div class="tcard" data-toast="暗场：低光护眼，青墨提亮"><div class="pre" style="background:linear-gradient(135deg,#201D18 55%,#171512 55%)"></div><b>暗场 · 夜书房</b><span>低光 · 护眼</span></div>
              <div class="tcard" data-toast="跟随系统：按系统外观自动切换"><div class="pre" style="background:linear-gradient(135deg,#FFFDF8 50%,#201D18 50%)"></div><b>跟随系统</b><span>自动适配</span></div>
            </div>
          </div>
          <div class="setsec">
            <h3>历史主题</h3><div class="desc">早期四主题保留，可在不同创作状态下切换。</div>
            <div class="theme-grid" style="grid-template-columns:repeat(4,1fr)">
              <div class="tcard" data-toast="书卷：衬线纸质风"><div class="pre" style="background:linear-gradient(135deg,#F6F1E3 55%,#E9E0CC 55%)"></div><b>书卷</b><span>纸质风</span></div>
              <div class="tcard" data-toast="暗夜：纯暗低饱和"><div class="pre" style="background:linear-gradient(135deg,#1C1B1A 55%,#121110 55%)"></div><b>暗夜</b><span>低饱和</span></div>
              <div class="tcard" data-toast="赛博：霓虹青紫"><div class="pre" style="background:linear-gradient(135deg,#0E1424 55%,#1A1030 55%)"></div><b>赛博</b><span>霓虹青紫</span></div>
              <div class="tcard" data-toast="极简：白底细线"><div class="pre" style="background:linear-gradient(135deg,#FFFFFF 55%,#F4F4F2 55%)"></div><b>极简</b><span>白底细线</span></div>
            </div>
          </div>
          <div class="setsec">
            <h3>强调色</h3><div class="desc">品牌与状态色，全文一致。</div>
            <div class="swatch-row">
              <span class="swatch on" style="background:#176C6B" data-toast="青墨（当前）：编辑部绿墨水"></span>
              <span class="swatch" style="background:#C4633F" data-toast="陶土：灵感与次要序列"></span>
              <span class="swatch" style="background:#4B4561" data-toast="靛夜：沉稳推理"></span>
              <span class="swatch" style="background:#B4485E" data-toast="绛红：高对比强调"></span>
            </div>
          </div>
          <div class="setsec">
            <h3>字号</h3><div class="desc">界面字号整体缩放，KPI 与正文同步。</div>
            <div class="seg"><span>小</span><span class="on">中</span><span>大</span></div>
          </div>
        </div>
      </section>'''
rep('        </div>\n      </section>', appearance_view, 'E_appearance_view')

# ── F. JS ──
# F1 goView 侧栏高亮
rep("function goView(v){\n  document.querySelectorAll('#tabs button').forEach(b=>b.classList.toggle('on',b.dataset.v===v));",
    "function goView(v){\n  document.querySelectorAll('#tabs button').forEach(b=>b.classList.toggle('on',b.dataset.v===v));\n  document.querySelectorAll('.side a[data-go-view]').forEach(a=>a.classList.toggle('on',a.dataset.goView===v));",
    'F1_goView')
# F2 主题切换 + tcard/swatch 交互
interact_js = '''
/* ── 主题快捷切换（深浅一键，完整管理在设置 · 外观） ── */
document.getElementById('themeBtn').onclick=()=>{
  document.body.classList.toggle('dark');
  toast(document.body.classList.contains('dark')?'已切换到暗场 · 完整管理在 设置 → 外观':'已切换回亮场');};
/* ── 设置 · 外观：主题卡 / 色板选择 ── */
document.querySelectorAll('.tcard').forEach(t=>t.onclick=()=>{
  document.querySelectorAll('.tcard').forEach(x=>x.classList.remove('on'));
  t.classList.add('on');});
document.querySelectorAll('.swatch').forEach(w=>w.onclick=()=>{
  document.querySelectorAll('.swatch').forEach(x=>x.classList.remove('on'));
  w.classList.add('on');});
'''
rep('/* ── 模型选择下拉 ── */', interact_js + '/* ── 模型选择下拉 ── */', 'F2_interact')
# F3 __UI_CAPTURE__：model 标注 + appearance
rep("{id:'model',   label:'模型配置视图', go:async()=>goView('model')},",
    "{id:'model',   label:'设置 · 模型管理', go:async()=>goView('model')},\n    {id:'appearance',label:'设置 · 外观', go:async()=>goView('appearance')},",
    'F3_capture')

io.open(P, 'w', encoding='utf-8', newline='').write(s)
print('OK, changed bytes:', len(orig), '->', len(s))
for k, v in cnt.items():
    print(f'{k}: {v}')
