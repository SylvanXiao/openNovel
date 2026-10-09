# -*- coding: utf-8 -*-
"""把内嵌页面（tasks/schedules/market）的老灰蓝硬编码色值统一为暖纸青墨 CSS 变量 token。"""
import re, io, sys

FILES = [
    r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\web\src\app\tasks\page.tsx",
    r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\web\src\app\schedules\page.tsx",
    r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\web\src\app\market\page.tsx",
]

# 顺序敏感：先精确的 background:/color: 上下文，再裸色值
RULES = [
    (r"background: '#fff'", "background: 'var(--card)'"),
    (r"background:'#fff'", "background:'var(--card)'"),
    (r"color: '#fff'", "color: 'var(--primary-foreground)'"),
    (r"color:'#fff'", "color:'var(--primary-foreground)'"),
    (r"'#6366f1'", "'var(--primary)'"),
    (r"'#4F46E5'", "'var(--primary)'"),
    (r"'#818CF8'", "'var(--primary)'"),
    (r"'#c7d2fe'", "'color-mix(in srgb, var(--primary) 45%, var(--card))'"),
    (r"'#ddd'", "'var(--border)'"),
    (r"'#f3f4f6'", "'var(--muted)'"),
    (r"'#fafafa'", "'var(--card)'"),
    (r"color: '#555'", "color: 'var(--muted-foreground)'"),
    (r"color:'#555'", "color:'var(--muted-foreground)'"),
    (r"color: '#333'", "color: 'var(--foreground)'"),
    (r"color:'#333'", "color:'var(--foreground)'"),
]

for fp in FILES:
    with io.open(fp, "r", encoding="utf-8") as f:
        src = f.read()
    orig = src
    for pat, rep in RULES:
        src = re.sub(pat, rep, src)
    with io.open(fp, "w", encoding="utf-8", newline="") as f:
        f.write(src)
    changed = orig != src
    # 剩余可疑硬编码色值
    rest = sorted(set(re.findall(r"'#(?:[0-9A-Fa-f]{3}){1,2}'", src)))
    print(f"{fp}: changed={changed} remaining={rest}")
