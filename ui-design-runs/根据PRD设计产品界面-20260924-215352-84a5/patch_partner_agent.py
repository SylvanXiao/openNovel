# -*- coding: utf-8 -*-
import io
p = r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\console\index.html"
s = io.open(p, encoding='utf-8').read()

# ── 1. 重写伙伴视图：豆包工作伙伴风格（卡片网格 + 互动数据 + 标签 + 新增按钮）──
vstart = '<div class="view" id="v-partners">'
vend = '        <!-- ══ 模型配置视图 ══ -->'
i0 = s.index(vstart)
i1 = s.index(vend)
new_partners = '''        <div class="view" id="v-partners">
          <div class="pt-top">
            <div><h2>伙伴 · 团队智能体</h2><span class="cnt">平台级配置：默认小队 = 当前小说创作团队 · 保存后全局生效</span></div>
            <span class="sp"></span>
            <button class="btn primary" id="pt-new">＋ 创建工作伙伴</button>
          </div>
          <div class="kpis" style="grid-template-columns:repeat(4,1fr)">
            <div class="kpi"><div class="k">团队规模</div><div class="v" style="font-size:24px"><span class="num">7</span><em>位伙伴</em></div><div class="foot"><span>5 在线</span></div></div>
            <div class="kpi"><div class="k">本周产出</div><div class="v" style="font-size:24px"><span class="num">12,480</span><em>字</em></div><div class="foot"><span>主笔贡献 58%</span></div></div>
            <div class="kpi"><div class="k">记忆条目</div><div class="v" style="font-size:24px"><span class="num">1,284</span><em>条</em></div><div class="foot"><span>跨任务共享</span></div></div>
            <div class="kpi"><div class="k">协作任务</div><div class="v" style="font-size:24px"><span class="num">31</span><em>次</em></div><div class="foot"><span>本周 · 平均 2.4 位参与</span></div></div>
          </div>
          <div class="pt-tabs"><span class="pt-tab on">伙伴 <b>7</b></span><span class="pt-tab" data-toast="智能体小队：由队长统筹安排成员间的协作">小队 <b>1</b></span></div>
          <div class="pt-grid">
            <div class="pt-card" data-name="青鸾">
              <div class="pth"><span class="av" style="background:#176C6B">青</span><div class="ptn"><b>青鸾</b><span class="rol">主笔 · 章节初稿</span></div><span class="sp"></span><span class="pt-tag">专属</span><span class="tag ok">在线</span></div>
              <div class="ptcfg"><span class="k">模型</span><span class="chip sm on">DeepSeek-R1</span><span class="chip sm">极致档</span></div>
              <div class="ptcfg"><span class="k">技能</span><span class="chips sm"><span class="chip sm">黄金三章打磨</span><span class="chip sm">爽点节奏</span></span></div>
              <div class="ptmeta"><span>本周任务 <b>9</b></span><span>对话 <b>48</b></span><span>记忆 · 共享开</span></div>
              <button class="btn sm" data-pedit="青鸾">编辑配置</button>
            </div>
            <div class="pt-card" data-name="墨渊">
              <div class="pth"><span class="av" style="background:#2F2B26">墨</span><div class="ptn"><b>墨渊</b><span class="rol">设定 · 世界观 / 设定库</span></div><span class="sp"></span><span class="pt-tag">团队</span><span class="tag ok">在线</span></div>
              <div class="ptcfg"><span class="k">模型</span><span class="chip sm on">自动调度</span><span class="chip sm">均衡档</span></div>
              <div class="ptcfg"><span class="k">技能</span><span class="chips sm"><span class="chip sm">世界观构建</span><span class="chip sm">人物卡生成</span></span></div>
              <div class="ptmeta"><span>本周任务 <b>7</b></span><span>对话 <b>32</b></span><span>记忆 · 共享开</span></div>
              <button class="btn sm" data-pedit="墨渊">编辑配置</button>
            </div>
            <div class="pt-card" data-name="拾光">
              <div class="pth"><span class="av" style="background:#B77A16">拾</span><div class="ptn"><b>拾光</b><span class="rol">审校 · 全文审校</span></div><span class="sp"></span><span class="pt-tag">团队</span><span class="tag ok">在线</span></div>
              <div class="ptcfg"><span class="k">模型</span><span class="chip sm on">DeepSeek-V3</span><span class="chip sm">快速档</span></div>
              <div class="ptcfg"><span class="k">技能</span><span class="chips sm"><span class="chip sm">设定一致性核查</span><span class="chip sm">逻辑漏洞扫描</span></span></div>
              <div class="ptmeta"><span>本周任务 <b>5</b></span><span>对话 <b>44</b></span><span>记忆 · 共享开</span></div>
              <button class="btn sm" data-pedit="拾光">编辑配置</button>
            </div>
            <div class="pt-card" data-name="流萤">
              <div class="pth"><span class="av" style="background:#C4633F">流</span><div class="ptn"><b>流萤</b><span class="rol">文风 · 一致性检测</span></div><span class="sp"></span><span class="pt-tag">团队</span><span class="tag neu">离线</span></div>
              <div class="ptcfg"><span class="k">模型</span><span class="chip sm on">自动调度</span><span class="chip sm">快速档</span></div>
              <div class="ptcfg"><span class="k">技能</span><span class="chips sm"><span class="chip sm">文风仿写</span><span class="chip sm">连贯性检查</span></span></div>
              <div class="ptmeta"><span>本周任务 <b>4</b></span><span>对话 <b>12</b></span><span>记忆 · 共享开</span></div>
              <button class="btn sm" data-pedit="流萤">编辑配置</button>
            </div>
            <div class="pt-card" data-name="夜枭">
              <div class="pth"><span class="av" style="background:#4B4561">夜</span><div class="ptn"><b>夜枭</b><span class="rol">伏笔 · 伏笔追踪</span></div><span class="sp"></span><span class="pt-tag">团队</span><span class="tag ok">在线</span></div>
              <div class="ptcfg"><span class="k">模型</span><span class="chip sm on">自动调度</span><span class="chip sm">快速档</span></div>
              <div class="ptcfg"><span class="k">技能</span><span class="chips sm"><span class="chip sm">伏笔管理</span><span class="chip sm">伏笔图谱</span></span></div>
              <div class="ptmeta"><span>本周任务 <b>3</b></span><span>对话 <b>27</b></span><span>记忆 · 共享开</span></div>
              <button class="btn sm" data-pedit="夜枭">编辑配置</button>
            </div>
            <div class="pt-card" data-name="白泽">
              <div class="pth"><span class="av" style="background:#7C7262">白</span><div class="ptn"><b>白泽</b><span class="rol">查重 · 去重 / 溯源</span></div><span class="sp"></span><span class="pt-tag">团队</span><span class="tag neu">离线</span></div>
              <div class="ptcfg"><span class="k">模型</span><span class="chip sm on">GPT-4o</span><span class="chip sm">均衡档</span></div>
              <div class="ptcfg"><span class="k">技能</span><span class="chips sm"><span class="chip sm">查重扫描</span><span class="chip sm">溯源报告</span></span></div>
              <div class="ptmeta"><span>本周任务 <b>2</b></span><span>对话 <b>8</b></span><span>记忆 · 共享开</span></div>
              <button class="btn sm" data-pedit="白泽">编辑配置</button>
            </div>
            <div class="pt-card" data-name="星尘">
              <div class="pth"><span class="av" style="background:#B77A16">星</span><div class="ptn"><b>星尘</b><span class="rol">灵感 · 灵感卡片 / 金句</span></div><span class="sp"></span><span class="pt-tag">团队</span><span class="tag ok">在线</span></div>
              <div class="ptcfg"><span class="k">模型</span><span class="chip sm on">Gemini-2.5 Flash</span><span class="chip sm">快速档</span></div>
              <div class="ptcfg"><span class="k">技能</span><span class="chips sm"><span class="chip sm">灵感卡片</span><span class="chip sm">金句收藏</span></span></div>
              <div class="ptmeta"><span>本周任务 <b>6</b></span><span>对话 <b>21</b></span><span>记忆 · 共享开</span></div>
              <button class="btn sm" data-pedit="星尘">编辑配置</button>
            </div>
          </div>
          <div class="pt-squad" data-toast="智能体小队：由队长统筹安排成员间的协作">
            <div class="psq-ic">队</div>
            <div><b>当前小说创作小队</b><span>工作空间的默认智能体小队，由队长统筹安排成员间的协作 · 7 位成员</span></div>
            <span class="sp"></span>
            <button class="btn sm" data-toast="创建小队：选择伙伴组建新小队（演示）">＋ 创建小队</button>
          </div>
        </div>

'''
s = s[:i0] + new_partners + s[i1:]

