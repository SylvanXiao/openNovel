# -*- coding: utf-8 -*-
"""
定时任务路由（v1.11）
对照 PRD 21.4：平台级（全部项目生效）与项目级（归属项目）定时任务。
- 落库：platform_kv namespace=schedules（key=schedule_id）
- 调度：后台线程（asyncio 事件循环）每 10s 扫描到期任务，标记 last_run 并投递待执行
  队列（真实执行引擎后续接入 workflow_engine / tasks 创建）。
"""
import asyncio
import logging
import os
import threading
import uuid
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, List
from enum import Enum

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field

from src.api.deps import require_auth
from src.core import platform_store, jobs

logger = logging.getLogger(__name__)
router = APIRouter(tags=["定时任务"])

NS = "schedules"
NS_RUNS = "schedule_runs"
NS_DIALOG_FEED = "dialog_feed"  # v1.42.5：定时任务执行结果推送到对话流（前端对话页展示产出卡片）


class ScheduleFreq(str, Enum):
    DAILY = "每日"
    WEEKLY = "每周"
    ONCE = "仅执行一次"
    CUSTOM = "自定义周期"


class ScheduleCreate(BaseModel):
    project_id: Optional[str] = None   # None=平台级（全部项目）；有值=项目级
    title: str = Field(..., min_length=1, max_length=80)
    freq: ScheduleFreq = ScheduleFreq.DAILY
    cron: Optional[str] = None         # CUSTOM 时的 cron 表达式（演示：分 时 日 月 周）
    partner: Optional[str] = "自动调度"
    action: str = "执行任务"           # 到期动作：执行任务 / 发布检查 / 生成灵感
    phase: str = "章节"               # 执行任务时的产出阶段：章节 / 大纲 / 设定 / 人物 / 审校
    dry_run: bool = False             # 章节阶段：true=只生成不落盘（演练，不消耗章节号）
    enabled: bool = True


class ScheduleUpdate(BaseModel):
    """F5 修复：update 契约统一为 JSON body（前端 PATCH 已用 body 传参）。
    原实现用 query 标量接收导致 body 被忽略、返回 200 但不生效。"""
    enabled: Optional[bool] = None
    title: Optional[str] = None
    freq: Optional[ScheduleFreq] = None
    cron: Optional[str] = None
    partner: Optional[str] = None
    action: Optional[str] = None
    dry_run: Optional[bool] = None


class ScheduleOut(BaseModel):
    id: str
    project_id: Optional[str]
    scope: str                        # platform | project
    title: str
    freq: ScheduleFreq
    cron: Optional[str]
    partner: str
    action: str
    phase: str = "章节"               # 执行任务时的产出阶段
    dry_run: bool = False             # 章节阶段演练开关（只生成不落盘）
    enabled: bool
    owner_id: Optional[str] = None    # v1.63 多租户：任务归属用户
    last_run: Optional[str] = None
    next_run: Optional[str] = None
    created_at: str
    updated_at: str


def _ensure_owner(data: dict, user: dict) -> None:
    """v1.63 多租户隔离：任务归属校验（对齐 dialogs/publish 先例）。
    - 有 owner_id 且非当前用户且非 admin → 403
    - 无 owner_id（迁移前旧数据）→ 非 admin 一律 403"""
    owner = data.get("owner_id")
    if owner and user.get("id") != owner and user.get("role") != "admin":
        raise HTTPException(403, "无权操作他人定时任务")
    if not owner and user.get("role") != "admin":
        raise HTTPException(403, "无权操作他人定时任务")


def _next_run(freq: ScheduleFreq, cron: Optional[str]) -> str:
    base = datetime.now()
    if freq == ScheduleFreq.DAILY:
        nxt = base.replace(hour=9, minute=0, second=0, microsecond=0)
        if nxt <= base:
            nxt += timedelta(days=1)
    elif freq == ScheduleFreq.WEEKLY:
        nxt = base.replace(hour=9, minute=0, second=0, microsecond=0)
        nxt += timedelta(days=(6 - base.weekday()) % 7 or 7)
    elif freq == ScheduleFreq.ONCE:
        nxt = base + timedelta(minutes=1)
    else:
        nxt = base + timedelta(minutes=10)
    return nxt.isoformat()


@router.get("/schedules")
async def list_schedules(project_id: Optional[str] = None,
                         user: dict = Depends(require_auth)):
    """定时任务列表：传 project_id 时仅返回该项目相关（项目内上下文感知，不跳平台页）。
    v1.63：仅返回当前用户自己的任务。"""
    uid = user.get("id")
    is_admin = user.get("role") == "admin"
    items = [s for s in platform_store.list_all(NS).values()
             if is_admin or s.get("owner_id") == uid]
    if project_id:
        items = [s for s in items if s.get("project_id") == project_id or s.get("scope") == "platform"]
    return items


