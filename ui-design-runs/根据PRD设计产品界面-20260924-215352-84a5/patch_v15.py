# -*- coding: utf-8 -*-
"""原型 v1.5 patch：章节版本与草稿 / 通知中心 / 回收站 / 发布下架与撤回"""
import io
P = r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\console\index.html"
s = io.open(P, encoding='utf-8').read()

def rep(old, new, must=1):
    global s
    n = s.count(old)
    assert n == must, 'anchor %d != %d: %r' % (n, must, old[:60])
    s = s.replace(old, new)

# ── 1. CSS ──
rep(".usr-noti .dot{position:absolute;top:4px;right:4px;width:6px;height:6px;border-radius:50%;background:var(--up)}",
    """.usr-noti .dot{position:absolute;top:4px;right:4px;width:6px;height:6px;border-radius:50%;background:var(--up)}
.notipanel{position:fixed;top:64px;right:16px;width:340px;max-height:70vh;overflow:auto;background:var(--panel);border:1px solid var(--line);border-radius:12px;box-shadow:0 12px 40px rgba(0,0,0,.18);z-index:90;display:none;padding:10px 12px}
.notipanel.on{display:block}
.notipanel h4{font-size:13px;margin:8px 6px 6px;display:flex;align-items:center;gap:8px}
.notipanel .nt{border-radius:10px;padding:9px 10px;display:flex;gap:8px;align-items:flex-start;cursor:pointer}
.notipanel .nt:hover{background:var(--panel-2)}
.notipanel .nt .ic{width:18px;height:18px;flex:none;margin-top:1px;color:var(--ink-2)}
.notipanel .nt b{font-size:12.5px;display:block}
.notipanel .nt span{font-size:11.5px;color:var(--ink-2)}
.notipanel .nt .tag{margin-left:auto;flex:none}
.notipanel .nt.unread{background:rgba(22,108,107,.06)}
.notipanel .nt.unread b::before{content:'·';color:var(--up);font-weight:900;margin-right:2px}
.recpanel{position:fixed;inset:0;z-index:120;display:none;align-items:center;justify-content:center;background:rgba(10,12,14,.5)}
.recpanel.on{display:flex}
.recbox{width:560px;max-height:80vh;overflow:auto;background:var(--panel);border:1px solid var(--line);border-radius:14px;box-shadow:0 20px 60px rgba(0,0,0,.3)}
.recbox header{display:flex;align-items:center;gap:10px;padding:14px 18px;border-bottom:1px solid var(--line)}
.recbox header h3{font-size:15px}
.recbox .recg{padding:8px 18px 4px;font-size:12px;color:var(--ink-2);font-weight:600}
.recbox .reci{display:flex;align-items:center;gap:10px;padding:9px 18px;border-top:1px solid var(--line-2,var(--line));font-size:12.5px}
.recbox .reci:hover{background:var(--panel-2)}
.recbox .reci .ttl{font-weight:600}
.recbox .reci .sub2{color:var(--ink-2);font-size:11.5px}
.recbox .reci .cnt{margin-left:auto;color:var(--down);font-size:11.5px;flex:none}
.recbox .reci .op{display:inline-flex;gap:6px;flex:none}
.recbox .reci .op span{cursor:pointer;color:var(--accent)}
.recbox .reci .op span.danger{color:var(--down)}
.recbox .recfoot{padding:10px 18px;border-top:1px solid var(--line);font-size:11.5px;color:var(--ink-2);display:flex;align-items:center;gap:8px}
.verpanel{position:fixed;inset:0;z-index:120;display:none;align-items:center;justify-content:center;background:rgba(10,12,14,.5)}
.verpanel.on{display:flex}
.verbox{width:600px;max-height:80vh;overflow:auto;background:var(--panel);border:1px solid var(--line);border-radius:14px;box-shadow:0 20px 60px rgba(0,0,0,.3)}
.verbox header{display:flex;align-items:center;gap:10px;padding:14px 18px;border-bottom:1px solid var(--line)}
.verbox header h3{font-size:15px}
.verbox .veri{display:flex;align-items:center;gap:10px;padding:10px 18px;border-top:1px solid var(--line);font-size:12.5px}
.verbox .veri:hover{background:var(--panel-2)}
.verbox .veri b{font-weight:700}
.verbox .veri .sub2{color:var(--ink-2);font-size:11.5px}
.verbox .veri .tag{margin-left:auto}
.verbox .veri .op{margin-left:10px;flex:none}
.verbox .veri .op span{cursor:pointer;color:var(--accent);font-size:12px}
.verbox .veri.cur{background:rgba(22,108,107,.07)}
.verbox .veri .op span.dim{color:var(--ink-3);cursor:default}""")

