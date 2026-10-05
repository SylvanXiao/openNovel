# -*- coding: utf-8 -*-
"""
发布与小说市场路由（v1.10 研发骨架）
对照 PRD 21.5「发布与小说市场」：先发布到本平台（整书上架 / 下架 / 章节发布 / 撤回 / 重发），
市场侧支持 发现 / 追更 / 收藏 / 详情阅读 / 书评。
内存态骨架：待接 SQLite（book / chapter / follow / star / review 表）+ 读者端统计聚合。
"""
from typing import Optional, Dict, Any, List
from datetime import datetime, date
from enum import Enum

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field

from src.api.deps import require_auth, project_manager
from src.core import platform_store

router = APIRouter(tags=["发布与市场"])

NS_BOOKS = "books"
NS_FOLLOWS = "follows"
NS_STARS = "stars"
NS_REVIEWS = "reviews"


class BookStatus(str, Enum):
    DRAFT = "未上架"
    REVIEW = "审核中"
    LIVE = "已上架"
    DOWN = "已下架"


class ChapterStatus(str, Enum):
    DRAFT = "未发布"
    LIVE = "已发布"
    WITHDRAWN = "已撤回"


class BookCreate(BaseModel):
    project_id: str
    title: str
    author: str = "匿名作者"
    genre: str = "科幻"
    tags: List[str] = []
    intro: str = ""
    cover: Optional[str] = None


class ChapterOut(BaseModel):
    book_id: str
    vol: int
    ch: int
    title: str
    status: ChapterStatus
    published_at: Optional[datetime] = None
    word_count: int = 0


class BookOut(BaseModel):
    id: str
    project_id: str
    title: str
    author: str
    genre: str
    tags: List[str]
    intro: str
    cover: Optional[str] = None
    status: BookStatus
    stats: Dict[str, Any] = {}     # followers / stars / rating / readers
    updated_at: datetime
    chapters: List[ChapterOut] = []


class ReviewCreate(BaseModel):
    content: str = Field(..., min_length=1, max_length=500)
    rating: float = Field(5.0, ge=1.0, le=5.0)


# ── 存储：platform_store（namespace=books / follows / stars / reviews） ──


def _books() -> dict:
    return platform_store.list_all(NS_BOOKS)


def _follows() -> dict:
    return platform_store.list_all(NS_FOLLOWS)


def _stars() -> dict:
    return platform_store.list_all(NS_STARS)


def _reviews() -> dict:
    return platform_store.list_all(NS_REVIEWS)


def _seed():
    if platform_store.get(NS_BOOKS, "bk-xiao"):
        return
    b = BookOut(id="bk-xiao", project_id="p-xiao", title="萧远行传奇", author="鸽巢信使",
                genre="科幻 · 轻松", tags=["星际", "悬疑"], intro="鸽巢站信使卷进星际旧案。",
                status=BookStatus.LIVE, stats={"followers": 128, "stars": 96, "rating": 4.8, "readers": 326},
                updated_at=datetime.utcnow(),
                chapters=[
                    ChapterOut(book_id="bk-xiao", vol=1, ch=1, title="初入鸽巢站", status=ChapterStatus.LIVE,
                               published_at=datetime.utcnow(), word_count=2450),
                    ChapterOut(book_id="bk-xiao", vol=1, ch=2, title="第一单生意", status=ChapterStatus.LIVE,
                               published_at=datetime.utcnow(), word_count=2630),
                ])
    platform_store.put(NS_BOOKS, b.id, b.model_dump(mode="json"))
    platform_store.put(NS_FOLLOWS, b.id, ["u-demo"])
    platform_store.put(NS_STARS, b.id, ["u-demo"])
    platform_store.put(NS_REVIEWS, b.id, [])


_seed()


