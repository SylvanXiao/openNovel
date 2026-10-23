# -*- coding: utf-8 -*-
import sys
sys.path.insert(0, '.')

from src.core.project_wiki import scan_project, generate_wiki_markdown

# 用刚才创建的测试项目测试
wiki = scan_project("70eead7d", "./projects")

print("=== 项目Wiki数据 ===")
print(f"项目名: {wiki['project_info'].get('name', '未知')}")
print(f"总章节: {wiki['stats']['total_chapters']}")
print(f"总字数: {wiki['stats']['total_words']}")
print(f"状态: {wiki['stats']['status']}")

print("\n=== 生成的Markdown Wiki预览 ===")
md = generate_wiki_markdown(wiki)
print(md[:800])
