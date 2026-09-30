# -*- coding: utf-8 -*-
import io
p = r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\console\index.html"
s = io.open(p, encoding='utf-8').read()

# ── 1. 顶栏删除「＋ 新工作任务」按钮 ──
old_new = '      <button class="btn primary" id="new">＋ 新工作任务</button>\n'
assert old_new in s
s = s.replace(old_new, '', 1)

# ── 2. JS 移除 #new 绑定（防 null 报错）──
old_nb = "document.getElementById('new').onclick=()=>openModal(true);\n"
assert old_nb in s
s = s.replace(old_nb, '', 1)

# ── 3. CSS：composer 模型切换器（composer input 定义后）──
old_css = '.composer input{flex:1;border:1px solid var(--border);border-radius:var(--r-pill);padding:9px 16px;'
new_css = '''.cmodel{position:relative;flex:none}
.cmodel>button{display:flex;align-items:center;gap:6px;padding:8px 12px;border:1px solid var(--line);border-radius:var(--r-pill);background:var(--panel-2);color:var(--ink);font-size:12.5px;cursor:pointer;white-space:nowrap}
.cmodel>button:hover{border-color:var(--accent)}
.cmodel>button i{width:8px;height:8px;border-radius:50%;flex:none}
.cmodel>button .ic{opacity:.65}
.cmmenu{position:absolute;bottom:calc(100%+8px);left:0;min-width:192px;background:var(--card);border:1px solid var(--line);border-radius:10px;box-shadow:0 8px 24px rgba(0,0,0,.14);padding:6px;display:none;z-index:50}
.cmmenu .hd{font-size:11px;color:var(--ink-3);padding:4px 8px 6px;border-bottom:1px solid var(--line);margin-bottom:4px}
.cmi{display:flex;align-items:center;gap:8px;padding:7px 8px;border-radius:7px;font-size:12.5px;color:var(--ink);cursor:pointer}
.cmi:hover{background:var(--bg)}
.cmi.on{background:var(--panel-2);color:var(--accent);font-weight:600}
.cmi i{width:8px;height:8px;border-radius:50%;flex:none}
.cmi small{margin-left:auto;color:var(--ink-3);font-size:10.5px}
''' + old_css
assert old_css in s
s = s.replace(old_css, new_css, 1)

# ── 4. composer：加模型切换器 ──
old_comp = '''            <div class="composer">
              <input id="msginput" placeholder="给主笔发消息，或 @伙伴 转派任务…">'''
new_comp = '''            <div class="composer">
              <div class="cmodel" id="cmodel">
                <button id="cmBtn"><i style="background:#176C6B"></i><span id="cmCur">自动调度</span><svg class="ic" width="11" height="11" viewBox="0 0 256 256" fill="currentColor"><path d="M213.66,101.66a8,8,0,0,1-11.32,0L128,27.31,53.66,101.66a8,8,0,0,1-11.32-11.32l80-80a8,8,0,0,1,11.32,0l80,80A8,8,0,0,1,213.66,101.66Zm0,53.32-80,80a8,8,0,0,1-11.32,0l-80-80a8,8,0,0,1,11.32-11.32L128,228.69l74.34-74.35a8,8,0,0,1,11.32,11.32Z"/></svg></button>
                <div class="cmmenu" id="cmMenu">
                  <div class="hd">对话模型 · 跟随自动调度</div>
                  <div class="cmi on" data-cm="自动调度"><i style="background:var(--up)"></i>自动调度<small>按优先级链</small></div>
                  <div class="cmi" data-cm="DeepSeek-V3"><i style="background:#2E6B63"></i>DeepSeek-V3<small>快速</small></div>
                  <div class="cmi" data-cm="DeepSeek-R1"><i style="background:#2E6B63"></i>DeepSeek-R1<small>极致</small></div>
                  <div class="cmi" data-cm="GPT-4o"><i style="background:#3A4A63"></i>GPT-4o<small>均衡</small></div>
                  <div class="cmi" data-cm="Gemini-2.5 Flash"><i style="background:#5B4BD1"></i>Gemini-2.5 Flash<small>快速</small></div>
                </div>
              </div>
              <input id="msginput" placeholder="给主笔发消息，或 @伙伴 转派任务…">'''
assert old_comp in s
s = s.replace(old_comp, new_comp, 1)

# ── 5. JS：模型切换器交互（追加到对话发送绑定前）──
old_send = "/* ── 对话：发送消息 ── */"
new_send = """/* ── 对话：输入框模型切换器（参考豆包） ── */
const cmBtn=document.getElementById('cmBtn'),cmMenu=document.getElementById('cmMenu'),cmCur=document.getElementById('cmCur');
if(cmBtn){
  cmBtn.onclick=e=>{e.stopPropagation();cmMenu.style.display=cmMenu.style.display==='block'?'none':'block';};
  document.querySelectorAll('.cmi').forEach(m=>m.onclick=()=>{
    document.querySelectorAll('.cmi').forEach(x=>x.classList.remove('on'));
    m.classList.add('on');
    cmCur.textContent=m.dataset.cm;
    cmMenu.style.display='none';
    toast('对话模型切换为「'+m.dataset.cm+'」');
  });
  document.addEventListener('click',e=>{if(!e.target.closest('#cmodel'))cmMenu.style.display='none';});
}
/* ── 对话：发送消息 ── */"""
assert old_send in s
s = s.replace(old_send, new_send, 1)

io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('topbar new removed + composer model switcher added')
