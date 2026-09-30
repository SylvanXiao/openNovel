# -*- coding: utf-8 -*-
import io
p = r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\console\index.html"
s = io.open(p, encoding='utf-8').read()

anchor = "document.querySelectorAll('#tabs button,[data-go-view]').forEach(el=>el.addEventListener('click',e=>{\n  e.preventDefault();const v=el.dataset.v||el.dataset.goView;goView(v);}));"
add = anchor + """

/* ── 选择项目：点击侧栏项目 → 选中并切回项目工作台 ── */
const prjNames=['萧远行传奇','雾都来信'];
const prjSubs=['科幻 · 轻松幽默 · 第 5 章写作中','悬疑 · 冷硬 · 大纲阶段'];
document.querySelectorAll('.side .prj').forEach(p=>p.addEventListener('click',e=>{
  if(e.target.closest('.more'))return;
  const idx=p.dataset.prj;
  document.querySelectorAll('.side .prj').forEach(x=>x.classList.remove('on'));
  p.classList.add('on');
  goView('dash');
  const hd=document.getElementById('hdPrj'),ht=document.getElementById('hdTitle'),hs=hd.querySelector('.sub');
  ht.textContent=prjNames[+idx]||prjNames[0];
  hs.textContent=prjSubs[+idx]||prjSubs[0];
  toast('已切换到项目「'+(prjNames[+idx]||prjNames[0])+'」');
}));"""
assert anchor in s
s = s.replace(anchor, add, 1)
io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('prj select added')
