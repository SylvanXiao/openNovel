# -*- coding: utf-8 -*-
"""原型 v1.5d patch：技能详情配置弹层（触发条件/参数/产物回写/权限契约）+ 伙伴状态统一就绪修复"""
import io
P = r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\console\index.html"
s = io.open(P, encoding='utf-8').read()

def rep(old, new, must=1):
    global s
    n = s.count(old)
    assert n == must, 'anchor %d != %d: %r' % (n, must, old[:60])
    s = s.replace(old, new)

# 0. 伙伴状态统一「就绪」（流萤 阻塞→就绪，白泽 离线→就绪）
rep('<span class="tag warn">阻塞</span><span class="sp"></span><button class="btn sm" data-toast="配置伙伴：流萤（演示）">配置</button>',
    '<span class="tag ok">就绪</span><span class="sp"></span><button class="btn sm" data-toast="配置伙伴：流萤（演示）">配置</button>')
rep('<span class="tag">离线</span><span class="sp"></span><button class="btn sm" data-toast="配置伙伴：白泽（演示）">配置</button>',
    '<span class="tag ok">就绪</span><span class="sp"></span><button class="btn sm" data-toast="配置伙伴：白泽（演示）">配置</button>')

# 1. CSS：技能详情弹层
rep('''            .cmt-more{text-align:center;color:var(--accent);font-size:12.5px;padding:8px 0 2px;cursor:pointer}''',
    '''            .cmt-more{text-align:center;color:var(--accent);font-size:12.5px;padding:8px 0 2px;cursor:pointer}
            .skpanel{position:absolute;left:50%;top:56px;transform:translateX(-50%);width:560px;max-height:calc(100vh - 120px);overflow:auto;background:var(--panel);border:1px solid var(--line);border-radius:14px;box-shadow:0 18px 48px rgba(0,0,0,.18);z-index:70;display:none}
            .skpanel.on{display:block}
            .skbox{padding:16px 18px}
            .skbox header{display:flex;align-items:center;gap:10px;margin-bottom:12px}
            .skbox header h3{font-family:var(--serif);font-size:17px;color:var(--ink-1)}
            .skf{display:flex;align-items:center;gap:8px;padding:7px 0;font-size:13px}
            .skf>span{color:var(--ink-2);width:86px;flex:none}
            .skf b{font-weight:600;color:var(--ink-1)}
            .skf .chip{display:inline-block;padding:1px 8px;border-radius:20px;background:var(--chip-bg,#EEF3F1);border:1px solid var(--line);font-size:12px;color:var(--ink-2);margin-right:5px}
            .skf .sw{display:inline-flex;align-items:center;gap:6px}
            .skf .sw .dot{width:7px;height:7px;border-radius:50%;background:#5DA37A;display:inline-block}
            .skf .sp2{flex:1}
            .skgrid{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin:10px 0 4px}
            .skcell{border:1px solid var(--line);border-radius:10px;padding:10px 12px;background:var(--card)}
            .skcell b{display:block;font-size:12.5px;color:var(--ink-2);margin-bottom:4px}
            .skcell span{font-size:12.5px;color:var(--ink-1);line-height:1.55}''')

# 2. 技能详情面板 HTML（能力页视图闭合后、外观视图前）
rep('''          </div>
        </div>

        <!-- ══ 设置 · 外观视图 ══ -->''',
    '''          </div>
        </div>
        <div class="skpanel" id="skPanel"><div class="skbox">
          <header><span class="mk2" id="skIco" style="background:#2E6B63">技</span><div><h3 id="skName">黄金三章打磨</h3><span class="cnt" id="skMeta">平台自研 · 已启用 · 本周 9 次</span></div><span class="sp"></span><button class="btn sm" id="skClose">关闭</button></header>
          <div class="skf"><span>触发条件</span><b id="skTrig"></b></div>
          <div class="skgrid">
            <div class="skcell"><b>输入参数</b><span id="skIn"></span></div>
            <div class="skcell"><b>输出与回写</b><span id="skOut"></span></div>
          </div>
          <div class="skf"><span>权限范围</span><b id="skPerm"></b></div>
          <div class="skf"><span>运行方式</span><b id="skMode"></b><span class="sp2"></span><span class="sw"><span class="dot"></span><b>启用中</b></span><button class="btn sm" id="skEdit" data-toast="编辑配置：参数模板 / 触发词 / 回写位置（演示）">编辑配置</button></div>
        </div></div>
        <!-- ══ 设置 · 外观视图 ══ -->''')

