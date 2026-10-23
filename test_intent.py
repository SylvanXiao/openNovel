# -*- coding: utf-8 -*-
import sys
sys.path.insert(0, '.')

from src.core.intent_recognizer import detect_intent, get_available_skills

# 测试用例
test_messages = [
    "帮我检查一下这章有没有敏感词",
    "这章的章末钩子怎么样？",
    "有没有什么伏笔没回收？",
    "帮我生成一个小说封面",
    "写第二章吧",
    "帮我润色一下这章",
    "今天天气怎么样",
]

print("=== 意图识别测试 ===")
for msg in test_messages:
    intent = detect_intent(msg)
    if intent:
        print(f"✅ '{msg}' → {intent['name']} ({intent['skill']})")
    else:
        print(f"❓ '{msg}' → 普通对话")

print("\n=== 可用技能列表 ===")
skills = get_available_skills()
for s in skills:
    print(f"• {s['name']}: {s['description']}")
    print(f"  示例: {s['example']}")
