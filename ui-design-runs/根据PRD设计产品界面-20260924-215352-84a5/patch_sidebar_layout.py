# -*- coding: utf-8 -*-
import io
p = r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\console\index.html"
s = io.open(p, encoding='utf-8').read()

# ── 1. 侧栏上部重排：创作工具 → 团队 → 我的项目(标题行+新建按钮) ──
start = '<nav class="side">'
end = '<div class="usr" id="acctBtn">'
i0 = s.index(start) + len(start)
i1 = s.index(end)
new_upper = '''
    <div class="brand"><span class="mk serif">开</span>OpenNovel</div>
    <div class="grp">创作工具</div>
    <a href="#" data-modal="new" data-toast="新建工作任务：六要素表单，模型由自动调度接管"><svg class="ic ic-plus" viewBox="0 0 256 256" fill="currentColor"><path d="M224,128a8,8,0,0,1-8,8H136v80a8,8,0,0,1-16,0V136H40a8,8,0,0,1,0-16h80V40a8,8,0,0,1,16,0v80h80A8,8,0,0,1,224,128Z"/></svg><span>新工作任务</span></a>
    <a href="#" data-newconv="1"><svg class="ic ic-chat-text" viewBox="0 0 256 256" fill="currentColor"><path d="M216,48H40A16,16,0,0,0,24,64V224a15.85,15.85,0,0,0,9.24,14.5A16.13,16.13,0,0,0,40,240a15.89,15.89,0,0,0,10.25-3.78l.09-.07L83,208H216a16,16,0,0,0,16-16V64A16,16,0,0,0,216,48ZM40,224h0ZM216,192H80a8,8,0,0,0-5.23,1.95L40,224V64H216ZM88,112a8,8,0,0,1,8-8h64a8,8,0,0,1,0,16H96A8,8,0,0,1,88,112Zm0,32a8,8,0,0,1,8-8h64a8,8,0,1,1,0,16H96A8,8,0,0,1,88,144Z"/></svg><span>新对话</span></a>
    <a href="#" data-toast="技能市场：大纲拆解、文风复刻、伏笔追踪等 24 个技能"><svg class="ic ic-squares-four" viewBox="0 0 256 256" fill="currentColor"><path d="M104,40H56A16,16,0,0,0,40,56v48a16,16,0,0,0,16,16h48a16,16,0,0,0,16-16V56A16,16,0,0,0,104,40Zm0,64H56V56h48v48Zm96-64H152a16,16,0,0,0-16,16v48a16,16,0,0,0,16,16h48a16,16,0,0,0,16-16V56A16,16,0,0,0,200,40Zm0,64H152V56h48v48Zm-96,32H56a16,16,0,0,0-16,16v48a16,16,0,0,0,16,16h48a16,16,0,0,0,16-16V152A16,16,0,0,0,104,136Zm0,64H56V152h48v48Zm96-64H152a16,16,0,0,0-16,16v48a16,16,0,0,0,16,16h48a16,16,0,0,0,16-16V152A16,16,0,0,0,200,136Zm0,64H152V152h48v48Z"/></svg><span>技能</span></a>
    <a href="#" data-toast="插件：一键排版、封面生成、错别字扫描等 9 个插件"><svg class="ic ic-puzzle-piece" viewBox="0 0 256 256" fill="currentColor"><path d="M220.27,158.54a8,8,0,0,0-7.7-.46,20,20,0,1,1,0-36.16A8,8,0,0,0,224,114.69V72a16,16,0,0,0-16-16H171.78a35.36,35.36,0,0,0,.22-4,36.11,36.11,0,0,0-11.36-26.24,36,36,0,0,0-60.55,23.62,36.56,36.56,0,0,0,.14,6.62H64A16,16,0,0,0,48,72v32.22a35.36,35.36,0,0,0-4-.22,36.12,36.12,0,0,0-26.24,11.36,35.7,35.7,0,0,0-9.69,27,36.08,36.08,0,0,0,33.31,33.6,35.68,35.68,0,0,0,6.62-.14V208a16,16,0,0,0,16,16H208a16,16,0,0,0,16-16V165.31A8,8,0,0,0,220.27,158.54ZM208,208H64V165.31a8,8,0,0,0-11.43-7.23,20,20,0,1,1,0-36.16A8,8,0,0,0,64,114.69V72h46.69a8,8,0,0,0,7.23-11.43,20,20,0,1,1,36.16,0A8,8,0,0,0,161.31,72H208v32.23a35.68,35.68,0,0,0-6.62-.14A36,36,0,0,0,204,176a35.36,35.36,0,0,0,4-.22Z"/></svg><span>插件</span></a>
    <div class="grp">团队</div>
    <a href="#" data-go-view="partners"><svg class="ic ic-users" viewBox="0 0 256 256" fill="currentColor"><path d="M117.25,157.92a60,60,0,1,0-66.5,0A95.83,95.83,0,0,0,3.53,195.63a8,8,0,1,0,13.4,8.74,80,80,0,0,1,134.14,0,8,8,0,0,0,13.4-8.74A95.83,95.83,0,0,0,117.25,157.92ZM40,108a44,44,0,1,1,44,44A44.05,44.05,0,0,1,40,108Zm210.14,98.7a8,8,0,0,1-11.07-2.33A79.83,79.83,0,0,0,172,168a8,8,0,0,1,0-16,44,44,0,1,0-16.34-84.87,8,8,0,1,1-5.94-14.85,60,60,0,0,1,55.53,105.64,95.83,95.83,0,0,1,47.22,37.71A8,8,0,0,1,250.14,206.7Z"/></svg><span>团队 · 伙伴（全局）</span></a>
    <div class="grp row"><span>我的项目</span><button class="grp-plus" data-toast="新建项目：选择空白稿本或导入大纲" title="新建项目">＋</button></div>
    <div class="prj on" data-prj="0"><img class="cov" src="assets/cover.jpg" alt=""><span class="nm">萧远行传奇</span><span class="st">连载中</span><button class="more" title="项目操作">⋯</button></div>
    <div class="prj" data-prj="1"><img class="cov" src="assets/cover.jpg" alt=""><span class="nm">雾都来信</span><span class="st">草稿</span><button class="more" title="项目操作">⋯</button></div>
'''
s = s[:i0] + new_upper + s[i1:]

