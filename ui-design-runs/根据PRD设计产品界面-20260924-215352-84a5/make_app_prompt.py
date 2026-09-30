import os, re

base = r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5"
html = open(os.path.join(base, "console", "index.html"), encoding="utf-8").read()
html = html.replace('src="assets/cover.jpg"', 'src="https://aka.doubaocdn.com/s/LILqxeUXgj"')
html = re.sub(r"<!--.*?-->", "", html, flags=re.S)

def minify_css(css):
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    css = re.sub(r"\s+", " ", css)
    css = re.sub(r"\s*([{}:;,])\s*", r"\1", css)
    return css

m = re.search(r"<style>(.*?)</style>", html, flags=re.S)
if m:
    html = html.replace(m.group(0), "<style>" + minify_css(m.group(1)) + "</style>")

# full-collapse: newlines are meaningless in HTML flow; JS statements end with ';'
html = re.sub(r"\s+", " ", html)
out = os.path.join(base, "deliver", "app-prompt.txt")
os.makedirs(os.path.dirname(out), exist_ok=True)
open(out, "w", encoding="utf-8").write(html)
print("prompt KB:", len(html.encode("utf-8")) // 1024)
