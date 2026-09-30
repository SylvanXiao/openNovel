# -*- coding: utf-8 -*-
import io, re
P = r"C:\Users\Administrator\AppData\Local\Doubao\User Data\Default\.doubao\agent_mode\workspace\.sessions\38443662126714114\agents\m_0cwpbtiRGRp\opennovel_ai_platform_design.html"
html = io.open(P, encoding='utf-8').read()
tail_old = '</script>\n</body>\n</html>\n\n</div>\n</body>\n</html>\n'
tail_new = '</script>\n</body>\n</html>\n'
assert tail_old in html, 'tail not found'
html = html.replace(tail_old, tail_new, 1)
io.open(P, 'w', encoding='utf-8').write(html)
for tag in ['div','section','table','span']:
    o = len(re.findall(r'<%s[\s>]'%tag, html)); c = html.count('</%s>'%tag)
    print(tag, o, c, 'OK' if o==c else 'IMBALANCE')
print('total', len(html))