# ── 2. 小说内容：版本按钮 + 草稿三态 ──
rep('''<span class="sp"></span>
                <button class="btn primary" data-toast="继续创作：按大纲接续本章，由主笔执行">继续创作</button>''',
    '''<span class="sp"></span>
                <button class="btn sm" id="nvVerBtn">v5 · 版本</button>
                <button class="btn primary" data-toast="继续创作：按大纲接续本章，由主笔执行">继续创作</button>''')
rep('''<div class="nbfoot"><span>自动保存中</span><span class="sp"></span><span>最近保存 14:32 · 本章修改可被章节对话引用</span></div>''',
    '''<div class="nbfoot"><span id="nvSaveState" class="tag neu">未保存</span><span id="nvSaveHint">输入停顿 2s 自动保存 · 最近保存 14:32</span><span class="sp"></span><span>本章修改可被章节对话引用</span></div>''')

# ── 3. 发布：整书下架按钮 ──
rep('''                <button class="btn" data-toast="编辑作品信息：封面 / 简介 / 分类（演示）">编辑信息</button>
                <button class="btn primary" data-toast="作品已提交本平台审核（演示）">上架</button>''',
    '''                <button class="btn" data-toast="编辑作品信息：封面 / 简介 / 分类（演示）">编辑信息</button>
                <button class="btn primary" id="pubOnBtn" data-toast="作品已提交本平台审核（演示）">上架</button>
                <button class="btn danger" id="pubOffBtn">下架作品</button>''')

# ── 4. 通知中心面板（usr 之后） ──
rep('''    <div class="acct-menu" id="acctMenu">''',
    '''    <div class="notipanel" id="notiPanel"><h4>通知中心 <span class="cnt" id="notiCnt"></span><span class="sp"></span><span class="op" id="notiClear" style="font-size:11.5px;cursor:pointer">全部已读</span></h4></div>
    <div class="acct-menu" id="acctMenu">''')

# ── 5. 回收站面板 / 版本面板（</body> 前插入） ──
rep('</body>', '''    <div class="verpanel" id="verPanel"><div class="verbox"><header><h3>章节版本 · 第 5 章</h3><span class="sp"></span><button class="btn sm" id="verClose">关闭</button></header><div id="verList"></div></div></div>
    <div class="recpanel" id="recPanel"><div class="recbox"><header><h3>回收站</h3><span class="cnt">删除后保留 90 天，到期自动清空</span><span class="sp"></span><button class="btn sm" id="recClose">关闭</button></header><div id="recList"></div><div class="recfoot">3 天前删除的项目将在 87 天后自动清空 · 彻底删除不可恢复</div></div></div>
</body>''')

