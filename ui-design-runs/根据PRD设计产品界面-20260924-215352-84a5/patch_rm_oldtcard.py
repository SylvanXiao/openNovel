# -*- coding: utf-8 -*-
import io
p = r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\console\index.html"
s = io.open(p, encoding='utf-8').read()

old = """document.querySelectorAll('.tcard').forEach(t=>t.onclick=()=>{
  document.querySelectorAll('.tcard').forEach(x=>x.classList.remove('on'));
  t.classList.add('on');});"""
assert old in s
s = s.replace(old, '', 1)

io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('old tcard binding removed')
