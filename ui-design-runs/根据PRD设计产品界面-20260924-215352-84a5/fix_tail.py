# -*- coding: utf-8 -*-
import io
P = r"C:\Users\Administrator\AppData\Local\Doubao\User Data\Default\.doubao\agent_mode\workspace\.sessions\38443662126714114\agents\m_0cwpbtiRGRp\opennovel_ai_platform_design.html"
html = io.open(P, encoding='utf-8').read()
old = '</script> </body> </html>  </div> </body> </html>'
assert old in html
html = html.replace(old, '</script> </body> </html>', 1)
io.open(P, 'w', encoding='utf-8').write(html)
import re
for tag in ['div','section','table','span']:
    o = len(re.findall(r'<%s[\s>]'%tag, html)); c = html.count('</%s>'%tag)
    print(tag, o, c, 'OK' if o==c else 'IMBALANCE')
print('total', len(html))
