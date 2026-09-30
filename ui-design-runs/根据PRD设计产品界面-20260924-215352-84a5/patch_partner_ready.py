# -*- coding: utf-8 -*-
import io
p = r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\console\index.html"
s = io.open(p, encoding='utf-8').read()

# 小队卡：header 文案 + 两个灰点（流萤/白泽）→ 就绪
s = s.replace('<span class="cnt">7 位伙伴 · 5 在线</span></header>', '<span class="cnt">7 位伙伴 · 全员就绪</span></header>', 1)
s = s.replace('<span class="stt" style="background:var(--panel-2)"></span></span>', '<span class="stt" style="background:var(--up)"></span></span>')

# 能力视图 KPI：5 在线 → 全员就绪
s = s.replace('<div class="foot"><span>5 在线</span></div>', '<div class="foot"><span>全员就绪</span></div>', 1)

# 伙伴列表 / 团队 tab：在线 → 就绪
s = s.replace('<span class="tag ok">在线</span>', '<span class="tag ok">就绪</span>')

io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('partner ready-state done')
