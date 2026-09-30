# -*- coding: utf-8 -*-
import io, re
p = r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\console\index.html"
s = io.open(p, encoding='utf-8').read()

# 提取「小说市场」整行 <a>
m = re.search(r'<a href="#" data-go-view="market" title="小说市场[^"]*">.*?</a>\n', s, re.S)
assert m
market_line = m.group(0)
s = s.replace(market_line, '', 1)

# 插到「能力」行之后（能力行以 </a>\n 结尾，其后是 <div class="grp row"> 我的项目）
old_after_ability = '><span>能力</span></a>\n    <div class="grp row"><span>我的项目</span>'
new_after_ability = '><span>能力</span></a>\n    ' + market_line + '    <div class="grp row"><span>我的项目</span>'
assert old_after_ability in s
s = s.replace(old_after_ability, new_after_ability, 1)

io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('market moved below ability')
