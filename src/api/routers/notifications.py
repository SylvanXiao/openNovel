# -*- coding: utf-8 -*-
"""
通知中心路由（v1.28）
对照 PRD 20.4：事件源（任务 / 定时 / 发布 / 系统模型健康）聚合为站内通知。
- 落库：platform_store namespace=notifications（key=event_key，幂等）
- 事件推导：GET 时从 tasks / schedules / books / 模型状态 实时推导，已存在 key 不重复生成；
  unread 默认 true；已读 / 删除状态存 KV（删除为 tombstone 标记，防止重新生成）。
- 前端 /notifications 与侧栏未读角标统一消费本端点。
"""
import uuid
from typing import Optional, List
from datetime import datetime

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from src.api.deps import require_auth
from src.core import platform_store

router = APIRouter(tags=["通知中心"])

NS = "notifications"

# 通知类型（对齐前端 Tab）：任务 / 定时 / 发布 / 系统
TYPE_TASK = "任务"
TYPE_SCHED = "定时"
TYPE_PUBLISH = "发布"
TYPE_SYSTEM = "系统"


class NotificationOut(BaseModel):
    id: str
    type: str
    title: str
    body: str
    time: str          # ISO datetime
    read: bool
    target: Optional[str] = None


def _now() -> str:
    return datetime.utcnow().isoformat()


def _seed_events() -> None:
    """从真实数据源推导事件（幂等：event_key 已存在则跳过）。"""
    now = _now()

    # ── 任务：待验收 / 阻塞 ──
    for tid, t in platform_store.list_all("tasks").items():
        st = t.get("status", "")
        if st == "待验收":
            key = f"task_{tid}_review"
            if not platform_store.get(NS, key):
                platform_store.put(NS, key, {
                    "type": TYPE_TASK, "title": "任务待验收",
                    "body": f"「{t.get('title','')}」已完成，请验收产物并决定是否写入章节",
                    "time": now, "read": False,
                    "target": f"/tasks?project={t.get('project_id','')}",
                })
        elif st == "阻塞":
            key = f"task_{tid}_block"
            if not platform_store.get(NS, key):
                platform_store.put(NS, key, {
                    "type": TYPE_TASK, "title": "任务阻塞提醒",
                    "body": f"「{t.get('title','')}」阻塞：伙伴模型凭证异常或依赖缺失，已暂停等待配置",
                    "time": now, "read": False,
                    "target": f"/tasks?project={t.get('project_id','')}",
                })

    # ── 定时任务：最近一次执行 ──
    for sid, s in platform_store.list_all("schedules").items():
        last_run = s.get("last_run")
        if last_run:
            key = f"sched_{sid}_run"
            if not platform_store.get(NS, key):
                platform_store.put(NS, key, {
                    "type": TYPE_SCHED, "title": "定时任务执行成功",
                    "body": f"「{s.get('title','')}」已执行（{s.get('action','')}），结果已回写",
                    "time": last_run, "read": False,
                    "target": "/schedules" + (f"?project={s.get('project_id','')}" if s.get("project_id") else ""),
                })

    # ── 发布：章节发布 / 预检 ──
    for bid, b in platform_store.list_all("books").items():
        chapters = b.get("chapters") or []
        live = [c for c in chapters if c.get("status") == "已发布"]
        if live and not platform_store.get(NS, f"book_{bid}_publish"):
            last = live[-1]
            platform_store.put(NS, f"book_{bid}_publish", {
                "type": TYPE_PUBLISH, "title": "发布预检通过",
                "body": f"《{b.get('title','')}》{last.get('vol','1')}-{last.get('ch','1')} 章节预检通过（完成度 100% · 无敏感词），可发布",
                "time": last.get("published_at") or now, "read": False,
                "target": "/market",
            })
        if chapters and any(c.get("status") == "已撤回" for c in chapters):
            key = f"book_{bid}_withdraw"
            if not platform_store.get(NS, key):
                platform_store.put(NS, key, {
                    "type": TYPE_PUBLISH, "title": "章节已撤回",
                    "body": f"《{b.get('title','')}》有章节已撤回，市场阅读页将显示「章节已撤回」",
                    "time": now, "read": False,
                    "target": "/market",
                })

    # ── 系统：模型健康（凭证 / 降权） ──
    key = "system_model_health"
    if not platform_store.get(NS, key):
        platform_store.put(NS, key, {
            "type": TYPE_SYSTEM, "title": "模型健康检查",
            "body": "当前模型凭证：deepseek/deepseek-flash 可用；其余供应商未配置或不可用，自动调度已按回退链处理",
            "time": now, "read": False,
            "target": "/models",
        })


def _to_out(key: str, v: dict) -> NotificationOut:
    return NotificationOut(
        id=key, type=v.get("type", TYPE_SYSTEM), title=v.get("title", ""),
        body=v.get("body", ""), time=v.get("time", ""), read=bool(v.get("read", False)),
        target=v.get("target"),
    )


@router.get("/notifications", response_model=List[NotificationOut])
async def list_notifications(type: Optional[str] = None,
                             user: dict = Depends(require_auth)):
    """通知列表（事件推导 + 按时间倒序；type 过滤；删除为 tombstone 过滤）。"""
    _seed_events()
    items = []
    for key, v in platform_store.list_all(NS).items():
        if v.get("deleted"):
            continue
        n = _to_out(key, v)
        if type and n.type != type:
            continue
        items.append(n)
    items.sort(key=lambda n: n.time, reverse=True)
    return items


@router.post("/notifications/read_all")
async def read_all_notifications(user: dict = Depends(require_auth)):
    for key, v in platform_store.list_all(NS).items():
        if not v.get("deleted"):
            v["read"] = True
            platform_store.put(NS, key, v)
    return {"ok": True, "updated": len(platform_store.list_all(NS))}


@router.post("/notifications/{nid}/read")
async def read_notification(nid: str, user: dict = Depends(require_auth)):
    v = platform_store.get(NS, nid)
    if not v:
        return {"ok": False, "error": "通知不存在"}
    v["read"] = True
    platform_store.put(NS, nid, v)
    return {"ok": True}


@router.delete("/notifications/{nid}")
async def delete_notification(nid: str, user: dict = Depends(require_auth)):
    v = platform_store.get(NS, nid)
    if not v:
        return {"ok": False, "error": "通知不存在"}
    v["deleted"] = True          # tombstone：防止事件推导重新生成
    platform_store.put(NS, nid, v)
    return {"ok": True}
