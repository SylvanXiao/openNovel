# -*- coding: utf-8 -*-
import io
p = r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\console\index.html"
s = io.open(p, encoding='utf-8').read()

# ═══ 4. 市场 JS：追更 / 收藏 tab + 联动 ═══
old_anchor = 'const mktHome=document.querySelector(\'.mkt-home\'),mktBook=document.getElementById(\'mktBook\');'
new_js = '''const mktHome=document.querySelector('.mkt-home'),mktBook=document.getElementById('mktBook');
/* 追更 / 收藏 数据与渲染 */
let MKT_FOLLOW=['xinghai','dangpu','lifadian'];
let MKT_STAR=['changan','wuye','huangyuan'];
const mktGrid=document.getElementById('mktGrid'),mktFollow=document.getElementById('mktFollow'),
      mktStar=document.getElementById('mktStar'),mktEmpty=document.getElementById('mktEmpty'),
      mktFilters=document.querySelector('.mkt-filters');
function mkRowHTML(bid,mode){const b=MKT[bid];
  const isFollow=MKT_FOLLOW.includes(bid),isStar=MKT_STAR.includes(bid);
  const chs=b.chs.length;
  const sub=mode==='follow'
    ? (chs?('已更新至 '+chs+' 章 · 最新章节：'+b.chs[chs-1][0].split(' · ')[1]):'尚未发布章节')
    : (chs?('连载中 · 已发布 '+chs+' 章'):'审核中 · 暂未上架');
  return '<div class="mkrow" data-bk="'+bid+'">'
    +'<div class="mkcover" style="background:'+b.grad+'">'+b.cover+'</div>'
    +'<div class="mkinfo"><b>'+b.title+'</b><p>'+b.author+' · '+sub+'</p></div>'
    +'<div class="mkstate">'
    +(mode==='follow'
      ? (isFollow?'<span class="tag warn">有更新</span><button class="btn sm" data-unfollow="'+bid+'">取消追更</button>'
                 :'<span class="tag neu">未追更</span><button class="btn sm primary" data-dofollow="'+bid+'">追更</button>')
      : (isStar?'<span class="tag ok">已收藏</span><button class="btn sm" data-unstar="'+bid+'">取消收藏</button>'
               :'<span class="tag neu">未收藏</span><button class="btn sm primary" data-dostar="'+bid+'">收藏</button>'))
    +'</div></div>';
}
function renderMktLists(){
  mktFollow.innerHTML=MKT_FOLLOW.length
    ? '<div class="mkt-list">'+MKT_FOLLOW.map(bid=>mkRowHTML(bid,'follow')).join('')+'</div>'
    : '<div class="mkempty">还没有追更的作品 · 在发现页或详情页点「追更」即可加入</div>';
  mktStar.innerHTML=MKT_STAR.length
    ? '<div class="mkt-list">'+MKT_STAR.map(bid=>mkRowHTML(bid,'star')).join('')+'</div>'
    : '<div class="mkempty">还没有收藏的作品 · 在详情页点「收藏」即可加入</div>';
  mktFollow.querySelectorAll('.mkrow').forEach(r=>r.addEventListener('click',e=>{
    if(e.target.closest('button'))return;
    mktOpen(r.dataset.bk);
  }));
  mktStar.querySelectorAll('.mkrow').forEach(r=>r.addEventListener('click',e=>{
    if(e.target.closest('button'))return;
    mktOpen(r.dataset.bk);
  }));
  mktFollow.querySelectorAll('[data-unfollow]').forEach(b=>b.addEventListener('click',e=>{
    e.stopPropagation();MKT_FOLLOW=MKT_FOLLOW.filter(x=>x!==b.dataset.unfollow);renderMktLists();
    toast('已取消追更');}));
  mktFollow.querySelectorAll('[data-dofollow]').forEach(b=>b.addEventListener('click',e=>{
    e.stopPropagation();MKT_FOLLOW.push(b.dataset.dofollow);renderMktLists();
    toast('已加入追更 · 新章节发布会提醒你');}));
  mktStar.querySelectorAll('[data-unstar]').forEach(b=>b.addEventListener('click',e=>{
    e.stopPropagation();MKT_STAR=MKT_STAR.filter(x=>x!==b.dataset.unstar);renderMktLists();
    toast('已取消收藏');}));
  mktStar.querySelectorAll('[data-dostar]').forEach(b=>b.addEventListener('click',e=>{
    e.stopPropagation();MKT_STAR.push(b.dataset.dostar);renderMktLists();
    toast('已收藏');}));
}
document.querySelectorAll('#mktTabs span').forEach(t=>t.addEventListener('click',()=>{
  document.querySelectorAll('#mktTabs span').forEach(x=>x.classList.remove('on'));
  t.classList.add('on');
  const mt=t.dataset.mt;
  mktGrid.style.display=mt==='discover'?'':'none';
  mktFollow.style.display=mt==='follow'?'':'none';
  mktStar.style.display=mt==='star'?'':'none';
  mktEmpty.style.display='none';
  mktFilters.style.display=mt==='discover'?'':'none';
  mktEmpty.style.display='none';
  if(mt==='follow'&&!MKT_FOLLOW.length)mktEmpty.style.display='';
  if(mt==='star'&&!MKT_STAR.length)mktEmpty.style.display='';
}));
renderMktLists();
'''
assert old_anchor in s
s = s.replace(old_anchor, new_js, 1)

# 详情「追更/收藏」按钮联动：mktOpen 里更新按钮状态
old_open = '''  document.getElementById('mkStats').textContent=b.stats;'''
new_open = '''  document.getElementById('mkStats').textContent=b.stats;
  const fb=document.getElementById('mkFollowBtn'),sb=document.getElementById('mkStarBtn');
  const fOn=MKT_FOLLOW.includes(bid),sOn=MKT_STAR.includes(bid);
  fb.textContent=fOn?'已追更':'追更';
  fb.classList.toggle('primary',!fOn);
  fb.onclick=()=>{ if(!MKT_FOLLOW.includes(bid)){MKT_FOLLOW.push(bid);renderMktLists();}
    fb.textContent='已追更';fb.classList.remove('primary');toast('已加入追更 · 新章节发布会提醒你（演示）');};
  sb.textContent=sOn?'已收藏':'收藏';
  sb.onclick=()=>{ if(!MKT_STAR.includes(bid)){MKT_STAR.push(bid);renderMktLists();}
    sb.textContent='已收藏';toast('已收藏（演示）');};'''
assert old_open in s
s = s.replace(old_open, new_open, 1)

io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('market tabs js done')
