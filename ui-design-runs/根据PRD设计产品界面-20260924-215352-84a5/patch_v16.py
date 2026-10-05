# -*- coding: utf-8 -*-
"""原型 v1.6 patch：对话中心深度完善 —— 置顶分组 / 停止生成 / 上下文引用卡"""
import io
P = r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\console\index.html"
s = io.open(P, encoding='utf-8').read()

def rep(old, new, must=1):
    global s
    n = s.count(old)
    assert n == must, 'anchor %d != %d: %r' % (n, must, old[:70])
    s = s.replace(old, new)

# 1. CSS：置顶分组 + 停止按钮 + 引用卡
rep('''.ctxpanel{position:fixed;top:196px;right:64px;width:290px;background:var(--bg);border:1px solid var(--border);border-radius:14px;box-shadow:0 8px 24px rgba(0,0,0,.12);padding:10px;z-index:60;display:none}
.ctxpanel.on{display:block}
.ctxitem{display:flex;gap:8px;align-items:center;padding:7px 8px;border-radius:8px;cursor:pointer;font-size:12px}''',
    '''.conv.pin{border-color:var(--accent);box-shadow:0 0 0 1px var(--accent) inset}
.conv.pin .meta b::after{content:" · 置顶";font-size:10.5px;color:var(--accent);font-weight:500}
.pin-grp{font-size:11px;color:var(--accent);font-weight:600;padding:4px 6px 2px;letter-spacing:.5px}
.stopsend{display:none;align-items:center;gap:4px;background:var(--bg2);border:1px solid var(--border);color:var(--ink-2);border-radius:20px;font-size:12px;padding:6px 12px;cursor:pointer;position:absolute;top:8px;right:14px;z-index:5}
.stopsend.on{display:flex}
.stopsend:hover{color:var(--danger);border-color:var(--danger)}
.ctxpanel{position:fixed;top:196px;right:64px;width:300px;background:var(--bg);border:1px solid var(--border);border-radius:14px;box-shadow:0 8px 24px rgba(0,0,0,.12);padding:10px;z-index:60;display:none}
.ctxpanel.on{display:block}
.ctxitem{display:flex;gap:8px;align-items:center;padding:7px 8px;border-radius:8px;cursor:pointer;font-size:12px}
.refcard{display:flex;gap:8px;align-items:flex-start;border:1px solid var(--border);border-radius:10px;padding:8px 9px;margin-bottom:6px;cursor:pointer;background:var(--card);transition:border-color .15s}
.refcard:hover{border-color:var(--accent)}
.refcard.on{border-color:var(--accent);box-shadow:0 0 0 1px var(--accent) inset}
.refcard .rc-ic{font-size:15px;line-height:1.2}
.refcard b{display:block;font-size:12.5px;margin-bottom:2px}
.refcard span{font-size:11.5px;color:var(--ink-3);display:block}
.refcard .rc-chk{margin-left:auto;color:var(--ink-3);font-size:12px;padding-top:2px}''')

# 2. 置顶增强（分组头 + pin 类 + 可取消）
rep("""menuAt([['置顶',0,()=>{const g=document.querySelector('#convs .conv-grp');conv.classList.remove('muted');g.parentNode.insertBefore(conv,g);toast('已置顶「'+raw+'」');}],""",
    """menuAt([['置顶',0,()=>{const grp=document.querySelector('#convs .conv-grp');conv.classList.remove('muted');conv.classList.add('pin');grp.parentNode.insertBefore(conv,grp);let pg=document.querySelector('#convs .pin-grp');if(!pg){pg=document.createElement('div');pg.className='pin-grp';pg.textContent='置顶';}grp.parentNode.insertBefore(pg,grp);toast('已置顶「'+raw+'」（可再次置顶取消）');}],
   ['取消置顶',0,()=>{conv.classList.remove('pin');const pg=document.querySelector('#convs .pin-grp');if(pg&&!document.querySelectorAll('#convs .conv.pin').length)pg.remove();toast('已取消置顶「'+raw+'」');}],""")

