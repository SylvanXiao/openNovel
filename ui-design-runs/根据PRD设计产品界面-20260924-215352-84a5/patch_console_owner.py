# -*- coding: utf-8 -*-
"""原型：平台级入口归属明确 —— 弹窗加所属项目；新对话=直接新建会话（非跳转）"""
import io

P = r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\console\index.html"
html = io.open(P, encoding='utf-8').read()
orig = html

def rep(old, new):
    global html
    assert old in html, 'NOT FOUND: ' + old[:70]
    html = html.replace(old, new, 1)

# 1 弹窗：加「所属项目」字段（默认当前选中项目 = 萧远行传奇）
rep('<div class="full"><label>任务名称</label><input class="inp" id="f-name" placeholder="如：第 6 章 · 初稿" value=""></div>',
    '<div class="full"><label>所属项目</label>\n      <select class="inp" id="f-project">\n        <option>萧远行传奇（当前项目）</option><option>雾都来信</option>\n      </select></div>\n    <div class="full"><label>任务名称</label><input class="inp" id="f-name" placeholder="如：第 6 章 · 初稿" value=""></div>')

# 2 create toast：带上项目归属
rep("const name=document.getElementById('f-name').value||'未命名任务';\n  const stage=document.getElementById('f-stage').value;\n  const part=document.getElementById('f-part').value;\n  toast('已创建任务「'+name+'」· '+stage+' · '+part+' · 自动调度');",
    "const name=document.getElementById('f-name').value||'未命名任务';\n  const stage=document.getElementById('f-stage').value;\n  const part=document.getElementById('f-part').value;\n  const prj=document.getElementById('f-project').value;\n  toast('已创建任务「'+name+'」· 项目：'+prj+' · '+stage+' · '+part+' · 自动调度');")

# 3 data-newconv：跳转 + 直接新建会话（非仅聚焦）
rep("document.querySelectorAll('[data-newconv]').forEach(el=>el.addEventListener('click',e=>{e.preventDefault();goView('dialog');toast('新建对话：与伙伴 / 项目创建新会话，多对话并行');const mi=document.getElementById('msginput');if(mi)mi.focus();}));",
    "document.querySelectorAll('[data-newconv]').forEach(el=>el.addEventListener('click',e=>{e.preventDefault();goView('dialog');newConversation();toast('已新建对话：选择伙伴 / 项目开始协作');}));\nfunction newConversation(){\n  const convs=document.getElementById('convs');\n  const grp=convs.querySelector('.conv-grp');\n  const cur=convs.querySelector('.conv.on');if(cur)cur.classList.remove('on');\n  const nc=document.createElement('div');\n  nc.className='conv on';nc.dataset.toast='切换到该会话';\n  nc.innerHTML='<span class=\"av serif\" style=\"background:var(--accent-2)\">新</span><div class=\"meta\"><b>新对话</b><span>与伙伴 / 项目创建的新会话</span></div><span class=\"tm num\">刚刚</span>';\n  grp.insertAdjacentElement('afterend',nc);\n  const h=document.querySelector('#v-dialog .dlg-main h2');if(h)h.textContent='新对话';\n  const c=document.querySelector('#v-dialog .dlg-main .cnt');if(c)c.textContent='上下文：选择伙伴 / 项目后注入';\n  const ms=document.querySelector('#v-dialog .msgs');if(ms)ms.innerHTML='<div class=\"msg\"><span class=\"av serif\" style=\"background:var(--accent-2)\">开</span><div><div class=\"bub\">这是新对话。输入创作问题，或 @伙伴 转派任务。</div><div class=\"tm num\">刚刚</div></div></div>';\n  const mi=document.getElementById('msginput');if(mi)mi.focus();\n}")

io.open(P, 'w', encoding='utf-8').write(html)
print('patched:', len(html), 'bytes (was', len(orig), ')')
