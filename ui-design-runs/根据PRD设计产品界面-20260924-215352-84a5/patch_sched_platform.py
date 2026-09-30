# -*- coding: utf-8 -*-
import io
p = r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\console\index.html"
s = io.open(p, encoding='utf-8').read()

# ── 1. v-sched 平台级化重写 ──
vstart = '<div class="view" id="v-sched">'
vend = '        <!-- ══ 伙伴视图 ══ -->'
i0 = s.index(vstart)
i1 = s.index(vend)
new_sched = '''        <div class="view" id="v-sched">
          <div class="pt-top">
            <div><h2>定时任务 · 平台级</h2><span class="cnt">平台级定时任务中心：可创建平台级（全部项目生效）或项目级（按项目归属执行）定时任务</span></div>
            <span class="sp"></span>
            <button class="btn primary" id="s-new">＋ 创建定时任务</button>
          </div>
          <div class="kpis" style="grid-template-columns:repeat(4,1fr)">
            <div class="kpi"><div class="k">运行中</div><div class="v" style="font-size:24px"><span class="num">3</span><em>个</em></div><div class="foot"><span>平台级 1 · 项目级 2</span></div></div>
            <div class="kpi"><div class="k">今日触发</div><div class="v" style="font-size:24px"><span class="num">5</span><em>次</em></div><div class="foot"><span>全部项目合计</span></div></div>
            <div class="kpi"><div class="k">下次执行</div><div class="v" style="font-size:24px"><span class="num">21:00</span></div><div class="foot"><span>每周发布检查 · 萧远行传奇</span></div></div>
            <div class="kpi"><div class="k">覆盖项目</div><div class="v" style="font-size:24px"><span class="num">2</span><em>个</em></div><div class="foot"><span>平台级任务跨项目生效</span></div></div>
          </div>
          <div class="panel">
            <header><h2>定时任务列表</h2><span class="sp"></span><span class="cnt">所属项目 · 平台级任务对所有项目生效</span></header>
            <div class="schedlist">
              <div class="srow"><span class="ic"><svg viewBox="0 0 256 256" fill="currentColor"><path d="M128,24A104,104,0,1,0,232,128,104.11,104.11,0,0,0,128,24Zm0,192a88,88,0,1,1,88-88A88.1,88.1,0,0,1,128,216Zm64-88a8,8,0,0,1-8,8H128a8,8,0,0,1-8-8V72a8,8,0,0,1,16,0v48h48A8,8,0,0,1,192,128Z"/></svg></span>
                <span class="meta"><b>每周发布检查</b><span>章节 · 星期五 21:00 · DeepSeek-V3 · 快速</span></span>
                <span class="prjchip">萧远行传奇</span>
                <span class="nx">下次触发<b class="num">09-27 21:00</b></span>
                <span class="tag ok">运行中</span></div>
              <div class="srow"><span class="ic"><svg viewBox="0 0 256 256" fill="currentColor"><path d="M128,24A104,104,0,1,0,232,128,104.11,104.11,0,0,0,128,24Zm0,192a88,88,0,1,1,88-88A88.1,88.1,0,0,1,128,216Zm64-88a8,8,0,0,1-8,8H128a8,8,0,0,1-8-8V72a8,8,0,0,1,16,0v48h48A8,8,0,0,1,192,128Z"/></svg></span>
                <span class="meta"><b>每章自动审校</b><span>审校 · 章节完成后触发 · 自动调度 · 均衡</span></span>
                <span class="prjchip">萧远行传奇</span>
                <span class="nx">上次执行<b class="num">09-24 16:10</b></span>
                <span class="tag ok">运行中</span></div>
              <div class="srow"><span class="ic"><svg viewBox="0 0 256 256" fill="currentColor"><path d="M128,24A104,104,0,1,0,232,128,104.11,104.11,0,0,0,128,24Zm0,192a88,88,0,1,1,88-88A88.1,88.1,0,0,1,128,216Zm64-88a8,8,0,0,1-8,8H128a8,8,0,0,1-8-8V72a8,8,0,0,1,16,0v48h48A8,8,0,0,1,192,128Z"/></svg></span>
                <span class="meta"><b>灵感卡片日报</b><span>设定 · 每日 09:00 · Gemini-2.5 · 快速</span></span>
                <span class="prjchip plat">平台级</span>
                <span class="nx">下次触发<b class="num">09-25 09:00</b></span>
                <span class="tag warn">预算受限 · 降档</span></div>
              <div class="srow"><span class="ic"><svg viewBox="0 0 256 256" fill="currentColor"><path d="M128,24A104,104,0,1,0,232,128,104.11,104.11,0,0,0,128,24Zm0,192a88,88,0,1,1,88-88A88.1,88.1,0,0,1,128,216Zm64-88a8,8,0,0,1-8,8H128a8,8,0,0,1-8-8V72a8,8,0,0,1,16,0v48h48A8,8,0,0,1,192,128Z"/></svg></span>
                <span class="meta"><b>金句收藏周报</b><span>灵感 · 每周一 08:00 · 自动调度 · 快速</span></span>
                <span class="prjchip plat">平台级</span>
                <span class="nx">下次触发<b class="num">09-29 08:00</b></span>
                <span class="tag ok">运行中</span></div>
              <div class="srow"><span class="ic"><svg viewBox="0 0 256 256" fill="currentColor"><path d="M128,24A104,104,0,1,0,232,128,104.11,104.11,0,0,0,128,24Zm0,192a88,88,0,1,1,88-88A88.1,88.1,0,0,1,128,216Zm64-88a8,8,0,0,1-8,8H128a8,8,0,0,1-8-8V72a8,8,0,0,1,16,0v48h48A8,8,0,0,1,192,128Z"/></svg></span>
                <span class="meta"><b>完结归档检查</b><span>复盘 · 完结后自动停用 · 自动调度</span></span>
                <span class="prjchip">雾都来信</span>
                <span class="nx">状态<b class="num">已停用</b></span>
                <span class="tag neu">停用</span></div>
            </div>
          </div>
        </div>

'''
s = s[:i0] + new_sched + s[i1:]

