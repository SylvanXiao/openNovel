# -*- coding: utf-8 -*-
"""对话中心 v2 patch：会话管理 / 消息流 / 输入区 / 上下文 / 联动"""
import io, sys
P = r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\console\index.html"
s = io.open(P, encoding='utf-8').read()

def rep(old, new, must=1):
    global s
    n = s.count(old)
    assert n == must, 'anchor count %d != %d: %r' % (n, must, old[:60])
    s = s.replace(old, new)

# ── 1. CSS：对话中心 v2 追加（插在 .composer input 规则前） ──
css_old = ".composer input{flex:1;border:1px solid var(--border);border-radius:var(--r-pill);padding:9px 16px;"
css_new = ("""/* 对话中心 v2 */
.cntbtn{display:inline-flex;align-items:center;gap:6px;background:var(--bg2);border:1px solid var(--border);border-radius:var(--r-pill);padding:4px 12px;font-size:12px;color:var(--fg2);cursor:pointer}
.cntbtn:hover{border-color:var(--accent)}
.dlg-main .panel{position:relative}
.ctxpanel{position:absolute;top:44px;right:60px;width:290px;background:var(--bg);border:1px solid var(--border);border-radius:14px;box-shadow:0 8px 24px rgba(0,0,0,.12);padding:10px;z-index:60;display:none}
.ctxpanel.on{display:block}
.ctxitem{display:flex;gap:8px;align-items:center;padding:7px 8px;border-radius:8px;cursor:pointer;font-size:12px}
.ctxitem:hover{background:var(--bg2)}
.ctxitem input{accent-color:var(--accent)}
.dlgmenu{position:fixed;background:var(--bg);border:1px solid var(--border);border-radius:12px;box-shadow:0 8px 24px rgba(0,0,0,.12);padding:6px;z-index:99;display:block;min-width:150px}
.dlgmenu div{padding:8px 12px;border-radius:8px;cursor:pointer;font-size:13px}
.dlgmenu div:hover{background:var(--bg2)}
.dlgmenu div.danger{color:var(--down)}
.conv{position:relative}
.convops{opacity:0;position:absolute;right:6px;top:50%;transform:translateY(-50%);background:var(--bg);border:1px solid var(--border);border-radius:8px;width:22px;height:22px;line-height:20px;text-align:center;font-size:14px;cursor:pointer;color:var(--fg2)}
.conv:hover .convops{opacity:1}
.msg{position:relative}
.msgops{position:absolute;top:2px;right:0;display:flex;gap:2px;background:var(--bg);border:1px solid var(--border);border-radius:10px;padding:3px 4px;box-shadow:0 4px 12px rgba(0,0,0,.1);opacity:0;transition:opacity .15s;z-index:5}
.msg:hover .msgops{opacity:1}
.msgops button{border:0;background:transparent;font-size:11px;color:var(--fg2);padding:2px 6px;border-radius:6px;cursor:pointer}
.msgops button:hover{background:var(--bg2);color:var(--fg)}
.msys{text-align:center;color:var(--fg3);font-size:11px;padding:2px 0}
.msys .syschip{display:inline-block;background:var(--bg2);border-radius:8px;padding:2px 10px}
.mcard{border:1px solid var(--border);border-left:3px solid var(--accent);border-radius:10px;padding:8px 12px;background:var(--bg2);font-size:12px;max-width:400px}
.mcard b{display:block;font-size:13px;margin-bottom:2px}
.mcard span{color:var(--fg2);display:block;margin-bottom:6px}
.mcard button{border:1px solid var(--accent);color:var(--accent);background:transparent;border-radius:8px;padding:3px 10px;font-size:12px;cursor:pointer}
.mcard button:hover{background:var(--accent);color:#fff}
.thinking .bub{display:flex;align-items:center;gap:6px;color:var(--fg3)}
.dot{width:6px;height:6px;border-radius:50%;background:var(--fg3);animation:blink 1.2s infinite}
.dot:nth-child(2){animation-delay:.2s}.dot:nth-child(3){animation-delay:.4s}
@keyframes blink{0%,100%{opacity:.25}50%{opacity:1}}
.atdrop{position:absolute;bottom:60px;left:16px;width:240px;background:var(--bg);border:1px solid var(--border);border-radius:12px;box-shadow:0 8px 24px rgba(0,0,0,.12);padding:6px;z-index:61;display:none}
.atdrop.on{display:block}
.atitem{display:flex;gap:8px;align-items:center;padding:6px 8px;border-radius:8px;cursor:pointer;font-size:12px}
.atitem:hover{background:var(--bg2)}
.atdrop .hd,.atitem small{color:var(--fg3)}
.atchips{display:flex;flex-wrap:wrap;gap:4px;padding:0 16px 4px;min-height:0}
.skillchip{display:inline-block;background:var(--bg2);border:1px solid var(--border);border-radius:10px;padding:2px 10px;font-size:12px;color:var(--accent);cursor:pointer}
.composer{flex-wrap:wrap}
.composer textarea{flex:1;border:1px solid var(--border);border-radius:18px;padding:9px 16px;font:inherit;color:var(--fg);background:var(--bg2);resize:none;min-height:38px;max-height:120px;line-height:1.45}
.composer textarea:focus{outline:none;border-color:var(--accent)}
.quote{display:inline-block;border-left:3px solid var(--accent);background:var(--bg2);padding:4px 10px;border-radius:0 8px 8px 0;font-size:12px;color:var(--fg2);margin-bottom:4px}
""" + css_old)
rep(css_old, css_new)

