# -*- coding: utf-8 -*-
import sys
sys.path.insert(0, '.')

from src.core.auto_context import get_context_manager

# 用刚才的测试项目测试
cm = get_context_manager("70eead7d")

print("=== 上下文自动管理测试 ===")
context = cm.get_auto_context()
print(f"自动上下文长度: {len(context)} 字符")
print("\n=== 自动上下文内容 ===")
print(context[:500] if context else "(暂无内容)")

print("\n=== 按分类统计 ===")
for cat in ["world", "character", "plot", "foreshadowing"]:
    items = cm.get_context_by_category(cat)
    print(f"• {cat}: {len(items)} 条")
