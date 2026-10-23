# -*- coding: utf-8 -*-
import sys
sys.path.insert(0, '.')

from src.core.dialogue_analyzer import DialogueAnalyzer

print("=== 对话占比统计测试 ===")

analyzer = DialogueAnalyzer()

# 测试文本
test_text = """
李明走进大殿，看着四周金碧辉煌的宫殿。

"你就是李明？"一个威严的声音响起。

李明抬头，看到一个穿着龙袍的中年人。

"我是。"李明点了点头。

"很好，"中年人笑了，"我等你很久了。"

李明心里一愣，不知道他是什么意思。

"陛下，这就是那个少年？"旁边的大臣问道。

"没错，"陛下说，"就是他。"

李明站在那里，心里七上八下。
"""

result = analyzer.analyze(test_text)

print(f"\n📊 统计结果:")
print(f"  总字数: {result['total_chars']}")
print(f"  对话字数: {result['dialogue_chars']}")
print(f"  叙述字数: {result['narration_chars']}")
print(f"  对话数量: {result['dialogue_count']}句")
print(f"  对话占比: {result['dialogue_ratio']}%")
print(f"\n📝 评价: {result['status']}")
