# -*- coding: utf-8 -*-
import io
p = r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\console\index.html"
s = io.open(p, encoding='utf-8').read()

# ── 1. CSS：cmmenu 改 fixed（脱离容器裁剪，位置由 JS 计算）──
old_css = '.cmmenu{position:absolute;bottom:calc(100%+8px);left:0;min-width:192px;background:var(--card);border:1px solid var(--line);border-radius:10px;box-shadow:0 8px 24px rgba(0,0,0,.14);padding:6px;display:none;z-index:50}'
new_css = '.cmmenu{position:fixed;min-width:192px;background:var(--card);border:1px solid var(--line);border-radius:10px;box-shadow:0 8px 24px rgba(0,0,0,.14);padding:6px;display:none;z-index:120}'
assert old_css in s
s = s.replace(old_css, new_css, 1)

# ── 2. JS：cmBtn 打开时 fixed 定位（优先上方，空间不足向下）──
old_js = """  cmBtn.onclick=e=>{e.stopPropagation();cmMenu.style.display=cmMenu.style.display==='block'?'none':'block';};"""
new_js = """  cmBtn.onclick=e=>{
    e.stopPropagation();
    const open=cmMenu.style.display==='block';
    if(open){cmMenu.style.display='none';return;}
    const r=cmBtn.getBoundingClientRect();
    const estH=214;
    cmMenu.style.left=Math.max(8,Math.min(r.left,window.innerWidth-200))+'px';
    if(r.top-estH-8>=8){cmMenu.style.top=(r.top-estH-8)+'px';}
    else{cmMenu.style.top=(r.bottom+8)+'px';}
    cmMenu.style.display='block';
  };"""
assert old_js in s
s = s.replace(old_js, new_js, 1)

io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('cmmenu fixed-positioned upward')
