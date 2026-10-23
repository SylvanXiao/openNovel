# -*- coding: utf-8 -*-
import sys
sys.path.insert(0, '.')

from src.core.sensitive_word_manager import get_sensitive_word_manager

print("=== 敏感词管理后台测试 ===")

mgr = get_sensitive_word_manager()

# 添加自定义敏感词
mgr.add_word("测试敏感词A", category="自定义", level=3)
mgr.add_word("测试敏感词B", category="自定义", level=1)
print("✅ 添加了2个自定义敏感词")

# 列出所有分类
print("\n=== 敏感词分类 ===")
cats = mgr.get_categories()
for cat in cats:
    print(f"• {cat}")

# 统计
print("\n=== 统计信息 ===")
stats = mgr.get_stats()
print(f"总词数: {stats['total']}")
print(f"启用: {stats['enabled']}")
print(f"分类分布: {stats['by_category']}")

# 检查文本
print("\n=== 文本检查测试 ===")
test_text = "这是一段测试文本，包含测试敏感词A和加微信"
result = mgr.check_text(test_text)
print(f"包含敏感词: {result['has_sensitive']}")
print(f"找到 {result['total_count']} 个敏感词:")
for w in result['found_words']:
    print(f"  • {w['word']} ({w['category']}, 级别{w['level']})")
print(f"风险等级: {result['risk_level']}")

# 导出
print("\n=== 导出测试 ===")
export_data = mgr.export_words()
print(f"导出数据长度: {len(export_data)} 字符")
