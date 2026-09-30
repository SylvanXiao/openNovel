# -*- coding: utf-8 -*-
import io
p = r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\console\index.html"
s = io.open(p, encoding='utf-8').read()

# 平台级视图：同时隐藏项目内 Tab 栏（#tabs）
old = 'body.plat .msel,body.plat [data-go]{display:none}'
new = 'body.plat .msel,body.plat [data-go],body.plat #tabs{display:none}'
assert old in s
s = s.replace(old, new, 1)

io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('plat hides project tabs done')
