# -*- coding: utf-8 -*-
import sys
sys.path.insert(0, '.')

from src.core.chapter_title_generator import ChapterTitleGenerator

print("=== 章节标题生成器测试 ===")

gen = ChapterTitleGenerator()

# 生成标题
result = gen.generate_titles(
    chapter_summary="李明在拍卖会意外获得上古传承",
    protagonist="李明",
)

print(f"\n📝 本章摘要: {result['chapter_summary']}")
print(f"⭐ 推荐标题: {result['recommended']}")
print(f"\n=== 所有选项（共{result['total_options']}个） ===")

for i, opt in enumerate(result['options'], 1):
    print(f"\n{i}. 《{opt['title']}》")
    print(f"   风格: {opt['style']}")
    print(f"   评分: {opt['score']}/10")
    print(f"   理由: {opt['reason']}")
