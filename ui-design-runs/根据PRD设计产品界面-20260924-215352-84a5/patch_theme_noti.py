# -*- coding: utf-8 -*-
import io
p = r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\console\index.html"
s = io.open(p, encoding='utf-8').read()

# ── 1. 顶栏移除深浅主题按钮 + 通知按钮（无缩进行）──
old_theme = '<button class="iconbtn" id="themeBtn" title="切换深浅主题"><svg class="ic" viewBox="0 0 256 256" fill="currentColor"><path d="M233.54,142.23a8,8,0,0,0-8-2A88.08,88.08,0,0,1,115.79,30.45a8,8,0,0,0-10.06-9.8A104.08,104.08,0,0,0,24,128a104,104,0,0,0,208,0A104.2,104.2,0,0,0,233.54,142.23ZM128,216a88,88,0,0,1-85.23-66.43,104.13,104.13,0,0,0,143.66-143.66A88.08,88.08,0,0,1,128,216Z"/></svg></button>\n'
assert old_theme in s, 'theme btn not found'
s = s.replace(old_theme, '', 1)

old_bell = '      <button class="iconbtn" data-toast="暂无新通知"><svg class="ic ic-bell" viewBox="0 0 256 256" fill="currentColor"><path d="M221.8,175.94C216.25,166.38,208,139.33,208,104a80,80,0,1,0-160,0c0,35.34-8.26,62.38-13.81,71.94A16,16,0,0,0,48,200H88.81a40,40,0,0,0,78.38,0H208a16,16,0,0,0,13.8-24.06ZM128,216a24,24,0,0,1-22.62-16h45.24A24,24,0,0,1,128,216ZM48,184c7.7-13.24,16-43.92,16-80a64,64,0,1,1,128,0c0,36.05,8.28,66.73,16,80Z"/></svg><span class="dot"></span></button>\n'
assert old_bell in s, 'bell btn not found'
s = s.replace(old_bell, '', 1)

# ── 2. JS：移除 themeBtn 绑定，替换为主题卡真实切换 ──
old_tb = "document.getElementById('themeBtn').onclick=()=>{\n  document.body.classList.toggle('dark');\n  toast(document.body.classList.contains('dark')?'已切换到暗场 · 完整管理在 设置 → 外观':'已切换回亮场');};"
new_tb = """document.querySelectorAll('.tcard[data-theme]').forEach(c=>c.onclick=()=>{
  document.querySelectorAll('.tcard').forEach(x=>x.classList.remove('on'));
  c.classList.add('on');
  if(c.dataset.theme==='dark')document.body.classList.add('dark');
  else document.body.classList.remove('dark');
  toast('外观已切换：'+c.querySelector('b').textContent);
});"""
assert old_tb in s, 'themeBtn binding not found'
s = s.replace(old_tb, new_tb, 1)

# ── 3. 外观主题卡：data-toast → data-theme ──
old_c1 = '              <div class="tcard on" data-toast="亮场（当前）：暖纸编辑部，默认基准">'
new_c1 = '              <div class="tcard on" data-theme="light">'
assert old_c1 in s; s = s.replace(old_c1, new_c1, 1)
old_c2 = '              <div class="tcard" data-toast="暗场：低光护眼，青墨提亮">'
new_c2 = '              <div class="tcard" data-theme="dark">'
assert old_c2 in s; s = s.replace(old_c2, new_c2, 1)
old_c3 = '              <div class="tcard" data-toast="跟随系统：按系统外观自动切换">'
new_c3 = '              <div class="tcard" data-theme="auto">'
assert old_c3 in s; s = s.replace(old_c3, new_c3, 1)

# ── 4. 底部用户栏加通知按钮 ──
old_usr = '''      <span class="meta"><b>肖辉 · 作者</b><span>个人版 · Pro</span></span>
      <svg class="chv"'''
new_usr = '''      <span class="meta"><b>肖辉 · 作者</b><span>个人版 · Pro</span></span>
      <button class="usr-noti" id="notiBtn" title="通知"><svg class="ic ic-bell" viewBox="0 0 256 256" fill="currentColor"><path d="M221.8,175.94C216.25,166.38,208,139.33,208,104a80,80,0,1,0-160,0c0,35.34-8.26,62.38-13.81,71.94A16,16,0,0,0,48,200H88.81a40,40,0,0,0,78.38,0H208a16,16,0,0,0,13.8-24.06ZM128,216a24,24,0,0,1-22.62-16h45.24A24,24,0,0,1,128,216ZM48,184c7.7-13.24,16-43.92,16-80a64,64,0,1,1,128,0c0,36.05,8.28,66.73,16,80Z"/></svg><span class="dot"></span></button>
      <svg class="chv"'''
assert old_usr in s, 'usr bar not found'
s = s.replace(old_usr, new_usr, 1)

# ── 5. CSS：通知按钮 ──
old_css = '.gen-row b.on2{color:var(--accent)}'
new_css = old_css + '\n.usr-noti{position:relative;width:28px;height:28px;border-radius:50%;display:grid;place-items:center;background:transparent;border:0;color:var(--ink-2);cursor:pointer;flex:none;margin-left:auto}\n.usr-noti:hover{background:var(--panel-2);color:var(--ink)}\n.usr-noti svg{width:15px;height:15px}\n.usr-noti .dot{position:absolute;top:4px;right:4px;width:6px;height:6px;border-radius:50%;background:var(--up)}'
assert old_css in s; s = s.replace(old_css, new_css, 1)

# ── 6. JS：通知按钮 ──
old_acct = "const acctBtn=document.getElementById('acctBtn'),acctMenu=document.getElementById('acctMenu');"
new_acct = """const acctBtn=document.getElementById('acctBtn'),acctMenu=document.getElementById('acctMenu');
const notiBtn=document.getElementById('notiBtn');
if(notiBtn)notiBtn.onclick=e=>{e.stopPropagation();toast('暂无新通知');};"""
assert old_acct in s; s = s.replace(old_acct, new_acct, 1)

io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('theme merged into appearance, noti moved to usr bar')
