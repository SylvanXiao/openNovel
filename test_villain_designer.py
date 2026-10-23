# -*- coding: utf-8 -*-
import sys
sys.path.insert(0, '.')

from src.core.villain_designer import VillainDesigner

print("=== 反派设计器测试 ===")

designer = VillainDesigner()

# 列出所有反派类型
print("\n=== 支持的反派类型 ===")
for vt in designer.list_villain_types():
    print(f"  • {vt['name']}: {vt['motivation'][:30]}...")

# 设计天才反派
print("\n=== 天才反派设计方案 ===")
design = designer.design_villain("天才反派")
print(f"📛 名称: {design['name']}")
print(f"🎯 动机: {design['motivation']}")
print(f"💪 能力: {design['ability']}")
print(f"👥 与主角关系: {design['relationship']}")
print(f"🎬 结局: {design['ending']}")