# ── 2. 定时任务创建弹窗（插在 pmodal 之后）──
p_end = '    <button class="btn primary" id="psave">保存配置</button></div>\n</div>'
smodal = p_end + '''

<div class="modal" id="smodal">
  <h3 class="serif">创建定时任务</h3>
  <div class="sub">平台级任务对全部项目生效；项目级任务按归属项目执行。</div>
  <div class="frm">
    <div class="full"><label>所属项目</label>
      <select class="inp" id="s-project">
        <option>平台级（全部项目）</option><option>萧远行传奇（当前项目）</option><option>雾都来信</option>
      </select></div>
    <div class="full"><label>任务名称</label><input class="inp" id="s-name" placeholder="如：每周发布检查"></div>
    <div class="full"><label>执行频率</label>
      <div class="chips" id="s-freq">
        <span class="chip on">每日</span><span class="chip">每周</span><span class="chip">仅执行一次</span><span class="chip">自定义周期</span>
      </div></div>
    <div class="full"><label>负责伙伴（可选）</label>
      <select class="inp" id="s-partner">
        <option>自动调度</option><option>主笔 · 青鸾</option><option>设定 · 墨渊</option><option>审校 · 拾光</option><option>灵感 · 星尘</option>
      </select></div>
    <div class="full"><label class="chk"><input type="checkbox" id="s-en" checked>创建后立即启用</label></div>
  </div>
  <div class="acts"><button class="btn" data-close4>取消</button>
    <button class="btn primary" id="screate">创建定时任务</button></div>
</div>'''
assert p_end in s, 'pmodal anchor not found'
s = s.replace(p_end, smodal, 1)

# ── 3. CSS：prjchip + 平台级顶栏 ──
css_anchor = '/* ── 窄屏适配 ── */'
css_block = '''/* ── 定时任务平台级 ── */
.srow .prjchip{font-size:10.5px;color:var(--ink-2);border:1px solid var(--line);border-radius:4px;padding:1px 6px;background:var(--panel-2);flex:none}
.srow .prjchip.plat{color:var(--accent);border-color:var(--accent);background:var(--accent-soft)}
/* ── 平台级视图：隐藏项目级顶栏控件 ── */
body.plat .msel,body.plat [data-go]{display:none}
/* ── 窄屏适配 ── */'''
assert css_anchor in s
s = s.replace(css_anchor, css_block, 1)

