# -*- coding: utf-8 -*-
import sys
sys.path.insert(0, '.')

from src.core.intent_recognizer import detect_intent, get_available_skills

# 测试用例
test_messages = [
    "帮我写个大纲",
    "主角怎么设计？",
    "世界观怎么设定？",
    "我卡文了怎么办？",
    "读者评论怎么样？",
    "今天写了多少字？",
    "帮我检查敏感词",
    "这章钩子够不够？",
    "今天天气怎么样",
]

print("=== 扩展后的意图识别测试 ===")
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
