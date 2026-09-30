# -*- coding: utf-8 -*-
import io
f = r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\shots2\user_upload_0927.png"
data = io.open(f, 'rb').read()
for enc in ['utf-8', 'gb18030']:
    try:
        txt = data.decode(enc)
        print('decoded as', enc, 'len', len(txt))
        io.open(r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\shots2\upload_dump.txt", 'w', encoding='utf-8').write(txt)
        print('first 500:', txt[:500].replace('\n', ' '))
        break
    except Exception as e:
        print(enc, 'fail', e)
