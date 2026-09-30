# -*- coding: utf-8 -*-
import io, re, sys
p = r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\console\index.html"
s = io.open(p, encoding='utf-8').read()
print('在线 remain:', s.count('在线'))
print('灰点 remain:', s.count('var(--panel-2)"></span></span>'))
print('全员就绪:', s.count('全员就绪'))
print('就绪 tag:', s.count('>就绪<'))
m = re.search(r'<script>(.*?)</script>', s, re.S)
io.open(r'C:\Users\Administrator\AppData\Local\Temp\check_script25.js', 'w', encoding='utf-8', newline='').write(m.group(1))
print('js extracted ok')