# ── 2. header 项目块加 id ──
old_h = '<div class="pr">\n        <img class="cov" src="assets/cover.jpg" alt="">\n        <div>\n          <h1 class="serif">萧远行传奇</h1>'
new_h = '<div class="pr" id="hdPrj">\n        <img class="cov" src="assets/cover.jpg" alt="">\n        <div>\n          <h1 class="serif" id="hdTitle">萧远行传奇</h1>'
assert old_h in s
s = s.replace(old_h, new_h, 1)

# ── 3. 伙伴配置弹窗（dcreate 行后插入）──
dend = '    <button class="btn primary" id="dcreate">创建对话</button></div>\n</div>'
pmodal = dend + '''

<div class="modal" id="pmodal">
  <h3 class="serif">配置伙伴 · 智能体</h3>
  <div class="sub">平台级智能体配置，保存后全局生效；「自动调度」按场景自动选模型。</div>
  <div class="frm">
    <div class="full"><label>名字</label><input class="inp" id="p-name" value="青鸾"></div>
    <div class="full"><label>身份 / 角色</label><input class="inp" id="p-role" value="主笔 · 章节初稿"></div>
    <div class="full"><label>风格</label><input class="inp" id="p-style" value="文笔灵动，节奏明快；开篇悬念、段落留钩"></div>
    <div class="full"><label>角色指令</label><textarea id="p-instr" rows="3">负责章节初稿撰写：开篇悬念、段落节奏、结尾钩子；产出后交审校。风格贴合「轻松幽默 · 科幻」。</textarea></div>
    <div class="full"><label>绑定模型</label>
      <div class="chips" id="p-model">
        <span class="chip on" data-m="自动调度">自动调度（推荐）</span>
        <span class="chip" data-m="DeepSeek-R1">DeepSeek-R1</span>
        <span class="chip" data-m="DeepSeek-V3">DeepSeek-V3</span>
        <span class="chip" data-m="GPT-4o">GPT-4o</span>
        <span class="chip" data-m="Gemini-2.5 Flash">Gemini-2.5 Flash</span>
      </div></div>
    <div class="full"><label>技能（多选）</label>
      <div class="chips" id="p-skill">
        <span class="chip" data-s="黄金三章打磨">黄金三章打磨</span>
        <span class="chip" data-s="爽点节奏">爽点节奏</span>
        <span class="chip" data-s="伏笔管理">伏笔管理</span>
        <span class="chip" data-s="文风仿写">文风仿写</span>
        <span class="chip" data-s="世界观构建">世界观构建</span>
        <span class="chip" data-s="人物卡生成">人物卡生成</span>
        <span class="chip" data-s="连贯性检查">连贯性检查</span>
        <span class="chip" data-s="设定一致性核查">设定一致性核查</span>
        <span class="chip" data-s="逻辑漏洞扫描">逻辑漏洞扫描</span>
        <span class="chip" data-s="伏笔图谱">伏笔图谱</span>
        <span class="chip" data-s="查重扫描">查重扫描</span>
        <span class="chip" data-s="灵感卡片">灵感卡片</span>
        <span class="chip" data-s="金句收藏">金句收藏</span>
      </div></div>
    <div class="full"><label class="chk"><input type="checkbox" id="p-mem" checked>记忆共享（跨任务学习，全局沉淀设定与偏好）</label></div>
    <div class="full"><label class="chk"><input type="checkbox" id="p-en" checked>启用该伙伴（参与任务分派）</label></div>
  </div>
  <div class="acts"><button class="btn" data-close3>取消</button>
    <button class="btn primary" id="psave">保存配置</button></div>
</div>'''
assert dend in s, 'dmodal anchor not found'
s = s.replace(dend, pmodal, 1)