# ── 6. JS：版本 / 草稿 / 通知 / 回收站 / 下架 ──
js_block = r'''
/* ── v1.5：章节版本与回滚 ── */
const nvVerBtn=document.getElementById('nvVerBtn'),verPanel=document.getElementById('verPanel'),verList=document.getElementById('verList');
const VERS=[['v7','09-30 14:38','手动 · 存为版本','当前版本','回滚自 v6'],['v6','09-30 14:32','自动保存','初稿续写 · 引用章节对话','回滚自 v5'],['v5','09-29 22:10','任务回写','审校修改落稿（拾光）','回滚自 v4'],['v4','09-29 21:47','对话产物','「写进大纲」落库','回滚自 v3'],['v3','09-29 09:15','自动保存','凌晨草稿','回滚自 v2'],['v2','09-28 20:02','手动 · 存为版本','大纲扩写','回滚自 v1'],['v1','09-28 19:40','自动保存','首次创建','—']];
function openVer(){verPanel.classList.add('on');renderVer();}
function renderVer(){
  verList.innerHTML=VERS.map((v,i)=>'<div class="veri'+(i===0?' cur':'')+'"><b>'+v[0]+'</b><span class="sub2">'+v[1]+' · '+v[2]+'</span><span class="tag neu">'+v[3]+'</span><span class="op">'+(i===0?'<span class="dim">当前</span>':'<span class="vrb" data-v="'+v[0]+'" data-d="'+v[3]+'">回滚</span>')+'</span></div>').join('');
}
if(nvVerBtn)nvVerBtn.onclick=openVer;
if(verPanel)verPanel.addEventListener('click',e=>{
  if(e.target.id==='verClose'||e.target===verPanel){verPanel.classList.remove('on');return;}
  const b=e.target.closest('.vrb');if(!b)return;
  toast('已回滚到 '+b.dataset.v+'（'+b.dataset.d+'）· 生成新版本并标记「回滚自 vN」，历史保留可再次回滚');
  verPanel.classList.remove('on');
});
/* ── 草稿三态演示 ── */
const nvText=document.getElementById('nvText'),nvSaveState=document.getElementById('nvSaveState'),nvSaveHint=document.getElementById('nvSaveHint');
let nvSaveTimer=null;
if(nvText)nvText.addEventListener('input',()=>{
  nvSaveState.textContent='未保存';nvSaveState.className='tag warn';
  clearTimeout(nvSaveTimer);
  nvSaveTimer=setTimeout(()=>{nvSaveState.textContent='已保存';nvSaveState.className='tag ok';
    const d=new Date(),hh=String(d.getHours()).padStart(2,'0'),mm=String(d.getMinutes()).padStart(2,'0');
    nvSaveHint.textContent='输入停顿 2s 自动保存 · 最近保存 '+hh+':'+mm;},2000);
});

/* ── v1.5：通知中心 ── */
const notiPanel=document.getElementById('notiPanel');
const NOTI_ITEMS=[
  ['ic-bell','验收提醒','任务「审校第 5 章」已完成待验收，点击前往任务详情',1,'tasks'],
  ['ic-bell','定时结果','每日 21:00 发布最新章节 · 本次已发布第 4 章',0,'sched'],
  ['ic-bell','任务失败','模型 DeepSeek 调用超时已自动回退 GPT · 任务继续执行',0,'tasks'],
  ['ic-bell','发布预检','第 5 章通过预检（敏感词 0 · 字数达标）',0,'publish'],
  ['ic-bell','市场通知','《萧远行传奇》第 4 章已上架 · 追更读者 +12',0,'market']];
function renderNoti(){
  notiPanel.querySelectorAll('.nt').forEach(x=>x.remove());
  const unread=NOTI_ITEMS.filter(n=>n[3]).length;
  document.getElementById('notiCnt').textContent=unread?'· '+unread+' 未读':'全部已读';
  NOTI_ITEMS.forEach(n=>{
    const d=document.createElement('div');d.className='nt'+(n[3]?' unread':'');
    d.innerHTML='<svg class="ic '+n[1]+'" viewBox="0 0 256 256" fill="currentColor"><path d="M221.8,175.94C216.25,166.38,208,139.33,208,104a80,80,0,1,0-160,0c0,35.34-8.26,62.38-13.81,71.94A16,16,0,0,0,48,200H88.81a40,40,0,0,0,78.38,0H208a16,16,0,0,0,13.8-24.06ZM128,216a24,24,0,0,1-22.62-16h45.24A24,24,0,0,1,128,216ZM48,184c7.7-13.24,16-43.92,16-80a64,64,0,1,1,128,0c0,36.05,8.28,66.73,16,80Z"/></svg><div><b>'+n[0]+'</b><span>'+n[1]+'</span></div><span class="tag '+(n[3]?'warn':'neu')+'">'+(n[3]?'未读':'已读')+'</span>';
    d.onclick=()=>{n[3]=0;renderNoti();notiPanel.classList.remove('on');const dot=notiBtn.querySelector('.dot');if(dot)dot.style.display='none';if(window.goView)goView(n[4]);toast('已跳转：'+n[0]);};
    notiPanel.appendChild(d);
  });
}
if(notiBtn)notiBtn.onclick=e=>{e.stopPropagation();const on=notiPanel.classList.contains('on');notiPanel.classList.remove('on');if(!on){renderNoti();notiPanel.classList.add('on');}};
document.addEventListener('click',e=>{if(notiPanel&&!notiPanel.contains(e.target)&&e.target!==notiBtn)notiPanel.classList.remove('on');});
document.getElementById('notiClear').onclick=e=>{e.stopPropagation();NOTI_ITEMS.forEach(n=>n[3]=0);renderNoti();const dot=notiBtn.querySelector('.dot');if(dot)dot.style.display='none';toast('全部已读');};

/* ── v1.5：回收站 ── */
const recPanel=document.getElementById('recPanel'),recList=document.getElementById('recList');
const REC_ITEMS=[
  ['g','项目','3 项 · 删除后 90 天自动清空',null],
  ['p','萧远行传奇（已删）','09-28 删除 · 87 天后清空 · 含 6 章 / 12 任务 / 8 会话','restore'],
  ['p','雾都来信（已删）','09-29 删除 · 86 天后清空 · 含 3 章 / 5 任务','restore'],
  ['p','旧稿合集（已删）','09-25 删除 · 82 天后清空 · 含 2 章','restore'],
  ['g','会话','4 项',null],
  ['s','「与青鸾的对话」','09-30 删除 · 88 天后清空','restore'],
  ['s','「大纲讨论」','09-28 删除 · 87 天后清空','restore'],
  ['g','章节','2 项',null],
  ['c','第 3 章 · 头盔密码（旧版）','09-27 删除 · 85 天后清空','restore']];
function openRec(){recPanel.classList.add('on');renderRec();}
function renderRec(){
  recList.innerHTML=REC_ITEMS.map((r,i)=>{
    if(r[0]==='g')return '<div class="recg">'+r[1]+' · '+r[2]+'</div>';
    return '<div class="reci" data-i="'+i+'"><span class="ttl">'+r[1]+'</span><span class="sub2">'+r[2]+'</span><span class="cnt">'+(r[3]==='restore'?'可恢复':'—')+'</span><span class="op"><span class="rb" data-i="'+i+'">恢复</span><span class="danger rd" data-i="'+i+'">彻底删除</span></span></div>';
  }).join('');
}
recList.addEventListener('click',e=>{
  const rb=e.target.closest('.rb'),rd=e.target.closest('.rd');if(!rb&&!rd)return;
  const i=+(rb||rd).dataset.i;const it=REC_ITEMS[i];
  if(rb){toast('已恢复「'+it[1].replace('（已删）','')+'」· 引用完整性校验通过（演示）');}
  else{if(confirm('彻底删除「'+it[1]+'」？此操作不可恢复。')){toast('已彻底删除（演示）');}}
});
if(document.getElementById('recClose'))document.getElementById('recClose').onclick=()=>recPanel.classList.remove('on');
recPanel.addEventListener('click',e=>{if(e.target===recPanel)recPanel.classList.remove('on');});

/* ── v1.5：发布 · 下架与撤回 ── */
const pubOffBtn=document.getElementById('pubOffBtn');
if(pubOffBtn)pubOffBtn.onclick=()=>{
  if(confirm('下架整部作品？市场详情与追更 / 收藏列表将移除该作品，已阅读记录保留。')){toast('已下架（演示）· 重新上架后热度与追更数保留');}
};
document.querySelectorAll('#pubtbody tr .op').forEach(op=>{
  const t=op.textContent.trim();
  if(t==='下架')op.onclick=e=>{
    e.stopPropagation();
    if(confirm('撤回「'+op.closest('tr').querySelector('.ttl').textContent+'」？市场阅读页将显示「章节已撤回」，追更读者将收到通知。')){
      const tr=op.closest('tr');
      tr.querySelector('.tag').textContent='已撤回';tr.querySelector('.tag').className='tag warn';
      op.textContent='重新发布';op.dataset.toast='重新发布：章节回到待发布（演示）';
      toast('已撤回章节 · 追更读者已收到通知（演示）');
    }
  };
  else if(t==='发布')op.onclick=e=>{
    e.stopPropagation();
    toast('预检通过并发布（演示）');
    const tr=op.closest('tr');
    tr.querySelector('.tag').textContent='已发布';tr.querySelector('.tag').className='tag ok';
    op.textContent='下架';op.dataset.toast='已下架（演示）';
  };
});
'''
rep('''/* ── 我的项目：⋯ 更多操作菜单（导入 / 新建 / 回收站） ── */''', js_block + '''
/* ── 我的项目：⋯ 更多操作菜单（导入 / 新建 / 回收站） ── */''')

# 回收站菜单项 → 打开回收站面板
rep("toast(a==='import'?'导入项目：从 OpenNovel 数据 / Markdown / 文档迁移项目与章节':a==='new'?'新建项目：选择空白稿本或导入大纲':'回收站：0 个项目 · 删除后保留 90 天，到期自动清空');",
    "if(a==='recycle'){openRec();}else{toast(a==='import'?'导入项目：从 OpenNovel 数据 / Markdown / 文档迁移项目与章节':'新建项目：选择空白稿本或导入大纲');}")

io.open(P, 'w', encoding='utf-8').write(s)
print('OK v1.5 applied')
