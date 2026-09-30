# -*- coding: utf-8 -*-
import io, re
P = r"C:\Users\Administrator\AppData\Local\Doubao\User Data\Default\.doubao\agent_mode\workspace\.sessions\38443662126714114\agents\m_0cwpbtiRGRp\opennovel_ai_platform_design.html"
html = io.open(P, encoding='utf-8').read()
tokens = re.findall(r'<div[\s>]|</div>', html)
depth = 0
for i, t in enumerate(tokens):
    if t.startswith('<div'):
        depth += 1
    else:
        depth -= 1
        if depth < 0:
            print('extra close at token', i, t)
    if i % 400 == 0 and i > 0:
        print('tok', i, 'depth', depth)
print('final depth', depth)
# 定位最后一次深度从1回0位置
depth = 0
for i, t in enumerate(tokens):
    if t.startswith('<div'):
        depth += 1
    else:
        depth -= 1
    if depth == 0:
        print('depth0 at token', i)