# ── 4. CSS 追加 ──
css_anchor = '/* ── 窄屏适配 ── */'
css_block = '''/* ── 伙伴 · 智能体配置（参考豆包工作伙伴） ── */
.pt-top{display:flex;align-items:center;gap:12px;margin-bottom:14px}
.pt-top h2{font-size:18px;margin:0}
.pt-top .cnt{font-size:12px;color:var(--ink-3)}
.pt-tabs{display:flex;gap:8px;margin-bottom:14px;border-bottom:1px solid var(--line)}
.pt-tab{padding:7px 14px;font-size:13px;color:var(--ink-3);cursor:pointer;border-bottom:2px solid transparent}
.pt-tab.on{color:var(--accent);font-weight:600;border-bottom-color:var(--accent)}
.pt-tab b{font-weight:600}
.pt-grid{display:grid;grid-template-columns:repeat(3,1fr);gap:12px}
.pt-card{border:1px solid var(--line);border-radius:var(--r-shell);background:var(--card);padding:14px;display:flex;flex-direction:column;gap:10px}
.pt-card:hover{border-color:var(--accent)}
.pt-card .pth{display:flex;align-items:center;gap:10px}
.pt-card .pth .av{width:38px;height:38px;border-radius:50%;display:flex;align-items:center;justify-content:center;color:#fff;font-size:16px;flex:none}
.pt-card .ptn b{font-size:14px;display:block}
.pt-card .ptn .rol{font-size:11.5px;color:var(--ink-3)}
.pt-card .pt-tag{font-size:10px;color:var(--accent);border:1px solid var(--accent);border-radius:4px;padding:1px 5px}
.pt-card .ptcfg{display:flex;align-items:center;gap:6px;flex-wrap:wrap}
.pt-card .ptcfg .k{font-size:11px;color:var(--ink-3);width:32px;flex:none}
.pt-card .chip.sm{padding:2px 8px;font-size:11px;border-radius:20px;border:1px solid var(--line);background:var(--panel-2);color:var(--ink-2)}
.pt-card .chip.sm.on{background:var(--accent-soft);border-color:var(--accent);color:var(--accent)}
.pt-card .ptmeta{display:flex;gap:12px;font-size:11px;color:var(--ink-3)}
.pt-card .ptmeta b{color:var(--ink-1)}
.pt-card .btn.sm{width:100%}
.pt-squad{display:flex;align-items:center;gap:12px;border:1px dashed var(--line);border-radius:var(--r-shell);padding:14px;margin-top:14px;cursor:pointer}
.pt-squad:hover{border-color:var(--accent)}
.pt-squad .psq-ic{width:38px;height:38px;border-radius:10px;background:var(--accent-soft);color:var(--accent);display:flex;align-items:center;justify-content:center;font-size:16px;flex:none}
.pt-squad b{font-size:13.5px;display:block}
.pt-squad span{font-size:11.5px;color:var(--ink-3)}
.top .pr.plat .cov{display:none}
.chips{display:flex;flex-wrap:wrap;gap:6px}
.chips .chip{cursor:pointer}
#pmodal textarea{width:100%;box-sizing:border-box;border:1px solid var(--line);border-radius:8px;padding:8px;font-size:12.5px;background:var(--panel-2);color:var(--ink-2);resize:vertical;font-family:inherit}
#pmodal .chk{display:flex;align-items:center;gap:6px;font-size:12.5px;color:var(--ink-2);cursor:pointer}
/* ── 窄屏适配 ── */'''
assert css_anchor in s
s = s.replace(css_anchor, css_block, 1)

