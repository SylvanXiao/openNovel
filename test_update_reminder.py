# -*- coding: utf-8 -*-
import sys
sys.path.insert(0, '.')

from src.core.update_reminder import UpdateReminderManager

print("=== 更新提醒器测试 ===")

manager = UpdateReminderManager()

# 添加提醒
print("\n=== 添加提醒 ===")
r1 = manager.add_reminder("番茄小说更新", interval_days=1)
print(f"  提醒{r1['id']}: {r1['name']}")
print(f"  上次更新: {r1['last_update']}")
print(f"  下次更新: {r1['next_update']}")
print(f"  状态: {r1['status']}")

r2 = manager.add_reminder("起点中文网更新", interval_days=2)
print(f"\n  提醒{r2['id']}: {r2['name']}")
print(f"  上次更新: {r2['last_update']}")
print(f"  下次更新: {r2['next_update']}")

# 标记已更新
print("\n=== 标记已更新 ===")
u1 = manager.mark_updated("R001")
print(f"  {u1['name']}已更新！")
print(f"  下次更新: {u1['next_update']}")

# 检查逾期
print("\n=== 检查逾期 ===")
overdue = manager.check_overdue()
if overdue:
    for o in overdue:
        print(f"  ⚠️ {o['name']}该更新了！")
else:
    print("  所有提醒都正常")
