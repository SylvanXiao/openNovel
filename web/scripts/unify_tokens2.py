# -*- coding: utf-8 -*-
"""第二轮：灰阶文字/边框/背景映射 token；保留状态语义色。"""
import re, io

FILES = [
    r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\web\src\app\tasks\page.tsx",
    r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\web\src\app\schedules\page.tsx",
    r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\web\src\app\market\page.tsx",
]

RULES = [
    ("'#333'", "'var(--foreground)'"),
    ("'#444'", "'var(--muted-foreground)'"),
    ("'#555'", "'var(--muted-foreground)'"),
    ("'#666'", "'var(--muted-foreground)'"),
    ("'#999'", "'var(--muted-foreground)'"),
    ("'#bbb'", "'var(--border)'"),
    ("'#111'", "'var(--foreground)'"),
    ("'#1f2a24'", "'var(--foreground)'"),
    ("'#2d2d2d'", "'var(--foreground)'"),
    ("'#3d3328'", "'var(--foreground)'"),
    ("'#cfd8d0'", "'var(--border)'"),
    ("'#e5e7eb'", "'var(--border)'"),
    ("'#f9fafb'", "'var(--muted)'"),
    ("'#ffffff'", "'var(--card)'"),
]

for fp in FILES:
    with io.open(fp, "r", encoding="utf-8") as f:
        src = f.read()
    orig = src
    for old, new in RULES:
        src = src.replace(old, new)
    with io.open(fp, "w", encoding="utf-8", newline="") as f:
        f.write(src)
    rest = sorted(set(re.findall(r"'#(?:[0-9A-Fa-f]{3}){1,2}'", src)))
    # 打印剩余的 '#fff' 上下文
    print(f"=== {fp}: changed={orig != src} remaining={rest}")
    for m in re.finditer(r"'#fff'", src):
        s = max(0, m.start() - 45)
        print("  ctx:", src[s:m.end() + 20].replace("\n", " "))
