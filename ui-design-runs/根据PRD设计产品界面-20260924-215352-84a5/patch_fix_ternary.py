# -*- coding: utf-8 -*-
import io
p = r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\console\index.html"
s = io.open(p, encoding='utf-8').read()
old = "toast(act==='rename'?'重命名「'+nm+'」：输入新名称（演示）':act==='archive'?'已归档「'+nm+'」':act==='del'?'删除「'+nm+'」需二次确认（演示）');"
new = "toast(act==='rename'?'重命名「'+nm+'」：输入新名称（演示）':act==='archive'?'已归档「'+nm+'」':act==='del'?'删除「'+nm+'」需二次确认（演示）':'未知操作');"
assert old in s, 'target not found'
s = s.replace(old, new, 1)
io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('ternary fixed')
