# -*- coding: utf-8 -*-
import sys
sys.path.insert(0, '.')

from src.core.chapter_outline_generator import ChapterOutlineGenerator

print("=== 章节大纲生成器测试 ===")

gen = ChapterOutlineGenerator()

# 生成大纲
outline = gen.generate_outline(
    chapter_title="第1章 穿越",
    main_plot="李明穿越到修仙世界，遇到神秘老者",
    characters=["李明", "王老头"],
    genre="修仙",
)

print(f"\n📖 章节: {outline['chapter_title']}")
print(f"📝 主线: {outline['main_plot']}")
print(f"🎭 类型: {outline['genre']}")
print(f"\n=== 场景大纲（共{outline['total_scenes']}个场景） ===")

for scene in outline['scenes']:
    print(f"\n{scene['scene_num']}. {scene['scene_name']}")
    print(f"   📍 地点: {scene['location']}")
    print(f"   👥 人物: {', '.join(scene['characters'])}")
    print(f"   📋 事件: {scene['event']}")
    print(f"   💫 情绪: {scene['emotion']}")
    print(f"   🎯 目的: {scene['purpose']}")

print(f"\n=== 写作建议 ===")
for i, tip in enumerate(outline['writing_tips'], 1):
    print(f"  {i}. {tip}")