# ── 5. JS ──
old_scrim = "scrim.onclick=()=>{openModal(false);openDModal(false);};"
new_scrim = "scrim.onclick=()=>{openModal(false);openDModal(false);openPModal(false);};"
assert old_scrim in s
s = s.replace(old_scrim, new_scrim, 1)

old_gv = '''function goView(v){
  document.querySelectorAll('#tabs button').forEach(b=>b.classList.toggle('on',b.dataset.v===v));
  document.querySelectorAll('.side a[data-go-view]').forEach(a=>a.classList.toggle('on',a.dataset.goView===v));
  document.querySelectorAll('.view').forEach(x=>x.classList.toggle('on',x.id==='v-'+v));
  show('data');
}'''
new_gv = '''const platTitles={partners:['伙伴 · 团队智能体','平台级 · 默认小队 = 当前小说创作团队'],model:['模型管理','平台级 · 供应商 / Key / 调度链'],appearance:['外观','平台级 · 主题与阅读风格']};
function goView(v){
  document.querySelectorAll('#tabs button').forEach(b=>b.classList.toggle('on',b.dataset.v===v));
  document.querySelectorAll('.side a[data-go-view]').forEach(a=>a.classList.toggle('on',a.dataset.goView===v));
  document.querySelectorAll('.view').forEach(x=>x.classList.toggle('on',x.id==='v-'+v));
  const hd=document.getElementById('hdPrj'),ht=document.getElementById('hdTitle'),hs=hd.querySelector('.sub');
  if(platTitles[v]){hd.classList.add('plat');ht.textContent=platTitles[v][0];hs.textContent=platTitles[v][1];}
  else{hd.classList.remove('plat');ht.textContent='萧远行传奇';hs.textContent='科幻 · 轻松幽默 · 第 5 章写作中';}
  show('data');
}'''
assert old_gv in s
s = s.replace(old_gv, new_gv, 1)

