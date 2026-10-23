# -*- coding: utf-8 -*-
import sys
sys.path.insert(0, '.')

from src.core.environment_generator import EnvironmentGenerator

print("=== 环境描写生成器测试 ===")

gen = EnvironmentGenerator()

# 列出所有场景类型
print("\n=== 支持的场景类型 ===")
for st in gen.list_scene_types():
    print(f"  • {st['id']}: {st['name']}")

# 生成都市夜景
print("\n=== 都市夜景示例 ===")
result = gen.generate_environment(
    scene_type="city_night",
    city_name="上海",
)
print(result['template'])

print("\n=== 感官细节 ===")
for sense, detail in result['sensory_details'].items():
    print(f"  • {sense}: {detail}")

print("\n=== 写作技巧 ===")
for tip in result['tips']:
    print(f"  • {tip}")
