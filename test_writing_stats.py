# -*- coding: utf-8 -*-
import sys
sys.path.insert(0, '.')

from src.core.writing_stats import get_writing_stats

print("=== 写作数据看板测试 ===")

stats = get_writing_stats("70eead7d")

# 记录几次写作会话
from datetime import datetime, timedelta

today = datetime.now().date()

for i in range(7):
    date = today - timedelta(days=i)
    words = 2000 + i * 500  # 每天字数递增
    stats.record_session(
        date=date.isoformat(),
        start_time=f"{date} 19:00",
        end_time=f"{date} 20:30",
        words=words,
        chapter=f"第{10-i}章",
        duration_minutes=90,
    )

print("✅ 记录了7天的写作会话")

# 获取总览
print("\n=== 总览数据 ===")
overview = stats.get_overview()
print(f"总字数: {overview['total_words']:,}")
print(f"总会话数: {overview['total_sessions']}")
print(f"总写作时长: {overview['total_hours']} 小时")
print(f"活跃天数: {overview['active_days']} 天")
print(f"平均每日字数: {overview['avg_daily_words']:,}")
print(f"写作速度: {overview['words_per_hour']} 字/小时")

# 每日字数
print("\n=== 最近7天每日字数 ===")
daily = stats.get_daily_words(7)
for d in daily:
    print(f"  {d['date']}: {d['words']:,} 字 ({d['sessions']}次)")

# 效率统计
print("\n=== 写作效率 ===")
eff = stats.get_efficiency_stats()
if eff['best_session']:
    print(f"最快: {eff['best_session']['date']} - {eff['best_session']['speed']} 字/分钟")
    print(f"平均速度: {eff['avg_speed']} 字/分钟")
