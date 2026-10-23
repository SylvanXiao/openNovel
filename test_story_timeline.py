# -*- coding: utf-8 -*-
import sys
sys.path.insert(0, '.')

from src.core.story_timeline import get_story_timeline

print("=== 故事时间线管理测试 ===")

tl = get_story_timeline("70eead7d")

# 添加事件
tl.add_event("第1章", "清晨", "李明醒来，发现自己穿越了", characters=["李明"], importance=3)
tl.add_event("第1章", "中午", "李明遇到神秘老者王老头", characters=["李明", "王老头"], importance=3)
tl.add_event("第2章", "三天后", "李明开始修炼，展现出惊人天赋", characters=["李明"], importance=2)
tl.add_event("第3章", "一个月后", "李明下山，前往青阳城", characters=["李明"], importance=2)
tl.add_event("第3章", "傍晚", "李明在城外遇到山贼", characters=["李明"], importance=1)
print("✅ 添加了5个时间线事件")

# 按章节查看
print("\n=== 第1章事件 ===")
for evt in tl.list_by_chapter("第1章"):
    print(f"  • [{evt.story_time}] {evt.event}")

# 按角色查看
print("\n=== 李明相关事件 ===")
for evt in tl.list_by_character("李明"):
    print(f"  • [{evt.chapter}] {evt.event}")

# 统计
print("\n=== 统计信息 ===")
stats = tl.get_stats()
print(f"总事件数: {stats['total_events']}")
print(f"涉及章节: {stats['total_chapters']}")
print(f"涉及角色: {stats['total_characters']}")

# 时间矛盾检测
print("\n=== 时间矛盾检测 ===")
conflicts = tl.detect_time_conflicts()
if conflicts:
    for c in conflicts:
        print(f"  ⚠️ {c['chapter']}: {c['warning']}")
        print(f"     时间点: {', '.join(c['times_found'])}")
else:
    print("  ✅ 未发现明显时间矛盾")
