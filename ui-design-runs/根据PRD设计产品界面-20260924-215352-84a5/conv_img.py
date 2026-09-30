# -*- coding: utf-8 -*-
import io
from PIL import Image
src = r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\shots2\user_upload_0927.png"
dst = r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\shots2\user_upload_0927_conv.png"
try:
    im = Image.open(src)
    print('format', im.format, 'mode', im.mode, 'size', im.size)
    im = im.convert('RGB')
    im.save(dst, 'PNG')
    print('saved', dst)
except Exception as e:
    print('ERR', e)
