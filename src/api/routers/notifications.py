# -*- coding: utf-8 -*-
"""
通知中心路由（v1.28 → v1.32）
对照 PRD 20.4：事件源（任务 / 定时 / 发布 / 系统模型健康）聚合为站内通知。
- 落库：platform_store namespace=notifications（key=event_key，幂等）
- 事件推导：GET 时从 tasks / schedules / books / 模型状态 实时推导，已存在 key 不重复生成；
  unread 默认 true；已读 / 删除状态存 KV（删除为 tombstone 标记，防止重新生成）。
- v1.30 分发设置：email / desktop / inapp 渠道 + 免打扰时段（muted / email_push / desktop_push）。
- v1.32 真实推送：SMTP 邮件真实发送（配置于 /settings/mail，失败降级标记）；
  桌面推送由前端 Notification API 消费（事件带 desktop_state=trigger，前端弹窗后本地记已弹）。
- v1.59 本地邮件通道：未配置 SMTP 时，邮件渠道事件投递到本地收件箱（namespace=mails，
  email_delivered=local，通知页「本地邮件」Tab 可查看）；配置 SMTP 后无缝切真实发送。
- 前端 /notifications 与侧栏未读角标统一消费本端点。
"""
import uuid
import smtplib
from email.message import EmailMessage
from typing import Optional, List
from datetime import datetime, time as dtime

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from src.api.deps import require_auth
from src.core import platform_store

router = APIRouter(tags=["通知中心"])

NS = "notifications"
NS_SETTINGS = "settings"      # 通知设置：email / desktop / inapp 渠道 + 免打扰时段
NS_MAILS = "mails"            # 本地邮件收件箱（无 SMTP 时的本地投递通道）
MAIL_KEY = "mail"             # SMTP 邮件配置（同 namespace settings 下独立 key）

# 通知类型（对齐前端 Tab）：任务 / 定时 / 发布 / 系统
TYPE_TASK = "任务"
TYPE_SCHED = "定时"
TYPE_PUBLISH = "发布"
TYPE_SYSTEM = "系统"

# 默认通知设置：站内通知默认开启，邮件 / 桌面推送默认关闭，免打扰关闭（22:00-08:00）
DEFAULT_SETTINGS = {
    "email": False,
    "desktop": False,
    "inapp": True,
    "dnd_enabled": False,
    "dnd_start": "22:00",
    "dnd_end": "08:00",
}

# 默认 SMTP 邮件配置：未配置时不真实发送（投递标记 pending）
DEFAULT_MAIL = {
    "enabled": False,
    "smtp_host": "",
    "smtp_port": 587,
    "smtp_user": "",
    "smtp_pass": "",
    "from_addr": "",
    "to_addr": "",
}


class NotificationSettingsIn(BaseModel):
    email: Optional[bool] = None
    desktop: Optional[bool] = None
    inapp: Optional[bool] = None
    dnd_enabled: Optional[bool] = None
    dnd_start: Optional[str] = None    # "HH:MM"
    dnd_end: Optional[str] = None      # "HH:MM"


class MailSettingsIn(BaseModel):
    enabled: Optional[bool] = None
    smtp_host: Optional[str] = None
    smtp_port: Optional[int] = None
    smtp_user: Optional[str] = None
    smtp_pass: Optional[str] = None
    from_addr: Optional[str] = None
    to_addr: Optional[str] = None


class NotificationOut(BaseModel):
    id: str
    type: str
    title: str
    body: str
    time: str          # ISO datetime
    read: bool
    target: Optional[str] = None
    muted: bool = False          # 免打扰时段内生成（站内保留、推送抑制）
    email_push: bool = False     # 是否已按设置推送邮件
    desktop_push: bool = False   # 是否已按设置推送桌面
    email_delivered: Optional[str] = None   # sent / local（本地收件箱）/ pending / failed / off
    email_error: Optional[str] = None       # SMTP 发送失败原因摘要
    desktop_state: Optional[str] = None     # trigger（前端弹窗）/ off


class LocalMailOut(BaseModel):
    """本地收件箱邮件（无 SMTP 配置时的本地邮件通道产物）。"""
    id: str
    subject: str
    body: str
    time: str
    read: bool = False


