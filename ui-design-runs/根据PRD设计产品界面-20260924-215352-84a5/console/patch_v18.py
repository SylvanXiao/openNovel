# -*- coding: utf-8 -*-
import io, re
P = r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\console\index.html"
s = io.open(P, encoding='utf-8').read()
orig = s
log = []

def rep(old, new, tag):
    global s
    assert s.count(old) == 1, (tag, s.count(old))
    s = s.replace(old, new)
    log.append(tag)

# 1) 工作台快捷操作条（KPI 前）
rep('''          <!-- KPI：一屏之内回答"这个项目现在怎么样" -->''',
'''          <!-- 快捷操作条：高频入口，完整功能在各 Tab（工作台=速览） -->
          <div class="quickbar">
            <span class="qb-t">快捷操作</span>
            <button class="btn primary sm" data-go-view="dialog" data-toast="新建对话：与伙伴 / 项目创建新会话，多对话并行（演示）">＋ 新对话</button>
            <button class="btn sm" data-toast="新建任务：选阶段、指派伙伴 / 小队，多任务并行（演示）">＋ 新任务</button>
            <button class="btn sm" data-go-view="publish" data-toast="作品上架与章节发布（演示）">发布</button>
            <button class="btn sm" data-go-view="market" data-toast="浏览本平台小说市场（演示）">小说市场</button>
            <button class="btn sm" data-go-view="prj-sched" data-toast="本项目定时任务（演示）">定时任务</button>
            <span class="sp"></span>
            <span class="hint">工作台 = 项目速览 + 高频入口；完整功能在各 Tab</span>
          </div>
          <!-- KPI：一屏之内回答"这个项目现在怎么样" -->''', 'quickbar')

# 2) 意图条细化：半自动/手动开关 + 技能匹配提示
rep('''  intentBar.innerHTML='<span class="itag">检测到意图：</span>'+hits.map(h=>'<button class="ichip" data-i="'+h+'">'+h+'</button>').join('');
  intentBar.classList.add('on');''',
'''  const mode=window.INTENT_MODE||'auto';
  const modeLbl=mode==='auto'?'半自动 · 点击确认后执行':'手动 · 仅识别不自动执行';
  intentBar.innerHTML='<span class="itag">检测到意图：</span><button class="imode" id="imode" title="切换识别执行模式">'+modeLbl+'</button>'+hits.map(h=>'<button class="ichip" data-i="'+h+'">'+h+'</button>').join('');
  intentBar.classList.add('on');
  const im=intentBar.querySelector('#imode');
  im.onclick=()=>{window.INTENT_MODE=(window.INTENT_MODE==='auto')?'manual':'auto';refreshIntents();toast('意图识别模式：'+(window.INTENT_MODE==='auto'?'半自动（点击确认后执行）':'手动（仅识别不自动执行）'));};''', 'intent-mode')

# 3) 模型自动调度策略面板（.prio 前）
rep('''          <div class="prio">
            <h3>调度优先级链</h3>''',
'''          <div class="sched-pol">
            <h3>自动调度策略</h3>
            <div class="seg" id="polSeg"><span class="on">质量优先</span><span>速度优先</span><span>成本优先</span></div>
            <div class="polrow"><b>当前策略</b><span>质量优先 · 长文 / 审校任务优先 DeepSeek-R1、GPT-4o；灵感类自动回退 Gemini</span></div>
            <div class="polrow"><b>回退链</b><span>DeepSeek-R1 → GPT-4o → Gemini-2.5 Flash → DeepSeek-V3（按场景权重排序）</span></div>
            <div class="polrow"><b>健康降权</b><span>成功率 &lt; 99.5% 自动降权并提示停用 · 连续失败 3 次熔断 60s</span></div>
            <div class="polrow"><b>预算保护</b><span>日预算消耗 80% 自动切成本档 · 可手动继续 / 降档 / 暂停</span></div>
            <button class="btn sm" data-toast="编辑自动调度策略：档位 / 回退链 / 健康阈值（演示）">编辑策略</button>
          </div>
          <div class="prio">
            <h3>调度优先级链</h3>''', 'sched-pol')

