# -*- coding: utf-8 -*-
"""
读者评论情感分析、写作计划器、更新提醒器路由
"""
import os
import json
import logging
from typing import Optional, List, Dict
from datetime import datetime, timedelta

from fastapi import APIRouter, HTTPException, Depends

from src.api.deps import project_manager, _validate_project_id, require_auth

router = APIRouter(tags=["评论与计划"])

logger = logging.getLogger(__name__)


# ═══════════════ 读者评论情感分析 ═══════════════

@router.post("/projects/{project_id}/comments/analyze")
async def analyze_comments(project_id: str, body: dict, user: dict = Depends(require_auth)):
    """
    分析读者评论情感
    """
    project_id = _validate_project_id(project_id)
    comments = body.get("comments", [])
    
    if not comments:
        raise HTTPException(status_code=400, detail="缺少comments参数")
    
    # 简单情感分析（规则版）
    positive_words = ["好看", "精彩", "喜欢", "追了", "期待", "赞", "牛", "爽"]
    negative_words = ["难看", "弃书", "拖沓", "无聊", "坑", "烂", "失望"]
    
    positive = 0
    negative = 0
    neutral = 0
    
    analysis_results = []
    for comment in comments:
        text = comment.get("content", "") if isinstance(comment, dict) else str(comment)
        
        pos_count = sum(1 for w in positive_words if w in text)
        neg_count = sum(1 for w in negative_words if w in text)
        
        if pos_count > neg_count:
            sentiment = "positive"
            positive += 1
        elif neg_count > pos_count:
            sentiment = "negative"
            negative += 1
        else:
            sentiment = "neutral"
            neutral += 1
        
        analysis_results.append({
            "text": text[:50],
            "sentiment": sentiment,
        })
    
    total = len(comments)
    satisfaction = (positive / total * 100) if total > 0 else 0
    
    return {
        "success": True,
        "total_comments": total,
        "positive": positive,
        "negative": negative,
        "neutral": neutral,
        "satisfaction_rate": round(satisfaction, 1),
        "details": analysis_results[:20],
    }


# ═══════════════ 写作计划器 ═══════════════

@router.get("/projects/{project_id}/writing-plans")
async def get_writing_plans(project_id: str, user: dict = Depends(require_auth)):
    """获取写作计划"""
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    
    plan_file = os.path.join(project_dir, "写作计划.json")
    
    if not os.path.exists(plan_file):
        return {
            "success": True,
            "has_plan": False,
            "plans": [],
        }
    
    with open(plan_file, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    return {
        "success": True,
        "has_plan": True,
        **data,
    }


@router.post("/projects/{project_id}/writing-plans")
async def create_writing_plan(project_id: str, body: dict, user: dict = Depends(require_auth)):
    """创建写作计划"""
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    
    plan_file = os.path.join(project_dir, "写作计划.json")
    
    plans = []
    if os.path.exists(plan_file):
        with open(plan_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
            plans = data.get("plans", [])
    
    new_plan = {
        "id": len(plans) + 1,
        "title": body.get("title", ""),
        "target_chapters": body.get("target_chapters", 0),
        "deadline": body.get("deadline", ""),
        "status": "pending",
        "created_at": datetime.now().isoformat(),
    }
    plans.append(new_plan)
    
    with open(plan_file, 'w', encoding='utf-8') as f:
        json.dump({"plans": plans}, f, ensure_ascii=False, indent=2)
    
    return {
        "success": True,
        "plan": new_plan,
        "total_plans": len(plans),
    }


# ═══════════════ 更新提醒器 ═══════════════

@router.get("/projects/{project_id}/update-reminder")
async def get_update_reminder(project_id: str, user: dict = Depends(require_auth)):
    """获取更新提醒设置"""
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    
    reminder_file = os.path.join(project_dir, "更新提醒.json")
    
    default_settings = {
        "enabled": True,
        "daily_target": 2,  # 每日更新章节数
        "remind_time": "20:00",
        "last_update": "",
        "streak_days": 0,
    }
    
    if not os.path.exists(reminder_file):
        return {
            "success": True,
            "settings": default_settings,
        }
    
    with open(reminder_file, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    return {
        "success": True,
        "settings": data,
    }


@router.put("/projects/{project_id}/update-reminder")
async def update_update_reminder(project_id: str, body: dict, user: dict = Depends(require_auth)):
    """更新提醒设置"""
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    
    reminder_file = os.path.join(project_dir, "更新提醒.json")
    with open(reminder_file, 'w', encoding='utf-8') as f:
        json.dump(body, f, ensure_ascii=False, indent=2)
    
    return {"success": True, "message": "提醒设置已更新"}