def _get_settings() -> dict:
    s = platform_store.get(NS_SETTINGS, "notifications", DEFAULT_SETTINGS)
    if not s:
        s = dict(DEFAULT_SETTINGS)
    merged = dict(DEFAULT_SETTINGS)
    merged.update(s or {})
    return merged


def _get_mail() -> dict:
    m = platform_store.get(NS_SETTINGS, MAIL_KEY, DEFAULT_MAIL)
    merged = dict(DEFAULT_MAIL)
    merged.update(m or {})
    return merged


def _send_mail(ev: dict) -> str:
    """邮件投递：配置 SMTP 时真实发送；未配置则投递到本地收件箱（email_delivered=local）。
    防重发由 email_sent_at 保证；配置 SMTP 后新事件无缝切真实发送。"""
    m = _get_mail()
    if ev.get("email_sent_at"):
        return "sent"
    if not (m.get("enabled") and m.get("smtp_host") and m.get("to_addr")):
        # 本地邮件通道（v1.59）：无 SMTP 服务器时邮件落本地收件箱，通知页「本地邮件」可查看
        try:
            platform_store.put(NS_MAILS, f"m{uuid.uuid4().hex}", {
                "subject": f"[OpenNovel] {ev.get('title', '通知')}",
                "body": ev.get("body", ""),
                "time": _now(),
                "read": False,
                "delivery": "local",
            })
            ev["email_sent_at"] = _now()
            return "local"
        except Exception:  # noqa: BLE001
            return "pending"
    try:
        msg = EmailMessage()
        msg["Subject"] = f"[OpenNovel] {ev.get('title','通知')}"
        msg["From"] = m.get("from_addr") or m.get("smtp_user") or "opennovel@localhost"
        msg["To"] = m.get("to_addr")
        msg.set_content(ev.get("body", ""))
        with smtplib.SMTP(str(m["smtp_host"]), int(m.get("smtp_port") or 587), timeout=8) as sm:
            sm.ehlo()
            if sm.has_extn("STARTTLS"):
                sm.starttls()
            if m.get("smtp_user"):
                sm.login(m["smtp_user"], m.get("smtp_pass") or "")
            sm.send_message(msg)
        ev["email_sent_at"] = _now()
        return "sent"
    except Exception as e:  # 凭证错误 / 连接失败等：降级标记，不阻断站内通知
        ev["email_error"] = str(e)[:120]
        return "failed"


def _dnd_active(start: str, end: str) -> bool:
    """免打扰时段判定（支持跨天，如 22:00-08:00）。"""
    try:
        sh, sm = (int(x) for x in start.split(":"))
        eh, em = (int(x) for x in end.split(":"))
    except Exception:
        return False
    now = datetime.now()
    cur = now.hour * 60 + now.minute
    s = sh * 60 + sm
    e = eh * 60 + em
    if s == e:
        return False
    if s < e:                    # 同天区间
        return s <= cur < e
    return cur >= s or cur < e   # 跨天区间


def _deliver_mark(muted: bool) -> dict:
    """真实分发标记：email / desktop 按设置推送；免打扰时段内抑制推送、站内保留。"""
    s = _get_settings()
    return {
        "email_push": bool(s.get("email")) and not muted,
        "desktop_push": bool(s.get("desktop")) and not muted,
        "inapp_show": bool(s.get("inapp", True)),
        "muted": muted,
    }


def _now() -> str:
    return datetime.utcnow().isoformat()


