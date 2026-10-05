# -*- coding: utf-8 -*-
"""原型 v1.5e patch：导入向导弹窗（迁移映射）+ 窄屏预览演示"""
import io
P = r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\console\index.html"
s = io.open(P, encoding='utf-8').read()

def rep(old, new, must=1):
    global s
    n = s.count(old)
    assert n == must, 'anchor %d != %d: %r' % (n, must, old[:60])
    s = s.replace(old, new)

# 1. CSS：导入弹窗 + 窄屏模拟
rep('''            .skgrid{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin:10px 0 4px}''',
    '''            .imppanel{position:absolute;left:50%;top:56px;transform:translateX(-50%);width:640px;max-height:calc(100vh - 120px);overflow:auto;background:var(--panel);border:1px solid var(--line);border-radius:14px;box-shadow:0 18px 48px rgba(0,0,0,.18);z-index:70;display:none}
            .imppanel.on{display:block}
            .impbox{padding:16px 18px}
            .impbox header{display:flex;align-items:center;gap:10px;margin-bottom:12px}
            .impbox header h3{font-family:var(--serif);font-size:17px}
            .stepbar{display:flex;align-items:center;gap:8px;font-size:12.5px;color:var(--ink-3);margin-bottom:14px}
            .stepbar .st{display:flex;align-items:center;gap:5px}
            .stepbar .st b{width:18px;height:18px;border-radius:50%;background:var(--line);display:inline-flex;align-items:center;justify-content:center;font-size:11px;color:var(--ink-3)}
            .stepbar .st.on{color:var(--accent);font-weight:600}
            .stepbar .st.on b{background:var(--accent);color:#fff}
            .imp-src{display:grid;grid-template-columns:1fr 1fr 1fr;gap:10px}
            .imp-src .sc{border:1px solid var(--line);border-radius:10px;padding:10px;cursor:pointer;background:var(--card)}
            .imp-src .sc.on{border-color:var(--accent);box-shadow:0 0 0 1px var(--accent) inset}
            .imp-src .sc b{display:block;font-size:13px;margin-bottom:3px}
            .imp-src .sc span{font-size:11.5px;color:var(--ink-3)}
            .imp-map{width:100%;border-collapse:collapse;font-size:12.5px;margin:6px 0 4px}
            .imp-map th{text-align:left;color:var(--ink-3);font-weight:500;padding:5px 8px;border-bottom:1px solid var(--line)}
            .imp-map td{padding:6px 8px;border-bottom:1px dashed var(--line);color:var(--ink-2)}
            .imp-map td b{color:var(--ink-1)}
            .imp-map .ok2{color:#5DA37A}
            .imp-map .warn2{color:#D99A2B}
            .app.narrow .side{width:64px}
            .app.narrow .side .s-logo span,.app.narrow .side .s-sec b,.app.narrow .side .s-item span:not(.ic),.app.narrow .side .s-item em,.app.narrow .side .s-user .nm{display:none}
            .app.narrow .side .s-item{justify-content:center;padding:10px 0}
            .app.narrow .side .s-item .ic{margin:0}
            .app.narrow .side .s-sec{justify-content:center;padding:10px 0}
            .app.narrow .side .s-user{flex-direction:column;gap:2px;padding:8px 0}
            .app.narrow .main{max-width:760px}
            .skgrid{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin:10px 0 4px}''')

# 2. 导入按钮改弹窗入口
rep('''<div class="gen-row" style="margin-top:10px"><span>导入数据</span><button class="btn sm" data-toast="导入项目：从 OpenNovel 数据 / Markdown / 文档迁移项目与章节（演示）">选择文件</button></div>''',
    '''<div class="gen-row" style="margin-top:10px"><span>导入数据</span><button class="btn sm" id="impOpenBtn">选择文件</button></div>''')

# 3. 演示与调试加窄屏按钮
rep('''<div class="demo-row"><button class="btn" data-go="empty">空状态</button><button class="btn" data-go="loading">加载态</button><button class="btn" data-go="error">异常态</button></div>''',
    '''<div class="demo-row"><button class="btn" data-go="empty">空状态</button><button class="btn" data-go="loading">加载态</button><button class="btn" data-go="error">异常态</button><button class="btn" id="narrowBtn">窄屏预览</button></div>''')

