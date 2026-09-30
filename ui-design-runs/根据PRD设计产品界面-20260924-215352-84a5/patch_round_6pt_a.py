# -*- coding: utf-8 -*-
import io
p = r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\console\index.html"
s = io.open(p, encoding='utf-8').read()

# ═══ 1. 顶栏删除自动调度（msel 块）═══
old_msel = """      <span class="sp"></span>
      <div class="msel" id="msel">
        <button class="mbtn" id="mbtn"><i></i><span id="mcur">自动调度</span><svg class="ic" width="12" height="12" viewBox="0 0 256 256" fill="currentColor"><path d="M213.66,101.66a8,8,0,0,1-11.32,0L128,27.31,53.66,101.66a8,8,0,0,1-11.32-11.32l80-80a8,8,0,0,1,11.32,0l80,80A8,8,0,0,1,213.66,101.66Zm0,53.32-80,80a8,8,0,0,1-11.32,0l-80-80a8,8,0,0,1,11.32-11.32L128,228.69l74.34-74.35a8,8,0,0,1,11.32,11.32Z"/></svg></button>
        <div class="menu" id="mmenu">
          <div class="hd">当前模型 · 项目级覆盖</div>
          <div class="mi on" data-m="自动调度"><i style="background:var(--up)"></i>自动调度<small>按优先级链</small></div>
          <div class="mi" data-m="DeepSeek-V3"><i style="background:#2E6B63"></i>DeepSeek-V3<small>快速</small></div>
          <div class="mi" data-m="DeepSeek-R1"><i style="background:#2E6B63"></i>DeepSeek-R1<small>极致</small></div>
          <div class="mi" data-m="GPT-4o"><i style="background:#3A4A63"></i>GPT-4o<small>均衡</small></div>
          <div class="mi" data-m="Gemini-2.5 Flash"><i style="background:#5B4BD1"></i>Gemini-2.5 Flash<small>快速</small></div>
        </div>
      </div>
    </header>"""
new_msel = """      <span class="sp"></span>
    </header>"""
assert old_msel in s
s = s.replace(old_msel, new_msel, 1)

# 删除 msel JS 绑定
old_mjs = """/* ── 模型选择下拉 ── */
const msel=document.getElementById('msel');
document.getElementById('mbtn').onclick=()=>document.getElementById('mmenu').classList.toggle('on');
document.addEventListener('click',e=>{if(!msel.contains(e.target))
  document.getElementById('mmenu').classList.remove('on');});
document.querySelectorAll('#mmenu .mi').forEach(mi=>mi.onclick=()=>{
  document.querySelectorAll('#mmenu .mi').forEach(x=>x.classList.remove('on'));
  mi.classList.add('on');
  document.getElementById('mcur').textContent=mi.dataset.m;
  document.getElementById('mmenu').classList.remove('on');
  toast('项目级覆盖已切换：'+mi.dataset.m);});
"""
assert old_mjs in s
s = s.replace(old_mjs, '', 1)

# platform 隐藏 CSS 清理（msel/#new 已删）
old_plat_css = 'body.plat .msel,body.plat #tabs,body.plat #new{display:none}'
new_plat_css = 'body.plat #tabs{display:none}'
assert old_plat_css in s
s = s.replace(old_plat_css, new_plat_css, 1)

# ═══ 2. 我的项目按钮合并：⇧＋ → ⋯ 菜单 ═══
old_grp = '    <div class="grp row"><span>我的项目</span><span class="sp"></span><button class="grp-plus" data-toast="导入项目：从 OpenNovel 数据 / Markdown / 文档迁移项目与章节" title="导入项目">⇧</button><button class="grp-plus" data-toast="新建项目：选择空白稿本或导入大纲" title="新建项目">＋</button></div>'
new_grp = '''    <div class="grp row"><span>我的项目</span><span class="sp"></span><button class="grp-plus" id="prjMoreBtn" title="项目操作">⋯</button>
      <div class="prj-more-menu" id="prjMoreMenu">
        <div class="mi" data-pm="import">导入项目</div>
        <div class="mi" data-pm="new">新建项目</div>
        <div class="mi" data-pm="recycle">回收站</div>
      </div></div>'''
