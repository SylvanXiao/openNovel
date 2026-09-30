from PIL import Image
import os

base = r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\shots"
for name, h in [("canvas-a", 5200), ("canvas-b", 4200)]:
    src = os.path.join(base, name + ".png")
    im = Image.open(src)
    w, hh = im.size
    mid = hh // 2
    im.crop((0, 0, w, mid)).save(os.path.join(base, name + "-1.png"))
    im.crop((0, mid, w, hh)).save(os.path.join(base, name + "-2.png"))
print("done", os.listdir(base))