# 4. 导入向导弹窗 HTML（插在技能详情弹层后）
rep('''        <!-- ══ 设置 · 外观视图 ══ -->''',
    '''        <div class="imppanel" id="impPanel"><div class="impbox">
          <header><h3>导入数据 · 迁移到 OpenNovel 平台</h3><span class="sp"></span><button class="btn sm" id="impClose">关闭</button></header>
          <div class="stepbar"><span class="st on" id="st1"><b>1</b>选择来源</span><span>›</span><span class="st" id="st2"><b>2</b>映射预览</span><span>›</span><span class="st" id="st3"><b>3</b>导入结果</span></div>
          <div id="impStep1">
            <div class="imp-src" id="impSrc">
              <div class="sc on" data-src="存档"><b>OpenNovel 存档</b><span>openovel-backup-2026-09.opennovel · 完整还原项目 / 章节 / 版本 / 设定</span></div>
              <div class="sc" data-src="Markdown"><b>Markdown 目录</b><span>md-books / 萧远行传奇 / · 章节 12 篇 + 设定文件</span></div>
              <div class="sc" data-src="文档"><b>Word / TXT 文档</b><span>整书单文件 · 自动拆分章节建议</span></div>
            </div>
            <div style="margin-top:14px;text-align:right"><button class="btn primary" id="impNext">下一步 · 映射预览</button></div>
          </div>
          <div id="impStep2" style="display:none">
            <p style="font-size:12.5px;color:var(--ink-2);margin-bottom:6px">映射预览：可改名 / 勾选跳过（演示为静态预览，正式版可交互编辑）</p>
            <table class="imp-map"><thead><tr><th>源</th><th>映射为</th><th>目标</th><th>状态</th></tr></thead><tbody>
              <tr><td>第 1-12 章 .md</td><td>章节</td><td><b>章节目录</b></td><td class="ok2">新增</td></tr>
              <tr><td>世界观.md / 人物卡.md / 大纲.md</td><td>设定条目</td><td><b>设定库</b></td><td class="ok2">新增</td></tr>
              <tr><td>素材图 / 参考附件</td><td>素材</td><td><b>资源中心</b></td><td class="ok2">新增</td></tr>
              <tr><td>第 5 章.md（与现有同名）</td><td>章节</td><td><b>章节目录</b></td><td class="warn2">冲突 · 默认保留</td></tr>
            </tbody></table>
            <div style="margin-top:12px;text-align:right"><button class="btn" id="impBack">上一步</button><button class="btn primary" id="impGo" style="margin-left:8px">开始导入</button></div>
          </div>
          <div id="impStep3" style="display:none">
            <p style="font-size:13px;line-height:1.8;color:var(--ink-2)">导入完成：项目「萧远行传奇 · 迁移」已创建。<br/>成功 18 项（章节 12 · 设定 3 · 资源 3）；1 项冲突已按「保留 + 副本」处理；0 项失败。</p>
            <p style="font-size:12px;color:var(--ink-3)">失败项将在此列出并支持单项重试（演示无失败项）。</p>
            <div style="margin-top:12px;text-align:right"><button class="btn primary" id="impDone">完成 · 打开项目</button></div>
          </div>
        </div>
        <!-- ══ 设置 · 外观视图 ══ -->''')

# 5. JS：导入向导 + 窄屏切换（插在 skClose 逻辑后）
rep("const skClose=document.getElementById('skClose');if(skClose)skClose.onclick=()=>document.getElementById('skPanel').classList.remove('on');",
    """const skClose=document.getElementById('skClose');if(skClose)skClose.onclick=()=>document.getElementById('skPanel').classList.remove('on');
const impOpenBtn=document.getElementById('impOpenBtn');
if(impOpenBtn)impOpenBtn.onclick=()=>{const p=document.getElementById('impPanel');document.getElementById('impStep1').style.display='';document.getElementById('impStep2').style.display='none';document.getElementById('impStep3').style.display='none';document.getElementById('st1').className='st on';document.getElementById('st2').className='st';document.getElementById('st3').className='st';p.classList.add('on');};
const impClose=document.getElementById('impClose');if(impClose)impClose.onclick=()=>document.getElementById('impPanel').classList.remove('on');
const impSrc=document.getElementById('impSrc');
if(impSrc)impSrc.querySelectorAll('.sc').forEach(sc=>sc.onclick=()=>{impSrc.querySelectorAll('.sc').forEach(x=>x.classList.remove('on'));sc.classList.add('on');});
const impNext=document.getElementById('impNext');
if(impNext)impNext.onclick=()=>{document.getElementById('impStep1').style.display='none';document.getElementById('impStep2').style.display='';document.getElementById('st1').className='st';document.getElementById('st2').className='st on';};
const impBack=document.getElementById('impBack');
if(impBack)impBack.onclick=()=>{document.getElementById('impStep2').style.display='none';document.getElementById('impStep1').style.display='';document.getElementById('st2').className='st';document.getElementById('st1').className='st on';};
const impGo=document.getElementById('impGo');
if(impGo)impGo.onclick=()=>{document.getElementById('impStep2').style.display='none';document.getElementById('impStep3').style.display='';document.getElementById('st2').className='st';document.getElementById('st3').className='st on';};
const impDone=document.getElementById('impDone');
if(impDone)impDone.onclick=()=>{document.getElementById('impPanel').classList.remove('on');toast('导入完成 · 已打开项目「萧远行传奇 · 迁移」（演示）');};
const narrowBtn=document.getElementById('narrowBtn');
if(narrowBtn)narrowBtn.onclick=()=>{const app=document.getElementById('app');if(!app)return;const on=app.classList.toggle('narrow');toast(on?'窄屏预览：模拟 <900px 侧栏图标栏 + 内容单列（演示）':'已恢复标准宽度（演示）');};""")
io.open(P, 'w', encoding='utf-8').write(s)
print('OK v1.5e applied')
