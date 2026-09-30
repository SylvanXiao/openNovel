# -*- coding: utf-8 -*-
import io
p = r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\console\index.html"
s = io.open(p, encoding='utf-8').read()
old = """  if(platTitles[v]){hd.classList.add('plat');ht.textContent=platTitles[v][0];hs.textContent=platTitles[v][1];document.body.classList.add('plat');}else{document.body.classList.remove('plat');}
  else{hd.classList.remove('plat');ht.textContent='萧远行传奇';hs.textContent='科幻 · 轻松幽默 · 第 5 章写作中';}"""
new = """  if(platTitles[v]){hd.classList.add('plat');ht.textContent=platTitles[v][0];hs.textContent=platTitles[v][1];document.body.classList.add('plat');}
  else{hd.classList.remove('plat');ht.textContent='萧远行传奇';hs.textContent='科幻 · 轻松幽默 · 第 5 章写作中';document.body.classList.remove('plat');}"""
assert old in s, 'target not found'
s = s.replace(old, new, 1)
io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('goView if-else fixed')
