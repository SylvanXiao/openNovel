# -*- coding: utf-8 -*-
import sys
sys.path.insert(0, '.')

from src.core.level_system_designer import LevelSystemDesigner

print("=== 升级体系设计器测试 ===")

designer = LevelSystemDesigner()

# 列出所有体系
print("\n=== 支持的体系 ===")
for s in designer.list_systems():
    print(f"  • {s['name']}: {s['tier_count']}个大境界")

# 设计修仙体系
print("\n=== 修仙体系设计方案 ===")
system = designer.design_system("修仙")
print(f"体系类型: {system['system_type']}")
print(f"总境界数: {system['total_tiers']}")
print(f"\n各境界详情:")
for tier in system['tiers']:
    print(f"\n  【{tier['tier_name']}】({tier['level_count']}个小境界)")
    print(f"    等级: {', '.join(tier['levels'][:3])}...")
    print(f"    能力: {tier['ability']}")
    print(f"    突破: {tier['breakthrough']}")
