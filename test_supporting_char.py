# -*- coding: utf-8 -*-
import sys
sys.path.insert(0, '.')

from src.core.supporting_character_designer import SupportingCharacterDesigner

print("=== 配角设计器测试 ===")

designer = SupportingCharacterDesigner()

# 列出所有配角类型
print("\n=== 支持的配角类型 ===")
for ct in designer.list_character_types():
    print(f"  • {ct['name']}: {ct['personality'][:30]}...")

# 设计女主
print("\n=== 女主设计方案 ===")
design = designer.design_character("女主")
print(f"📛 名称: {design['name']}")
print(f"🎭 性格: {design['personality']}")
print(f"🎯 作用: {design['role']}")
print(f"👥 与主角关系: {design['relationship']}")
