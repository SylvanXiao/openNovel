# -*- coding: utf-8 -*-
"""模型网关查询与管理接口（P0-6）。"""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from src.api.deps import require_auth, user_can_access_project
from src.core import model_gateway

router = APIRouter(tags=["模型网关"])


class LimitBody(BaseModel):
    scope: str = Field(..., description="user / project / global")
    scope_id: str = Field(..., description="用户 id 或项目 id；global 传 global")
    monthly_budget_usd: float = Field(0, ge=0, description="月度预算上限（美元），0=不限")
    daily_calls: int = Field(0, ge=0, description="每日调用次数上限，0=不限")
    monthly_calls: int = Field(0, ge=0, description="月度调用次数上限，0=不限")
    enabled: bool = True


@router.get("/model-gateway/usage")
async def usage(user_id: Optional[str] = None, project_id: Optional[str] = None,
                since: Optional[str] = None, until: Optional[str] = None,
                limit: int = Query(20, ge=1, le=100),
                user: dict = Depends(require_auth)):
    """按用户/项目查模型调用与成本；普通用户只能查自己。"""
    is_admin = user.get("role") == "admin"
    target_user = user_id if (is_admin and user_id) else user.get("id")
    if not is_admin and user_id and user_id != user.get("id"):
        raise HTTPException(403, "无权查询其他用户的用量")
    if project_id and not is_admin and not user_can_access_project(user, project_id):
        raise HTTPException(403, "无权查看该项目")
    return model_gateway.usage_summary(
        user_id=target_user, project_id=project_id,
        since=since, until=until, limit=limit)


@router.get("/model-gateway/limits")
async def get_limits(user_id: Optional[str] = None, project_id: Optional[str] = None,
                     user: dict = Depends(require_auth)):
    is_admin = user.get("role") == "admin"
    target_user = user_id if (is_admin and user_id) else user.get("id")
    if not is_admin and user_id and user_id != user.get("id"):
        raise HTTPException(403, "无权查询其他用户的额度")
    if project_id and not is_admin and not user_can_access_project(user, project_id):
        raise HTTPException(403, "无权查看该项目")
    result = {"user": model_gateway.get_limits("user", str(target_user))}
    if project_id:
        result["project"] = model_gateway.get_limits("project", str(project_id))
    if is_admin:
        result["global"] = model_gateway.get_limits("global", "global")
    return result


@router.put("/model-gateway/limits")
async def set_limits(body: LimitBody, user: dict = Depends(require_auth)):
    """仅管理员可调整额度，避免用户自行抬高上限。"""
    if user.get("role") != "admin":
        raise HTTPException(403, "仅管理员可调整模型额度")
    if body.scope == "user" and not body.scope_id:
        raise HTTPException(400, "scope_id 不能为空")
    if body.scope == "project" and not body.scope_id:
        raise HTTPException(400, "scope_id 不能为空")
    try:
        return model_gateway.set_limits(
            body.scope, body.scope_id,
            monthly_budget_usd=body.monthly_budget_usd,
            daily_calls=body.daily_calls, monthly_calls=body.monthly_calls,
            enabled=body.enabled)
    except ValueError as exc:
        raise HTTPException(400, str(exc))


@router.get("/model-gateway/stats")
async def stats(user: dict = Depends(require_auth)):
    """当前用户本月汇总（管理员看全局）。"""
    is_admin = user.get("role") == "admin"
    summary = model_gateway.usage_summary(
        user_id=None if is_admin else user.get("id"), limit=10)
    summary["scope"] = "global" if is_admin else "user"
    return summary