assert old_grp in s
s = s.replace(old_grp, new_grp, 1)

# ═══ 3. 项目右键菜单：层级提升 + 删除确认（回收站）═══
old_pjcss = '.pj-menu{position:fixed;z-index:60;min-width:132px;'
new_pjcss = '.pj-menu{position:fixed;z-index:130;min-width:132px;'
assert old_pjcss in s
s = s.replace(old_pjcss, new_pjcss, 1)

# 项目菜单删除逻辑改造（确认弹窗 + 回收站）
old_pjjs = """pjMenu.querySelectorAll('.mi').forEach(mi=>mi.addEventListener('click',()=>{
  const nm=pjMenu.dataset.prj||'项目';
  const act=mi.dataset.act;
  toast(act==='rename'?'重命名「'+nm+'」：输入新名称（演示）':act==='archive'?'已归档「'+nm+'」':act==='del'?'删除「'+nm+'」需二次确认（演示）':'未知操作');
  pjMenu.classList.remove('on');
}));"""
new_pjjs = """const delDlg=document.getElementById('delDlg');
function openDelModal(on){document.getElementById('scrim').classList.toggle('on',on);delDlg.classList.toggle('on',on);}
document.querySelectorAll('[data-close7]').forEach(b=>b.onclick=()=>openDelModal(false));
pjMenu.querySelectorAll('.mi').forEach(mi=>mi.addEventListener('click',()=>{
  const nm=pjMenu.dataset.prj||'项目';
  const act=mi.dataset.act;
  pjMenu.classList.remove('on');
  if(act==='del'){
    document.getElementById('delName').textContent=nm;
    openDelModal(true);return;
  }
  toast(act==='rename'?'重命名「'+nm+'」：输入新名称（演示）':act==='archive'?'已归档「'+nm+'」，可移至回收站恢复':'未知操作');
}));
document.getElementById('delOk').addEventListener('click',()=>{
  const idx=pjMenu.dataset.idx;
  const el=document.querySelector('.side .prj[data-prj="'+idx+'"]');
  if(el){el.remove();toast('「'+pjMenu.dataset.prj+'」已移入回收站 · 90 天后自动清空，可随时恢复');}
  else{toast('已移入回收站 · 90 天后自动清空');}
  openDelModal(false);
});"""
assert old_pjjs in s
s = s.replace(old_pjjs, new_pjjs, 1)

# 项目菜单打开时记录 idx（供删除定位）
old_open = """  pjMenu.dataset.prj=nm;
  const r=prj.getBoundingClientRect();
  pjMenu.style.top=(r.bottom+4)+'px';
  pjMenu.style.left=Math.max(8,Math.round(r.right-136))+'px';
  pjMenu.classList.add('on');"""
new_open = """  pjMenu.dataset.prj=nm;
  pjMenu.dataset.idx=prj.dataset.prj;
  const r=prj.getBoundingClientRect();
  pjMenu.style.top=(r.bottom+4)+'px';
  pjMenu.style.left=Math.max(8,Math.round(r.right-136))+'px';
  pjMenu.classList.add('on');"""
assert old_open in s
s = s.replace(old_open, new_open, 1)

# 删除确认弹窗（插在 smodal 前）
old_modal_anchor = '<div class="modal" id="smodal">'
del_dlg = """<div class="modal" id="delDlg">
  <h3 class="serif">删除项目</h3>
  <div class="sub">删除「<b id="delName">萧远行传奇</b>」后将移入<b>回收站</b>，保留 90 天可恢复；90 天后回收站自动清空，不可找回。</div>
  <div class="acts"><button class="btn" data-close7>取消</button>
    <button class="btn danger" id="delOk">移入回收站</button></div>
</div>

<div class="modal" id="smodal">"""
assert old_modal_anchor in s
s = s.replace(old_modal_anchor, del_dlg, 1)