# ── 2. header：cnt → 可点按钮，⋯ 加 id ──
rep('<header><h2>与主笔 · 青鸾的对话</h2><span class="sp"></span><span class="cnt">上下文已注入：设定库 + 大纲 + 第 4 章</span>',
    '<header><h2>与主笔 · 青鸾的对话</h2><span class="sp"></span><button class="cntbtn" id="ctxBtn">🧩 上下文 · 设定库 + 大纲 + 第 4 章 ▾</button>')
rep('<button class="iconbtn" data-toast="会话操作：置顶 / 归档 / 删除">',
    '<button class="iconbtn" id="dlgOps" title="会话操作">')

# ── 3. composer：input → 附件/技能按钮 + textarea；composer 上方加 atChips；send 后加 atDrop ──
rep('''<div class="composer">
              <div class="cmodel" id="cmodel">''',
    '''<div class="atchips" id="atChips"></div>
            <div class="composer">
              <div class="cmodel" id="cmodel">''')
rep('<input id="msginput" placeholder="给主笔发消息，或 @伙伴 转派任务…">',
    '''<button class="iconbtn" id="attBtn" title="挂素材：章节 / 大纲 / 角色卡 / 图片">＋</button>
              <button class="iconbtn" id="skBtn" title="技能：作用于本条消息">✦</button>
              <textarea id="msginput" rows="1" placeholder="给主笔发消息，@伙伴 转派任务；输入 / 查看指令…"></textarea>''')

