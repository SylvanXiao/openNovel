# -*- coding: utf-8 -*-
"""
项目路由 - /projects/* 端点
"""
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

router = APIRouter(prefix="/projects", tags=["项目"])

# 项目相关路由占位 - 待迁移


@router.get("")
async def list_projects():
    """获取项目列表 - 占位符"""
    return {"success": True, "data": [], "detail": "待从main.py迁移"}


@router.post("")
async def create_project():
    """创建项目 - 占位符"""
    return {"success": True, "detail": "待从main.py迁移"}


@router.get("/{project_id}")
async def get_project(project_id: str):
    """获取项目详情 - 占位符"""
    return {"success": True, "detail": "待从main.py迁移"}


@router.delete("/{project_id}")
async def delete_project(project_id: str):
    """删除项目 - 占位符"""
    return {"success": True, "detail": "待从main.py迁移"}