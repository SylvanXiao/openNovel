# -*- coding: utf-8 -*-
import sys
sys.path.insert(0, '.')

from src.core.knowledge_base import get_knowledge_base

# 用测试项目测试
kb = get_knowledge_base("70eead7d")

print("=== 知识库系统测试 ===")

# 添加知识条目
entry1 = kb.add_entry(
    title="修仙等级划分",
    content="炼气、筑基、金丹、元婴、化神、炼虚、合体、大乘、渡劫",
    category="reference",
    tags=["修仙", "设定"],
)
print(f"✅ 添加知识: {entry1.title}")

entry2 = kb.add_entry(
    title="主角金手指",
    content="主角有一个神秘玉佩，里面有上古修仙传承，可以无限吸收灵气",
    category="character",
    tags=["主角", "金手指"],
)
print(f"✅ 添加知识: {entry2.title}")

# 搜索
print("\n=== 搜索测试 ===")
results = kb.search("修仙等级")
print(f"搜索'修仙等级': 找到 {len(results)} 条")
for r in results:
    print(f"  • {r.title}")

# 获取相关上下文
print("\n=== 相关上下文测试 ===")
context = kb.get_relevant_context("主角怎么升级")
print(f"相关上下文长度: {len(context)} 字符")
print(context[:300])

# 统计
print("\n=== 统计 ===")
stats = kb.get_stats()
print(f"总条目: {stats['total']}")
print(f"分类: {stats['categories']}")
