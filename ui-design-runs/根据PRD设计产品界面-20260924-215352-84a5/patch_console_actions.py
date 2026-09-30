# -*- coding: utf-8 -*-
"""原型：侧栏动作入口改为直接触发新建（新工作任务→弹窗；新对话→新建会话）"""
import io

P = r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\console\index.html"
html = io.open(P, encoding='utf-8').read()
orig = html

def rep(old, new):
    global html
    assert old in html, 'NOT FOUND: ' + old[:70]
    html = html.replace(old, new, 1)

# 1 侧栏「新工作任务」：跳视图 → 直接打开新建弹窗
rep('<a href="#" data-go-view="tasks" data-toast="任务中心：全部任务一屏管理，多任务并行">',
    '<a href="#" data-modal="new" data-toast="新建工作任务：六要素表单，模型由自动调度接管">')

# 2 侧栏「新对话」：跳视图 → 进入对话视图并聚焦新建
rep('<a href="#" data-go-view="dialog">',
    '<a href="#" data-newconv="1">')

# 3 JS：绑定动作入口
rep('scrim.onclick=()=>openModal(false);',
    'scrim.onclick=()=>openModal(false);\ndocument.querySelectorAll(\'[data-modal]\').forEach(el=>el.addEventListener(\'click\',e=>{e.preventDefault();openModal(true);}));\ndocument.querySelectorAll(\'[data-newconv]\').forEach(el=>el.addEventListener(\'click\',e=>{e.preventDefault();goView(\'dialog\');toast(\'新建对话：与伙伴 / 项目创建新会话，多对话并行\');const mi=document.getElementById(\'msginput\');if(mi)mi.focus();}));')

io.open(P, 'w', encoding='utf-8').write(html)
print('patched:', len(html), 'bytes (was', len(orig), ')')
