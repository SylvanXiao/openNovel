# -*- coding: utf-8 -*-
import sys
sys.path.insert(0, '.')

from src.core.scene_templates import get_categories, get_templates, render_prompt

print("=== 场景分类 ===")
for cat in get_categories():
    print(f"• {cat['name']}: {cat['description']}")

print("\n=== 场景模板列表 ===")
templates = get_templates()
for t in templates:
    print(f"• {t['name']}: {t['description']}")

print("\n=== 渲染测试 ===")
prompt = render_prompt("new_book", {"genre": "都市", "style": "爽文"})
print(f"开新书模板:\n{prompt}")

prompt2 = render_prompt("write_chapter", {"chapter_num": "6", "last_end": "主角刚打完boss", "plot_point": "开始练级"})
print(f"\n写新章节模板:\n{prompt2}")