# ── 4. conv 列表项加 ⋯ 操作钮 ──
rep('''<div class="conv on" data-toast="切换到该会话"><span class="av" style="background:#176C6B">青</span><div class="meta"><b>与主笔 · 青鸾 <em class="ttag">任务工作</em></b><span>第 5 章开头切入 · 3 条新消息</span></div><span class="tm num">现在</span></div>
              <div class="conv" data-toast="切换到该会话"><span class="av" style="background:#4B4561">夜</span><div class="meta"><b>伏笔核对 · 夜枭 <em class="ttag">任务工作</em></b><span>3 处伏笔已核对 · 待验收</span></div><span class="tm num">13:52</span></div>
              <div class="conv" data-toast="切换到该会话"><span class="av" style="background:#2F2B26">墨</span><div class="meta"><b>反派动机 · 墨渊</b><span>大纲已更新，请复核人物卡</span></div><span class="tm num">13:40</span></div>
              <div class="conv" data-toast="切换到该会话"><span class="av serif" style="background:var(--accent-2)">策</span><div class="meta"><b>创作策划（自由对话）</b><span>帮我想 10 个冲突升级的点子</span></div><span class="tm num">昨天</span></div>
              <div class="conv-grp">归档</div>
              <div class="conv muted" data-toast="查看归档会话"><span class="av" style="background:#B77A16">拾</span><div class="meta"><b>第 1–3 章审校 · 拾光</b><span>已归档 · 09-18</span></div></div>
              <div class="conv muted" data-toast="查看归档会话"><span class="av" style="background:#C4633F">流</span><div class="meta"><b>文风校准 · 流萤</b><span>已归档 · 09-10</span></div></div>''',
    '''<div class="conv on" data-toast="切换到该会话"><span class="av" style="background:#176C6B">青</span><div class="meta"><b>与主笔 · 青鸾 <em class="ttag">任务工作</em></b><span>第 5 章开头切入 · 3 条新消息</span></div><span class="tm num">现在</span><span class="convops" title="会话操作">⋯</span></div>
              <div class="conv" data-toast="切换到该会话"><span class="av" style="background:#4B4561">夜</span><div class="meta"><b>伏笔核对 · 夜枭 <em class="ttag">任务工作</em></b><span>3 处伏笔已核对 · 待验收</span></div><span class="tm num">13:52</span><span class="convops" title="会话操作">⋯</span></div>
              <div class="conv" data-toast="切换到该会话"><span class="av" style="background:#2F2B26">墨</span><div class="meta"><b>反派动机 · 墨渊</b><span>大纲已更新，请复核人物卡</span></div><span class="tm num">13:40</span><span class="convops" title="会话操作">⋯</span></div>
              <div class="conv" data-toast="切换到该会话"><span class="av serif" style="background:var(--accent-2)">策</span><div class="meta"><b>创作策划（自由对话）</b><span>帮我想 10 个冲突升级的点子</span></div><span class="tm num">昨天</span><span class="convops" title="会话操作">⋯</span></div>
              <div class="conv-grp">归档</div>
              <div class="conv muted" data-toast="查看归档会话"><span class="av" style="background:#B77A16">拾</span><div class="meta"><b>第 1–3 章审校 · 拾光</b><span>已归档 · 09-18</span></div><span class="convops" title="会话操作">⋯</span></div>
              <div class="conv muted" data-toast="查看归档会话"><span class="av" style="background:#C4633F">流</span><div class="meta"><b>文风校准 · 流萤</b><span>已归档 · 09-10</span></div><span class="convops" title="会话操作">⋯</span></div>''')