# ── 2. 项目操作菜单：插在 </nav> 前 ──
old_tail = '''      <a href="#" data-toast="退出登录：当前设备将退出，云端数据保留" class="acct-item danger"><span class="ac-ic" style="background:rgba(224,114,134,.14);color:var(--down)">↪</span><span>退出登录</span></a>
    </div>
  </nav>'''
new_tail = old_tail + '''
    <div class="pj-menu" id="pjMenu">
      <div class="mi" data-act="rename">重命名</div>
      <div class="mi" data-act="archive">归档</div>
      <div class="mi danger" data-act="del">删除</div>
    </div>
'''
assert old_tail in s
s = s.replace(old_tail, new_tail, 1)

# ── 3. CSS：grp 标题行 / grp-plus / prj more / pj-menu ──
css_anchor = '/* ── 窄屏适配 ── */'
css_block = '''/* ── 侧栏：分组标题行与项目操作 ── */
.side .grp{display:flex;align-items:center;justify-content:space-between}
.side .grp .grp-plus{width:22px;height:22px;border:1px solid var(--line);border-radius:6px;background:var(--card);color:var(--accent);font-size:14px;line-height:1;cursor:pointer;display:grid;place-items:center;padding:0}
.side .grp .grp-plus:hover{background:var(--accent-soft)}
.side .prj{padding-right:30px;position:relative}
.side .prj .more{position:absolute;right:6px;top:50%;transform:translateY(-50%);width:22px;height:22px;border:none;border-radius:6px;background:transparent;color:var(--ink-3);font-size:16px;line-height:1;cursor:pointer;opacity:0;transition:opacity .15s;display:grid;place-items:center;padding:0}
.side .prj:hover .more{opacity:1}
.side .prj .more:hover{background:var(--panel-2);color:var(--ink-1)}
.pj-menu{position:fixed;z-index:60;min-width:132px;background:var(--card);border:1px solid var(--line);border-radius:10px;box-shadow:0 8px 24px rgba(0,0,0,.14);padding:4px;display:none}
.pj-menu.on{display:block}
.pj-menu .mi{padding:7px 11px;font-size:12.5px;border-radius:6px;cursor:pointer;color:var(--ink-2)}
.pj-menu .mi:hover{background:var(--panel-2);color:var(--ink-1)}
.pj-menu .mi.danger{color:var(--down)}
.pj-menu .mi.danger:hover{background:rgba(224,114,134,.12)}
/* ── 窄屏适配 ── */'''
assert css_anchor in s
s = s.replace(css_anchor, css_block, 1)

# ── 4. JS：项目操作菜单 ──
js_anchor = '/* ── 主题快捷切换（深浅一键，完整管理在设置 · 外观） ── */'
js_block = '''/* ── 项目操作菜单（重命名 / 归档 / 删除） ── */
const pjMenu=document.getElementById('pjMenu');
document.querySelectorAll('.side .prj .more').forEach(m=>m.addEventListener('click',e=>{
  e.stopPropagation();
  const prj=m.closest('.prj'),nm=prj.querySelector('.nm').textContent;
  pjMenu.dataset.prj=nm;
  const r=prj.getBoundingClientRect();
  pjMenu.style.top=(r.bottom+4)+'px';
  pjMenu.style.left=(r.left)+'px';
  pjMenu.classList.add('on');
}));
pjMenu.querySelectorAll('.mi').forEach(mi=>mi.addEventListener('click',()=>{
  const nm=pjMenu.dataset.prj||'项目';
  const act=mi.dataset.act;
  toast(act==='rename'?'重命名「'+nm+'」：输入新名称（演示）':act==='archive'?'已归档「'+nm+'」':act==='del'?'删除「'+nm+'」需二次确认（演示）');
  pjMenu.classList.remove('on');
}));
document.addEventListener('click',e=>{
  if(!pjMenu.contains(e.target)&&!e.target.closest('.side .prj .more'))pjMenu.classList.remove('on');
});
/* ── 主题快捷切换（深浅一键，完整管理在设置 · 外观） ── */'''
assert js_anchor in s
s = s.replace(js_anchor, js_block, 1)

io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('sidebar restructure done')
