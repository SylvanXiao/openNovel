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

from src.api.deps import require_auth

router = APIRouter(tags=["发布与市场"])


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


# ── 内存态存储 ──
_BOOKS: Dict[str, BookOut] = {}
_FOLLOWS: Dict[str, set] = {}   # book_id -> user set
_STARS: Dict[str, set] = {}
_REVIEWS: Dict[str, List[Dict[str, Any]]] = {}
_SEQ = 0


def _seed():
    global _SEQ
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
    _BOOKS[b.id] = b
    _FOLLOWS[b.id] = {"u-demo"}
    _STARS[b.id] = {"u-demo"}


_seed()


@router.post("/publish/books")
async def publish_book(payload: BookCreate, user: dict = Depends(require_auth)):
    """作品上架（先本平台）：状态 审核中 → 已上架（演示直接上架）。"""
    global _SEQ
    _SEQ += 1
    b = BookOut(id=f"bk-{_SEQ:04d}", project_id=payload.project_id, title=payload.title,
                author=payload.author, genre=payload.genre, tags=payload.tags, intro=payload.intro,
                cover=payload.cover, status=BookStatus.LIVE,
                stats={"followers": 0, "stars": 0, "rating": 0, "readers": 0},
                updated_at=datetime.utcnow(), chapters=[])
    _BOOKS[b.id] = b
    _FOLLOWS[b.id] = set()
    _STARS[b.id] = set()
    _REVIEWS[b.id] = []
    return b


@router.post("/publish/books/{book_id}/down")
async def take_down(book_id: str, user: dict = Depends(require_auth)):
    """整书下架（读者端不可见，作者侧保留）。"""
    b = _BOOKS.get(book_id)
    if not b:
        raise HTTPException(404, "作品不存在")
    b.status = BookStatus.DOWN
    return b


@router.post("/publish/books/{book_id}/relist")
async def relist(book_id: str, user: dict = Depends(require_auth)):
    """重新上架。"""
    b = _BOOKS.get(book_id)
    if not b:
        raise HTTPException(404, "作品不存在")
    b.status = BookStatus.LIVE
    return b


@router.post("/publish/chapters/{book_id}/{vol}/{ch}/withdraw")
async def withdraw_chapter(book_id: str, vol: int, ch: int, user: dict = Depends(require_auth)):
    """章节撤回（仅撤回单章，读者端该章不可读）。"""
    b = _BOOKS.get(book_id)
    if not b:
        raise HTTPException(404, "作品不存在")
    for c in b.chapters:
        if c.vol == vol and c.ch == ch:
            c.status = ChapterStatus.WITHDRAWN
            return c
    raise HTTPException(404, "章节不存在")


@router.post("/publish/chapters/{book_id}/{vol}/{ch}/reissue")
async def reissue_chapter(book_id: str, vol: int, ch: int, user: dict = Depends(require_auth)):
    """章节重发。"""
    b = _BOOKS.get(book_id)
    if not b:
        raise HTTPException(404, "作品不存在")
    for c in b.chapters:
        if c.vol == vol and c.ch == ch:
            c.status = ChapterStatus.LIVE
            c.published_at = datetime.utcnow()
            return c
    raise HTTPException(404, "章节不存在")


# ── 市场侧 ──
@router.get("/market/books")
async def discover(view: Optional[str] = None, q: Optional[str] = None,
                   user: dict = Depends(require_auth)):
    """发现 / 追更 / 收藏 三视图；默认仅返回已上架作品。"""
    items = [b for b in _BOOKS.values() if b.status == BookStatus.LIVE]
    if view == "follow":
        items = [b for b in items if user and user.get("id") in _FOLLOWS.get(b.id, set())]
    elif view == "star":
        items = [b for b in items if user and user.get("id") in _STARS.get(b.id, set())]
    if q:
        items = [b for b in items if q.lower() in (b.title + b.author + " ".join(b.tags)).lower()]
    return items


@router.get("/market/books/{book_id}")
async def book_detail(book_id: str, user: dict = Depends(require_auth)):
    """作品详情（含章节目录 + 我的追更/收藏状态）。"""
    b = _BOOKS.get(book_id)
    if not b or b.status == BookStatus.DOWN:
        raise HTTPException(404, "作品不存在或已下架")
    uid = user.get("id")
    return b.model_dump() | {
        "my_follow": uid in _FOLLOWS.get(book_id, set()),
        "my_star": uid in _STARS.get(book_id, set()),
        "reviews": _REVIEWS.get(book_id, []),
    }


@router.get("/market/books/{book_id}/chapters/{vol}/{ch}")
async def chapter_content(book_id: str, vol: int, ch: int, user: dict = Depends(require_auth)):
    """章节正文（撤回章节对读者不可读）。"""
    b = _BOOKS.get(book_id)
    if not b or b.status == BookStatus.DOWN:
        raise HTTPException(404, "作品不存在或已下架")
    c = next((x for x in b.chapters if x.vol == vol and x.ch == ch), None)
    if not c:
        raise HTTPException(404, "章节不存在")
    if c.status == ChapterStatus.WITHDRAWN:
        raise HTTPException(410, "该章节已撤回")
    return {"book_id": book_id, "vol": vol, "ch": ch, "title": c.title,
            "content": f"（第 {vol} 卷 · 第 {ch} 章 · {c.title} 正文占位，待接章节存储）"}


@router.post("/market/books/{book_id}/follow")
async def follow(book_id: str, on: bool = True, user: dict = Depends(require_auth)):
    """追更（订阅章节更新通知）。"""
    if book_id not in _BOOKS:
        raise HTTPException(404, "作品不存在")
    uid = user.get("id")
    s = _FOLLOWS.setdefault(book_id, set())
    if on:
        s.add(uid)
    else:
        s.discard(uid)
    return {"follow": on}


@router.post("/market/books/{book_id}/star")
async def star(book_id: str, on: bool = True, user: dict = Depends(require_auth)):
    """收藏。"""
    if book_id not in _BOOKS:
        raise HTTPException(404, "作品不存在")
    uid = user.get("id")
    s = _STARS.setdefault(book_id, set())
    if on:
        s.add(uid)
    else:
        s.discard(uid)
    return {"star": on}


@router.post("/market/books/{book_id}/reviews")
async def add_review(book_id: str, payload: ReviewCreate, user: dict = Depends(require_auth)):
    """书评（评分随评；均分实时重算）。"""
    if book_id not in _BOOKS:
        raise HTTPException(404, "作品不存在")
    b = _BOOKS[book_id]
    uid = user.get("id")
    revs = _REVIEWS.setdefault(book_id, [])
    revs.append({"user": uid, "content": payload.content, "rating": payload.rating,
                 "at": datetime.utcnow().isoformat()})
    ratings = [r["rating"] for r in revs]
    b.stats["rating"] = round(sum(ratings) / len(ratings), 1)
    b.stats["readers"] = len(_FOLLOWS.get(book_id, set())) + len(revs)
    return revs[-1]
