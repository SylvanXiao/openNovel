# -*- coding: utf-8 -*-
import io
p = r'C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\console\index.html'
s = io.open(p, encoding='utf-8').read()
old = "else if(h==='tasks-open'){setDetail(true);}"
new = "else if(h==='tasks-open'||h==='v-tasks-open'){goView('tasks');setDetail(true);}"
assert s.count(old) == 1
s = s.replace(old, new, 1)
io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('hash ok')