# ═══ 4. 顶栏删除「伙伴」Tab ═══
old_ptab = '      <button data-v="partners"><svg class="ic ic-users"'
# 找到伙伴 tab 完整行：以 </button> 结束
import re
m = re.search(r'      <button data-v="partners">.*?</button>\n', s, re.S)
assert m
s = s.replace(m.group(0), '', 1)

# ═══ 5. 新增「小说内容」Tab（插在 任务 与 对话 之间）═══
old_dtab = '      <button data-v="dialog"><svg class="ic ic-chat-text"'
new_dtab = '''      <button data-v="novel"><svg class="ic ic-book-open" viewBox="0 0 256 256" fill="currentColor"><path d="M224,48a32,32,0,0,0-32-32H80A40,40,0,0,0,40,56V224a8,8,0,0,0,13.66,5.66L80,203.31l26.34,26.34A8,8,0,0,0,120,224V72a24,24,0,0,1,24-24h48a16,16,0,0,1,16,16v48a8,8,0,0,0,16,0ZM56,200.69V56A24,24,0,0,1,80,32h86.44A31.9,31.9,0,0,0,160,48v0H96a8,8,0,0,0-8,8v97.69L56,200.69ZM224,122.09a8,8,0,0,1-16,0V64a16,16,0,0,0-16-16H136a8,8,0,0,0-8,8v84.69l26.34-26.35a8,8,0,0,1,11.32,0L176,120.69V96a8,8,0,0,1,16,0v32a8,8,0,0,0,2.34,5.66l8,8Z"/></svg>小说内容</button>
      <button data-v="dialog"><svg class="ic ic-chat-text"'''
assert old_dtab in s
s = s.replace(old_dtab, new_dtab, 1)