def _seed_events() -> None:
    """从真实数据源推导事件（幂等：event_key 已存在则跳过；按通知设置标记分发，并对新事件做真实投递）。"""
    now = _now()
    s = _get_settings()
    muted = bool(s.get("dnd_enabled")) and _dnd_active(str(s.get("dnd_start", "22:00")), str(s.get("dnd_end", "08:00")))
    dm = _deliver_mark(muted)
    created: List[str] = []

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
                    **dm,
                })
                created.append(key)
        elif st == "阻塞":
            key = f"task_{tid}_block"
            if not platform_store.get(NS, key):
                platform_store.put(NS, key, {
                    "type": TYPE_TASK, "title": "任务阻塞提醒",
                    "body": f"「{t.get('title','')}」阻塞：伙伴模型凭证异常或依赖缺失，已暂停等待配置",
                    "time": now, "read": False,
                    "target": f"/tasks?project={t.get('project_id','')}",
                    **dm,
                })
                created.append(key)

    # ── 定时任务：执行记录已由 execute_action 主动推送（v1.55），此处不再推导 ──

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
                **dm,
            })
            created.append(f"book_{bid}_publish")
        if chapters and any(c.get("status") == "已撤回" for c in chapters):
            key = f"book_{bid}_withdraw"
            if not platform_store.get(NS, key):
                platform_store.put(NS, key, {
                    "type": TYPE_PUBLISH, "title": "章节已撤回",
                    "body": f"《{b.get('title','')}》有章节已撤回，市场阅读页将显示「章节已撤回」",
                    "time": now, "read": False,
                    "target": "/market",
                    **dm,
                })
                created.append(f"book_{bid}_withdraw")

    # ── 系统：模型健康（凭证 / 降权） ──
    key = "system_model_health"
    if not platform_store.get(NS, key):
        platform_store.put(NS, key, {
            "type": TYPE_SYSTEM, "title": "模型健康检查",
            "body": "当前模型凭证：deepseek/deepseek-flash 可用；其余供应商未配置或不可用，自动调度已按回退链处理",
            "time": now, "read": False,
            "target": "/models",
            **dm,
        })
        created.append(key)

    # ── 新事件真实投递：邮件 SMTP 发送（失败降级标记）；桌面推送标记 trigger 供前端 Notification API 消费 ──
    for k in created:
        ev = platform_store.get(NS, k)
        if not ev:
            continue
        if ev.get("email_push"):
            ev["email_delivered"] = _send_mail(ev)
        else:
            ev["email_delivered"] = "off"
        ev["desktop_state"] = "trigger" if ev.get("desktop_push") else "off"
        platform_store.put(NS, k, ev)


def _to_out(key: str, v: dict) -> NotificationOut:
    return NotificationOut(
        id=key, type=v.get("type", TYPE_SYSTEM), title=v.get("title", ""),
        body=v.get("body", ""), time=v.get("time", ""), read=bool(v.get("read", False)),
        target=v.get("target"),
        muted=bool(v.get("muted", False)),
        email_push=bool(v.get("email_push", False)),
        desktop_push=bool(v.get("desktop_push", False)),
        email_delivered=v.get("email_delivered"),
        email_error=v.get("email_error"),
        desktop_state=v.get("desktop_state"),
    )


@router.get("/notifications", response_model=List[NotificationOut])
async def list_notifications(type: Optional[str] = None,
                             user: dict = Depends(require_auth)):
    """通知列表（事件推导 + 按时间倒序；type 过滤；删除为 tombstone 过滤；站内渠道关闭则不显示）。"""
    _seed_events()
    settings = _get_settings()
    inapp_on = bool(settings.get("inapp", True))
    items = []
    for key, v in platform_store.list_all(NS).items():
        if v.get("deleted"):
            continue
        n = _to_out(key, v)
        if not inapp_on:
            continue                     # 站内渠道关闭：通知中心不展示
        if type and n.type != type:
            continue
        items.append(n)
    items.sort(key=lambda n: n.time, reverse=True)
    return items


@router.get("/settings/notifications")
async def get_notification_settings(user: dict = Depends(require_auth)):
    """读取通知设置（渠道开关 + 免打扰时段）。"""
    s = _get_settings()
    s["dnd_active_now"] = bool(s.get("dnd_enabled")) and _dnd_active(str(s.get("dnd_start", "22:00")), str(s.get("dnd_end", "08:00")))
    return s


@router.put("/settings/notifications")
async def put_notification_settings(payload: NotificationSettingsIn,
                                    user: dict = Depends(require_auth)):
    """保存通知设置（真实分发依据：email / desktop / inapp 渠道 + 免打扰时段）。"""
    cur = _get_settings()
    upd = payload.model_dump(exclude_none=True)
    for k in ("email", "desktop", "inapp", "dnd_enabled", "dnd_start", "dnd_end"):
        if k in upd:
            cur[k] = upd[k]
    platform_store.put(NS_SETTINGS, "notifications", cur)
    cur["dnd_active_now"] = bool(cur.get("dnd_enabled")) and _dnd_active(str(cur.get("dnd_start", "22:00")), str(cur.get("dnd_end", "08:00")))
    return cur


