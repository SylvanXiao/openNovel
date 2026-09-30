# -*- coding: utf-8 -*-
import io
p = r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\console\index.html"
s = io.open(p, encoding='utf-8').read()
old = "  if(!tdetail.contains(e.target))setDetail(false);"
new = "  if(!tdetail.contains(e.target)&&!e.target.closest('#tbody2'))setDetail(false);"
assert old in s
s = s.replace(old, new, 1)
io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('tdetail click bug fixed')
