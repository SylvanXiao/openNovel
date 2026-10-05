# -*- coding: utf-8 -*-
import io
P = r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\console\index.html"
s = io.open(P, encoding='utf-8').read()
log = []
def rep(old, new, tag):
    global s
    assert s.count(old) == 1, (tag, s.count(old))
    s = s.replace(old, new)
    log.append(tag)

# 1) 能力市场安装确认弹层（marketDlg 关闭按钮前插入）
rep('''  <div class="acts"><button class="btn" data-close6>关闭</button></div>
</div>

<div class="toast" id="toast"></div>''',
'''  <div class="acts"><button class="btn" data-close6>关闭</button></div>
</div>

<div class="modal" id="instDlg">
  <h3 class="serif">安装能力</h3>
  <div class="sub" id="instSub">确认安装信息与权限范围，安装后即启用，可在「能力」页管理与配置。</div>
  <div class="frm">
    <div class="full"><label>能力</label><b id="instName" style="font-size:14px">叙事引擎（InkOS）</b></div>
    <div class="full"><label>类型 / 来源</label><span id="instSrc" style="font-size:12.5px;color:var(--ink-2)">技能 · GitHub InkOS</span></div>
    <div class="full"><label>权限范围</label><div class="instperm">
      <div><b>读取</b><span>章节草稿 / 设定库 / 大纲（只读）</span></div>
      <div><b>写入</b><span>仅任务产物（章节 / 设定 / 灵感卡），需二次确认</span></div>
      <div><b>外部</b><span>无网络请求 · 本地运行</span></div>
    </div></div>
    <div class="full"><label>运行方式</label><span style="font-size:12.5px;color:var(--ink-2)">任务内按需调用 · 可参与自动调度 · 不常驻</span></div>
    <div class="full"><label class="chk"><input type="checkbox" id="inst-en" checked>安装后立即启用</label></div>
  </div>
  <div class="acts"><button class="btn" data-close9>取消</button>
    <button class="btn primary" id="instOk">安装并启用</button></div>
</div>

<div class="toast" id="toast"></div>''', 'inst-dlg')

# 2) data-mkadd 升级为安装确认闭环 + 能力页同步
rep('''document.querySelectorAll('[data-mkadd]').forEach(b=>b.onclick=()=>{toast('已安装「'+b.dataset.mkadd+'」');b.textContent='已安装';b.disabled=true;});''',
'''/* ── 能力市场安装闭环（v1.9）：确认弹层 → 安装 → 能力页同步 ── */
const instDlg=document.getElementById('instDlg');
const MKINFO={skill:{label:'技能',tab:'skill',src:'GitHub 开源'},plugin:{label:'插件',tab:'plugin',src:'GitHub 开源'},mcp:{label:'MCP 服务器',tab:'mcp',src:'MCP 官方'},partner:{label:'伙伴',tab:'team',src:'平台模板'}};
let instTarget=null;
function openInst(on){scrim.classList.toggle('on',on);instDlg.classList.toggle('on',on);}
document.querySelectorAll('[data-close9]').forEach(b=>b.onclick=()=>openInst(false));
document.querySelectorAll('[data-mkadd]').forEach(b=>b.onclick=()=>{
  const item=b.closest('.mk-item');const mk=item?item.dataset.mk:'skill';const info=MKINFO[mk]||MKINFO.skill;
  instTarget={btn:b,mk:mk,name:b.dataset.mkadd};
  document.getElementById('instName').textContent=b.dataset.mkadd;
  document.getElementById('instSrc').textContent=info.label+' · '+info.src;
  openInst(true);
});
document.getElementById('instOk').onclick=()=>{
  if(!instTarget)return;
  const t=instTarget;openInst(false);
  if(!t.btn.disabled){t.btn.textContent='已安装';t.btn.disabled=true;}
  const info=MKINFO[t.mk]||MKINFO.skill;const nm=t.name.replace(/（.*/,'');
  const pane=document.getElementById('ab-'+info.tab);
  if(pane&&!pane.querySelector('.mk2')?.textContent.includes(nm)){
    const card=document.createElement('div');card.className='ab-card';
    card.innerHTML='<span class="mk2" style="background:#176C6B">'+(nm[0]||'新')+'</span><div><b>'+nm+'</b><span>'+info.label+' · 刚刚安装</span><em>'+info.src+' · 已启用</em></div><span class="sp"></span><span class="tag ok">已启用</span>';
    const grid=pane.querySelector('.ab-grid');if(grid)grid.prepend(card);
    const tab=document.querySelector('.ab-tab[data-pane="'+info.tab+'"] b');
    if(tab)tab.textContent=parseInt(tab.textContent||'0',10)+1;
  }
  toast('已安装并启用「'+t.name+'」 · 可在能力页管理与配置');
};''', 'mkadd-closed-loop')

