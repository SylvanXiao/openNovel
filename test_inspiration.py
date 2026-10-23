# -*- coding: utf-8 -*-
import sys
sys.path.insert(0, '.')

from src.core.inspiration_generator import InspirationGenerator

print("=== 灵感生成器测试 ===")

gen = InspirationGenerator()

# 生成剧情灵感
print("\n=== 剧情灵感（3个） ===")
result = gen.generate(category="剧情", count=3)
for i, insp in enumerate(result['inspirations'], 1):
    print(f"\n{i}. {insp['title']}")
    print(f"   {insp['description']}")