# 4) 版本对比：verPanel header 加对比按钮 + cmpPanel 容器
rep('''    <div class="verpanel" id="verPanel"><div class="verbox"><header><h3>章节版本 · 第 5 章</h3><span class="sp"></span><button class="btn sm" id="verClose">关闭</button></header><div id="verList"></div></div></div>''',
'''    <div class="verpanel" id="verPanel"><div class="verbox"><header><h3>章节版本 · 第 5 章</h3><span class="sp"></span><button class="btn sm" id="verCmpBtn" title="对比两个版本">对比</button><button class="btn sm" id="verClose">关闭</button></header><div id="verList"></div></div></div>
    <div class="verpanel" id="cmpPanel"><div class="verbox" style="width:760px"><header><h3>版本对比 · 第 5 章</h3><span class="sp"></span><button class="btn sm" id="cmpClose">关闭</button></header>
      <div class="cmppick"><span>对比</span><select id="cmpA"></select><span>与</span><select id="cmpB"></select><button class="btn sm primary" id="cmpGo">对比</button><span class="hint">绿色=新增 · 红色=删除 · 蓝色=修改</span></div>
      <div id="cmpView"></div>
    </div></div>''', 'ver-cmp-html')

# 5) 版本 JS 追加（对比逻辑） + 模型 seg 切换 + quickbar 样式等 CSS
rep('''if(nvVerBtn)nvVerBtn.onclick=openVer;''',
'''if(nvVerBtn)nvVerBtn.onclick=openVer;
/* ── v1.8 版本对比 ── */
const cmpPanel=document.getElementById('cmpPanel'),cmpA=document.getElementById('cmpA'),cmpB=document.getElementById('cmpB'),cmpView=document.getElementById('cmpView');
const VER_TXT={v7:'傍晚六点的鸽巢站像一只巨大的铁肺，在暮色里一收一放。萧远行把签收单塞回工牌夹层，抬头看了眼穹顶屏——离最后一班信使号离港还有四十分钟。（当前稿）',v6:'傍晚六点的鸽巢站像一只巨大的铁肺，在暮色里一收一放。萧远行把签收单塞回工牌夹层。（旧稿）',v5:'傍晚六点的鸽巢站像一只巨大的铁肺。萧远行把签收单塞回工牌夹层，抬头看了眼穹顶屏。（旧稿）',v4:'傍晚六点的鸽巢站，暮色像一层薄锈爬满穹顶。萧远行把签收单塞回工牌夹层。（旧稿）'};
function openCmp(){cmpPanel.classList.add('on');
  cmpA.innerHTML='';cmpB.innerHTML='';const vs=VERS.slice(0,4);
  vs.forEach((v,i)=>{cmpA.insertAdjacentHTML('beforeend','<option value="'+v[0]+'">'+v[0]+' · '+v[1]+'</option>');cmpB.insertAdjacentHTML('beforeend','<option value="'+v[0]+'">'+v[0]+' · '+v[1]+'</option>');});
  cmpA.value=vs[0][0];cmpB.value=vs[1][0];renderCmp();
}
function renderCmp(){
  const a=cmpA.value,b=cmpB.value;
  if(a===b){cmpView.innerHTML='<p class="cmphint">请选择两个不同版本进行对比</p>';return;}
  const ta=VER_TXT[a]||'（该版本无正文摘要）',tb=VER_TXT[b]||'（该版本无正文摘要）';
  cmpView.innerHTML='<div class="cmpcols"><div class="cmpl"><h4>'+a+' · 较早</h4><p>'+tb+'</p></div><div class="cmpr"><h4>'+b+' · 较新</h4><p>'+ta+'</p></div></div>'
    +'<div class="cmpdiffs"><div class="dline add">＋ 新增 · 穹顶屏 / 离港倒计时细节（较新版增加悬念节奏）</div>'
    +'<div class="dline del">－ 删除 · 开篇「暮色像薄锈」环境句（较新版压缩开头）</div>'
    +'<div class="dline mod">～ 修改 · 「把签收单塞回工牌夹层」衔接位置前移</div></div>'
    +'<p class="cmphint">行级 diff 由版本管理 MCP（git）生成；演示为示意。</p>';
}
if(cmpPanel){cmpPanel.addEventListener('click',e=>{if(e.target.id==='cmpClose'||e.target===cmpPanel){cmpPanel.classList.remove('on');return;}});
  document.getElementById('verCmpBtn').onclick=openCmp;
  document.getElementById('cmpGo').onclick=renderCmp;}
/* ── v1.8 自动调度策略 seg 切换 ── */
const polSeg=document.getElementById('polSeg');
if(polSeg){const POL={0:'质量优先 · 长文 / 审校任务优先 DeepSeek-R1、GPT-4o；灵感类自动回退 Gemini',1:'速度优先 · 快速生成优先 DeepSeek-V3、Gemini-2.5 Flash；长文任务保持质量底线',2:'成本优先 · 低开销模型优先 DeepSeek-V3；推理 / 审校任务仍可上调档位'};
  polSeg.querySelectorAll('span').forEach((sp,i)=>sp.onclick=()=>{polSeg.querySelectorAll('span').forEach(x=>x.classList.remove('on'));sp.classList.add('on');
    const r=polSeg.parentElement.querySelectorAll('.polrow')[0];if(r)r.querySelector('span').textContent=POL[i];toast('自动调度策略：'+(['质量优先','速度优先','成本优先'][i]));});}''', 'ver-cmp-js')