# 3) 伙伴编辑弹层：角色卡 + 记忆库区块（p-mem 行后）
rep('''    <div class="full"><label class="chk"><input type="checkbox" id="p-mem" checked>记忆共享（平台级沉淀，跨项目学习设定与偏好）</label></div>
    <div class="full"><label class="chk"><input type="checkbox" id="p-en" checked>启用该伙伴（参与任务分派）</label></div>''',
'''    <div class="full"><label class="chk"><input type="checkbox" id="p-mem" checked>记忆共享（平台级沉淀，跨项目学习设定与偏好）</label></div>
    <div class="full" style="border-top:1px dashed var(--line);padding-top:10px;margin-top:6px">
      <label>角色卡 · 立人设</label>
      <div class="pmem">
        <div class="pmrow"><b>人设摘要</b><span>鸽巢站信使 · 嘴硬心软 · 卷进星际旧案</span></div>
        <div class="pmrow"><b>性格</b><span>怕麻烦但责任感强 · 冷幽默</span></div>
        <div class="pmrow"><b>目标</b><span>查清「第十二舰队失联案」与自己身世</span></div>
        <div class="pmrow"><b>口头禅</b><span>“先签收，再谈别的。”</span></div>
        <button class="btn sm" style="margin-top:8px" data-toast="编辑角色卡：人设 / 性格 / 目标 / 口头禅（演示）">编辑角色卡</button>
      </div>
    </div>
    <div class="full">
      <label>记忆库 · 沉淀摘要（跨项目共享）</label>
      <div class="pmem">
        <div class="pmrow"><span class="pmt">09-28 · 项目 萧远行传奇</span><span>青鸾偏好短段落 + 结尾留钩；第 4 章伏笔已按「头盔密码」回收计划执行。</span></div>
        <div class="pmrow"><span class="pmt">09-25 · 项目 雾都来信</span><span>审校口径：术语统一「鸽巢站 / 信使号」，避免混用。</span></div>
        <div class="pmrow"><span class="pmt">09-22 · 全局</span><span>用户反感水字数，对话中明确「压缩 80 字」类指令要直接执行。</span></div>
        <button class="btn sm" style="margin-top:8px" data-toast="管理记忆库：检索 / 置顶 / 遗忘条目（演示）">管理记忆库</button>
      </div>
    </div>
    <div class="full"><label class="chk"><input type="checkbox" id="p-en" checked>启用该伙伴（参与任务分派）</label></div>''', 'p-modal-mem')

# 4) CSS
rep('''</style>''',
'''.instperm{display:grid;grid-template-columns:1fr 1fr 1fr;gap:8px;width:100%}
.instperm>div{border:1px solid var(--line);border-radius:10px;padding:8px 10px;background:var(--bg)}
.instperm b{display:block;font-size:12px;color:var(--ink-1);margin-bottom:2px}
.instperm span{font-size:11.5px;color:var(--ink-3);line-height:1.6}
.pmem{border:1px solid var(--line);border-radius:10px;padding:10px;background:var(--bg);width:100%}
.pmem .pmrow{display:flex;flex-direction:column;gap:2px;padding:6px 2px;border-bottom:1px dashed var(--line);font-size:12px;color:var(--ink-2)}
.pmem .pmrow:last-of-type{border-bottom:none}
.pmem .pmrow b{color:var(--ink-1);font-size:12px}
.pmem .pmrow .pmt{font-size:11px;color:var(--ink-3)}
</style>''', 'css-v19')

io.open(P, 'w', encoding='utf-8').write(s)
print('OK', log)
print('bytes', len(s))
