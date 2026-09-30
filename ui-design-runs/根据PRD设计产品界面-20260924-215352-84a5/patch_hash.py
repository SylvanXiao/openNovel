# -*- coding: utf-8 -*-
import io
P = r'C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\console\index.html'
s = io.open(P, encoding='utf-8').read()
old = "  if(h==='modal'){openModal(true);}"
new = "  if(h==='modal'){openModal(true);}\n  else if(h==='dark'){document.body.classList.add('dark');}"
n = s.count(old)
s = s.replace(old, new)
io.open(P, 'w', encoding='utf-8', newline='').write(s)
print('dark hash added:', n)
