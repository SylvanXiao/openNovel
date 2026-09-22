# -*- coding: utf-8 -*-
"""
项目路由 - /projects/* 端点

注意：main.py 中的项目端点尚未迁移到此处。
在迁移完成前，本文件**不得**被 app.include_router 接线，
否则占位/重复定义会与 main.py 中的真实端点冲突。
迁移时请从 src/api/deps.py 引入共享依赖。
"""
from fastapi import APIRouter

router = APIRouter(prefix="/projects", tags=["项目"])