# 3. 停止生成：改造 dlgReply 流式（思考/流式期显示停止按钮）
rep("""function dlgReply(who,txt){
  const t=document.createElement('div');t.className='msg thinking';
  t.innerHTML='<span class="av" style="background:'+dlgPColor(who)+'">'+who[0]+'</span><div><div class="bub"><span class="dot"></span><span class="dot"></span><span class="dot"></span>&nbsp; 正在组织回答…</div></div>';
  dlgBox().appendChild(t);dlgBox().scrollTop=dlgBox().scrollHeight;
  const pool=DIALOG_REPLIES[who]||DIALOG_REPLIES['青鸾'];
  const r=pool[Math.floor(Math.random()*pool.length)];
  setTimeout(()=>{
    t.classList.remove('thinking');
    const bub=t.querySelector('.bub');bub.textContent='';
    let i=0;
    const iv=setInterval(()=>{
      bub.textContent+=r[i++];
      if(i>=r.length){clearInterval(iv);
        const tm=document.createElement('div');tm.className='tm num';tm.textContent=dlgTime();
        const wrap=t.querySelector('div');wrap.appendChild(tm);
        dlgCount++;
        if(dlgCount%2===0){
          dlgAdd('<div class="msg"><span class="av" style="background:'+dlgPColor(who)+'">'+who[0]+'</span><div><div class="mcard"><b>已生成产物 · 章节片段</b><span>'+who+' 依据本次讨论产出「第 5 章扩写 · 橘猫抢舱」片段（约 320 字）</span><button data-toast="打开产物：进入第 5 章编辑器审阅">打开产物</button></div><div class="tm num">'+dlgTime()+'</div></div></div>','msg');
          toast(who+' 已产出章节片段，可从卡片打开');
        }
      }
    },60);
  },900);
}""",
    """function dlgReply(who,txt){
  const t=document.createElement('div');t.className='msg thinking';
  t.innerHTML='<span class="av" style="background:'+dlgPColor(who)+'">'+who[0]+'</span><div><div class="bub"><span class="dot"></span><span class="dot"></span><span class="dot"></span>&nbsp; 正在组织回答…</div></div>';
  dlgBox().appendChild(t);dlgBox().scrollTop=dlgBox().scrollHeight;
  const pool=DIALOG_REPLIES[who]||DIALOG_REPLIES['青鸾'];
  const r=pool[Math.floor(Math.random()*pool.length)];
  const stopBtn=document.createElement('button');stopBtn.className='stopsend on';stopBtn.textContent='■ 停止生成';
  dlgBox().appendChild(stopBtn);
  let stopped=false;
  stopBtn.onclick=()=>{stopped=true;clearInterval(iv);t.classList.remove('thinking');
    const bub=t.querySelector('.bub');bub.textContent=(bub.textContent||'')+'…（已停止生成）';
    const tm=document.createElement('div');tm.className='tm num';tm.textContent=dlgTime();
    const wrap=t.querySelector('div');wrap.appendChild(tm);stopBtn.classList.remove('on');
    toast('已停止生成，可「重新生成」继续');};
  const iv=setInterval(()=>{if(stopped){clearInterval(iv);return;}
    bub.textContent+=r[i++];dlgBox().scrollTop=dlgBox().scrollHeight;
    if(i>=r.length){clearInterval(iv);stopBtn.classList.remove('on');
      const tm=document.createElement('div');tm.className='tm num';tm.textContent=dlgTime();
      const wrap=t.querySelector('div');wrap.appendChild(tm);
      dlgCount++;
      if(dlgCount%2===0){
        dlgAdd('<div class="msg"><span class="av" style="background:'+dlgPColor(who)+'">'+who[0]+'</span><div><div class="mcard"><b>已生成产物 · 章节片段</b><span>'+who+' 依据本次讨论产出「第 5 章扩写 · 橘猫抢舱」片段（约 320 字）</span><button data-toast="打开产物：进入第 5 章编辑器审阅">打开产物</button></div><div class="tm num">'+dlgTime()+'</div></div></div>','msg');
        toast(who+' 已产出章节片段，可从卡片打开');
      }
    }
  },60);
  return t;
}""")

