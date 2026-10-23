# -*- coding: utf-8 -*-
import sys
sys.path.insert(0, '.')

from src.core.writing_planner import WritingPlanner

print("=== 写作计划器测试 ===")

planner = WritingPlanner()

# 创建计划
print("\n=== 创建计划 ===")
plan = planner.create_plan(
    plan_name="第一卷写作计划",
    target_words=100000,
    days=30,
)
print(f"计划名称: {plan['plan_name']}")
print(f"目标字数: {plan['target_words']}")
print(f"每日目标: {plan['daily_target']}")
print(f"开始日期: {plan['start_date']}")
print(f"结束日期: {plan['end_date']}")
print(f"状态: {plan['status']}")

# 更新进度
print("\n=== 更新进度 ===")
update = planner.update_progress("第一卷写作计划", 5000)
print(f"当前进度: {update['current_words']}/{update['target_words']}")
print(f"完成率: {update['progress']}%")

# 再更新一次
update2 = planner.update_progress("第一卷写作计划", 3000)
print(f"\n再写3000字后:")
print(f"当前进度: {update2['current_words']}/{update2['target_words']}")
print(f"完成率: {update2['progress']}%")
