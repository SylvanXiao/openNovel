# -*- coding: utf-8 -*-
import io
p = r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\console\index.html"
s = io.open(p, encoding='utf-8').read()

# 1. 团队分组标题可点击（进伙伴视图）
old1 = '    <div class="grp">团队</div>\n    <a href="#" data-go-view="partners">'
new1 = '    <div class="grp act" data-go-view="partners" title="伙伴 · 团队管理">团队</div>\n    <a href="#" data-go-view="partners">'
assert old1 in s, 'team grp not found'
s = s.replace(old1, new1, 1)

# 2. CSS：可点击分组标题样式
css_anchor = '/* ── 侧栏：分组标题行与项目操作 ── */'
css_add = '/* ── 侧栏：分组标题行与项目操作 ── */\n.side .grp.act{cursor:pointer}\n.side .grp.act:hover{color:var(--accent)}'
assert css_anchor in s
s = s.replace(css_anchor, css_add, 1)

io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('team grp clickable done')