@router.get("/schedules/runs")
async def list_schedule_runs(schedule_id: Optional[str] = None,
                              user: dict = Depends(require_auth)):
    """定时任务执行记录（execute_action 落库的 schedule_runs）：传 schedule_id 只看单个；否则全部（倒序）。
    v1.63：仅返回当前用户可见任务的执行记录。"""
    uid = user.get("id")
    is_admin = user.get("role") == "admin"
    my_ids = {sid for sid, s in platform_store.list_all(NS).items()
              if is_admin or s.get("owner_id") == uid}
    runs = [r for r in platform_store.list_all(NS_RUNS).values()
            if r.get("schedule_id") in my_ids]
    if schedule_id:
        runs = [r for r in runs if r.get("schedule_id") == schedule_id]
    runs.sort(key=lambda r: r.get("at", ""), reverse=True)
    return runs


@router.get("/dialog-feed")
async def list_dialog_feed(project_id: Optional[str] = None,
                           user: dict = Depends(require_auth)):
    """v1.42.5：定时任务执行结果推送到对话流——传 project_id 仅返回该项目（含平台级产出）；否则全部（倒序）。
    每条产出：{id, schedule_id, project_id, title, action, phase, chapter_ref, preview, at}。
    v1.63：仅返回当前用户可见任务的产出。"""
    uid = user.get("id")
    is_admin = user.get("role") == "admin"
    my_ids = {sid for sid, s in platform_store.list_all(NS).items()
              if is_admin or s.get("owner_id") == uid}
    items = [it for it in platform_store.list_all(NS_DIALOG_FEED).values()
             if it.get("schedule_id") in my_ids]
    if project_id:
        items = [it for it in items if it.get("project_id") == project_id or not it.get("project_id")]
    items.sort(key=lambda r: r.get("at", ""), reverse=True)
    return items


@router.post("/schedules", response_model=ScheduleOut)
async def create_schedule(payload: ScheduleCreate, user: dict = Depends(require_auth)):
    sid = f"S{uuid.uuid4().hex[:8]}"
    now = datetime.now().isoformat()
    item = ScheduleOut(
        id=sid, project_id=payload.project_id,
        scope="platform" if not payload.project_id else "project",
        title=payload.title, freq=payload.freq, cron=payload.cron,
        partner=payload.partner, action=payload.action, phase=payload.phase,
        dry_run=payload.dry_run, enabled=payload.enabled,
        owner_id=user.get("id"),
        next_run=_next_run(payload.freq, payload.cron), created_at=now, updated_at=now,
    )
    platform_store.put(NS, sid, item.model_dump(mode="json"))
    return item


@router.patch("/schedules/{schedule_id}", response_model=ScheduleOut)
async def update_schedule(schedule_id: str, payload: ScheduleUpdate, user: dict = Depends(require_auth)):
    data = platform_store.get(NS, schedule_id)
    if not data:
        raise HTTPException(404, "定时任务不存在")
    _ensure_owner(data, user)
    if payload.enabled is not None:
        data["enabled"] = payload.enabled
    if payload.title:
        data["title"] = payload.title
    if payload.freq:
        data["freq"] = payload.freq.value
        data["next_run"] = _next_run(payload.freq, payload.cron or data.get("cron"))
    if payload.cron:
        data["cron"] = payload.cron
    if payload.partner:
        data["partner"] = payload.partner
    if payload.action:
        data["action"] = payload.action
    if payload.dry_run is not None:
        data["dry_run"] = payload.dry_run
    data["updated_at"] = datetime.now().isoformat()
    platform_store.put(NS, schedule_id, data)
    return data


@router.post("/schedules/{schedule_id}/run")
async def run_now(schedule_id: str, user: dict = Depends(require_auth)):
    """立即执行（手动触发，不等 cron）：只入队，由 worker 异步执行。

    P0-3：HTTP 不再承担模型调用，入队毫秒级返回；前端拿 job_id 轮询进度。
    连点两次由 active_key 去重，第二次返回同一个 job_id（不重复执行）。
    """
    data = platform_store.get(NS, schedule_id)
    if not data:
        raise HTTPException(404, "定时任务不存在")
    _ensure_owner(data, user)
    job, created = jobs.enqueue(
        "schedule.run",
        {"schedule_id": schedule_id, "schedule": data, "trigger": "manual",
         "dry_run": bool(data.get("dry_run"))},
        owner_id=data.get("owner_id") or user.get("id"),
        project_id=data.get("project_id"),
        schedule_id=schedule_id,
        active_key=f"sched-manual:{schedule_id}",
    )
    return {
        "ok": True, "queued": True, "job_id": job["id"], "deduped": not created,
        "message": (f"已入队「{data['title']}」（动作：{data['action']}），job {job['id']}"
                    + ("" if created else "，已有未完成任务，复用该任务")),
    }


