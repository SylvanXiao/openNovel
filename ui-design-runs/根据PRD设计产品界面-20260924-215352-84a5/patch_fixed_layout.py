# -*- coding: utf-8 -*-
import io
p = r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\console\index.html"
s = io.open(p, encoding='utf-8').read()

# 1. body 禁滚（页面滚动交给 .main）
old_body = 'html,body{height:100%}'
new_body = 'html,body{height:100%;overflow:hidden}'
assert old_body in s
s = s.replace(old_body, new_body, 1)

# 2. .app 固定高度不滚动（grid 行高 = 视口）
old_app = '.app{display:grid;grid-template-columns:var(--side) 1fr;min-height:100vh}'
new_app = '.app{display:grid;grid-template-columns:var(--side) 1fr;height:100vh;overflow:hidden}'
assert old_app in s
s = s.replace(old_app, new_app, 1)

# 3. .main 内部独立滚动（侧栏/顶栏固定）
old_main = '.main{display:flex;flex-direction:column;min-width:0}'
new_main = '.main{display:flex;flex-direction:column;min-width:0;height:100vh;overflow-y:auto}'
assert old_main in s
s = s.replace(old_main, new_main, 1)

# 4. 清理窄屏断点残留（grid 布局下 .main 不需要 padding-left）
old_narrow = '.side{width:56px}.side .lbl,.side .nm,.side .st,.side .badge,.side .cov{display:none}.side .prj{justify-content:center}.main{padding-left:56px}'
new_narrow = '.side{width:56px}.side .lbl,.side .nm,.side .st,.side .badge,.side .cov{display:none}.side .prj{justify-content:center}'
assert old_narrow in s
s = s.replace(old_narrow, new_narrow, 1)

io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('fixed layout: sidebar+top sticky, main scrolls')
