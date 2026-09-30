# -*- coding: utf-8 -*-
import io
p = r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\console\index.html"
s = io.open(p, encoding='utf-8').read()

# 1. 全局 curPrj：声明在 platTitles 之后、goView 之前
old_gt = "const platTitles={partners:['伙伴 · 平台级智能体库','平台级 · 归属平台 · 项目按需调用'],sched:['定时任务 · 平台级','平台级 · 支持项目级定时任务'],ability:['能力 · 平台级','平台级 · 技能 / 插件 / MCP'],model:['模型管理','平台级 · 供应商 / Key / 调度链'],appearance:['外观','平台级 · 主题与阅读风格']};"
new_gt = old_gt + "\nlet curPrj='0';"
assert old_gt in s
s = s.replace(old_gt, new_gt, 1)

# 2. goView 恢复选中：data-prj="0" → data-prj="' + curPrj + '"（跟随当前项目）
old_gv = "  if(!platTitles[v]){const cur=document.querySelector('.side .prj[data-prj=\"0\"]');if(cur)cur.classList.add('on');}"
new_gv = "  if(!platTitles[v]){const cur=document.querySelector('.side .prj[data-prj=\"'+curPrj+'\"]');if(cur)cur.classList.add('on');}"
assert old_gv in s
s = s.replace(old_gv, new_gv, 1)

# 3. selectPrj 块重写：curPrj 赋值 + 弹窗项目默认跟随
old_sp = """const prjNames=['萧远行传奇','雾都来信'];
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
new_sp = """const prjNames=['萧远行传奇','雾都来信'];
const prjSubs=['科幻 · 轻松幽默 · 第 5 章写作中','悬疑 · 冷硬 · 大纲阶段'];
function syncProjectSelects(){
  const curName=prjNames[+curPrj];
  ['f-project','d-project','s-project'].forEach(id=>{
    const sel=document.getElementById(id);if(!sel)return;
    [...sel.options].forEach(o=>{
      const n=o.textContent.replace('（当前项目）','').trim();
      o.textContent=(n===curName)?curName+'（当前项目）':n;
    });
  });
}
document.querySelectorAll('.side .prj').forEach(p=>p.addEventListener('click',e=>{
  if(e.target.closest('.more'))return;
  curPrj=p.dataset.prj;
  document.querySelectorAll('.side .prj').forEach(x=>x.classList.remove('on'));
  p.classList.add('on');
  goView('dash');
  const hd=document.getElementById('hdPrj'),ht=document.getElementById('hdTitle'),hs=hd.querySelector('.sub');
  ht.textContent=prjNames[+curPrj];
  hs.textContent=prjSubs[+curPrj];
  syncProjectSelects();
  toast('已切换到项目「'+prjNames[+curPrj]+'」');
}));"""
assert old_sp in s
s = s.replace(old_sp, new_sp, 1)

io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('curPrj state fixed')
