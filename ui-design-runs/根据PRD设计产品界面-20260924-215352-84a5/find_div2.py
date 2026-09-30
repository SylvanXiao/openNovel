# -*- coding: utf-8 -*-
import io, re
P = r"C:\Users\Administrator\AppData\Local\Doubao\User Data\Default\.doubao\agent_mode\workspace\.sessions\38443662126714114\agents\m_0cwpbtiRGRp\opennovel_ai_platform_design.html"
html = io.open(P, encoding='utf-8').read()
tokens = re.findall(r'<div[\s>]|</div>', html)
# 重建带 token 的源码位置
pos = 0
depth = 0
hits = []
for i, t in enumerate(tokens):
    idx = html.find(t, pos)
    if idx < 0:
        break
    if i in range(390, 410):
        snippet = html[max(0,idx-60):idx+len(t)+60].replace('\n',' ')
        hits.append((i, t, snippet))
    pos = idx + len(t)
for h in hits:
    print(h[0], h[1], '...', h[2])