def _detach_tasks(schedule_id: str) -> int:
    """调度被删除后摘掉任务上的 schedule_id。

    任务里的 schedule_id 只是回指，调度删掉后若不清理，tasks 侧就留下指向不存在
    调度的孤儿引用（T20FD 挂 Seb148adc 即此因）。删除接口必须同时收尾。
    """
    detached = 0
    for tid, task in platform_store.list_all("tasks").items():
        if isinstance(task, dict) and task.get("schedule_id") == schedule_id:
            task.pop("schedule_id", None)
            # 用 replace_value 而不是 put：清理回指不该刷新 updated_at，
            # 否则任务中心会把这些任务顶到列表最前面
            platform_store.replace_value("tasks", tid, task)
            detached += 1
    if detached:
        logger.info("调度 %s 已删除，摘除 %d 个任务的 schedule_id", schedule_id, detached)
    return detached


@router.delete("/schedules/{schedule_id}")
async def delete_schedule(schedule_id: str, user: dict = Depends(require_auth)):
    data = platform_store.get(NS, schedule_id)
    if not data:
        raise HTTPException(404, "定时任务不存在")
    _ensure_owner(data, user)
    platform_store.delete(NS, schedule_id)
    detached = _detach_tasks(schedule_id)
    return {"ok": True, "detached_tasks": detached}


# ── 后台调度线程：每 10s 扫描到期任务，到期执行真实动作 ──