# 小说内容视图（插在定时任务视图前）
old_vanchor = '        <!-- ══ 项目级定时任务视图（工作台统计卡进入） ══ -->'
novel_v = '''        <!-- ══ 小说内容视图：章节列表 + 内容编辑 + 章节对话 ══ -->
        <div class="view" id="v-novel">
          <div class="novel-wrap">
            <aside class="nchs">
              <div class="nchd">章节目录<span class="cnt">6 章</span></div>
              <div class="nci" data-ch="1"><b>第 1 章</b><span>初入鸽巢站</span><em>已完成 · 2,812 字</em></div>
              <div class="nci" data-ch="2"><b>第 2 章</b><span>第一单生意</span><em>已完成 · 2,604 字</em></div>
              <div class="nci" data-ch="3"><b>第 3 章</b><span>头盔密码</span><em>已完成 · 2,790 字</em></div>
              <div class="nci" data-ch="4"><b>第 4 章</b><span>伏笔与暗线</span><em>已完成 · 2,518 字</em></div>
              <div class="nci on" data-ch="5"><b>第 5 章</b><span>星际快递风波</span><em>初稿中 · 1,240 字</em></div>
              <div class="nci dim" data-ch="6"><b>第 6 章</b><span>（待写）</span><em>大纲已就绪</em></div>
            </aside>
            <section class="nbody">
              <div class="nbhd"><h2 id="nvTitle">第 5 章 · 星际快递风波</h2><span class="tag ok">初稿中</span><span class="cnt" id="nvWords">1,240 / 2,600 字</span><span class="sp"></span>
                <button class="btn primary" data-toast="继续创作：按大纲接续本章，由主笔执行">继续创作</button>
                <button class="btn" data-toast="审校本章：交予拾光，完成后回到本章">审校</button></div>
              <textarea class="nedit" id="nvText" spellcheck="false">傍晚六点的鸽巢站像一只巨大的铁肺，在暮色里一收一放。萧远行把签收单塞回工牌夹层，抬头看了眼穹顶屏——离最后一班信使号离港还有四十分钟。

“星历 213 年第 117 单，”柜台后的仿生职员报出流水号，声音里带着电流的毛边，“收件人：白狐座 3 号公寓，602 室。寄件人栏……”它顿了顿，“空白。”

萧远行皱了皱眉。空白单在鸽巢站不常见，但也不算罕见——真正让他警觉的，是包裹上传送带时，封签上那枚暗红色的徽记。他认得它：联盟邮政总局的密级印，上一次出现，还是在第十二舰队失联案里。</textarea>
              <div class="nbfoot"><span>自动保存中</span><span class="sp"></span><span>最近保存 14:32 · 本章修改可被章节对话引用</span></div>
            </section>
            <aside class="nchat">
              <header><h2>章节对话</h2><span class="cnt">上下文已注入：第 5 章草稿 + 大纲 + 设定库</span></header>
              <div class="nmsgs">
                <div class="msg them"><b>主笔 · 青鸾</b><span>第 5 章从「星际快递延误」切入，悬念已埋好。要我把开篇再压缩 80 字，让悬念更早出现吗？</span></div>
                <div class="msg me"><b>我</b><span>好，压缩一下，结尾翻包袱的节奏保持。</span></div>
                <div class="msg them"><b>主笔 · 青鸾</b><span>已按你的要求调整开篇 3 段，进度同步到本章正文。继续往下写「橘猫抢舱」桥段？</span></div>
              </div>
              <div class="composer">
                <div class="cmodel" id="cmodel2">
                  <button id="cmBtn2"><i style="background:#176C6B"></i><span id="cmCur2">自动调度</span><svg class="ic" width="11" height="11" viewBox="0 0 256 256" fill="currentColor"><path d="M213.66,101.66a8,8,0,0,1-11.32,0L128,27.31,53.66,101.66a8,8,0,0,1-11.32-11.32l80-80a8,8,0,0,1,11.32,0l80,80A8,8,0,0,1,213.66,101.66Zm0,53.32-80,80a8,8,0,0,1-11.32,0l-80-80a8,8,0,0,1,11.32-11.32L128,228.69l74.34-74.35a8,8,0,0,1,11.32,11.32Z"/></svg></button>
                  <div class="cmmenu" id="cmMenu2">
                    <div class="hd">对话模型 · 跟随自动调度</div>
                    <div class="cmi on" data-cm2="自动调度"><i style="background:var(--up)"></i>自动调度<small>按优先级链</small></div>
                    <div class="cmi" data-cm2="DeepSeek-V3"><i style="background:#2E6B63"></i>DeepSeek-V3<small>快速</small></div>
                    <div class="cmi" data-cm2="DeepSeek-R1"><i style="background:#2E6B63"></i>DeepSeek-R1<small>极致</small></div>
                    <div class="cmi" data-cm2="GPT-4o"><i style="background:#3A4A63"></i>GPT-4o<small>均衡</small></div>
                    <div class="cmi" data-cm2="Gemini-2.5 Flash"><i style="background:#5B4BD1"></i>Gemini-2.5 Flash<small>快速</small></div>
                  </div>
                </div>
                <input id="nmsg" placeholder="在章节中对话：调整内容 / 续写 / 提问…">
                <button class="sendbtn" data-toast="消息已发送 · 主笔将据此调整本章（演示）"><svg viewBox="0 0 256 256" fill="currentColor"><path d="M200,32a8,8,0,0,0-8,8V72H56a16,16,0,0,0-16,16v32a8,8,0,0,0,16,0V88H192v32a8,8,0,0,0,13.66,5.66l48-48a8,8,0,0,0,0-11.32l-48-48A8,8,0,0,0,200,32Z" transform="translate(256) rotate(180)"/></svg></button>
              </div>
            </aside>
          </div>
        </div>

        <!-- ══ 项目级定时任务视图（工作台统计卡进入） ══ -->'''
assert old_vanchor in s
s = s.replace(old_vanchor, novel_v, 1)

io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('part1 done')
