# -*- coding: utf-8 -*-
import io, sys

P = r'C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\console\index.html'
s = io.open(P, encoding='utf-8').read()

def rep(old, new, must=1):
    global s
    n = s.count(old)
    assert n == must, 'anchor %d != %d: %r' % (n, must, old[:70])
    s = s.replace(old, new)

# 1) CSS：小队面板样式（锚 .pt-squad span 行后）
rep('''.pt-squad span{font-size:11.5px;color:var(--ink-3)}''',
    '''.pt-squad span{font-size:11.5px;color:var(--ink-3)}
.sq-tool{display:flex;align-items:center;gap:10px;margin-bottom:12px}
.sq-list{display:flex;flex-direction:column;gap:12px}
.sq-card{border:1px solid var(--line);border-radius:var(--r-shell);background:var(--card);padding:16px;display:flex;flex-direction:column;gap:12px}
.sq-card:hover{border-color:var(--accent)}
.sq-head{display:flex;align-items:center;gap:12px}
.sq-head b{font-size:14px}
.sq-meta{font-size:11.5px;color:var(--ink-3)}
.sq-org{border:1px dashed var(--line);border-radius:var(--r-card);padding:12px;display:flex;flex-direction:column;gap:10px}
.sq-flow{display:flex;align-items:stretch;gap:6px;flex-wrap:wrap}
.sq-flow .node{flex:1;min-width:92px;border:1px solid var(--line);border-radius:10px;padding:8px;text-align:center;background:var(--panel-2)}
.sq-flow .node b{display:block;font-size:12px}
.sq-flow .node i{font-style:normal;font-size:10.5px;color:var(--ink-3)}
.sq-flow em{display:flex;align-items:center;color:var(--ink-3);font-size:13px;font-style:normal}
.sq-side{font-size:11.5px;color:var(--ink-3)}
.sq-members{display:flex;gap:8px;flex-wrap:wrap}
.sqm{display:flex;align-items:center;gap:6px;border:1px solid var(--line);border-radius:20px;padding:4px 10px;font-size:12px;background:var(--panel-2)}
.sqm.on{border-color:var(--accent);color:var(--accent)}
.sqm i{width:20px;height:20px;border-radius:50%;color:#fff;font-style:normal;font-size:11px;display:flex;align-items:center;justify-content:center;flex:none}
.sqm em{font-style:normal;font-size:10.5px;color:var(--ink-3)}
.sq-tasks{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.sq-tasks .k{font-size:11px;color:var(--ink-3)}''')

# 2) tabs：伙伴 / 小队 可点击切换
rep('''          <div class="pt-tabs"><span class="pt-tab on">伙伴 <b>7</b></span><span class="pt-tab" data-toast="智能体小队：由队长统筹安排成员间的协作">小队 <b>1</b></span></div>''',
    '''          <div class="pt-tabs"><span class="pt-tab on" data-pt="partners">伙伴 <b>7</b></span><span class="pt-tab" data-pt="squad">小队 <b>1</b></span></div>''')

# 3) 包一层 pt-partners（伙伴 Tab 内容）
rep('''          <div class="pt-grid">''',
    '''          <div id="pt-partners"><div class="pt-grid">''')