@router.post("/publish/books")
async def publish_book(payload: BookCreate, user: dict = Depends(require_auth)):
    """作品上架（先本平台）：状态 审核中 → 已上架（演示直接上架）。"""
    import uuid
    bid = f"bk-{uuid.uuid4().hex[:4]}"
    b = BookOut(id=bid, project_id=payload.project_id, title=payload.title,
                author=payload.author, genre=payload.genre, tags=payload.tags, intro=payload.intro,
                cover=payload.cover, status=BookStatus.LIVE,
                stats={"followers": 0, "stars": 0, "rating": 0, "readers": 0},
                updated_at=datetime.utcnow(), chapters=[])
    platform_store.put(NS_BOOKS, bid, b.model_dump(mode="json"))
    platform_store.put(NS_FOLLOWS, bid, [])
    platform_store.put(NS_STARS, bid, [])
    platform_store.put(NS_REVIEWS, bid, [])
    return b


@router.post("/publish/books/{book_id}/down")
async def take_down(book_id: str, user: dict = Depends(require_auth)):
    """整书下架（读者端不可见，作者侧保留）。"""
    b = platform_store.get(NS_BOOKS, book_id)
    if not b:
        raise HTTPException(404, "作品不存在")
    b["status"] = BookStatus.DOWN.value
    platform_store.put(NS_BOOKS, book_id, b)
    return b


@router.post("/publish/books/{book_id}/relist")
async def relist(book_id: str, user: dict = Depends(require_auth)):
    """重新上架。"""
    b = platform_store.get(NS_BOOKS, book_id)
    if not b:
        raise HTTPException(404, "作品不存在")
    b["status"] = BookStatus.LIVE.value
    platform_store.put(NS_BOOKS, book_id, b)
    return b


@router.post("/publish/chapters/{book_id}/{vol}/{ch}/withdraw")
async def withdraw_chapter(book_id: str, vol: int, ch: int, user: dict = Depends(require_auth)):
    """章节撤回（仅撤回单章，读者端该章不可读）。"""
    b = platform_store.get(NS_BOOKS, book_id)
    if not b:
        raise HTTPException(404, "作品不存在")
    for c in b.get("chapters", []):
        if c["vol"] == vol and c["ch"] == ch:
            c["status"] = ChapterStatus.WITHDRAWN.value
            platform_store.put(NS_BOOKS, book_id, b)
            return c
    raise HTTPException(404, "章节不存在")


@router.post("/publish/chapters/{book_id}/{vol}/{ch}/reissue")
async def reissue_chapter(book_id: str, vol: int, ch: int, user: dict = Depends(require_auth)):
    """章节重发。"""
    b = platform_store.get(NS_BOOKS, book_id)
    if not b:
        raise HTTPException(404, "作品不存在")
    for c in b.get("chapters", []):
        if c["vol"] == vol and c["ch"] == ch:
            c["status"] = ChapterStatus.LIVE.value
            c["published_at"] = datetime.utcnow().isoformat()
            platform_store.put(NS_BOOKS, book_id, b)
            return c
    raise HTTPException(404, "章节不存在")


# ── 市场侧 ──
@router.get("/market/books")
async def discover(view: Optional[str] = None, q: Optional[str] = None,
                   user: dict = Depends(require_auth)):
    """发现 / 追更 / 收藏 三视图；默认仅返回已上架作品。"""
    items = [b for b in _books().values() if b.get("status") == BookStatus.LIVE.value]
    uid = user.get("id")
    if view == "follow":
        items = [b for b in items if uid in _follows().get(b["id"], [])]
    elif view == "star":
        items = [b for b in items if uid in _stars().get(b["id"], [])]
    if q:
        items = [b for b in items if q.lower() in (b["title"] + b["author"] + " ".join(b.get("tags", []))).lower()]
    return items


@router.get("/market/books/{book_id}")
async def book_detail(book_id: str, user: dict = Depends(require_auth)):
    """作品详情（含章节目录 + 我的追更/收藏状态）。"""
    b = platform_store.get(NS_BOOKS, book_id)
    if not b or b.get("status") == BookStatus.DOWN.value:
        raise HTTPException(404, "作品不存在或已下架")
    uid = user.get("id")
    return b | {
        "my_follow": uid in _follows().get(book_id, []),
        "my_star": uid in _stars().get(book_id, []),
        "reviews": _reviews().get(book_id, []),
    }