async def execute_action(schedule_id: str, data: dict, existing_task_id: str | None = None,
                         notify: bool = True, progress_cb=None) -> dict:
    """到期动作真实执行（不依赖 HTTP 路由，直接经 platform_store 落库）：
    - 执行任务：按定时任务动作创建任务，并按 phase 真实调用模型产出（v1.40）：
        章节 → 生成整章正文写入章节文件（已存在先备份版本记录可回滚）
        大纲 / 设定 / 人物 / 审校 → 生成对应内容附到任务 outputs（不落盘）
    - 发布检查：记录检查动作（schedule_runs）
    - 生成灵感：真实调用模型生成灵感内容并创建灵感任务（v1.39）
    返回执行摘要。
    """
    action = data.get("action", "执行任务")
    result = {"ok": True, "schedule_id": schedule_id, "action": action, "at": datetime.now().isoformat()}

    def _prog(pct: int, msg: str) -> None:
        if progress_cb:
            try:
                progress_cb(pct, msg)
            except Exception:  # noqa: BLE001
                pass

    _prog(20, f"开始执行：{action}")
    # 执行产出摘要：所有 action 分支共用（供对话流 note / 通知摘要使用），
    # 必须在分支外初始化，否则「发布检查 / 生成灵感」等分支会 UnboundLocalError
    outputs: list = []
    if action == "执行任务":
        import uuid
        from src.core.workflow_engine import WorkflowEngine, Phase
        from src.api.routers.generation import _project_chapter_path, _backup_version, _project_meta, _llm
        from src.api.deps import project_manager
        tid = f"T{uuid.uuid4().hex[:4].upper()}"
        now = datetime.now().isoformat()
        # 阶段映射：任务 phase → 工作流阶段（调度触发即进入执行流）
        _PHASE_MAP = {"章节": Phase.WRITING, "大纲": Phase.OUTLINE, "设定": Phase.WORLD_BUILDING,
                      "审校": Phase.REVIEW, "人物": Phase.CHARACTER_DESIGN, "复盘": Phase.INIT}
        phase = data.get("phase", "章节")
        phase_cfg = WorkflowEngine.PHASE_CONFIGS.get(_PHASE_MAP.get(phase, Phase.WRITING))
        pid = data.get("project_id")
        detail: dict = {}
        try:
            if phase == "章节" and pid:
                _prog(35, "生成章节正文")
                # 自动定位下一章：取项目最大卷 / 最大章 → +1；空项目从 卷1-第001章 开始
                vol, ch = 1, 1
                proj_dir = os.path.join(project_manager.projects_root, pid)
                ch_dir = os.path.join(proj_dir, "章节")
                if os.path.isdir(ch_dir):
                    vols = [int(v[1:]) for v in os.listdir(ch_dir) if v.startswith("卷") and os.path.isdir(os.path.join(ch_dir, v))]
                    if vols:
                        vol = max(vols)
                        chs = [int(f[1:4]) for f in os.listdir(os.path.join(ch_dir, f"卷{vol}")) if f.endswith(".md")]
                        ch = (max(chs) + 1) if chs else 1
                # 历史实现硬编码「约 800 字 + 只给主角/女主两行设定」，与主写作链路
                # （min_words 下限 / 设定与摘要注入 / 结构守门重试 / 标题回填 / 摘要与伏笔落库）
                # 完全脱节；定时写正文若走那条路径，等于每天自动产出一章 800 字残章。
                # 这里改为复用 auto_chapter（内部有 409 防覆盖 + 写后回读校验）。
                from src.api.routers.writing import AutoChapterRequest, auto_chapter

                req = AutoChapterRequest(
                    instruction=(data.get("instruction") or
                                 "延续上一章钩子推进主线，保持人物口吻与既有设定一致，章末留下未解悬念。"),
                    save=not bool(data.get("dry_run")),
                    overwrite=False,
                    score=False,
                    summarize=True,
                    min_words=2500,
                )
                res = await auto_chapter(pid, vol, ch, req, {
                    "id": data.get("owner_id") or "scheduler",
                    "username": data.get("partner") or "定时任务",
                    "role": "admin",
                })
                if res.get("success") and res.get("saved"):
                    outputs.append(
                        f"已生成第 {vol} 卷第 {ch} 章（{res.get('word_count', 0)} 有效字），"
                        f"落盘 {res.get('saved_to_chapter')}，标题「{res.get('title') or '未命名'}」")
                    detail.update({"chapter_ref": f"卷{vol}-第{ch}章",
                                   "preview": (res.get("content") or "")[:160]})
                elif res.get("success"):
                    outputs.append(f"已生成第 {vol} 卷第 {ch} 章（dry_run，未落盘，{res.get('word_count', 0)} 字）")
                    detail.update({"chapter_ref": f"卷{vol}-第{ch}章",
                                   "preview": (res.get("content") or "")[:160]})
                else:
                    outputs.append(f"章节生成未完成：{res.get('chapter_save_error') or '未知原因'}")
            elif phase == "审校" and pid:
                # 审校必须对着真实章节说话：旧实现只给模型一句"输出审校意见"、不给正文，
                # 实测产出的问题与本书毫无关系（凭空编出"某组织""凛冬深夜"），还追加进设定库。
                # 现在先定位最新章、注入正文，意见单独落 审校记录/定时审校/，不碰设定库。
                meta = _project_meta(pid)
                proj_dir2 = os.path.join(project_manager.projects_root, pid)
                ch_dir2 = os.path.join(proj_dir2, "章节")
                vol2 = ch2 = None
                if os.path.isdir(ch_dir2):
                    vols2 = [int(v[1:]) for v in os.listdir(ch_dir2)
                             if v.startswith("卷") and os.path.isdir(os.path.join(ch_dir2, v)) and v[1:].isdigit()]
                    for v in sorted(vols2, reverse=True):
                        chs2 = [int(f[1:4]) for f in os.listdir(os.path.join(ch_dir2, f"卷{v}"))
                                if f.endswith(".md") and f[1:4].isdigit()]
                        if chs2:
                            vol2, ch2 = v, max(chs2)
                            break
                if vol2 and ch2:
                    ch_path2 = _project_chapter_path(pid, vol2, ch2)
                    body = ""
                    if os.path.exists(ch_path2):
                        with open(ch_path2, "r", encoding="utf-8") as f:
                            body = f.read()
                    # 长章不能只截前 3500 字符：模型会把截断处当章末，产出「末句未完成」这类伪问题。
                    # 超过上限时改为「开头 + 结尾」分段注入，并明确告知中间省略，保证结尾审校有效。
                    _MAX_INJECT = 3500
                    if len(body) <= _MAX_INJECT:
                        excerpt = body
                        excerpt_note = f"全文，共 {len(body)} 字符"
                    else:
                        _head_len, _tail_len = 2000, 1500
                        excerpt = (
                            body[:_head_len]
                            + f"\n\n……（中间约 {len(body) - _head_len - _tail_len} 字符省略）……\n\n"
                            + body[-_tail_len:]
                        )
                        excerpt_note = (
                            f"开头 {_head_len} 字符 + 结尾 {_tail_len} 字符，中间省略，"
                            f"原文共 {len(body)} 字符；省略处不是章节结尾"
                        )
                    prompt = f"""你是审校「拾光」。下面是《{meta['name'] or '未命名'}》第 {vol2} 卷第 {ch2} 章的真实正文（{excerpt_note}）：

{excerpt}

只针对以上文字输出 3-5 条审校意见（问题｜建议），聚焦逻辑、人物一致性、文笔。
硬约束：不得提及正文里没有的人物、组织、季节或情节；正文没写到的不要替它补设定。
若上文出现省略标记，省略标记处不是章节结尾，不要评论「末句未完成」。
直接从第 1 条开始写，不要用「以下是」这类引导语。"""
                    # 小额 token 会被模型推理段吃光（实测 2500/4000 都曾只剩「以下是」「##」），
                    # 6000 三次实测稳定 699-764 字；再过短重试一次 + 过短不落盘，避免把垃圾写进记录。
                    content = ""
                    for _try in range(2):
                        content = (await _llm(prompt, task_type="chapter_write", max_tokens=6000)).strip()
                        if len(content) >= 80:
                            break
                    if len(content) >= 80:
                        rec_dir = os.path.join(proj_dir2, "审校记录", "定时审校")
                        os.makedirs(rec_dir, exist_ok=True)
                        stamp = datetime.now().strftime("%Y%m%d_%H%M")
                        rec_file = os.path.join(rec_dir, f"卷{vol2}_第{ch2:03d}章_{stamp}.md")
                        with open(rec_file, "w", encoding="utf-8") as f:
                            f.write(f"# 第{ch2:03d}章 定时审校\n\n"
                                    f"- 时间：{datetime.now().isoformat()}\n"
                                    f"- 定时任务：{data.get('title', '')}（{schedule_id}）\n"
                                    f"- 正文长度：{len(body)} 字符\n\n{content}\n")
                        file_ref = os.path.relpath(rec_file, proj_dir2).replace("\\", "/")
                        outputs.append(f"已审校第 {vol2} 卷第 {ch2} 章（正文 {len(body)} 字符），意见落盘 {file_ref}")
                        detail.update({"file_ref": file_ref,
                                       "chapter_ref": f"卷{vol2}-第{ch2}章",
                                       "preview": content[:160]})
                    else:
                        outputs.append(f"模型未返回有效审校意见（两次输出均不足 80 字，最后一次 {len(content)} 字），本次未落盘")
                else:
                    outputs.append("项目内没有可审章节，本次未生成审校意见")
            else:
                # 大纲 / 设定 / 人物：真实生成内容并落盘项目设定库（v1.41）
                meta = _project_meta(pid) if pid else {"name": "", "protagonist": "萧远行", "heroine": "苏晚晴"}
                prompt_map = {
                    "大纲": f"你是大纲策划「墨渊」。为《{meta['name'] or '未命名'}》（主角 {meta['protagonist']} / 女主 {meta['heroine']}）生成三卷式大纲：卷名、主线、关键事件、结尾钩子。",
                    "设定": f"你是设定师「墨渊」。为《{meta['name'] or '未命名'}》构建世界观设定卡：力量体系 / 势力版图 / 核心规则，每条一行。",
                    "人物": f"你是角色设计师「墨渊」。为《{meta['name'] or '未命名'}》设计主角团角色卡：姓名 / 定位 / 动机 / 弧光，每条一人。",
                }
                content = (await _llm(prompt_map.get(phase, prompt_map["大纲"]), task_type="chapter_write", max_tokens=4000)).strip()
                if content and pid:
                    from src.api.routers.generation import _persist_setting
                    file_ref = _persist_setting(pid, phase, content, append=(phase == "审校"))
                    outputs.append(f"已按阶段「{phase_cfg.name}」生成并落盘（{file_ref}）" if file_ref else f"已按阶段「{phase_cfg.name}」生成 {len(content)} 字（落盘失败，检查项目目录权限）")
                    detail.update({"file_ref": file_ref, "preview": content[:160]})
                else:
                    outputs.append(f"已按阶段「{phase_cfg.name}」生成内容（{len(content) or 0} 字，待落盘或模型未返回）")
                    detail.update({"preview": (content or "")[:160]})
        except Exception as e:  # noqa: BLE001
            outputs.append(f"真实产出失败：{str(e)}；任务仍落库")
        # 执行在同一请求内已完成，状态按结果落库：失败→阻塞（需人工介入），成功→待验收
        _prog(75, "整理执行结果")
        failed = any(("失败" in o) or ("未返回" in o) or ("未落盘" in o) for o in outputs)
        # 同一调度已有未收敛的任务时更新该条，而不是每触发一次就新增一条：
        # 否则一个每日任务会把任务中心刷满重复的「待验收 / 阻塞」，真实待办被淹没。
        prev_task = None
        # 手工创建的任务要就地执行：直接认领这条任务，不再按 schedule_id 新建一条
        if existing_task_id:
            _own = platform_store.get("tasks", existing_task_id)
            prev_task = _own if isinstance(_own, dict) else None
        try:
            if prev_task is None:
                for _tid, _t in platform_store.list_all("tasks").items():
                    if not isinstance(_t, dict) or _t.get("schedule_id") != schedule_id:
                        continue
                    if _t.get("status") not in ("待验收", "阻塞"):
                        continue
                    if prev_task is None or str(_t.get("updated_at") or "") > str(prev_task.get("updated_at") or ""):
                        prev_task = _t
        except Exception:  # noqa: BLE001
            prev_task = None
        prev_runs: list = []
        created_at = now
        if prev_task:
            tid = str(prev_task.get("id") or tid)
            created_at = prev_task.get("created_at") or now
            prev_runs = list(prev_task.get("previous_runs") or [])[:4]
            prev_runs.insert(0, {
                "at": prev_task.get("updated_at"),
                "status": prev_task.get("status"),
                "summary": str(((prev_task.get("outputs") or [""])[0]))[:160],
            })
        # 手工任务（existing_task_id）沿用原标题/原 brief，且不挂 schedule_id
        _manual = bool(existing_task_id)
        task = {
            "id": tid,
            "project_id": pid,
            "title": (data.get("title") if _manual else f"[定时] {data.get('title', '')}") or "未命名任务",
            "phase": phase,
            "status": "阻塞" if failed else "待验收",
            "brief": (
                (prev_task or {}).get("brief") or data.get("brief") or ""
            ) if _manual else f"定时触发：{action}（schedule {schedule_id}）· 执行阶段：{phase_cfg.name}",
            "assign_type": "伙伴",
            "assign_to": data.get("partner", "自动调度"),
            "assign_to_display": data.get("partner", "自动调度"),
            "model": "自动调度", "tier": "均衡",
            "created_at": created_at, "updated_at": now, "due_at": None,
            "schedule_id": (prev_task or {}).get("schedule_id") if _manual else schedule_id,
            "previous_runs": prev_runs,
            "outputs": outputs or [f"执行阶段：{phase_cfg.name}｜主导：{phase_cfg.leader}｜协作：{('、'.join(phase_cfg.collaborators)) or '无'}｜目标产出：{('、'.join(phase_cfg.outputs))}"],
        }
        platform_store.put("tasks", tid, task)
        # outputs 一并回传：通知中心据此判定成败（含「失败 / 模型未返回」字样）
        result.update({"created_task": tid, "project_id": pid,
                       "phase": phase_cfg.name, "leader": phase_cfg.leader,
                       "outputs": outputs, **detail})
    elif action == "发布检查":
        result.update({"note": "发布检查动作已触发（检查最近章节状态），详见 schedule_runs"})
    elif action == "生成灵感":
        # 真实调用模型生成灵感卡，落为灵感任务（v1.39；execute_action 为 async，可直接 await）
        content = await _generate_idea(data)
        import uuid
        tid = f"T{uuid.uuid4().hex[:4].upper()}"
        now = datetime.now().isoformat()
        task = {
            "id": tid, "project_id": data.get("project_id"),
            "title": f"[灵感] {data.get('title', '定时灵感')}", "phase": "灵感",
            "status": "待验收" if content else "阻塞", "brief": f"定时触发：生成灵感（schedule {schedule_id}）",
            "assign_type": "伙伴", "assign_to": data.get("partner", "星尘"),
            "assign_to_display": data.get("partner", "星尘 · 灵感"),
            "model": "自动调度", "tier": "均衡",
            "created_at": now, "updated_at": now, "due_at": None,
            "schedule_id": schedule_id,
            "outputs": [content[:500] if content else "（模型未返回内容，请检查模型配置）"],
        }
        platform_store.put("tasks", tid, task)
        outputs = task["outputs"]
        result.update({
            "created_task": tid,
            "idea": (content[:120] + "…" if len(content or "") > 120 else content or "（空）"),
            "note": outputs[0],
            "ok": bool(content),
        })
    # 手工任务（notify=False）不走 run/通知/对话流：那些是定时任务的执行记录，
    # 混进来会把「定时任务执行记录」页和通知中心刷成手工任务
    if not notify:
        return result
    # 执行记录防覆盖：key 带序号追加（v1.39）
    import uuid
    run_key = f"{schedule_id}#{uuid.uuid4().hex[:4]}"
    platform_store.put(NS_RUNS, run_key, result)
    # v1.55：执行记录 → 通知中心（每次执行一条，含结果摘要；邮件 / 桌面按设置真实投递）
    _push_notification(schedule_id, data, result, run_key)
    # v1.42.5：执行结果推送到对话流（前端对话页「定时任务产出」区块展示）
    feed_item = {
        "id": f"D{uuid.uuid4().hex[:8]}",
        "schedule_id": schedule_id,
        "project_id": data.get("project_id"),
        "title": data.get("title", "定时任务"),
        "action": action,
        "phase": data.get("phase", ""),
        "chapter_ref": result.get("chapter_ref"),
        "preview": result.get("preview", result.get("idea", "")),
        "note": (result.get("note") or (outputs[0] if outputs else "")),
        "at": datetime.now().isoformat(),
    }
    platform_store.put(NS_DIALOG_FEED, feed_item["id"], feed_item)
    return result


