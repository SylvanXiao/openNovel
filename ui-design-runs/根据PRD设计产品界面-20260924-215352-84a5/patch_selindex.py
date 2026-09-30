# -*- coding: utf-8 -*-
import io
p = r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\console\index.html"
s = io.open(p, encoding='utf-8').read()

old = """function syncProjectSelects(){
  const curName=prjNames[+curPrj];
  ['f-project','d-project','s-project'].forEach(id=>{
    const sel=document.getElementById(id);if(!sel)return;
    [...sel.options].forEach(o=>{
      const n=o.textContent.replace('（当前项目）','').trim();
      o.textContent=(n===curName)?curName+'（当前项目）':n;
    });
  });
}"""
new = """function syncProjectSelects(){
  const curName=prjNames[+curPrj];
  ['f-project','d-project','s-project'].forEach(id=>{
    const sel=document.getElementById(id);if(!sel)return;
    [...sel.options].forEach(o=>{
      const n=o.textContent.replace('（当前项目）','').trim();
      o.textContent=(n===curName)?curName+'（当前项目）':n;
    });
    if(id!=='s-project'){
      [...sel.options].forEach((o,i)=>{ if(o.textContent.includes(curName)){sel.selectedIndex=i;} });
    }
  });
}"""
assert old in s
s = s.replace(old, new, 1)
io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('select index follow fixed')
