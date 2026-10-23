# -*- coding: utf-8 -*-
import sys
sys.path.insert(0, '.')

from src.core.sentiment_analyzer import SentimentAnalyzer

print("=== 读者评论情感分析测试 ===")

analyzer = SentimentAnalyzer()

# 测试评论
test_comments = [
    "这本书太好看了！作者写得太棒了，超级喜欢！",
    "精彩！看得我欲罢不能，每天都在等更新",
    "不错，作者加油！支持你",
    "一般般吧，剧情有点拖沓",
    "难看，剧情不合理，弃书了",
    "垃圾，作者会不会写？浪费时间",
    "还可以，中规中矩",
    "神作！五星好评！",
]

print("=== 单条评论分析 ===")
for comment in test_comments:
    result = analyzer.analyze_comment(comment)
    sentiment_emoji = {"positive": "👍", "negative": "👎", "neutral": "😐"}
    print(f"\n{sentiment_emoji[result.sentiment]} [{result.sentiment}] {result.score:.2f}")
    print(f"   {comment[:50]}...")

print("\n=== 批量分析统计 ===")
stats = analyzer.analyze_batch(test_comments)
print(f"总评论数: {stats['total_comments']}")
print(f"好评: {stats['positive']} ({stats['positive_ratio']}%)")
print(f"差评: {stats['negative']} ({stats['negative_ratio']}%)")
print(f"中性: {stats['neutral']}")
print(f"平均情感分: {stats['avg_score']}")
print(f"整体评价: {stats['sentiment_level']}")
print(f"\n高频关键词:")
for kw, freq in stats['top_keywords'][:5]:
    print(f"  • {kw}: {freq}次")