# ── 4. JS：smodal + goView plat class ──
old_scrim = "scrim.onclick=()=>{openModal(false);openDModal(false);openPModal(false);};"
new_scrim = "scrim.onclick=()=>{openModal(false);openDModal(false);openPModal(false);openSModal(false);};"
assert old_scrim in s
s = s.replace(old_scrim, new_scrim, 1)

old_pt = "const platTitles={partners:['伙伴 · 平台级智能体库','平台级 · 归属平台 · 项目按需调用'],model:['模型管理','平台级 · 供应商 / Key / 调度链'],appearance:['外观','平台级 · 主题与阅读风格']};"
new_pt = "const platTitles={partners:['伙伴 · 平台级智能体库','平台级 · 归属平台 · 项目按需调用'],sched:['定时任务 · 平台级','平台级 · 支持项目级定时任务'],model:['模型管理','平台级 · 供应商 / Key / 调度链'],appearance:['外观','平台级 · 主题与阅读风格']};"
assert old_pt in s
s = s.replace(old_pt, new_pt, 1)

old_gv2 = "  if(platTitles[v]){hd.classList.add('plat');ht.textContent=platTitles[v][0];hs.textContent=platTitles[v][1];}"
new_gv2 = "  if(platTitles[v]){hd.classList.add('plat');ht.textContent=platTitles[v][0];hs.textContent=platTitles[v][1];document.body.classList.add('plat');}else{document.body.classList.remove('plat');}"
assert old_gv2 in s
s = s.replace(old_gv2, new_gv2, 1)

js_anchor = '/* ── 主题快捷切换（深浅一键，完整管理在设置 · 外观） ── */'
js_block = '''/* ── 定时任务创建弹窗（平台级 / 项目级） ── */
const smodal=document.getElementById('smodal');
function openSModal(on){scrim.classList.toggle('on',on);smodal.classList.toggle('on',on);}
document.querySelectorAll('[data-close4]').forEach(b=>b.onclick=()=>openSModal(false));
document.getElementById('s-new').onclick=()=>openSModal(true);
document.querySelectorAll('#s-freq .chip').forEach(ch=>ch.onclick=()=>{
  document.querySelectorAll('#s-freq .chip').forEach(x=>x.classList.remove('on'));
  ch.classList.add('on');
});
document.getElementById('screate').onclick=()=>{
  const prj=document.getElementById('s-project').value;
  const nm=document.getElementById('s-name').value||'定时任务';
  const partner=document.getElementById('s-partner').value;
  const list=document.querySelector('#v-sched .schedlist');
  const row=document.createElement('div');row.className='srow';
  row.innerHTML='<span class="ic"><svg viewBox="0 0 256 256" fill="currentColor"><path d="M128,24A104,104,0,1,0,232,128,104.11,104.11,0,0,0,128,24Zm0,192a88,88,0,1,1,88-88A88.1,88.1,0,0,1,128,216Zm64-88a8,8,0,0,1-8,8H128a8,8,0,0,1-8-8V72a8,8,0,0,1,16,0v48h48A8,8,0,0,1,192,128Z"/></svg></span><span class="meta"><b>'+nm.replace(/</g,'&lt;')+'</b><span>新建 · '+partner+'</span></span><span class="prjchip'+(prj.indexOf('平台级')>-1?' plat':'')+'">'+prj.replace(/</g,'&lt;')+'</span><span class="nx">状态<b class="num">已启用</b></span><span class="tag ok">运行中</span>';
  list.insertBefore(row,list.firstChild);
  openSModal(false);
  toast('已创建定时任务「'+nm+'」· '+prj);
};
/* ── 主题快捷切换（深浅一键，完整管理在设置 · 外观） ── */'''
assert js_anchor in s
s = s.replace(js_anchor, js_block, 1)

io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('sched platform + plat header done')
