# -*- coding: utf-8 -*-
import io
p = r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\console\index.html"
s = io.open(p, encoding='utf-8').read()
old = "@media (max-width:1180px){.app{grid-template-columns:64px 1fr}"
new = "@media (max-width:900px){.app{grid-template-columns:64px 1fr}"
assert old in s, 'orig rule not found'
s = s.replace(old, new, 1)
io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('orig 1180 -> 900 fixed')
