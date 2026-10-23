# -*- coding: utf-8 -*-
import sys
sys.path.insert(0, '.')

from src.core.cool_point_designer import CoolPointDesigner

print("=== 爽点设计器测试 ===")

designer = CoolPointDesigner()

# 列出所有爽点类型
print("\n=== 支持的爽点类型 ===")
for pt in designer.list_point_types():
    print(f"  • {pt['name']}: {pt['scenario'][:30]}...")

# 设计打脸爽点
print("\n=== 打脸爽点设计方案 ===")
design = designer.design_point("打脸")
print(f"📛 名称: {design['name']}")
print(f"🎬 场景: {design['scenario']}")
print(f"🎵 节奏: {design['rhythm']}")
print(f"\n✍️ 写作技巧:")
for tip in design['tips']:
    print(f"  • {tip}")