# ── 5. send JS 替换为 dlgSend ──
rep('''/* ── 对话：发送消息 ── */
document.getElementById('send').onclick=()=>{
  const inp=document.getElementById('msginput');
  const txt=inp.value.trim();if(!txt)return;
  const box=document.querySelector('#v-dialog .msgs');
  const d=document.createElement('div');d.className='msg me';
  d.innerHTML='<span class="av serif" style="background:var(--accent-2)">我</span><div><div class="bub"></div><div class="tm num">刚刚</div></div>';
  d.querySelector('.bub').textContent=txt;
  box.appendChild(d);inp.value='';toast('已发给主笔 · 青鸾');
  box.scrollTop=box.scrollHeight;};''',
    '''/* ── 对话：发送消息（v2 闭环：思考态 → 流式回复 → 产物卡片） ── */
function dlgSend(){
  const inp=document.getElementById('msginput');
  let txt=inp.value.trim();if(!txt)return;
  const ats=txt.match(/@([\\u4e00-\\u9fa5A-Za-z]+)/g)||[];
  const plain=txt.replace(/<[^>]+>/g,'').trim();
  const box=document.querySelector('#v-dialog .msgs');
  const d=document.createElement('div');d.className='msg me';
  d.innerHTML='<span class="av serif" style="background:var(--accent-2)">我</span><div><div class="bub"></div><div class="tm num">'+dlgTime()+'</div></div>';
  d.querySelector('.bub').textContent=plain;
  box.appendChild(d);inp.value='';
  const chips=document.getElementById('atChips');if(chips)chips.innerHTML='';
  box.scrollTop=box.scrollHeight;
  if(ats.length){
    const who=ats[0].slice(1);
    dlgAdd('<div class="msys"><span class="syschip">已转为任务：将「'+plain.slice(0,16)+'…」转派给 '+who+'（任务详情可回溯本会话）</span></div>','');
    toast('已转派任务给 '+who);
    setTimeout(()=>dlgReply(who,plain),900);
    return;
  }
  dlgReply(dlgPartner,plain);
}
document.getElementById('send').onclick=dlgSend;
document.getElementById('msginput').addEventListener('keydown',e=>{
  if(e.key==='Enter'&&!e.shiftKey){e.preventDefault();dlgSend();}
});''')