# 4. 上下文引用卡：替换 ctxPanel 渲染
rep("""ctxPanel.innerHTML='<div class="hd" style="font-size:12px;color:var(--fg3);padding:4px 6px 8px">注入当前会话的上下文（勾选即切换）</div>'+CTX_POOL.map((c,i)=>'<label class="ctxitem"><input type="checkbox" '+(i<3?'checked':'')+' data-c="'+c+'"/><span>'+c+'</span></label>').join('');""",
    """ctxPanel.innerHTML='<div class="hd" style="font-size:12px;color:var(--fg3);padding:4px 6px 8px">注入当前会话的上下文 · 点击卡片勾选 / 取消（含章节 / 设定 / 任务快照）</div>'+CTX_CARDS.map((c,i)=>'<div class="refcard'+(i<3?' on':'')+'" data-c="'+c.t+'"><span class="rc-ic">'+c.i+'</span><div><b>'+c.t+'</b><span>'+c.d+'</span></div><span class="rc-chk">'+(i<3?'✓':'＋')+'</span></div>').join('');""")

# 5. CTX_CARDS 数据 + 引用卡点击逻辑（插在 CTX_POOL 定义后）
rep("""const CTX_POOL=['设定库 · 全书世界观','大纲 · 主线 + 卷纲','第 4 章 · 星际快递风波','第 5 章 · 章节大纲','角色卡 · 青鸾','灵感卡 · 冲突升级 ×3'];""",
    """const CTX_POOL=['设定库 · 全书世界观','大纲 · 主线 + 卷纲','第 4 章 · 星际快递风波','第 5 章 · 章节大纲','角色卡 · 青鸾','灵感卡 · 冲突升级 ×3'];
const CTX_CARDS=[
 {i:'📖',t:'章节目录 · 第 5 章草稿',d:'星际快递风波 · 初稿 1,240 字 · v5 版本'},
 {i:'📚',t:'设定库 · 世界观 + 人物卡',d:'星际快递 / 鸽巢站 · 青鸾 / 墨渊'},
 {i:'📌',t:'任务快照 · 续写任务 T-12',d:'自动续写 2,600 字 · 主笔青鸾 · 18:30 前出稿'},
 {i:'💡',t:'灵感卡 · 冲突升级 ×3',d:'橘猫抢舱 / 空白签收单 / 密级印'},
 {i:'🗂',t:'角色卡 · 青鸾',d:'主笔 · 节奏感强 · 擅压缩开篇'},
 {i:'🧩',t:'伏笔图谱 · 头盔密码',d:'第 3 章埋设 · 待第 5 章回收'}
];""")

# 6. ctxPanel change 逻辑适配卡片点击
rep("""ctxPanel.addEventListener('change',()=>{
  const on=ctxPanel.querySelectorAll('input:checked');
  const short=[...on].map(i=>i.dataset.c.split(' · ')[0]).slice(0,3).join(' + ');
  ctxBtn.textContent='🧩 上下文 · '+(short||'未注入')+' ▾';
  toast('上下文已更新：'+on.length+' 项注入当前会话');
});""",
    """ctxPanel.addEventListener('click',e=>{
  const card=e.target.closest('.refcard');if(!card)return;
  card.classList.toggle('on');
  const on=card.classList.contains('on');
  card.querySelector('.rc-chk').textContent=on?'✓':'＋';
  const n=ctxPanel.querySelectorAll('.refcard.on').length;
  const short=[...ctxPanel.querySelectorAll('.refcard.on')].map(i=>i.dataset.c.split(' · ')[0]).slice(0,3).join(' + ');
  ctxBtn.textContent='🧩 上下文 · '+(short||'未注入')+' ▾';
  toast('上下文已更新：'+n+' 项注入当前会话');
});""")
io.open(P, 'w', encoding='utf-8').write(s)
print('OK v1.6 applied')
