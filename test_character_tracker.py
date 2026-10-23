# -*- coding: utf-8 -*-
import sys
sys.path.insert(0, '.')

from src.core.character_tracker import CharacterTracker

print("=== 人物出场统计测试 ===")

tracker = CharacterTracker()

# 测试文本
test_text = """
李明走进大殿，看到了王老头。
王老头看着李明，笑了笑。
"你来了。"王老头说。
李明点了点头，走到王老头身边。
这时，赵天也走了进来。
赵天看到李明，脸色一变。
"你怎么在这？"赵天问道。
李明还没说话，王老头就开口了。
"""

# 统计人物
result = tracker.track(test_text, ["李明", "王老头", "赵天"])

print(f"\n📊 统计结果:")
print(f"  总人物数: {result['total_characters']}")
print(f"  出场最多: {result['most_appearing']}")

print(f"\n📋 详细统计:")
for app in result['appearances']:
    print(f"  • {app['name']}: 出场{app['count']}次")