# ── 6. hash 路由前插入对话中心 v2 JS ──
js_block = r'''
/* ══ 对话中心 v2：会话管理 / 消息流 / 输入区 / 上下文 / 联动 ══ */
const DIALOG_PARTNERS=[
 {n:'青鸾',r:'主笔 · 章节初稿',c:'#176C6B'},{n:'墨渊',r:'设定 · 世界观',c:'#2F2B26'},
 {n:'拾光',r:'审校 · 全文',c:'#B77A16'},{n:'流萤',r:'文风 · 一致性',c:'#C4633F'},
 {n:'夜枭',r:'伏笔 · 暗线',c:'#4B4561'},{n:'白泽',r:'查重 · 版权',c:'#8A6FA0'},{n:'星尘',r:'灵感 · 金句',c:'#5B7A99'}];
const DIALOG_REPLIES={
 '青鸾':['好，包裹先不揭晓，结尾再翻。橘猫抢舱正好接第 3 章"头盔密码"伏笔，我写进章节大纲，初稿 18:30 前出。','收到，审校组拾光已同步排期，出稿后先过一遍语病与节奏，再交你验收。','这条建议我标记为任务：由我起草第 5 章扩写段落，产物完成后自动推送给你验收。'],
 '墨渊':['反派动机已复核：他缺的不是利益，是被正名——人物卡"动机"一栏已更新并回填设定库。','设定库新增"星港黑市"词条，同步修正第 2 章酒吧场景的地名一致性，无冲突。'],
 '拾光':['第 5 章全文已过审校：3 处语病、1 处时间线冲突已修复，批注留在审阅面板。','节奏提示：第 5 章开场稍慢，建议把"快递延误"提前到第二段，冲突更早落地。'],
 '流萤':['文风一致性扫描完成：对话口语化指数 0.72，与全书均值一致，无漂移。','检测到 2 处与第 1 章重复的比喻，已列替换建议，可随改随查。'],
 '夜枭':['伏笔核对完成：第 3 章"头盔密码"将在第 8 章回收，中间 2 处暗线已标记状态。','新增暗线建议：橘猫项圈数字与"星门坐标"呼应，可埋在第 6 章开头。'],
 '白泽':['查重完成：该段落与公开文本相似度 2.1%，可安全使用。','版权提示：角色名"星门"平台已有 3 部同名作品，建议加副标题区分。'],
 '星尘':['灵感卡已收录：这句话拆成 3 张金句卡，可用于第 8 章情绪高潮。','已归档到项目灵感库"冲突升级"标签，章节对话里可直接引用。']};
let dlgPartner='青鸾';let dlgCount=0;
const dlgBox=()=>document.querySelector('#v-dialog .msgs');
function dlgTitle(){const h=document.querySelector('#v-dialog .dlg-main h2');return h?h.textContent:'';}
function dlgTime(){const d=new Date(),p=n=>(n<10?'0':'')+n;return p(d.getHours())+':'+p(d.getMinutes());}
function dlgAdd(html,cls){const d=document.createElement('div');if(cls)d.className=cls;d.innerHTML=html;dlgBox().appendChild(d);dlgBox().scrollTop=dlgBox().scrollHeight;return d;}
function dlgPColor(n){const p=DIALOG_PARTNERS.find(x=>x.n===n);return p?p.c:'#176C6B';}
function dlgReply(who,txt){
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
}
/* 1. 会话切换（委托，兼容动态新建） */
document.getElementById('convs').addEventListener('click',e=>{
  const ops=e.target.closest('.convops');const conv=e.target.closest('.conv');
  if(ops){e.stopPropagation();convOps(conv);return;}
  if(!conv||conv.classList.contains('muted'))return;
  document.querySelectorAll('#convs .conv').forEach(c=>c.classList.remove('on'));
  conv.classList.add('on');
  const b=conv.querySelector('.meta b');const raw=b.textContent.replace(/<em.*$/,'').trim();
  const av=conv.querySelector('.av').textContent.trim();
  dlgPartner=av==='策'?'策划':raw.includes('青鸾')?'青鸾':raw.includes('夜枭')?'夜枭':raw.includes('墨渊')?'墨渊':raw.includes('拾光')?'拾光':raw.includes('流萤')?'流萤':raw.includes('白泽')?'白泽':raw.includes('星尘')?'星尘':'青鸾';
  const h=document.querySelector('#v-dialog .dlg-main h2');if(h)h.textContent=raw;
  const cb=document.getElementById('ctxBtn');if(cb)cb.textContent='🧩 上下文 · 设定库 + 大纲 + 第 4 章 ▾';
  dlgAdd('<div class="msys"><span class="syschip">已切换到「'+raw+'」· 上下文就绪</span></div>','');
  toast('已切换到「'+raw+'」');
});
/* 2. 通用菜单 */
function menuAt(items,x,y){
  const m=document.createElement('div');m.className='dlgmenu';
  m.style.left=Math.min(Math.max(4,x),window.innerWidth-170)+'px';m.style.top=Math.max(4,y)+'px';
  items.forEach(it=>{const d=document.createElement('div');d.textContent=it[0];if(it[1])d.classList.add('danger');d.onclick=()=>{m.remove();it[2]();};m.appendChild(d);});
  m.onclick=e=>e.stopPropagation();
  document.body.appendChild(m);
  setTimeout(()=>{document.addEventListener('click',function rm(){m.remove();document.removeEventListener('click',rm);});},0);
}
function convOps(conv){
  const raw=conv.querySelector('.meta b').textContent.replace(/<em.*$/,'').trim();
  menuAt([['置顶',0,()=>{const g=document.querySelector('#convs .conv-grp');conv.classList.remove('muted');g.parentNode.insertBefore(conv,g);toast('已置顶「'+raw+'」');}],
   ['重命名',0,()=>{const t=prompt('新会话名称',raw);if(t){conv.querySelector('.meta b').innerHTML=t;toast('已重命名');}}],
   ['归档',0,()=>{conv.classList.add('muted');const gs=document.querySelectorAll('#convs .conv-grp');const last=gs[gs.length-1];if(last)last.insertAdjacentElement('afterend',conv);toast('已归档「'+raw+'」（归档组可查可恢复）');}],
   ['删除',1,()=>{if(confirm('删除后进入回收站，90 天后清空。确认删除「'+raw+'」？')){conv.remove();toast('已移入回收站');}}]],
   (document.getElementById('convs').getBoundingClientRect().right-150),conv.getBoundingClientRect().top);
}
/* 3. 头部会话菜单 */
document.getElementById('dlgOps').onclick=e=>{e.stopPropagation();
  menuAt([['置顶',0,()=>toast('已置顶「'+dlgTitle()+'」')],
   ['重命名',0,()=>{const t=prompt('新会话名称',dlgTitle());if(t){document.querySelector('#v-dialog .dlg-main h2').textContent=t;toast('已重命名');}}],
   ['归档',0,()=>toast('已归档该会话（归档组可查可恢复）')],
   ['删除',1,()=>{if(confirm('删除后进入回收站，90 天后清空。确认删除？'))toast('已移入回收站');}]],e.clientX,e.clientY);
};
/* 4. 上下文面板 */
const ctxBtn=document.getElementById('ctxBtn');
const ctxPanel=document.createElement('div');ctxPanel.className='ctxpanel';ctxPanel.id='ctxPanel';
const CTX_POOL=['设定库 · 全书世界观','大纲 · 主线 + 卷纲','第 4 章 · 星际快递风波','第 5 章 · 章节大纲','角色卡 · 青鸾','灵感卡 · 冲突升级 ×3'];
ctxPanel.innerHTML='<div class="hd" style="font-size:12px;color:var(--fg3);padding:4px 6px 8px">注入当前会话的上下文（勾选即切换）</div>'+CTX_POOL.map((c,i)=>'<label class="ctxitem"><input type="checkbox" '+(i<3?'checked':'')+' data-c="'+c+'"/><span>'+c+'</span></label>').join('');
document.querySelector('#v-dialog .panel').insertBefore(ctxPanel,document.querySelector('#v-dialog .msgs'));
ctxBtn.onclick=e=>{e.stopPropagation();ctxPanel.classList.toggle('on');};
ctxPanel.onclick=e=>e.stopPropagation();
document.addEventListener('click',()=>ctxPanel.classList.remove('on'));
ctxPanel.addEventListener('change',()=>{
  const on=ctxPanel.querySelectorAll('input:checked');
  const short=[...on].map(i=>i.dataset.c.split(' · ')[0]).slice(0,3).join(' + ');
  ctxBtn.textContent='🧩 上下文 · '+(short||'未注入')+' ▾';
  toast('上下文已更新：'+on.length+' 项注入当前会话');
});
/* 5. 消息操作条（hover 委托） */
document.getElementById('v-dialog').addEventListener('mouseover',e=>{
  const msg=e.target.closest('.msg');
  if(!msg||msg.querySelector('.msgops')||msg.querySelector('.mcard')||msg.classList.contains('msys'))return;
  const ops=document.createElement('div');ops.className='msgops';
  ops.innerHTML='<button data-a="copy">复制</button>'+(msg.classList.contains('me')?'<button data-a="edit">编辑</button>':'<button data-a="reg">重新生成</button>')+'<button data-a="quote">引用</button><button data-a="del">删除</button>';
  msg.appendChild(ops);
});
document.getElementById('v-dialog').addEventListener('click',e=>{
  const b=e.target.closest('.msgops button');if(!b)return;
  const msg=b.closest('.msg');const bub=msg.querySelector('.bub');const txt=bub?bub.textContent:'';
  const a=b.dataset.a;
  if(a==='copy')toast('已复制消息文本');
  else if(a==='del'){if(confirm('删除该消息？'))msg.remove();}
  else if(a==='quote'){const q=document.createElement('div');q.className='quote';q.textContent=txt;
    const sys=document.createElement('div');sys.className='msys';sys.innerHTML='<span class="syschip">已引用上文，继续输入回复…</span>';
    dlgBox().insertBefore(q,dlgBox().lastElementChild);dlgBox().insertBefore(sys,dlgBox().lastElementChild);toast('已插入引用');}
  else if(a==='edit'){const ta=document.createElement('textarea');ta.value=txt;ta.rows=2;bub.replaceWith(ta);ta.focus();
    ta.onblur=()=>{const nb=document.createElement('div');nb.className='bub';nb.textContent=ta.value||txt;ta.replaceWith(nb);toast('已更新消息');};}
  else if(a==='reg'){const who=msg.querySelector('.av')?msg.querySelector('.av').textContent.trim():dlgPartner;
    bub.textContent='正在重新生成…';setTimeout(()=>{bub.textContent='（已重新生成）'+txt.slice(0,18)+'…',toast('已重新生成');},1200);}
});
/* 6. @伙伴面板 */
const atDrop=document.createElement('div');atDrop.className='atdrop';atDrop.id='atDrop';
document.querySelector('#v-dialog .composer').appendChild(atDrop);
const atInp=document.getElementById('msginput');
atInp.addEventListener('input',e=>{
  const v=e.target.value;
  if(v.startsWith('/'))toast('/任务 转任务 · /章节 引用章节 · /灵感 存为灵感卡 · /设定 查设定库');
  const idx=v.lastIndexOf('@');
  if(idx>=0&&!v.slice(idx+1).includes(' ')){
    const q=v.slice(idx+1).toLowerCase();
    const list=DIALOG_PARTNERS.filter(p=>p.n.toLowerCase().includes(q)||p.r.includes(q));
    atDrop.innerHTML='<div class="hd" style="padding:3px 8px">选择伙伴（@ 转派任务）</div>'+list.map(p=>'<div class="atitem" data-n="'+p.n+'"><span class="av" style="background:'+p.c+'">'+p.n[0]+'</span><div><b>'+p.n+'</b><small>'+p.r+'</small></div></div>').join('');
    atDrop.classList.add('on');
  }else atDrop.classList.remove('on');
});
atDrop.addEventListener('click',e=>{
  const it=e.target.closest('.atitem');if(!it)return;
  const chips=document.getElementById('atChips');
  const c=document.createElement('span');c.className='skillchip';c.textContent='@'+it.dataset.n+' ×';c.onclick=()=>c.remove();
  chips.appendChild(c);
  const inp=document.getElementById('msginput');inp.value=inp.value.replace(/@[^@ ]*$/,'')+'@'+it.dataset.n+' ';
  atDrop.classList.remove('on');toast('已提及 '+it.dataset.n+'（发送后转派任务）');inp.focus();
});
/* 7. 附件 / 技能 */
document.getElementById('attBtn').onclick=()=>{
  const chips=document.getElementById('atChips');
  const c=document.createElement('span');c.className='skillchip';c.textContent='📎 挂素材 · 第 5 章章节大纲 ×';c.onclick=()=>c.remove();
  chips.appendChild(c);toast('已挂素材：第 5 章章节大纲（本条消息上下文）');
};
document.getElementById('skBtn').onclick=e=>{e.stopPropagation();
  menuAt([['冲突设计',0,()=>pickSkill('冲突设计')],['文风润色',0,()=>pickSkill('文风润色')],['伏笔核对',0,()=>pickSkill('伏笔核对')],['查重预检',0,()=>pickSkill('查重预检')]],e.clientX,e.clientY);
};
function pickSkill(s){const c=document.createElement('span');c.className='skillchip';c.textContent='✦ '+s+' ×';c.onclick=()=>c.remove();document.getElementById('atChips').appendChild(c);toast('技能已启用：'+s+'（仅本条消息）');}
/* 8. newConversation 增强：上下文按钮同步 */
const _newConversation=newConversation;
function newConversation(prj,title,partner){
  _newConversation(prj,title,partner);
  dlgPartner=partner||'青鸾';
  const cb=document.getElementById('ctxBtn');if(cb)cb.textContent='🧩 上下文 · 设定库 + 大纲 + 第 5 章 ▾';
}

/* hash 路由：便于无头截图逐状态验收 */
'''
rep('/* hash 路由：便于无头截图逐状态验收 */', js_block, 1)

io.open(P, 'w', encoding='utf-8').write(s)
print('OK patch applied')