js_anchor = '/* ── 主题快捷切换（深浅一键，完整管理在设置 · 外观） ── */'
js_block = '''/* ── 伙伴 · 智能体配置弹窗 ── */
const pmodal=document.getElementById('pmodal');
function openPModal(on){scrim.classList.toggle('on',on);pmodal.classList.toggle('on',on);}
document.querySelectorAll('[data-close3]').forEach(b=>b.onclick=()=>openPModal(false));
document.querySelectorAll('[data-pedit]').forEach(b=>b.addEventListener('click',e=>{
  e.stopPropagation();
  const nm=b.dataset.pedit;
  document.getElementById('p-name').value=nm;
  const card=document.querySelector('.pt-card[data-name="'+nm+'"]');
  const role=card?card.querySelector('.rol').textContent:'';
  document.getElementById('p-role').value=role.trim();
  openPModal(true);
}));
document.getElementById('pt-new').onclick=()=>{
  document.getElementById('p-name').value='';
  document.getElementById('p-role').value='';
  openPModal(true);
};
document.getElementById('psave').onclick=()=>{
  const nm=document.getElementById('p-name').value||'新伙伴';
  openPModal(false);
  toast('已更新伙伴「'+nm+'」智能体配置 · 全局生效');
};
document.querySelectorAll('#p-model .chip').forEach(ch=>ch.onclick=()=>{
  document.querySelectorAll('#p-model .chip').forEach(x=>x.classList.remove('on'));
  ch.classList.add('on');
});
document.querySelectorAll('#p-skill .chip').forEach(ch=>ch.onclick=()=>ch.classList.toggle('on'));
/* ── 主题快捷切换（深浅一键，完整管理在设置 · 外观） ── */'''
assert js_anchor in s
s = s.replace(js_anchor, js_block, 1)

io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('partner agent config done (doubao-style)')
