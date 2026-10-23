# -*- coding: utf-8 -*-
import sys
sys.path.insert(0, '.')

from src.core.chapter_scorer import ChapterScorer

print("=== 章节质量评分系统测试 ===")

scorer = ChapterScorer()

# 测试文本
test_text = """
李明推开门，忽然感觉到一阵寒意。
他猛地抬头，只见房间里竟然站着一个陌生人。

"你是谁？"李明警惕地后退一步。
那个人缓缓转过身，脸上带着一丝诡异的微笑。
"我是谁？你很快就会知道了……"

李明心里咯噔一下，难道说，这一切都是真的？
他下意识地摸了摸胸口，那块玉佩竟然在发烫。
就在这时，窗外突然闪过一道黑影……

难道说，他已经被盯上了？
"""

print("=== 章节评分结果 ===")
score = scorer.score_chapter(test_text, "测试章节")

print(f"\n总分: {score.total_score}/100 ({score.level})")
print(f"\n各维度评分:")
print(f"  文笔: {score.writing}/10")
print(f"  节奏: {score.pacing}/10")
print(f"  吸引力: {score.attraction}/10")
print(f"  逻辑: {score.logic}/10")
print(f"  对话: {score.dialogue}/10")

print(f"\n改进建议:")
for i, s in enumerate(score.suggestions, 1):
    print(f"  {i}. {s}")