def _push_notification(schedule_id: str, data: dict, result: dict, run_key: str) -> None:
    """定时任务执行记录 → 通知中心：每次执行写入一条「定时」通知（含结果摘要），
    并按通知设置做真实投递（邮件 SMTP 发送 / 桌面推送 trigger），失败不阻断执行。"""
    try:
        from src.api.routers.notifications import (
            _send_mail, _deliver_mark, _dnd_active, _get_settings,
            NS as NS_NOTIF, TYPE_SCHED,
        )
        s = _get_settings()
        muted = bool(s.get("dnd_enabled")) and _dnd_active(str(s.get("dnd_start", "22:00")), str(s.get("dnd_end", "08:00")))
        dm = _deliver_mark(muted)
        summary = (result.get("note") or result.get("idea")
                   or (result.get("outputs") or [None])[0] if isinstance(result.get("outputs"), list) else result.get("note")
                   or result.get("idea") or "")
        ok = bool(result.get("ok")) and not any("失败" in str(x) or "模型未返回" in str(x) for x in (result.get("outputs") or []))
        nkey = f"sched_{schedule_id}_run_{run_key.split('#')[-1]}"
        ev = {
            "type": TYPE_SCHED,
            "title": f"定时任务执行{'成功' if ok else '完成'}",
            "body": f"「{data.get('title','定时任务')}」{data.get('action','执行任务')}已完成"
                    + (f"：{summary[:180]}" if summary else ""),
            "time": result.get("at", datetime.now().isoformat()),
            "read": False,
            "target": "/schedules" + (f"?project={data.get('project_id','')}" if data.get("project_id") else ""),
            **dm,
        }
        if ev.get("email_push"):
            ev["email_delivered"] = _send_mail(ev)
        else:
            ev["email_delivered"] = "off"
        ev["desktop_state"] = "trigger" if ev.get("desktop_push") else "off"
        platform_store.put(NS_NOTIF, nkey, ev)
    except Exception as e:  # noqa: BLE001
        logger.warning("push schedule notification failed: %s", e)


