# -*- coding: utf-8 -*-
import sys
sys.path.insert(0, '.')

from src.core.intro_generator import IntroGenerator

print("=== 小说简介生成器测试 ===")

gen = IntroGenerator()

# 列出所有风格
print("\n=== 支持的风格 ===")
for s in gen.list_styles():
    print(f"  • {s['id']}: {s['name']}")

# 生成爽文风简介
print("\n=== 爽文风简介示例 ===")
result = gen.generate_intro(
    style="爽文",
    protagonist="李明",
    golden_finger="签到系统",
    identity="废柴少年",
    highlight1="签到就得神功",
    highlight2="美女校花倒追",
    highlight3="踩遍各路天才",
    start_point="底层小人物",
    end_point="仙界至尊",
)
print(result['intro'])

print("\n=== 特点 ===")
for f in result['features']:
    print(f"  • {f}")
