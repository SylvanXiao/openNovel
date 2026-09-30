# -*- coding: utf-8 -*-
import io
p = r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\console\index.html"
s = io.open(p, encoding='utf-8').read()

# ═══ 侧栏「定时任务」入口：项目内 → 项目级定时任务视图；平台级 → 平台定时任务 ═══
old_side = '<a href="#" data-go-view="sched" title="定时任务：平台级中心，可创建项目级定时任务">'
new_side = '<a href="#" id="sideSched" data-go-view="sched" title="定时任务：当前项目内显示项目相关任务；平台级显示全部">'
assert old_side in s
s = s.replace(old_side, new_side, 1)

# 统一绑定里特判：侧栏定时任务与顶栏 Tab 同样按上下文（项目内 → prj-sched）
old_bind = """  if(el.id==='schedTab'){goView(document.body.classList.contains('plat')?'sched':'prj-sched');return;}
  goView(v);}));"""
new_bind = """  if(el.id==='schedTab'||el.id==='sideSched'){goView(document.body.classList.contains('plat')?'sched':'prj-sched');return;}
  goView(v);}));"""
assert old_bind in s
s = s.replace(old_bind, new_bind, 1)

# 项目级定时任务视图标题加说明「仅显示本项目」
old_title = '<div class="view" id="v-prj-sched">'
if old_title in s:
    s = s.replace(old_title, '<div class="view" id="v-prj-sched">\n          <div class="sub" style="padding:2px 0 0 2px;margin-bottom:10px">此处仅显示「萧远行传奇」相关定时任务；平台级全部定时任务在平台视图查看。</div>', 1)

io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('side sched contextual done')
