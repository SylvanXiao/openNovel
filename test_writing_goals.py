# -*- coding: utf-8 -*-
import sys
sys.path.insert(0, '.')

from src.core.writing_goals import get_writing_goals

print("=== 写作目标与成就系统测试 ===")

goals = get_writing_goals("70eead7d")

# 设置每日目标
goals.set_daily_target(3000)
print("✅ 设置每日目标: 3000字")

# 记录几天的写作
print("\n=== 记录写作 ===")
for day in range(1, 8):
    goals.record_writing(words=2500, chapters=1)
    print(f"  第{day}天: 写了2500字, 连续{goals.current_streak}天")

# 查看进度
print("\n=== 今日进度 ===")
progress = goals.get_progress(today_words=1500)
print(f"每日目标: {progress['daily_target']}字")
print(f"今日已写: {progress['today_words']}字")
print(f"完成进度: {progress['progress_percent']}%")
print(f"连续更新: {progress['current_streak']}天")
print(f"最长记录: {progress['longest_streak']}天")
print(f"总字数: {progress['total_words']:,}")
print(f"总章节: {progress['total_chapters']}章")

# 成就
print("\n=== 成就系统 ===")
ach_stats = goals.get_unlocked_count()
print(f"已解锁: {ach_stats['unlocked']}/{ach_stats['total']} ({ach_stats['percent']}%)")

print("\n已解锁的成就:")
for ach in goals.get_achievements():
    if ach.unlocked:
        print(f"  {ach.icon} {ach.name} - {ach.description}")
