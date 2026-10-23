# -*- coding: utf-8 -*-
import sys
sys.path.insert(0, '.')

from src.core.stuck_helper import StuckHelper

print("=== 卡文救星测试 ===")

helper = StuckHelper()

# 列出所有问题类型
print("\n=== 支持的问题类型 ===")
for pt in helper.list_problem_types():
    print(f"  • {pt['name']}: {pt['solution_count']}个解决方案")

# 获取剧情卡文解决方案
print("\n=== 剧情卡文解决方案 ===")
result = helper.get_solution("剧情")
for i, sol in enumerate(result['solutions'], 1):
    print(f"\n{i}. 问题: {sol['problem']}")
    print(f"   方案: {sol['solution']}")
    print(f"   示例: {sol['example']}")
