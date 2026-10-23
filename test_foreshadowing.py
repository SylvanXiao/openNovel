# -*- coding: utf-8 -*-
import sys
sys.path.insert(0, '.')

from src.core.foreshadowing_tracker import get_foreshadowing_tracker

print("=== 伏笔追踪增强版测试 ===")

tracker = get_foreshadowing_tracker("70eead7d")

# 测试文本
test_text = """
李明走进房间，似乎感觉到了一丝异样。
他隐隐觉得，这件事情背后一定有什么秘密。
难道说，这一切都是早就安排好的？
不久之后，他就会发现真相。
多年以后，他回想起今天的选择，依然觉得不可思议。
"""

print("=== 从文本提取伏笔 ===")
found = tracker.extract_from_text(test_text, "第1章")
print(f"提取到 {len(found)} 个伏笔:")
for i, fs in enumerate(found, 1):
    print(f"\n{i}. {fs.description[:80]}...")
    print(f"   章节: {fs.planted_chapter}")
    print(f"   状态: {fs.status}")

# 统计
print("\n=== 统计信息 ===")
stats = tracker.get_stats()
print(f"总伏笔数: {stats['total']}")
print(f"已埋: {stats['planted']}")
print(f"已收: {stats['payoff']}")
print(f"回收率: {stats['payoff_rate']}%")

# 手动添加
print("\n=== 手动添加伏笔 ===")
manual = tracker.add_manual("主角的神秘玉佩来历不明", "第1章", importance=3)
print(f"✅ 手动添加: {manual.description}")

# 标记回收
if found:
    print("\n=== 标记伏笔回收 ===")
    payoff = tracker.mark_payoff(found[0].id, "第10章")
    if payoff:
        print(f"✅ 已标记回收: {payoff.description[:50]}...")
        print(f"   回收章节: {payoff.payoff_chapter}")
