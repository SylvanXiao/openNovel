# -*- coding: utf-8 -*-
import io
p = r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\console\index.html"
s = io.open(p, encoding='utf-8').read()

old = """  document.querySelectorAll('#tabs button').forEach(b=>b.classList.toggle('on',b.dataset.v===v));
  document.querySelectorAll('.side a[data-go-view]').forEach(a=>a.classList.toggle('on',a.dataset.goView===v));
  document.querySelectorAll('.view').forEach(x=>x.classList.toggle('on',x.id==='v-'+v));"""
new = """  document.querySelectorAll('#tabs button').forEach(b=>b.classList.toggle('on',b.dataset.v===v));
  document.querySelectorAll('.side a[data-go-view]').forEach(a=>a.classList.toggle('on',a.dataset.goView===v));
  document.querySelectorAll('.side .prj').forEach(p=>p.classList.remove('on'));
  if(!platTitles[v]){const cur=document.querySelector('.side .prj[data-prj="0"]');if(cur)cur.classList.add('on');}
  document.querySelectorAll('.view').forEach(x=>x.classList.toggle('on',x.id==='v-'+v));"""
assert old in s
s = s.replace(old, new, 1)

io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('prj select state fixed')
