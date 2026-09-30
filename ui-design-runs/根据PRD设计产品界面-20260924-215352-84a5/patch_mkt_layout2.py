# -*- coding: utf-8 -*-
import io
p = r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\console\index.html"
s = io.open(p, encoding='utf-8').read()

# 详情打开时更新面包屑
old_open = """  document.getElementById('mkTitle').textContent=b.title;"""
new_open = """  document.getElementById('mkTitle').textContent=b.title;
  document.getElementById('mktCrumb').textContent=b.title;"""
assert old_open in s
s = s.replace(old_open, new_open, 1)

# 返回时重置面包屑
old_backjs = """document.getElementById('mktBack').addEventListener('click',()=>{mktBook.style.display='none';mktHome.style.display='flex';});"""
new_backjs = """document.getElementById('mktBack').addEventListener('click',()=>{mktBook.style.display='none';mktHome.style.display='flex';document.getElementById('mktCrumb').textContent='小说市场';});"""
assert old_backjs in s
s = s.replace(old_backjs, new_backjs, 1)

io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('mkt crumb js done')
