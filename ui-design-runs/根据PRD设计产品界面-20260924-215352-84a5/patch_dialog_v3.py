# -*- coding: utf-8 -*-
"""对话中心 v3 patch：意图建议条 + 技能自动匹配（确认才执行）"""
import io
P = r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\console\index.html"
s = io.open(P, encoding='utf-8').read()

def rep(old, new, must=1):
    global s
    n = s.count(old)
    assert n == must, 'anchor count %d != %d: %r' % (n, must, old[:60])
    s = s.replace(old, new)

# ── 1. CSS：意图建议条 ──
rep(".atchips{display:flex;flex-wrap:wrap;gap:4px;padding:0 16px 4px;min-height:0}",
    """.intentbar{display:none;gap:6px;align-items:center;padding:6px 16px 0;flex-wrap:wrap}
.intentbar.on{display:flex}
.itag{font-size:11px;color:var(--fg3)}
.ichip{display:inline-flex;align-items:center;gap:4px;border:1px solid var(--border);background:var(--bg2);color:var(--fg);border-radius:12px;padding:3px 10px;font-size:12px;cursor:pointer}
.ichip:hover{border-color:var(--accent)}
.ichip.on{border-color:var(--accent);color:var(--accent);background:rgba(22,108,107,.08)}
.atchips{display:flex;flex-wrap:wrap;gap:4px;padding:0 16px 4px;min-height:0}""")

# ── 2. JS：意图检测 + 执行 ──
js_block = r'''
/* ── 意图建议条 + 技能自动匹配（v3，确认才执行） ── */
const intentBar=document.createElement('div');intentBar.className='intentbar';intentBar.id='intentBar';
const atChipsEl=document.getElementById('atChips');if(atChipsEl)atChipsEl.after(intentBar);
const INTENT_MAP=[
  {k:/写进大纲|进大纲|章节大纲|更新大纲/,a:'📌 写进大纲'},
  {k:/转任务|转给|派给|转派/,a:'📌 转为任务'},
  {k:/存为灵感卡|灵感卡|记下来|收藏金句/,a:'📌 存为灵感卡'},
  {k:/发布|上架|连载计划/,a:'📌 发布预检'},
  {k:/查重|抄袭|相似度/,a:'⚡ 敏感词查重'},
  {k:/润色|文风|口语化/,a:'⚡ 文风润色'},
  {k:/伏笔|埋线|回收/,a:'⚡ 伏笔核对'}];
let pendingIntents=[];
function refreshIntents(){
  const txt=atInp.value;
  const hits=INTENT_MAP.filter(it=>it.k.test(txt)).map(it=>it.a);
  if(!hits.length){intentBar.classList.remove('on');intentBar.innerHTML='';return;}
  intentBar.innerHTML='<span class="itag">检测到意图：</span>'+hits.map(h=>'<button class="ichip" data-i="'+h+'">'+h+'</button>').join('');
  intentBar.classList.add('on');
  intentBar.querySelectorAll('.ichip').forEach(b=>{
    if(pendingIntents.includes(b.dataset.i))b.classList.add('on');
    b.onclick=()=>{
      const i=b.dataset.i;
      const idx=pendingIntents.indexOf(i);
      if(idx>=0){pendingIntents.splice(idx,1);b.classList.remove('on');toast('已取消：'+i);}
      else{pendingIntents.push(i);b.classList.add('on');toast('已确认：'+i+'（发送时执行）');}
    };
  });
}
atInp.addEventListener('input',refreshIntents);
function runPendingIntents(){
  if(!pendingIntents.length)return;
  const acts=pendingIntents.slice();
  pendingIntents=[];
  intentBar.classList.remove('on');intentBar.innerHTML='';
  dlgAdd('<div class="msys"><span class="syschip">已执行：'+acts.join(' · ')+'（产物卡片可打开审阅）</span></div>','');
  toast('已执行：'+acts.join(' · '));
}
'''
rep('''/* 7. 附件 / 技能 */''', js_block + '''/* 7. 附件 / 技能 */''')

# ── 3. dlgSend：发送时执行已确认意图 ──
rep('''  const chips=document.getElementById('atChips');if(chips)chips.innerHTML='';
  box.scrollTop=box.scrollHeight;
  if(ats.length){''',
    '''  const chips=document.getElementById('atChips');if(chips)chips.innerHTML='';
  box.scrollTop=box.scrollHeight;
  runPendingIntents();
  if(ats.length){''')

io.open(P, 'w', encoding='utf-8').write(s)
print('OK v3 applied')