@router.get("/market/books/{book_id}/chapters/{vol}/{ch}")
async def chapter_content(book_id: str, vol: int, ch: int, user: dict = Depends(require_auth)):
    """章节正文：优先读项目内真实章节文件（章节/卷{vol}/第{ch:03d}章.md），无文件回退占位。
    撤回章节对读者不可读（410）。"""
    b = platform_store.get(NS_BOOKS, book_id)
    if not b or b.get("status") == BookStatus.DOWN.value:
        raise HTTPException(404, "作品不存在或已下架")
    c = next((x for x in b.get("chapters", []) if x["vol"] == vol and x["ch"] == ch), None)
    if not c:
        raise HTTPException(404, "章节不存在")
    if c["status"] == ChapterStatus.WITHDRAWN.value:
        raise HTTPException(410, "该章节已撤回")
    # 读项目内真实章节正文
    import os
    project_id = b.get("project_id")
    content = None
    if project_id:
        project_dir = os.path.join(project_manager.projects_root, project_id)
        for cand in (os.path.join(project_dir, "章节", f"卷{vol}", f"第{ch:03d}章.md"),
                     os.path.join(project_dir, "章节", f"第{vol}卷", f"第{ch:03d}章.md"),
                     os.path.join(project_dir, "章节", f"卷{vol}", f"第{ch}章.md")):
            if os.path.exists(cand):
                with open(cand, "r", encoding="utf-8") as f:
                    content = f.read()
                break
    if content is None:
        content = f"（第 {vol} 卷 · 第 {ch} 章 · {c['title']} 正文占位：项目内章节文件未找到，待创作该章后自动接入）"
    return {"book_id": book_id, "vol": vol, "ch": ch, "title": c["title"],
            "content": content, "word_count": len(content)}


@router.post("/market/books/{book_id}/follow")
async def follow(book_id: str, on: bool = True, user: dict = Depends(require_auth)):
    """追更（订阅章节更新通知）。"""
    if not platform_store.get(NS_BOOKS, book_id):
        raise HTTPException(404, "作品不存在")
    uid = user.get("id")
    s = set(_follows().get(book_id, []))
    if on:
        s.add(uid)
    else:
        s.discard(uid)
    platform_store.put(NS_FOLLOWS, book_id, list(s))
    return {"follow": on}


@router.post("/market/books/{book_id}/star")
async def star(book_id: str, on: bool = True, user: dict = Depends(require_auth)):
    """收藏。"""
    if not platform_store.get(NS_BOOKS, book_id):
        raise HTTPException(404, "作品不存在")
    uid = user.get("id")
    s = set(_stars().get(book_id, []))
    if on:
        s.add(uid)
    else:
        s.discard(uid)
    platform_store.put(NS_STARS, book_id, list(s))
    return {"star": on}


@router.post("/market/books/{book_id}/reviews")
async def add_review(book_id: str, payload: ReviewCreate, user: dict = Depends(require_auth)):
    """书评（评分随评；均分实时重算）。"""
    if not platform_store.get(NS_BOOKS, book_id):
        raise HTTPException(404, "作品不存在")
    b = platform_store.get(NS_BOOKS, book_id)
    uid = user.get("id")
    revs = _reviews().get(book_id, [])
    revs.append({"user": uid, "content": payload.content, "rating": payload.rating,
                 "at": datetime.utcnow().isoformat()})
    platform_store.put(NS_REVIEWS, book_id, revs)
    ratings = [r["rating"] for r in revs]
    b["stats"]["rating"] = round(sum(ratings) / len(ratings), 1)
    b["stats"]["readers"] = len(_follows().get(book_id, [])) + len(revs)
    platform_store.put(NS_BOOKS, book_id, b)
    return revs[-1]
