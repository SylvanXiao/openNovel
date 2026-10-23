# -*- coding: utf-8 -*-
import sys
sys.path.insert(0, '.')

from src.core.relationship_map import get_relationship_map

print("=== 角色关系图谱测试 ===")

rm = get_relationship_map("70eead7d")

# 添加角色
rm.add_character("李明", role="主角", description="主角，修仙者")
rm.add_character("王老头", role="师父", description="神秘的老道士")
rm.add_character("赵天", role="反派", description="敌对势力首领")
rm.add_character("小红", role="恋人", description="女主角")
print("✅ 添加了4个角色")

# 添加关系
rm.add_relationship("李明", "王老头", "师徒", description="王老头是李明的师父", strength=3)
rm.add_relationship("李明", "赵天", "敌对", description="正邪对立", strength=3)
rm.add_relationship("李明", "小红", "恋人", description="互相爱慕", strength=2)
print("✅ 添加了3个关系")

# 统计
print("\n=== 统计信息 ===")
stats = rm.get_stats()
print(f"总角色数: {stats['total_characters']}")
print(f"总关系数: {stats['total_relationships']}")
print(f"关系类型分布: {stats['by_type']}")

# 图谱数据
print("\n=== 图谱数据（用于可视化） ===")
graph = rm.get_graph_data()
print(f"节点数: {len(graph['nodes'])}")
print(f"边数: {len(graph['edges'])}")
print("\n角色列表:")
for node in graph['nodes']:
    print(f"  • {node['label']} ({node['role']})")

print("\n关系列表:")
for edge in graph['edges']:
    print(f"  • {edge['from']} ↔ {edge['to']} ({edge['relation']})")
