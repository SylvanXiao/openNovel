# -*- coding: utf-8 -*-
import io
P = r'C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\console\index.html'
s = io.open(P, encoding='utf-8').read()
old = '          </div>\n\n        <!-- ══ 设置 · 外观视图 ══ -->'
new = '          </div>\n        </div>\n\n        <!-- ══ 设置 · 外观视图 ══ -->'
n = s.count(old)
s = s.replace(old, new)
io.open(P, 'w', encoding='utf-8', newline='').write(s)
print('v-model closed:', n)
