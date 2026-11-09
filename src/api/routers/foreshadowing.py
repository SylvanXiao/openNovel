# -*- coding: utf-8 -*-
"""
伏笔追踪路由
记录和管理小说中的伏笔，追踪伏笔状态
"""
import os
import logging
from typing import Optional, List, Dict

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel

from src.api.deps import project_manager, _validate_project_id, require_auth
from src.core.foreshadowing_tracker import ForeshadowingTracker, Foreshadowing

router = APIRouter(tags=["伏笔追踪"])

logger = logging.getLogger(__name__)


def _get_tracker(project_id: str) -> ForeshadowingTracker:
    """获取伏笔追踪器实例"""
    return ForeshadowingTracker(project_id, project_manager.projects_root)


class ForeshadowingCreate(BaseModel):
    """创建伏笔请求"""
    description: str
    planted_chapter: str
    importance: int = 2
    notes: str = ""


class ForeshadowingPayoff(BaseModel):
    """回收伏笔请求"""
    payoff_chapter: str


@router.get("/projects/{project_id}/foreshadowing")
async def list_foreshadowing(project_id: str, 
                               status: Optional[str] = None,
                               user: dict = Depends(require_auth)):
    """
    获取伏笔列表
    
    status:
    - planted: 已埋设未回收
    - payoff: 已回收
    - 不传则返回全部
    """
    project_id = _validate_project_id(project_id)
    tracker = _get_tracker(project_id)
    tracker._load()
    
    items = tracker.items
    if status:
        items = [item for item in items if item.status == status]
    
    # 转换为字典
    result = []
    for item in items:
        result.append({
            "id": item.id,
            "description": item.description,
            "planted_chapter": item.planted_chapter,
            "planted_date": item.planted_date,
            "payoff_chapter": item.payoff_chapter,
            "payoff_date": item.payoff_date,
            "status": item.status,
            "importance": item.importance,
            "notes": item.notes,
        })
    
    # 统计
    stats = {
        "total": len(tracker.items),
        "planted": len([i for i in tracker.items if i.status == "planted"]),
        "payoff": len([i for i in tracker.items if i.status == "payoff"]),
    }
    
    return {
        "success": True,
        "foreshadowing": result,
        "stats": stats,
    }


@router.post("/projects/{project_id}/foreshadowing")
async def create_foreshadowing(project_id: str, body: ForeshadowingCreate,
                                  user: dict = Depends(require_auth)):
    """手动添加伏笔"""
    project_id = _validate_project_id(project_id)
    tracker = _get_tracker(project_id)
    # 必须先把已有记录读进来再追加：tracker 每次请求都是新实例、items 初值为空，
    # 漏掉这一行就会用「只有新条目」的列表整体覆盖历史（本轮实测把 3 条伏笔清成了 1 条）。
    tracker._load()
    
    import uuid
    from datetime import datetime
    
    item = Foreshadowing(
        id=uuid.uuid4().hex[:8],
        description=body.description,
        planted_chapter=body.planted_chapter,
        planted_date=datetime.now().isoformat(),
        importance=body.importance,
        notes=body.notes,
    )
    
    tracker.items.append(item)
    tracker._save()
    
    return {
        "success": True,
        "foreshadowing": {
            "id": item.id,
            "description": item.description,
            "status": item.status,
        },
    }


@router.post("/projects/{project_id}/foreshadowing/{fid}/payoff")
async def payoff_foreshadowing(project_id: str, fid: str, body: ForeshadowingPayoff,
                                 user: dict = Depends(require_auth)):
    """回收伏笔"""
    project_id = _validate_project_id(project_id)
    tracker = _get_tracker(project_id)
    tracker._load()
    
    from datetime import datetime
    
    for item in tracker.items:
        if item.id == fid:
            item.status = "payoff"
            item.payoff_chapter = body.payoff_chapter
            item.payoff_date = datetime.now().isoformat()
            tracker._save()
            return {
                "success": True,
                "message": f"伏笔「{item.description[:20]}...」已回收",
            }
    
    raise HTTPException(status_code=404, detail="伏笔不存在")


@router.delete("/projects/{project_id}/foreshadowing/{fid}")
async def delete_foreshadowing(project_id: str, fid: str,
                                user: dict = Depends(require_auth)):
    """删除伏笔"""
    project_id = _validate_project_id(project_id)
    tracker = _get_tracker(project_id)
    tracker._load()
    
    original_len = len(tracker.items)
    tracker.items = [item for item in tracker.items if item.id != fid]
    
    if len(tracker.items) < original_len:
        tracker._save()
        return {"success": True, "message": "伏笔已删除"}
    
    raise HTTPException(status_code=404, detail="伏笔不存在")


@router.post("/projects/{project_id}/foreshadowing/scan")
async def scan_foreshadowing(project_id: str, 
                               volume: Optional[int] = None,
                               chapter: Optional[int] = None,
                               user: dict = Depends(require_auth)):
    """
    扫描章节自动提取伏笔
    """
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    
    tracker = _get_tracker(project_id)
    
    # 读取章节内容
    content = ""
    if volume and chapter:
        volume_dir = os.path.join(project_dir, "章节", f"卷{volume}")
        if os.path.exists(volume_dir):
            import re
            for filename in os.listdir(volume_dir):
                if filename.endswith('.md'):
                    match = re.match(rf'第{chapter:03d}章', filename)
                    if match:
                        with open(os.path.join(volume_dir, filename), 'r', encoding='utf-8') as f:
                            content = f.read()
                        break
    
    if not content:
        raise HTTPException(status_code=400, detail="请提供章节内容或指定卷号+章节号")
    
    # 扫描提取伏笔
    found = []
    for pattern in tracker.FORESHADOWING_PATTERNS:
        matches = re.findall(pattern, content)
        for match in matches:
            found.append(match.strip())
    
    # 去重
    found = list(set(found))[:10]  # 最多10个
    
    return {
        "success": True,
        "scanned_chapter": f"卷{volume}_第{chapter}章" if volume and chapter else "未知",
        "found_count": len(found),
        "found": found,
    }