# 4) pt-squad 占位块 → 小队 Tab 面板
rep('''          <div class="pt-squad" data-toast="智能体小队：由队长统筹安排成员间的协作">
            <div class="psq-ic">队</div>
            <div><b>创作小队 · 平台级</b><span>平台默认智能体小队，队长统筹协作；各项目按需调用成员 · 7 位成员</span></div>
            <span class="sp"></span>
            <button class="btn sm" data-toast="创建小队：选择伙伴组建新小队（演示）">＋ 创建小队</button>
          </div>''',
    '''          </div>
          <div id="pt-squads" style="display:none">
            <div class="sq-tool"><span class="cnt">小队由队长统筹成员协作；成员从平台伙伴库选择，支持配置组织架构与创作流程。</span><span class="sp"></span><button class="btn primary" id="sq-new">＋ 新建小队</button></div>
            <div class="sq-list">
              <div class="sq-card" data-sq="创作小队">
                <div class="sq-head"><span class="psq-ic">队</span><div><b>创作小队 · 平台级</b><span class="sq-meta">队长 · 总编统筹：青鸾　|　成员 7 位　|　默认用于全部项目</span></div><span class="sp"></span><span class="tag ok">默认</span><button class="btn sm" data-sqorg>组织架构</button><button class="btn sm" data-sqedit>编辑小队</button></div>
                <div class="sq-org" style="display:none">
                  <div class="sq-flow"><span class="node"><b>策划 · 星尘</b><i>灵感 / 金句</i></span><em>→</em><span class="node"><b>设定 · 墨渊</b><i>世界观 / 人物卡</i></span><em>→</em><span class="node"><b>大纲 · 墨渊</b><i>章节大纲</i></span><em>→</em><span class="node"><b>正文 · 青鸾</b><i>章节初稿</i></span><em>→</em><span class="node"><b>审校 · 拾光</b><i>一致性 / 逻辑</i></span><em>→</em><span class="node"><b>发布</b><i>连载 / 上架</i></span></div>
                  <div class="sq-side">支撑位：文风 · 流萤 / 伏笔 · 夜枭 / 查重 · 白泽（随任务自动参与，不占主线）</div>
                </div>
                <div class="sq-members">
                  <span class="sqm on"><i style="background:#176C6B">青</i>青鸾<em>总编 · 队长</em></span>
                  <span class="sqm"><i style="background:#2F2B26">墨</i>墨渊<em>设定</em></span>
                  <span class="sqm"><i style="background:#B77A16">拾</i>拾光<em>审校</em></span>
                  <span class="sqm"><i style="background:#C4633F">流</i>流萤<em>文风</em></span>
                  <span class="sqm"><i style="background:#4B4561">夜</i>夜枭<em>伏笔</em></span>
                  <span class="sqm"><i style="background:#7C7262">白</i>白泽<em>查重</em></span>
                  <span class="sqm"><i style="background:#B77A16">星</i>星尘<em>灵感</em></span>
                </div>
                <div class="sq-tasks"><span class="k">进行中任务</span><span class="chip sm">第 5 章初稿 · 青鸾</span><span class="chip sm">设定一致性检查 · 拾光</span><span class="chip sm">灵感卡片接线 · 星尘</span></div>
              </div>
            </div>
          </div>''')

# 5) 创建小队弹层（插在删除确认弹层前）
rep('''<div class="modal" id="delDlg">''',
    '''<div class="modal" id="sqmodal">
  <h3 class="serif">创建小队</h3>
  <div class="sub">小队成员从平台伙伴库选择；创建后可配置组织架构与队长。</div>
  <div class="frm">
    <div class="full"><label>小队名称</label><input class="inp" id="sq-name" placeholder="如：爆款连载突击队" value=""></div>
    <div class="full"><label>队长（统筹）</label>
      <select class="inp" id="sq-cap">
        <option>主笔 · 青鸾</option><option>设定 · 墨渊</option><option>审校 · 拾光</option>
        <option>文风 · 流萤</option><option>伏笔 · 夜枭</option><option>查重 · 白泽</option><option>灵感 · 星尘</option>
      </select></div>
    <div class="full"><label>成员（从伙伴库多选）</label>
      <div class="chips" id="sq-mems">
        <span class="chip on">主笔 · 青鸾</span><span class="chip on">设定 · 墨渊</span><span class="chip">审校 · 拾光</span>
        <span class="chip">文风 · 流萤</span><span class="chip">伏笔 · 夜枭</span><span class="chip">查重 · 白泽</span><span class="chip">灵感 · 星尘</span>
      </div></div>
  </div>
  <div class="acts"><button class="btn" data-close8>取消</button>
    <button class="btn primary" id="sqsave">创建小队</button></div>
</div>

<div class="modal" id="delDlg">''')

# 6) 任务创建弹窗：指派方式（伙伴 / 小队）
rep('''    <div><label>负责伙伴</label>
      <select class="inp" id="f-part">
        <option>主笔 · 青鸾</option>''',
    '''    <div><label>指派方式</label>
      <div class="opt" id="f-assign">
        <span class="chip on" data-as="伙伴">伙伴 · 单点指派</span>
        <span class="chip" data-as="小队">小队 · 整队协作</span>
      </div></div>
    <div><label>指派对象</label>
      <select class="inp" id="f-part">
        <option>创作小队 · 全体成员</option>
        <option>主笔 · 青鸾</option>''')

# 7) 状态统一：流萤 / 白泽 离线 → 就绪（伙伴卡）
rep('''<span class="pt-tag">团队</span><span class="tag neu">离线</span>''',
    '''<span class="pt-tag">团队</span><span class="tag ok">就绪</span>''', must=2)