# 3. JS：技能配置数据 + 打开/关闭逻辑（插在 ab-tab 绑定前）
rep("document.querySelectorAll('.ab-tab').forEach(t=>t.onclick=()=>{",
    """const SKILLCFG={
'黄金三章打磨':{ico:'#C4633F',meta:'平台自研 · 已启用 · 本周 9 次',trig:'关键词「黄金三章 / 开篇打磨」；上下文=章节阶段',inn:'章节草稿 + 大纲钩子设定',out:'修订后章节正文（回写编辑器，状态栏提示可回滚）',perm:'读写当前章节 · 只读大纲与设定库',mode:'任务内自动匹配 · 随消息确认执行'},
'爽点节奏':{ico:'#B77A16',meta:'平台自研 · 已启用 · 本周 6 次',trig:'关键词「爽点 / 情绪曲线」；上下文=章节阶段',inn:'章节草稿 + 情感密度要求',out:'节奏标注 + 修订稿（回写编辑器）',perm:'读写当前章节',mode:'任务内自动匹配 · 随消息确认执行'},
'世界观构建':{ico:'#2E6B63',meta:'平台自研 · 已启用 · 本周 7 次',trig:'关键词「世界观 / 力量体系」；上下文=设定阶段',inn:'题材 + 已有设定条目',out:'设定卡（写入设定库）',perm:'读写设定库 · 只读章节',mode:'任务内自动匹配 · 随消息确认执行'},
'设定一致性核查':{ico:'#5B4BD1',meta:'平台自研 · 已启用 · 本周 5 次',trig:'关键词「一致性 / 矛盾」；上下文=审校阶段',inn:'章节草稿 + 设定库',out:'矛盾清单（报告到任务产物）',perm:'只读章节与设定库',mode:'任务内自动匹配 · 随消息确认执行'},
'伏笔管理':{ico:'#2E6B63',meta:'平台自研 · 已启用 · 本周 3 次',trig:'关键词「伏笔」；上下文=章节 / 审校阶段',inn:'章节草稿 + 大纲',out:'伏笔清单（写入伏笔库）',perm:'读写伏笔库 · 只读章节',mode:'任务内自动匹配 · 随消息确认执行'},
'网文续写':{ico:'#C4633F',meta:'GitHub · AI-Writer（BlinkDL）· 已启用 · 本周 8 次',trig:'关键词「续写」；上下文=章节阶段',inn:'章节开头 + 设定摘要',out:'续写章节（回写编辑器，可回滚）',perm:'读写当前章节',mode:'任务内自动匹配 · 随消息确认执行'}
};
function openSk(n){const c=SKILLCFG[n];if(!c)return;const p=document.getElementById('skPanel');document.getElementById('skIco').style.background=c.ico;document.getElementById('skName').textContent=n;document.getElementById('skMeta').textContent=c.meta;document.getElementById('skTrig').textContent=c.trig;document.getElementById('skIn').textContent=c.inn;document.getElementById('skOut').textContent=c.out;document.getElementById('skPerm').textContent=c.perm;document.getElementById('skMode').textContent=c.mode;p.classList.add('on');}
document.querySelectorAll('#ab-skill .ab-card').forEach(c=>{const nm=c.querySelector('b').textContent;if(!SKILLCFG[nm])return;c.style.cursor='pointer';c.title='点击查看配置';c.onclick=()=>openSk(nm);});
document.querySelectorAll('#ab-skill .ab-card .btn').forEach(b=>b.onclick=e=>e.stopPropagation());
const skClose=document.getElementById('skClose');if(skClose)skClose.onclick=()=>document.getElementById('skPanel').classList.remove('on');
document.querySelectorAll('.ab-tab').forEach(t=>t.onclick=()=>{""")
io.open(P, 'w', encoding='utf-8').write(s)
print('OK v1.5d applied')
