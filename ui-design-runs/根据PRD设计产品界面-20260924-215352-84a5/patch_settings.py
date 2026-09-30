# -*- coding: utf-8 -*-
"""原型改造：侧栏「设置」分组 → 底部账号信息点击展开设置菜单"""
import io

P = r'C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\console\index.html'
s = io.open(P, encoding='utf-8').read()
orig = s
cnt = {}

def rep(old, new, tag):
    global s
    n = s.count(old)
    s = s.replace(old, new)
    cnt[tag] = n

# ── A. 删除侧栏「设置」分组（grp + 3 个入口）──
settings_block = '''    <div class="grp">设置</div>
<a href="#" data-go-view="model"><svg class="ic ic-cpu" viewBox="0 0 256 256" fill="currentColor"><path d="M152,96H104a8,8,0,0,0-8,8v48a8,8,0,0,0,8,8h48a8,8,0,0,0,8-8V104A8,8,0,0,0,152,96Zm-8,48H112V112h32Zm88,0H216V112h16a8,8,0,0,0,0-16H216V56a16,16,0,0,0-16-16H160V24a8,8,0,0,0-16,0V40H112V24a8,8,0,0,0-16,0V40H56A16,16,0,0,0,40,56V96H24a8,8,0,0,0,0,16H40v32H24a8,8,0,0,0,0,16H40v40a16,16,0,0,0,16,16H96v16a8,8,0,0,0,16,0V216h32v16a8,8,0,0,0,16,0V216h40a16,16,0,0,0,16-16V160h16a8,8,0,0,0,0-16Zm-32,56H56V56H200v95.87s0,.09,0,.13,0,.09,0,.13V200Z"/></svg><span>模型管理</span><span class="badge" style="background:var(--up)">调度</span></a>
<a href="#" data-go-view="appearance"><span style="font-weight:700;font-size:15px;width:17px;text-align:center;flex:none">Aa</span><span>外观</span></a>
<a href="#" data-toast="通用：账号、快捷键、数据与隐私"><span style="font-weight:700;font-size:15px;width:17px;text-align:center;flex:none;letter-spacing:0">•••</span><span>通用</span></a>
'''
rep(settings_block, '', 'A_del_settings_group')

# ── B. 底部账号块：可点击 + 展开浮层 ──
usr_old = '''    <div class="usr">
      <span class="av serif">肖</span>
      <span class="meta"><b>肖辉 · 作者</b><span>个人版 · Pro</span></span>
    </div>
  </nav>'''
usr_new = '''    <div class="usr" id="acctBtn">
      <span class="av serif">肖</span>
      <span class="meta"><b>肖辉 · 作者</b><span>个人版 · Pro</span></span>
      <svg class="chv" width="12" height="12" viewBox="0 0 256 256" fill="currentColor"><path d="M213.66,101.66a8,8,0,0,1-11.32,0L128,27.31,53.66,101.66a8,8,0,0,1-11.32-11.32l80-80a8,8,0,0,1,11.32,0l80,80A8,8,0,0,1,213.66,101.66Zm0,53.32-80,80a8,8,0,0,1-11.32,0l-80-80a8,8,0,0,1,11.32-11.32L128,228.69l74.34-74.35a8,8,0,0,1,11.32,11.32Z"/></svg>
    </div>
    <div class="acct-menu" id="acctMenu">
      <div class="acct-card"><span class="av serif">肖</span><div><b>肖辉 · 作者</b><span>个人版 · Pro</span></div></div>
      <a href="#" data-go-view="model" class="acct-item"><span class="ac-ic" style="background:#2E6B63">机</span><span>模型管理</span><span class="badge" style="background:var(--up)">调度</span></a>
      <a href="#" data-go-view="appearance" class="acct-item"><span class="ac-ic" style="background:#4B4561">Aa</span><span>外观</span></a>
      <a href="#" data-toast="通用：账号、快捷键、数据与隐私" class="acct-item"><span class="ac-ic" style="background:#7C7262">•••</span><span>通用</span></a>
      <div class="acct-sep"></div>
      <a href="#" data-toast="退出登录：当前设备将退出，云端数据保留" class="acct-item danger"><span class="ac-ic" style="background:rgba(224,114,134,.14);color:var(--down)">↪</span><span>退出登录</span></a>
    </div>
  </nav>'''