# 6) CSS 追加
rep('''</style>''',
'''.quickbar{display:flex;align-items:center;gap:8px;margin:14px 0 2px;padding:10px 12px;background:var(--bg);border:1px solid var(--border);border-radius:var(--r-card)}
.quickbar .qb-t{font-size:12.5px;font-weight:700;color:var(--ink-2);margin-right:2px}
.quickbar .hint{font-size:11.5px;color:var(--ink-3)}
.imode{border:1px dashed var(--accent);color:var(--accent);background:transparent;border-radius:var(--r-pill);padding:3px 9px;font-size:11.5px;cursor:pointer}
.sched-pol{background:var(--bg);border:1px solid var(--border);border-radius:var(--r-card);padding:16px;margin-bottom:12px}
.sched-pol h3{font-size:14px;color:var(--ink-1);margin-bottom:8px;font-weight:700}
.sched-pol .polrow{display:flex;gap:10px;font-size:12.5px;line-height:1.7;border-top:1px dashed var(--line);padding:7px 0}
.sched-pol .polrow b{flex:none;width:76px;color:var(--ink-2);font-weight:600}
.sched-pol .polrow span{color:var(--ink-1)}
.sched-pol .seg{margin-bottom:10px}
.cmppick{display:flex;align-items:center;gap:8px;padding:12px 18px;border-bottom:1px solid var(--line);font-size:12.5px;flex-wrap:wrap}
.cmppick select{background:var(--bg);border:1px solid var(--border);border-radius:8px;padding:4px 8px;color:var(--ink-1);font-size:12.5px}
.cmpview{padding:14px 18px;font-size:13px;line-height:1.8}
.cmpcols{display:flex;gap:12px}
.cmpcols>div{flex:1;border:1px solid var(--line);border-radius:10px;padding:10px 12px;background:var(--bg)}
.cmpcols h4{font-size:12.5px;color:var(--ink-2);margin-bottom:6px}
.cmpcols p{font-size:13px;color:var(--ink-1)}
.cmpdiffs{margin-top:12px;border-top:1px dashed var(--line);padding-top:10px}
.cmpdiffs .dline{font-size:12.5px;padding:4px 8px;border-radius:6px;margin-bottom:4px}
.cmpdiffs .add{background:rgba(46,107,99,.12);color:var(--up)}
.cmpdiffs .del{background:rgba(180,72,94,.12);color:var(--down)}
.cmpdiffs .mod{background:rgba(59,74,99,.12);color:var(--accent)}
.cmphint{font-size:11.5px;color:var(--ink-3);margin-top:8px}
</style>''', 'css-v18')

io.open(P, 'w', encoding='utf-8').write(s)
print('OK changed', len(log), '->', log)
print('bytes', len(orig), '->', len(s))
