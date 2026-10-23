# -*- coding: utf-8 -*-
import sys
sys.path.insert(0, '.')

from src.core.title_generator import TitleGenerator

print("=== 书名A/B方案工具测试 ===")

gen = TitleGenerator()

# 测试生成书名
titles = gen.generate_titles(
    genre="仙侠",
    style="爽文",
    protagonist="李明",
    golden_finger="签到系统",
    count=5,
)

print("\n=== 生成的书名方案 ===")
for i, t in enumerate(titles, 1):
    print(f"\n{i}. 《{t.title}》")
    print(f"   风格: {t.style}")
    print(f"   评分: {t.score}/10")
    print(f"   优点: {', '.join(t.pros)}")
    print(f"   缺点: {', '.join(t.cons)}")
    print(f"   目标读者: {t.target_audience}")

# 推荐最优
best = gen.recommend_best(titles)
print(f"\n=== 推荐最优书名 ===")
print(f"《{best.title}》 - 评分 {best.score}/10")
