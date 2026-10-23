# -*- coding: utf-8 -*-
import sys
sys.path.insert(0, '.')

from src.core.cheat_designer import CheatDesigner

print("=== 金手指设计器测试 ===")

designer = CheatDesigner()

# 列出所有金手指类型
print("\n=== 支持的金手指类型 ===")
for ct in designer.list_cheat_types():
    print(f"  • {ct['name']}: {ct['core_function'][:30]}...")

# 设计签到系统
print("\n=== 签到系统设计方案 ===")
design = designer.design_cheat("签到系统")
print(f"📛 名称: {design['name']}")
print(f"⚙️ 核心功能: {design['core_function']}")
print(f"\n✅ 优势:")
for adv in design['advantages']:
    print(f"  • {adv}")
print(f"\n⚠️ 限制:")
for lim in design['limitations']:
    print(f"  • {lim}")
print(f"\n📈 成长曲线: {design['growth_curve']}")