async def _generate_idea(data: dict) -> str:
    """生成灵感：基于项目设定生成 2-3 条创作灵感（供作者选用）。"""
    from src.core.model_router import ModelRouter
    config_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__)))), "config", "agent-config.json")
    router = ModelRouter(config_path=config_path)
    project_hint = ""
    pid = data.get("project_id")
    if pid:
        from src.api.deps import project_manager
        try:
            project_manager.load_project(pid)
            if project_manager.current_project:
                project_hint = f"项目《{project_manager.current_project.name}》（{project_manager.current_project.genre} / {project_manager.current_project.style}）"
        except Exception:  # noqa: BLE001
            project_hint = ""
    prompt = f"""你是灵感策划「星尘」。为小说平台生成创作灵感。{project_hint}
主题方向：{data.get('title', '每日创作灵感')}
请输出 2-3 条可用灵感，每条一行「灵感名｜一句话点子」，聚焦情节推进、人物冲突或世界观扩展。"""
    # 首选模型可经 OPENNOVEL_PREFERRED_MODEL 指定；未指定时由路由按成本/可用性自动挑选
    result = await router.call(prompt=prompt, task_type="write_chapter", max_tokens=5120,
                               preferred_model=os.getenv("OPENNOVEL_PREFERRED_MODEL") or None)
    return result.content if result.success else ""


