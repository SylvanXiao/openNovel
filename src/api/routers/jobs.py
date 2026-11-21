# -*- coding: utf-8 -*-
"""任务队列查询接口（P0-3）：列表 / 详情 / 统计 / 取消。"""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query

from src.api.deps import require_auth
from src.core import jobs

router = APIRouter(tags=["任务队列"])


@router.get("/jobs")
async def list_jobs(status: Optional[str] = None, kind: Optional[str] = None,
                    limit: int = Query(50, ge=1, le=200),
                    user: dict = Depends(require_auth)):
    is_admin = user.get("role") == "admin"
    items = jobs.list_jobs(status=status, kind=kind, owner_id=user.get("id"),
                           is_admin=is_admin, limit=limit)
    return {"items": items, "count": len(items)}


@router.get("/jobs/stats")
async def job_stats(user: dict = Depends(require_auth)):
    return jobs.stats(owner_id=user.get("id"), is_admin=user.get("role") == "admin")


@router.get("/jobs/{job_id}")
async def get_job(job_id: str, user: dict = Depends(require_auth)):
    job = jobs.get(job_id)
    if not job:
        raise HTTPException(404, "任务不存在")
    if user.get("role") != "admin" and job.get("owner_id") != user.get("id"):
        raise HTTPException(403, "无权查看该任务")
    return job


@router.post("/jobs/{job_id}/cancel")
async def cancel_job(job_id: str, user: dict = Depends(require_auth)):
    job = jobs.get(job_id)
    if not job:
        raise HTTPException(404, "任务不存在")
    if user.get("role") != "admin" and job.get("owner_id") != user.get("id"):
        raise HTTPException(403, "无权操作该任务")
    try:
        return {"ok": True, "job": jobs.cancel(job_id)}
    except RuntimeError as exc:
        raise HTTPException(409, str(exc))
    except KeyError:
        raise HTTPException(404, "任务不存在")
