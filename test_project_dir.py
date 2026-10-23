# -*- coding: utf-8 -*-
import os
import sys
sys.path.insert(0, '.')

from src.core.project_manager import ProjectManager

pm = ProjectManager()
p = pm.create_project('测试小说', '仙侠', '热血')
print(f'项目创建成功: {p.project_id}')

project_dir = os.path.join('./projects', p.project_id)
print('\n目录结构:')
for root, dirs, files in os.walk(project_dir):
    level = root.replace(project_dir, '').count(os.sep)
    indent = ' ' * 2 * level
    print(f'{indent}{os.path.basename(root)}/')
