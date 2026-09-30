# -*- coding: utf-8 -*-
import io
p = r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\console\index.html"
s = io.open(p, encoding='utf-8').read()

old = """.sendbtn{width:34px;height:34px;border-radius:50%;background:var(--accent);color:var(--on-accent);
  display:grid;place-items:center;flex:none}
.sendbtn svg{width:16px;height:16px}"""
new = """.sendbtn{width:40px;height:40px;border-radius:50%;background:var(--accent);color:var(--on-accent);
  display:grid;place-items:center;flex:none;border:0;cursor:pointer;transition:transform .12s ease,box-shadow .12s ease}
.sendbtn:hover{transform:scale(1.06);box-shadow:0 4px 12px rgba(23,108,107,.28)}
.sendbtn:active{transform:scale(.94)}
.sendbtn svg{width:20px;height:20px}"""
assert old in s
s = s.replace(old, new, 1)

io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('sendbtn enlarged')
