# -*- coding: utf-8 -*-
"""清理章节文件中重复的创作信息块"""

import os
import re

def clean_chapter_file(filepath):
    """清理单个章节文件的重复创作信息"""
    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()

    # 移除所有重复的创作信息块，只保留一个标准格式
    # 匹配模式：连续的多个 "---" 块中间夹着创作信息

    lines = content.split('\n')
    result_lines = []
    skip_until_copyright = False

    i = 0
    while i < len(lines):
        line = lines[i]

        # 检测到 "---" 开始分隔线
        if line.strip() == '---':
            # 检查接下来的内容是否是重复的创作信息
            next_few = '\n'.join(lines[i:i+10]).lower()

            if '*本章由' in next_few or '*创作团队' in next_few or '*生成时间' in next_few:
                # 这是重复的创作信息块，跳过它
                # 找到这个块的结束
                while i < len(lines) and not (lines[i].strip() == '---' and i > 0 and lines[i-1].strip() == ''):
                    i += 1
                i += 1  # 跳过最后的 ---
                continue

        result_lines.append(line)
        i += 1

    # 重新组合
    content = '\n'.join(result_lines)

    # 确保末尾有标准格式
    if not content.rstrip().endswith('© 2026 OpenNovel v1.0 | Powered by iFlow'):
        content = content.rstrip() + '\n\n© 2026 OpenNovel v1.0 | Powered by iFlow\n'

    with open(filepath, 'w', encoding='utf-8') as f:
        f.write(content)

    print(f"已清理: {filepath}")

# 要清理的文件列表
files = [
    'D:\\项目\\my-project\\OpenNovel\\projects\\3952f432\\章节\\卷2\\第003章.md',
    'D:\\项目\\my-project\\OpenNovel\\projects\\3952f432\\章节\\卷2\\第013章.md',
    'D:\\项目\\my-project\\OpenNovel\\projects\\3952f432\\章节\\卷3\\第007章.md',
    'D:\\项目\\my-project\\OpenNovel\\projects\\3952f432\\章节\\卷3\\第014章.md',
]

for f in files:
    if os.path.exists(f):
        clean_chapter_file(f)
    else:
        print(f"文件不存在: {f}")

print("\n清理完成！")