def _skip_overdue(sid: str, data: dict, scheduled_for: str, reason: str) -> None:
    """补跑策略 none：把错过的触发记成 skipped，推进 next_run，不调用模型。"""
    now = datetime.now()
    run_key = f"{sid}#skip#{uuid.uuid4().hex[:4]}"
    platform_store.put(NS_RUNS, run_key, {
        "ok": True, "skipped": True, "schedule_id": sid,
        "action": data.get("action", "执行任务"),
        "scheduled_for": scheduled_for,
        "at": now.isoformat(),
        "note": f"未执行：{reason}",
    })
    data["next_run"] = _next_run(ScheduleFreq(data["freq"]), data.get("cron"))
    if data.get("freq") == ScheduleFreq.ONCE:
        data["enabled"] = False
    data["updated_at"] = now.isoformat()
    platform_store.put(NS, sid, data)
    logger.info("定时任务跳过 %s（%s）：%s", data.get("title"), sid, reason)


async def tick_once() -> None:
    """扫描一次到期任务：只入队，不执行（P0-3 / P0-4）。

    - 幂等键 = 调度 id + 本次应触发时间槽，多个副本同时扫描也只会产生一个 job
    - 补跑策略 OPENNOVEL_SCHEDULE_CATCHUP=none（默认）/ last；超过 grace 的旧触发
      在 none 下直接记为 skipped，避免重启后批量补写章节
    - 章节阶段默认强制 dry_run；只有显式 OPENNOVEL_SCHEDULE_ALLOW_WRITE=1 才允许自动落盘
    """
    now = datetime.now()
    try:
        jobs.recover_stale()
    except Exception as e:  # noqa: BLE001
        logger.warning("recover stale jobs failed: %s", e)
    catchup = (os.getenv("OPENNOVEL_SCHEDULE_CATCHUP") or "none").strip().lower()
    try:
        grace = int(os.getenv("OPENNOVEL_SCHEDULE_GRACE_SEC", "120"))
    except ValueError:
        grace = 120
    allow_write = (os.getenv("OPENNOVEL_SCHEDULE_ALLOW_WRITE") or "0").strip().lower() in ("1", "true", "yes")

    for sid, data in platform_store.list_all(NS).items():
        if not isinstance(data, dict) or not data.get("enabled"):
            continue
        nxt = data.get("next_run")
        if not nxt:
            continue
        try:
            due = datetime.fromisoformat(nxt)
        except ValueError:
            continue
        if due > now:
            continue
        overdue = (now - due).total_seconds()
        if overdue > grace and catchup != "last":
            _skip_overdue(sid, data, nxt,
                          f"服务恢复时已错过 {int(overdue)} 秒，补跑策略=none")
            continue

        phase = data.get("phase", "章节")
        dry_run = bool(data.get("dry_run"))
        if data.get("action") == "执行任务" and phase == "章节" and not allow_write:
            dry_run = True
        job, created = jobs.enqueue(
            "schedule.run",
            {"schedule_id": sid, "schedule": data, "trigger": "schedule", "dry_run": dry_run},
            owner_id=data.get("owner_id"),
            project_id=data.get("project_id"),
            schedule_id=sid,
            idempotency_key=f"sched:{sid}:{nxt}",
            active_key=f"sched-active:{sid}",
        )
        data["next_run"] = _next_run(ScheduleFreq(data["freq"]), data.get("cron"))
        if data.get("freq") == ScheduleFreq.ONCE:
            data["enabled"] = False
        data["updated_at"] = now.isoformat()
        platform_store.put(NS, sid, data)
        logger.info("定时任务入队：%s（%s）→ job %s%s",
                    data.get("title"), sid, job["id"],
                    "" if created else "（已存在，未重复入队）")


async def run_scheduler_forever(interval: float = 10) -> None:
    while True:
        try:
            await tick_once()
        except Exception as e:  # noqa: BLE001
            logger.warning("scheduler tick error: %s", e)
        await asyncio.sleep(max(1.0, float(interval)))


def start_scheduler() -> None:
    """应用启动时调用一次；幂等。多副本部署时设 OPENNOVEL_SCHEDULER_IN_WEB=0，
    由独立进程 `python scripts/run_scheduler.py` 承担。"""
    if getattr(start_scheduler, "_started", False):
        return
    start_scheduler._started = True
    if os.getenv("OPENNOVEL_SCHEDULER_IN_WEB", "1").strip().lower() in ("0", "false", "no"):
        logger.info("Web 内嵌调度已关闭（OPENNOVEL_SCHEDULER_IN_WEB=0）")
        return

    def _run():
        try:
            asyncio.run(run_scheduler_forever())
        except Exception as e:  # noqa: BLE001
            logger.warning("scheduler loop exited: %s", e)

    t = threading.Thread(target=_run, name="schedule-tick", daemon=True)
    t.start()
