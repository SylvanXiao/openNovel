# -*- coding: utf-8 -*-
import sys
sys.path.insert(0, '.')

from src.core.battle_generator import BattleSceneGenerator

print("=== 战斗场景描写生成器测试 ===")

gen = BattleSceneGenerator()

# 列出所有战斗类型
print("\n=== 支持的战斗类型 ===")
for bt in gen.list_battle_types():
    print(f"  • {bt['id']}: {bt['name']}")

# 生成单挑战斗
print("\n=== 单挑对决示例 ===")
result = gen.generate_battle(
    battle_type="duel",
    attacker="李明",
    defender="赵天",
    skill_name="破天拳",
    ultimate_skill="降龙十八掌",
    winner="李明",
    loser="赵天",
)
print(result['template'])

print("\n=== 写作要点 ===")
for point in result['key_points']:
    print(f"  • {point}")

print("\n=== 写作技巧 ===")
for tip in result['tips']:
    print(f"  • {tip}")
