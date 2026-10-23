# -*- coding: utf-8 -*-
import sys
sys.path.insert(0, '.')

from src.core.foreshadow_tracker import ForeshadowTracker

print("=== 伏笔回收统计测试 ===")

tracker = ForeshadowTracker()

# 埋设伏笔
print("\n=== 埋设伏笔 ===")
f1 = tracker.plant("主角的神秘身世", 1)
print(f"  伏笔{f1['id']}: {f1['description']} (第{f1['planted_chapter']}章埋设)")

f2 = tracker.plant("王老头的真实身份", 3)
print(f"  伏笔{f2['id']}: {f2['description']} (第{f2['planted_chapter']}章埋设)")

f3 = tracker.plant("玉佩里的秘密", 5)
print(f"  伏笔{f3['id']}: {f3['description']} (第{f3['planted_chapter']}章埋设)")

# 回收一个伏笔
print("\n=== 回收伏笔 ===")
r1 = tracker.resolve("F001", 20)
print(f"  伏笔{r1['id']}: 第{r1['resolved_chapter']}章回收")

# 获取统计
print("\n=== 统计结果 ===")
stats = tracker.get_stats()
print(f"  总伏笔数: {stats['total']}")
print(f"  已回收: {stats['resolved']}")
print(f"  未回收: {stats['unresolved']}")
print(f"  回收率: {stats['recovery_rate']}%")
print(f"\n  未回收的伏笔:")
for f in stats['unresolved_list']:
    print(f"    • {f['id']}: {f['description']} (第{f['planted_chapter']}章埋设)")
