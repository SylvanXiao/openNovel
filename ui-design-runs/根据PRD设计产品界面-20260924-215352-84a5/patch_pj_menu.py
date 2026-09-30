# -*- coding: utf-8 -*-
import io
p = r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\console\index.html"
s = io.open(p, encoding='utf-8').read()
old = """  const r=prj.getBoundingClientRect();
  pjMenu.style.top=(r.bottom+4)+'px';
  pjMenu.style.left=(r.left)+'px';"""
new = """  const r=prj.getBoundingClientRect();
  pjMenu.style.top=(r.bottom+4)+'px';
  pjMenu.style.left=Math.max(8,Math.round(r.right-136))+'px';"""
assert old in s
s = s.replace(old, new, 1)
io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('pj menu right-aligned')
