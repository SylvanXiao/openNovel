import base64, json, os

base = r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5"
emb = os.path.join(base, "shots", "embed")

def b64(name):
    with open(os.path.join(emb, name), "rb") as f:
        return base64.b64encode(f.read()).decode()

dash, model, dialog = b64("k-dash.jpg"), b64("k-model.jpg"), b64("k-dialog.jpg")

html = open(os.path.join(base, "doc", "canvas-a.html"), encoding="utf-8").read()

start = "<!-- KEY-SCREENS-START -->"
end = "<!-- KEY-SCREENS-END -->"
frag = start + """
    <div class="plate"><img src="data:image/jpeg;base64,""" + dash + """" alt="">
      <div class="cap"><b>作者一进来，先看见这本书的进度。</b>八阶段流程条 + 任务表 + 伙伴与模型面板，一眼全。</div></div>
    <div class="duo">
      <figure><img src="data:image/jpeg;base64,""" + model + """" alt=""><figcaption><b>模型配置</b>供应商为中心接入，调度优先级链一目了然：手动指定→项目级→场景→任务类型→池。</figcaption></figure>
      <figure><img src="data:image/jpeg;base64,""" + dialog + """" alt=""><figcaption><b>对话</b>与主笔·青鸾协作，上下文已注入设定库+大纲+第4章，消息可转任务。</figcaption></figure>
    </div>
    """ + end

i = html.index(start)
j = html.index(end) + len(end)
html = html[:i] + frag + html[j:]

with open(os.path.join(base, "doc", "canvas-a.html"), "w", encoding="utf-8") as f:
    f.write(html)
print("written, size KB:", os.path.getsize(os.path.join(base, "doc", "canvas-a.html")) // 1024)