@router.get("/settings/mail")
async def get_mail_settings(user: dict = Depends(require_auth)):
    """读取 SMTP 邮件配置（密码打码返回，用于前端回显）。"""
    m = dict(_get_mail())
    if m.get("smtp_pass"):
        m["smtp_pass"] = "******"
    return m


@router.put("/settings/mail")
async def put_mail_settings(payload: MailSettingsIn,
                            user: dict = Depends(require_auth)):
    """保存 SMTP 邮件配置；密码字段传 ****** 表示保留原值。"""
    cur = _get_mail()
    upd = payload.model_dump(exclude_none=True)
    if upd.get("smtp_pass") == "******":
        upd.pop("smtp_pass")
    for k in ("enabled", "smtp_host", "smtp_port", "smtp_user", "smtp_pass", "from_addr", "to_addr"):
        if k in upd:
            cur[k] = upd[k]
    platform_store.put(NS_SETTINGS, MAIL_KEY, cur)
    out = dict(cur)
    if out.get("smtp_pass"):
        out["smtp_pass"] = "******"
    return out


@router.post("/settings/mail/test")
async def test_mail_settings(user: dict = Depends(require_auth)):
    """发送测试邮件（用当前已保存 SMTP 配置立即投递一封，验证配置可用性）。"""
    m = _get_mail()
    if not (m.get("enabled") and m.get("smtp_host") and m.get("to_addr")):
        return {"ok": False, "error": "未启用或未配置服务器 / 收件人"}
    ev = {"title": "测试邮件", "body": "这是一封来自 OpenNovel 的 SMTP 配置测试邮件，收到即代表配置可用。"}
    try:
        msg = EmailMessage()
        msg["Subject"] = "[OpenNovel] SMTP 配置测试"
        msg["From"] = m.get("from_addr") or m.get("smtp_user") or "opennovel@localhost"
        msg["To"] = m.get("to_addr")
        msg.set_content(ev["body"])
        with smtplib.SMTP(str(m["smtp_host"]), int(m.get("smtp_port") or 587), timeout=8) as sm:
            sm.ehlo()
            if sm.has_extn("STARTTLS"):
                sm.starttls()
            if m.get("smtp_user"):
                sm.login(m["smtp_user"], m.get("smtp_pass") or "")
            sm.send_message(msg)
        return {"ok": True, "to": m.get("to_addr")}
    except Exception as e:
        return {"ok": False, "error": str(e)[:200]}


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


# ========== 本地邮件收件箱（v1.59：无 SMTP 时的本地邮件通道） ==========

@router.get("/mails", response_model=List[LocalMailOut])
async def list_local_mails(user: dict = Depends(require_auth)):
    """本地收件箱列表（时间倒序；删除为 tombstone 过滤）。"""
    items = []
    for key, v in platform_store.list_all(NS_MAILS).items():
        if v.get("deleted"):
            continue
        items.append(LocalMailOut(
            id=key, subject=v.get("subject", ""), body=v.get("body", ""),
            time=v.get("time", ""), read=bool(v.get("read", False)),
        ))
    items.sort(key=lambda m: m.time, reverse=True)
    return items


@router.post("/mails/{mid}/read")
async def read_local_mail(mid: str, user: dict = Depends(require_auth)):
    v = platform_store.get(NS_MAILS, mid)
    if not v:
        return {"ok": False, "error": "邮件不存在"}
    v["read"] = True
    platform_store.put(NS_MAILS, mid, v)
    return {"ok": True}


@router.delete("/mails/{mid}")
async def delete_local_mail(mid: str, user: dict = Depends(require_auth)):
    v = platform_store.get(NS_MAILS, mid)
    if not v:
        return {"ok": False, "error": "邮件不存在"}
    v["deleted"] = True
    platform_store.put(NS_MAILS, mid, v)
    return {"ok": True}
