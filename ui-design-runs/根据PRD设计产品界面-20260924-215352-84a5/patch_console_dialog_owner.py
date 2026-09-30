# -*- coding: utf-8 -*-
"""原型：新对话也带项目归属 —— 新建对话弹窗（所属项目/主题/伙伴）"""
import io

P = r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\console\index.html"
html = io.open(P, encoding='utf-8').read()
orig = html

def rep(old, new):
    global html
    assert old in html, 'NOT FOUND: ' + old[:70]
    html = html.replace(old, new, 1)

# 1 新建对话弹窗（插入到任务弹窗后）
rep('  <div class="acts"><button class="btn" data-close>取消</button>\n    <button class="btn primary" id="create">创建并开始</button></div>\n</div>',
    '  <div class="acts"><button class="btn" data-close>取消</button>\n    <button class="btn primary" id="create">创建并开始</button></div>\n</div>\n\n<div class="modal" id="dmodal">\n  <h3 class="serif">新建对话</h3>\n  <div class="sub">选择所属项目与对话主题 —— 对话上下文按项目聚合。</div>\n  <div class="frm">\n    <div class="full"><label>所属项目</label>\n      <select class="inp" id="d-project">\n        <option>萧远行传奇（当前项目）</option><option>雾都来信</option>\n      </select></div>\n    <div class="full"><label>对话主题</label><input class="inp" id="d-title" placeholder="如：第 6 章情节讨论" value=""></div>\n    <div class="full"><label>对话伙伴（可选）</label>\n      <select class="inp" id="d-partner">\n        <option>自由对话（策划）</option><option>主笔 · 青鸾</option><option>设定 · 墨渊</option><option>审校 · 拾光</option>\n      </select></div>\n  </div>\n  <div class="acts"><button class="btn" data-close2>取消</button>\n    <button class="btn primary" id="dcreate">创建对话</button></div>\n</div>')

# 2 scrim 关闭两个弹窗
rep('scrim.onclick=()=>openModal(false);',
    'scrim.onclick=()=>{openModal(false);openDModal(false);};')

# 3 data-newconv：打开新建对话弹窗（非直接建）
rep("document.querySelectorAll('[data-newconv]').forEach(el=>el.addEventListener('click',e=>{e.preventDefault();goView('dialog');newConversation();toast('已新建对话：选择伙伴 / 项目开始协作');}));\nfunction newConversation(){\n  const convs=document.getElementById('convs');\n  const grp=convs.querySelector('.conv-grp');\n  const cur=convs.querySelector('.conv.on');if(cur)cur.classList.remove('on');\n  const nc=document.createElement('div');\n  nc.className='conv on';nc.dataset.toast='切换到该会话';\n  nc.innerHTML='<span class=\"av serif\" style=\"background:var(--accent-2)\">新</span><div class=\"meta\"><b>新对话</b><span>与伙伴 / 项目创建的新会话</span></div><span class=\"tm num\">刚刚</span>';\n  grp.insertAdjacentElement('afterend',nc);\n  const h=document.querySelector('#v-dialog .dlg-main h2');if(h)h.textContent='新对话';\n  const c=document.querySelector('#v-dialog .dlg-main .cnt');if(c)c.textContent='上下文：选择伙伴 / 项目后注入';\n  const ms=document.querySelector('#v-dialog .msgs');if(ms)ms.innerHTML='<div class=\"msg\"><span class=\"av serif\" style=\"background:var(--accent-2)\">开</span><div><div class=\"bub\">这是新对话。输入创作问题，或 @伙伴 转派任务。</div><div class=\"tm num\">刚刚</div></div></div>';\n  const mi=document.getElementById('msginput');if(mi)mi.focus();\n}",
    "document.querySelectorAll('[data-newconv]').forEach(el=>el.addEventListener('click',e=>{e.preventDefault();goView('dialog');openDModal(true);}));\nconst dmodal=document.getElementById('dmodal');\nfunction openDModal(on){scrim.classList.toggle('on',on);dmodal.classList.toggle('on',on);}\ndocument.querySelectorAll('[data-close2]').forEach(b=>b.onclick=()=>openDModal(false));\ndocument.getElementById('dcreate').onclick=()=>{\n  openDModal(false);\n  const prj=document.getElementById('d-project').value;\n  const title=document.getElementById('d-title').value||'新对话';\n  const partner=document.getElementById('d-partner').value;\n  newConversation(prj,title,partner);\n  toast('已新建对话「'+title+'」· '+prj+' · '+partner);\n};\nfunction newConversation(prj,title,partner){\n  const convs=document.getElementById('convs');\n  const grp=convs.querySelector('.conv-grp');\n  const cur=convs.querySelector('.conv.on');if(cur)cur.classList.remove('on');\n  const nc=document.createElement('div');\n  nc.className='conv on';nc.dataset.toast='切换到该会话';\n  nc.innerHTML='<span class=\"av serif\" style=\"background:var(--accent-2)\">新</span><div class=\"meta\"><b>'+title+'</b><span>'+prj+' · 新会话</span></div><span class=\"tm num\">刚刚</span>';\n  grp.insertAdjacentElement('afterend',nc);\n  const h=document.querySelector('#v-dialog .dlg-main h2');if(h)h.textContent=title;\n  const c=document.querySelector('#v-dialog .dlg-main .cnt');if(c)c.textContent='上下文：'+prj+' · 设定库 + 大纲 + 第 5 章';\n  const ms=document.querySelector('#v-dialog .msgs');if(ms)ms.innerHTML='<div class=\"msg\"><span class=\"av serif\" style=\"background:var(--accent-2)\">开</span><div><div class=\"bub\">这是「'+prj+'」的新对话（'+partner+'）。输入创作问题，或 @伙伴 转派任务。</div><div class=\"tm num\">刚刚</div></div></div>';\n  const mi=document.getElementById('msginput');if(mi)mi.focus();\n}")

io.open(P, 'w', encoding='utf-8').write(html)
print('patched:', len(html), 'bytes (was', len(orig), ')')
