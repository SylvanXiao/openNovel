# -*- coding: utf-8 -*-
import sys
sys.path.insert(0, '.')

from src.core.repetition_detector import RepetitionDetector

print("=== 重复词检测工具测试 ===")

detector = RepetitionDetector()

# 测试文本
test_text = """
李明走进了大殿，大殿里金碧辉煌。李明看着四周的宫殿，宫殿里有很多人。
李明心里很激动，激动得说不出话来。他看着这些人，这些人也在看着他。
李明深吸一口气，吸了一口气，然后缓缓吐出来。他知道，这一刻终于来了。
"""

result = detector.detect(test_text)

print(f"\n📊 文本统计:")
print(f"  总字数: {result['total_chars']}")
print(f"  总词数: {result['total_words']}")

print(f"\n🔝 高频词Top 5:")
for i, w in enumerate(result['top_words'][:5], 1):
    print(f"  {i}. 「{w['word']}」出现{w['count']}次 ({w['ratio']}%)")

print(f"\n🔁 重复短语:")
if result['repeated_phrases']:
    for p in result['repeated_phrases']:
        print(f"  • {p}")
else:
    print("  无明显重复短语")

print(f"\n💡 优化建议:")
for s in result['suggestions']:
    print(f"  • {s}")