rep(usr_old, usr_new, 'B_acct_menu')

# ── C. CSS：侧栏定位 + 账号块交互 + 浮层样式 ──
css_add = '''
/* 侧栏底部账号：点击展开设置 */
.side{position:relative}
.usr{cursor:pointer;user-select:none}
.usr:hover{background:var(--panel-2)}
.usr .chv{margin-left:auto;flex:none;opacity:.5;transition:transform .2s}
.usr.open .chv{transform:rotate(180deg)}
.acct-menu{position:absolute;left:10px;right:10px;bottom:58px;z-index:80;background:var(--bg);
 border:1px solid var(--border);border-radius:var(--r-shell);box-shadow:var(--sh-float);
 padding:8px;display:none;flex-direction:column;gap:2px}
.acct-menu.on{display:flex}
.acct-card{display:flex;align-items:center;gap:10px;padding:10px;border-bottom:1px solid var(--border);margin-bottom:6px}
.acct-card .av{width:30px;height:30px;border-radius:50%;background:var(--accent-2-soft);color:var(--accent-2);display:flex;align-items:center;justify-content:center;font-size:14px}
.acct-card b{display:block;font-size:13px;color:var(--ink-1)}
.acct-card span{font-size:11px;color:var(--ink-3)}
.acct-item{display:flex;align-items:center;gap:10px;padding:8px 10px;border-radius:var(--r-ctl);font-size:13px;color:var(--ink-2);cursor:pointer}
.acct-item:hover{background:var(--panel-2);color:var(--ink-1)}
.acct-item .ac-ic{width:20px;height:20px;border-radius:6px;display:flex;align-items:center;justify-content:center;font-size:11px;font-weight:700;color:#fff;flex:none}
.acct-item .badge{margin-left:auto}
.acct-sep{height:1px;background:var(--border);margin:6px 4px}
.acct-item.danger:hover{background:rgba(224,114,134,.12)}
'''
rep('\n</style>', css_add + '\n</style>', 'C_css')

# ── D. JS：展开/收起 + 外部点击关闭 + 点击项关闭 ──
js_add = '''
/* ── 侧栏底部账号：展开设置菜单 ── */
const acctBtn=document.getElementById('acctBtn'),acctMenu=document.getElementById('acctMenu');
function setAcct(on){acctBtn.classList.toggle('open',on);acctMenu.classList.toggle('on',on);}
acctBtn.addEventListener('click',e=>{e.stopPropagation();setAcct(!acctMenu.classList.contains('on'));});
document.addEventListener('click',e=>{
  if(!acctMenu.contains(e.target)&&!acctBtn.contains(e.target))setAcct(false);});
acctMenu.querySelectorAll('.acct-item').forEach(it=>it.addEventListener('click',()=>setAcct(false)));
'''
rep('/* ── 主题快捷切换（深浅一键，完整管理在设置 · 外观） ── */', js_add + '/* ── 主题快捷切换（深浅一键，完整管理在设置 · 外观） ── */', 'D_js')

# ── E. hash 路由：支持 #acct ──
old_hash = "  else if(h==='dark'){document.body.classList.add('dark');}"
new_hash = "  else if(h==='dark'){document.body.classList.add('dark');}\n  else if(h==='acct'){setAcct(true);}"
rep(old_hash, new_hash, 'E_hash')

io.open(P, 'w', encoding='utf-8', newline='').write(s)
print('OK bytes', len(orig), '->', len(s))
for k, v in cnt.items():
    print(f'{k}: {v}')