# 8) 任务中心 t2 文案（伙伴就绪）
rep('''<em class="sub2">12 章待润色 · 流萤离线，任务保持排队</em>''',
    '''<em class="sub2">12 章待润色 · 流萤就绪 · 等待模型调度排期</em>''')

# 9) JS：小队切换 / 组织架构 / 新建小队 / 指派方式（插在伙伴配置弹窗注释前）
rep('''/* ── 伙伴 · 智能体配置弹窗 ── */''',
    '''/* ── 小队 · 创建与组织架构（v1.7） ── */
const sqPanel=document.getElementById('pt-squads');
document.querySelectorAll('.pt-tab[data-pt]').forEach(t=>t.onclick=()=>{
  document.querySelectorAll('.pt-tab').forEach(x=>x.classList.remove('on'));
  t.classList.add('on');
  const k=t.dataset.pt;
  document.getElementById('pt-partners').style.display=(k==='partners')?'':'none';
  sqPanel.style.display=(k==='squad')?'':'none';
});
document.querySelectorAll('[data-sqorg]').forEach(b=>b.onclick=()=>{
  const org=b.closest('.sq-card').querySelector('.sq-org');
  org.style.display=(org.style.display==='none')?'':'none';
  toast(org.style.display!=='none'?'已展开组织架构':'已收起组织架构');
});
document.querySelectorAll('[data-sqedit]').forEach(b=>b.onclick=()=>toast('编辑小队：调整成员 / 角色 / 队长（演示）'));
const sqmodal=document.getElementById('sqmodal');
function openSqModal(on){scrim.classList.toggle('on',on);sqmodal.classList.toggle('on',on);}
document.querySelectorAll('[data-close8]').forEach(b=>b.onclick=()=>openSqModal(false));
document.getElementById('sq-new').onclick=()=>openSqModal(true);
document.querySelectorAll('#sq-mems .chip').forEach(ch=>ch.onclick=()=>ch.classList.toggle('on'));
document.getElementById('sqsave').onclick=()=>{
  const nm=document.getElementById('sq-name').value||'新小队';
  const cap=document.getElementById('sq-cap').value;
  const mems=[...document.querySelectorAll('#sq-mems .chip.on')].map(c=>c.textContent.trim());
  openSqModal(false);
  const card=document.createElement('div');card.className='sq-card';
  card.innerHTML='<div class="sq-head"><span class="psq-ic">队</span><div><b>'+nm+' · 平台级</b><span class="sq-meta">队长 · '+cap+'　|　成员 '+mems.length+' 位　|　按需用于项目</span></div><span class="sp"></span><button class="btn sm" data-sqorg>组织架构</button><button class="btn sm" data-sqedit>编辑小队</button></div><div class="sq-org" style="display:none"><div class="sq-flow"><span class="node"><b>策划 · 星尘</b><i>灵感 / 金句</i></span><em>→</em><span class="node"><b>正文 · '+cap+'</b><i>章节初稿</i></span><em>→</em><span class="node"><b>审校 · 拾光</b><i>一致性 / 逻辑</i></span></div></div><div class="sq-members">'+mems.map(m=>'<span class="sqm"><i>'+m.slice(0,1)+'</i>'+m+'</span>').join('')+'</div>';
  card.querySelector('[data-sqorg]').onclick=()=>{const o=card.querySelector('.sq-org');o.style.display=(o.style.display==='none')?'':'none';};
  card.querySelector('[data-sqedit]').onclick=()=>toast('编辑小队：调整成员 / 角色 / 队长（演示）');
  document.querySelector('.sq-list').appendChild(card);
  toast('已创建小队「'+nm+'」 · '+mems.length+' 位成员 · 队长 '+cap);
};
document.querySelectorAll('#f-assign .chip').forEach(ch=>ch.onclick=()=>{
  document.querySelectorAll('#f-assign .chip').forEach(x=>x.classList.remove('on'));
  ch.classList.add('on');
  if(ch.dataset.as==='squad'){document.getElementById('f-part').value='创作小队 · 全体成员';toast('整队协作：队长统筹，成员按组织架构认领');}
});
/* ── 伙伴 · 智能体配置弹窗 ── */''')

io.open(P, 'w', encoding='utf-8').write(s)
print('OK v1.7 applied')
