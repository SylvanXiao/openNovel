# -*- coding: utf-8 -*-
"""发布与小说市场路由（v2：快照 + 审核状态机）。

市场读的是 book_chapters 中审核通过的不可变快照，不再实时读作者项目正文；
上架后改稿必须重新提交，旧快照在审核期间继续对外可见。
"""
from typing import Optional, Dict, Any, List
from datetime import datetime
from enum import Enum
import os
import uuid

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field

from src.api.deps import require_auth, require_admin, assert_project_access, project_manager
from src.core import market_store
from src.core.platform_rules import chapter_path
from src.utils.output_cleaner import count_effective_chars
from src.utils.word_stats import strip_chapter_title_line

router = APIRouter(tags=["发布与市场"])

# 兼容旧状态值；新增驳回与违规下架，前端未识别的状态按原值展示。
BookStatus = Enum("BookStatus", {
    "DRAFT": market_store.STATUS_DRAFT,
    "REVIEW": market_store.STATUS_REVIEW,
    "LIVE": market_store.STATUS_LIVE,
    "DOWN": market_store.STATUS_DOWN,
    "REJECTED": market_store.STATUS_REJECTED,
    "BANNED": market_store.STATUS_BANNED,
})
ChapterStatus = Enum("ChapterStatus", {
    "DRAFT": market_store.CHAPTER_DRAFT,
    "REVIEW": market_store.CHAPTER_REVIEW,
    "LIVE": market_store.CHAPTER_LIVE,
    "WITHDRAWN": market_store.CHAPTER_WITHDRAWN,
    "REJECTED": market_store.CHAPTER_REJECTED,
})


class BookCreate(BaseModel):
    project_id: str
    title: str
    author: str = "匿名作者"
    genre: str = "科幻"
    tags: List[str] = []
    intro: str = ""
    cover: Optional[str] = None


class ReviewCreate(BaseModel):
    content: str = Field(..., min_length=1, max_length=500)
    rating: float = Field(5.0, ge=1.0, le=5.0)


class ReviewUpdate(BaseModel):
    content: str = Field(..., min_length=1, max_length=500)
    rating: float = Field(5.0, ge=1.0, le=5.0)


class ChapterPublishRequest(BaseModel):
    title: str = ""
    word_count: int = 0
    content: Optional[str] = None


class PrecheckRequest(BaseModel):
    project_id: str
    vol: int
    ch: int
    platform: str = "fanqie"
    title: str = ""
    content: Optional[str] = None
    book_id: Optional[str] = None
    # create：首次发布，检查同章是否已收录；update：改稿重提/重发，允许本章已存在
    mode: str = "create"


class BookUpdate(BaseModel):
    title: Optional[str] = None
    intro: Optional[str] = None
    tags: Optional[List[str]] = None
    genre: Optional[str] = None


class ModerationReject(BaseModel):
    reason: str = Field(..., min_length=1, max_length=300)


class BanRequest(BaseModel):
    reason: str = Field(..., min_length=1, max_length=300)


class ReportCreate(BaseModel):
    reason: str = Field(..., min_length=5, max_length=300)


class ReportDecision(BaseModel):
    note: Optional[str] = Field(None, max_length=300)


# ── 初始化：建表 + 旧 platform_kv 数据迁移（幂等） ──
market_store.init_db()
market_store.migrate_from_platform_kv()


def _moderation_mode() -> str:
    """auto：机审通过即上架；manual：全部进人工队列。邀请期默认 auto。"""
    value = (os.getenv("MARKET_MODERATION_MODE") or "auto").strip().lower()
    return value if value in ("auto", "manual") else "auto"


def _read_chapter_body(project_id: Optional[str], vol: int, ch: int) -> Optional[str]:
    if not project_id:
        return None
    path = chapter_path(os.path.join(project_manager.projects_root, project_id), vol, ch)
    if not path:
        return None
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def _ensure_owner(book: Dict[str, Any], user: Dict[str, Any]) -> None:
    owner = book.get("owner_id")
    if owner and user.get("id") != owner and user.get("role") != "admin":
        raise HTTPException(403, "无权操作他人作品")
    if book.get("status") == market_store.STATUS_BANNED and user.get("role") != "admin":
        raise HTTPException(403, "作品已被平台违规下架，作者不可操作")


def _book_or_404(book_id: str) -> Dict[str, Any]:
    book = market_store.get_book(book_id)
    if not book:
        raise HTTPException(404, "作品不存在")
    return book


def _review_author_name(uid: Optional[str]) -> str:
    if not uid:
        return "匿名读者"
    try:
        from src.core.user_store import load_users
        u = load_users().get(uid)
        return u.username if u else uid[:8]
    except Exception:
        return uid[:8]


def _chapter_payload(vol: int, ch: int, title: str, body: str) -> Dict[str, Any]:
    clean = strip_chapter_title_line(body)
    return {
        "vol": vol, "ch": ch, "title": title or f"第 {ch} 章",
        "content": clean,
        "word_count": count_effective_chars(clean),
    }


def _apply_book_payload(item: Dict[str, Any], reviewer_id: Optional[str]) -> None:
    book = market_store.get_book(item["book_id"])
    if not book:
        return
    payload = item.get("payload") or {}
    from_status = book.get("status")
    now = datetime.utcnow().isoformat()
    fields: Dict[str, Any] = {
        "title": payload.get("title", book["title"]),
        "author": payload.get("author", book["author"]),
        "genre": payload.get("genre", book["genre"]),
        "tags": payload.get("tags", book["tags"]),
        "intro": payload.get("intro", book["intro"]),
        "cover_url": payload.get("cover", book.get("cover")),
        "updated_at": now,
        "pending_update": 0,
    }
    if item["kind"] in ("book_create", "book_relist"):
        fields.update({"status": market_store.STATUS_LIVE, "published_at": now,
                       "status_reason": None})
    market_store.update_book_fields(item["book_id"], **fields)
    to_status = market_store.get_book(item["book_id"])["status"]
    market_store._event(item["book_id"], from_status, to_status, reviewer_id)


def _apply_chapter_payload(item: Dict[str, Any], reviewer_id: Optional[str]) -> None:
    payload = item.get("payload") or {}
    market_store.put_chapter(
        item["book_id"], int(payload.get("vol") or 0), int(payload.get("ch") or 0),
        payload.get("title") or "", payload.get("content") or "",
        status=market_store.CHAPTER_LIVE,
    )
    book = market_store.get_book(item["book_id"])
    if book:
        market_store.update_book_fields(item["book_id"], updated_at=datetime.utcnow().isoformat())


def _apply_queue_item(item: Dict[str, Any], reviewer_id: Optional[str]) -> None:
    if item["kind"].startswith("book"):
        _apply_book_payload(item, reviewer_id)
    else:
        _apply_chapter_payload(item, reviewer_id)


def _submit(kind: str, book_id: str, payload: Dict[str, Any], user: Dict[str, Any],
            vol: Optional[int] = None, ch: Optional[int] = None) -> Dict[str, Any]:
    """提交审核：auto 模式立即通过并落快照，manual 模式留 pending。"""
    auto = _moderation_mode() == "auto"
    q = market_store.enqueue(kind, book_id, payload, user.get("id"), vol=vol, ch=ch,
                             status=market_store.QUEUE_AUTO if auto else market_store.QUEUE_PENDING)
    if auto:
        _apply_queue_item(q, "system:auto")
    return q


def _pending_chapter_keys(book_id: str) -> set:
    rows = market_store.db.fetchall(
        "SELECT vol, ch FROM moderation_queue WHERE book_id=? AND status='pending' "
        "AND kind IN ('chapter_create', 'chapter_update')", (book_id,)
    )
    return {(int(r[0]), int(r[1])) for r in rows if r[0] is not None and r[1] is not None}


def _author_book(book: Dict[str, Any]) -> Dict[str, Any]:
    item = market_store.serialize_book(book, include_chapters=True)
    pending = _pending_chapter_keys(book["id"])
    for c in item.get("chapters") or []:
        c["pending_update"] = (c["vol"], c["ch"]) in pending
    return item


def _public_book(book: Dict[str, Any]) -> Dict[str, Any]:
    """市场列表只暴露已发布章节；审核中/驳回的章节元数据也不外泄。"""
    item = market_store.serialize_book(book, include_chapters=True)
    item["chapters"] = [c for c in item.get("chapters") or []
                        if c.get("status") == market_store.CHAPTER_LIVE]
    return item


# ── 作者侧 ──

@router.post("/publish/books")
async def publish_book(payload: BookCreate, user: dict = Depends(require_auth)):
    """新建并提交作品。auto 模式审核通过即上架，manual 模式进入审核中。"""
    from src.core.content_review import review_book
    assert_project_access(user, payload.project_id)
    ok, hits = review_book(payload.title, payload.intro, payload.tags)
    if not ok:
        raise HTTPException(422, f"作品信息未通过内容审核（涉及：{'、'.join(hits)}），请修改后重试")
    bid = f"bk-{uuid.uuid4().hex[:4]}"
    author = payload.author if payload.author and payload.author != "匿名作者" else user.get("username", "匿名作者")
    now = datetime.utcnow().isoformat()
    market_store.upsert_book({
        "id": bid, "owner_id": user.get("id"), "project_id": payload.project_id,
        "title": payload.title, "author": author, "genre": payload.genre,
        "tags": payload.tags, "intro": payload.intro, "cover": payload.cover,
        "status": market_store.STATUS_REVIEW, "published_at": None,
        "created_at": now, "updated_at": now,
    })
    market_store._event(bid, None, market_store.STATUS_REVIEW, user.get("id"), "作者提交")
    _submit("book_create", bid, {
        "title": payload.title, "author": author, "genre": payload.genre,
        "tags": payload.tags, "intro": payload.intro, "cover": payload.cover,
    }, user)
    return _author_book(_book_or_404(bid))


@router.post("/publish/books/{book_id}/down")
async def take_down(book_id: str, user: dict = Depends(require_auth)):
    """作者下架（保留快照与历史，可重新提交）。"""
    b = _book_or_404(book_id)
    _ensure_owner(b, user)
    market_store.update_book_fields(book_id, status=market_store.STATUS_DOWN,
                                    status_reason="作者主动下架", pending_update=0,
                                    updated_at=datetime.utcnow().isoformat())
    market_store._event(book_id, b.get("status"), market_store.STATUS_DOWN, user.get("id"), "作者下架")
    return _author_book(_book_or_404(book_id))


@router.post("/publish/books/{book_id}/relist")
async def relist(book_id: str, user: dict = Depends(require_auth)):
    """重新提交上架；manual 模式重新审核，审核期间保持不可见。"""
    b = _book_or_404(book_id)
    _ensure_owner(b, user)
    from src.core.content_review import review_book
    ok, hits = review_book(b.get("title", ""), b.get("intro", ""), b.get("tags"))
    if not ok:
        raise HTTPException(422, f"作品信息未通过内容审核（涉及：{'、'.join(hits)}），请修改后重试")
    market_store.update_book_fields(book_id, status=market_store.STATUS_REVIEW,
                                    status_reason=None, pending_update=0,
                                    updated_at=datetime.utcnow().isoformat())
    market_store._event(book_id, b.get("status"), market_store.STATUS_REVIEW, user.get("id"), "重新提交")
    _submit("book_relist", book_id, {
        "title": b["title"], "author": b["author"], "genre": b.get("genre"),
        "tags": b.get("tags"), "intro": b.get("intro"), "cover": b.get("cover"),
    }, user)
    return _author_book(_book_or_404(book_id))


@router.put("/publish/books/{book_id}")
async def update_book(book_id: str, payload: BookUpdate, user: dict = Depends(require_auth)):
    """编辑作品信息。auto 立即生效；manual 旧信息继续可见，新信息待审。"""
    b = _book_or_404(book_id)
    _ensure_owner(b, user)
    from src.core.content_review import review_book
    new_title = payload.title if payload.title is not None else b.get("title", "")
    new_intro = payload.intro if payload.intro is not None else b.get("intro", "")
    new_tags = payload.tags if payload.tags is not None else b.get("tags", [])
    ok, hits = review_book(new_title, new_intro, new_tags)
    if not ok:
        raise HTTPException(422, f"作品信息未通过内容审核（涉及：{'、'.join(hits)}），请修改后重试")
    changes = {}
    if payload.title is not None:
        changes["title"] = payload.title
    if payload.intro is not None:
        changes["intro"] = payload.intro
    if payload.tags is not None:
        changes["tags"] = payload.tags
    if payload.genre is not None:
        changes["genre"] = payload.genre
    if not changes:
        return _author_book(b)
    merged = {
        "title": changes.get("title", b["title"]),
        "author": b["author"],
        "genre": changes.get("genre", b.get("genre")),
        "tags": changes.get("tags", b.get("tags")),
        "intro": changes.get("intro", b.get("intro")),
        "cover": b.get("cover"),
    }
    q = _submit("book_update", book_id, merged, user)
    if q["status"] == market_store.QUEUE_PENDING:
        market_store.update_book_fields(book_id, pending_update=1,
                                        updated_at=datetime.utcnow().isoformat())
    return _author_book(_book_or_404(book_id))


@router.post("/publish/chapters/{book_id}/{vol}/{ch}/withdraw")
async def withdraw_chapter(book_id: str, vol: int, ch: int, user: dict = Depends(require_auth)):
    b = _book_or_404(book_id)
    _ensure_owner(b, user)
    c = market_store.get_chapter(book_id, vol, ch)
    if not c:
        raise HTTPException(404, "章节不存在")
    market_store.set_chapter_status(book_id, vol, ch, market_store.CHAPTER_WITHDRAWN)
    market_store.update_book_fields(book_id, updated_at=datetime.utcnow().isoformat())
    return market_store.get_chapter(book_id, vol, ch, include_content=False)


@router.post("/publish/chapters/{book_id}/{vol}/{ch}/reissue")
async def reissue_chapter(book_id: str, vol: int, ch: int, user: dict = Depends(require_auth)):
    """重发撤回章节：重新读取当前正文、过审并落新快照。"""
    return await _resubmit(book_id, vol, ch, ChapterPublishRequest(), user, kind="chapter_create")


@router.post("/publish/chapters/{book_id}/{vol}/{ch}/publish")
async def publish_chapter(book_id: str, vol: int, ch: int, payload: ChapterPublishRequest,
                          user: dict = Depends(require_auth)):
    """章节首次发布：审核通过后落快照；已存在请走 resubmit。"""
    b = _book_or_404(book_id)
    _ensure_owner(b, user)
    if market_store.get_chapter(book_id, vol, ch):
        raise HTTPException(400, "章节已发布，请使用更新发布")
    return await _publish_or_submit_chapter(book_id, vol, ch, payload, user, "chapter_create")


@router.post("/publish/chapters/{book_id}/{vol}/{ch}/resubmit")
async def resubmit_chapter(book_id: str, vol: int, ch: int, payload: ChapterPublishRequest,
                           user: dict = Depends(require_auth)):
    """更新已发布章节：重新审核；manual 模式旧快照继续对外可见。"""
    return await _resubmit(book_id, vol, ch, payload, user, kind="chapter_update")


async def _resubmit(book_id: str, vol: int, ch: int, payload: ChapterPublishRequest,
                    user: Dict[str, Any], kind: str):
    b = _book_or_404(book_id)
    _ensure_owner(b, user)
    if not market_store.get_chapter(book_id, vol, ch):
        raise HTTPException(404, "章节不存在，请先发布")
    return await _publish_or_submit_chapter(book_id, vol, ch, payload, user, kind)


async def _publish_or_submit_chapter(book_id: str, vol: int, ch: int,
                                     payload: ChapterPublishRequest, user: Dict[str, Any],
                                     kind: str):
    b = _book_or_404(book_id)
    _ensure_owner(b, user)
    body = payload.content
    if body is None:
        body = _read_chapter_body(b.get("project_id"), vol, ch)
    if not (body or "").strip():
        raise HTTPException(422, f"章节正文为空，无法发布：第 {vol} 卷第 {ch} 章在项目内没有正文内容")
    from src.core.content_review import review_chapter
    ok, hits = review_chapter(payload.title, body)
    if not ok:
        raise HTTPException(422, f"章节未通过内容审核（涉及：{'、'.join(hits)}），请修改后重试")
    data = _chapter_payload(vol, ch, payload.title, body)
    if kind == "chapter_create" and _moderation_mode() == "manual":
        # 首次发布先落审核中行，未过审不对外可见。
        market_store.put_chapter(book_id, vol, ch, data["title"], data["content"],
                                 status=market_store.CHAPTER_REVIEW)
    _submit(kind, book_id, data, user, vol=vol, ch=ch)
    if _moderation_mode() == "auto":
        c = market_store.get_chapter(book_id, vol, ch, include_content=False)
    else:
        c = market_store.get_chapter(book_id, vol, ch, include_content=False) or {}
        c["pending_review"] = True
    return c


@router.post("/publish/precheck")
async def publish_precheck(payload: PrecheckRequest, user: dict = Depends(require_auth)):
    from src.core.platform_rules import check_publish_readiness
    assert_project_access(user, payload.project_id)
    project_dir = os.path.join(project_manager.projects_root, payload.project_id)
    if not os.path.isdir(project_dir):
        raise HTTPException(404, "项目不存在")
    existing = None
    if payload.book_id and payload.mode == "create":
        b = market_store.get_book(payload.book_id)
        if b:
            _ensure_owner(b, user)
            existing = market_store.chapters_for(payload.book_id)
    return check_publish_readiness(
        project_dir=project_dir, vol=payload.vol, ch=payload.ch,
        platform=payload.platform, title=payload.title, content=payload.content,
        existing_chapters=existing,
    )


@router.get("/publish/my-books")
async def my_books(user: dict = Depends(require_auth)):
    """作者全量书单，含审核中、已驳回、已下架与违规下架。"""
    uid = user.get("id")
    data = market_store.list_books(owner_id=uid, page=1, page_size=100)
    items = [_author_book(b) for b in data["items"]]
    items.sort(key=lambda b: (b.get("created_at") or ""), reverse=True)
    return {"items": items, "total": len(items)}


# ── 市场侧 ──

@router.get("/market/books")
async def discover(view: Optional[str] = None, q: Optional[str] = None,
                   page: int = 1, page_size: int = 20, cursor: Optional[str] = None,
                   user: dict = Depends(require_auth)):
    """只读已上架作品；支持 page 与 cursor 两种翻页方式。"""
    uid = user.get("id")
    if view in ("follow", "star"):
        all_items = market_store.list_books(status=market_store.STATUS_LIVE, q=q, page=1, page_size=1000)["items"]
        all_items = [_public_book(b) for b in all_items]
        if view == "follow":
            all_items = [b for b in all_items if market_store.is_following(b["id"], uid)]
            all_items.sort(key=lambda b: (b.get("last_update") or ""), reverse=True)
        else:
            all_items = [b for b in all_items if market_store.is_starred(b["id"], uid)]
            all_items.sort(key=lambda b: (b.get("created_at") or ""), reverse=True)
        total = len(all_items)
        page = max(1, page)
        page_size = max(1, min(100, page_size))
        items = all_items[(page - 1) * page_size: page * page_size]
        next_cursor = ""
    else:
        data = market_store.list_books(status=market_store.STATUS_LIVE, q=q, page=page,
                                       page_size=page_size, cursor=cursor)
        items = [_public_book(b) for b in data["items"]]
        total = data["total"]
        next_cursor = data.get("next_cursor", "")
    return {"items": items, "total": total, "page": page, "page_size": page_size,
            "next_cursor": next_cursor}


@router.get("/market/books/{book_id}")
async def book_detail(book_id: str, user: dict = Depends(require_auth)):
    b = market_store.get_book(book_id)
    if not b or b.get("status") != market_store.STATUS_LIVE:
        raise HTTPException(404, "作品不存在或未上架")
    item = market_store.serialize_book(b)
    item["chapters"] = [c for c in item.get("chapters") or []
                        if c.get("status") in (market_store.CHAPTER_LIVE, market_store.CHAPTER_WITHDRAWN)]
    uid = user.get("id")
    revs = market_store.list_reviews(book_id)
    rev_out = []
    for r in revs:
        author = _review_author_name(r.get("user"))
        item_rev = dict(r)
        item_rev.pop("user", None)
        item_rev["mine"] = r.get("user") == uid
        item_rev["author"] = author
        rev_out.append(item_rev)
    item.update({
        "my_follow": market_store.is_following(book_id, uid),
        "my_star": market_store.is_starred(book_id, uid),
        "reviews": rev_out,
        "pending_update": bool(b.get("pending_update")),
    })
    return item


@router.get("/market/books/{book_id}/chapters/{vol}/{ch}")
async def chapter_content(book_id: str, vol: int, ch: int, user: dict = Depends(require_auth)):
    """阅读页只读数据库快照，不再读作者当前文件。"""
    b = market_store.get_book(book_id)
    if not b or b.get("status") != market_store.STATUS_LIVE:
        raise HTTPException(404, "作品不存在或未上架")
    c = market_store.get_chapter(book_id, vol, ch)
    if not c:
        raise HTTPException(404, "章节不存在")
    if c["status"] == market_store.CHAPTER_WITHDRAWN:
        raise HTTPException(410, "该章节已撤回")
    if c["status"] != market_store.CHAPTER_LIVE:
        raise HTTPException(404, "该章节尚未通过审核")
    market_store.increment_view(book_id)
    return {"book_id": book_id, "vol": vol, "ch": ch, "title": c["title"],
            "content": c["content"], "word_count": c["word_count"],
            "snapshot_version": c["snapshot_version"], "snapshot_at": c["snapshot_at"]}


@router.post("/market/books/{book_id}/follow")
async def follow(book_id: str, on: bool = True, user: dict = Depends(require_auth)):
    b = _book_or_404(book_id)
    if b.get("status") != market_store.STATUS_LIVE:
        raise HTTPException(404, "作品未上架")
    market_store.set_follow(book_id, user.get("id"), on)
    return {"follow": on}


@router.post("/market/books/{book_id}/star")
async def star(book_id: str, on: bool = True, user: dict = Depends(require_auth)):
    b = _book_or_404(book_id)
    if b.get("status") != market_store.STATUS_LIVE:
        raise HTTPException(404, "作品未上架")
    market_store.set_star(book_id, user.get("id"), on)
    return {"star": on}


@router.post("/market/books/{book_id}/reviews")
async def add_review(book_id: str, payload: ReviewCreate, user: dict = Depends(require_auth)):
    b = _book_or_404(book_id)
    if b.get("status") != market_store.STATUS_LIVE:
        raise HTTPException(404, "作品未上架")
    from src.core.content_review import review_review
    ok, hits = review_review(payload.content)
    if not ok:
        raise HTTPException(422, f"评论未通过内容审核（涉及：{'、'.join(hits)}），请修改后重试")
    return market_store.add_review(book_id, user.get("id"), payload.content, payload.rating)


@router.put("/market/books/{book_id}/reviews/{review_id}")
async def update_review(book_id: str, review_id: str, payload: ReviewUpdate,
                        user: dict = Depends(require_auth)):
    r = market_store.get_review(book_id, review_id)
    if not r:
        raise HTTPException(404, "书评不存在")
    if r.get("user") != user.get("id"):
        raise HTTPException(403, "只能修改自己的书评")
    from src.core.content_review import review_review
    ok, hits = review_review(payload.content)
    if not ok:
        raise HTTPException(422, f"评论未通过内容审核（涉及：{'、'.join(hits)}），请修改后重试")
    market_store.update_review(book_id, review_id, payload.content, payload.rating)
    return market_store.get_review(book_id, review_id)


@router.delete("/market/books/{book_id}/reviews/{review_id}")
async def delete_review(book_id: str, review_id: str, user: dict = Depends(require_auth)):
    r = market_store.get_review(book_id, review_id)
    if not r:
        raise HTTPException(404, "书评不存在")
    if r.get("user") != user.get("id"):
        raise HTTPException(403, "只能删除自己的书评")
    market_store.delete_review(book_id, review_id)
    return {"deleted": review_id}


@router.post("/market/books/{book_id}/reports")
async def report_book(book_id: str, payload: ReportCreate, user: dict = Depends(require_auth)):
    b = _book_or_404(book_id)
    if b.get("status") != market_store.STATUS_LIVE:
        raise HTTPException(404, "作品未上架")
    return market_store.create_report(book_id, user.get("id"), payload.reason)


# ── 管理员审核与处置 ──

@router.get("/admin/moderation/queue")
async def moderation_queue(status: str = market_store.QUEUE_PENDING, limit: int = 50,
                           user: dict = Depends(require_admin)):
    rows = market_store.list_queue(status=status, limit=limit)
    items = []
    for q in rows:
        payload = q.get("payload") or {}
        items.append({
            "id": q["id"], "kind": q["kind"], "book_id": q["book_id"],
            "vol": q.get("vol"), "ch": q.get("ch"), "status": q["status"],
            "submitter_id": q.get("submitter_id"), "submitted_at": q["submitted_at"],
            "title": payload.get("title"), "word_count": payload.get("word_count"),
            "book": (market_store.get_book(q["book_id"]) or {}).get("title"),
        })
    return {"items": items, "total": len(items)}


@router.post("/admin/moderation/{queue_id}/approve")
async def approve_queue(queue_id: str, user: dict = Depends(require_admin)):
    q = market_store.get_queue_item(queue_id)
    if not q:
        raise HTTPException(404, "审核项不存在")
    if q["status"] != market_store.QUEUE_PENDING:
        raise HTTPException(400, "该审核项已处理")
    _apply_queue_item(q, user.get("id"))
    market_store.decide_queue(queue_id, market_store.QUEUE_APPROVED, user.get("id"))
    return {"approved": queue_id, "book_id": q["book_id"]}


@router.post("/admin/moderation/{queue_id}/reject")
async def reject_queue(queue_id: str, payload: ModerationReject, user: dict = Depends(require_admin)):
    q = market_store.get_queue_item(queue_id)
    if not q:
        raise HTTPException(404, "审核项不存在")
    if q["status"] != market_store.QUEUE_PENDING:
        raise HTTPException(400, "该审核项已处理")
    if q["kind"] == "book_create":
        b = market_store.get_book(q["book_id"])
        market_store.update_book_fields(q["book_id"], status=market_store.STATUS_REJECTED,
                                        status_reason=payload.reason, pending_update=0,
                                        updated_at=datetime.utcnow().isoformat())
        market_store._event(q["book_id"], (b or {}).get("status"), market_store.STATUS_REJECTED,
                            user.get("id"), payload.reason)
    elif q["kind"] == "book_relist":
        b = market_store.get_book(q["book_id"])
        market_store.update_book_fields(q["book_id"], status=market_store.STATUS_DOWN,
                                        status_reason=payload.reason, pending_update=0,
                                        updated_at=datetime.utcnow().isoformat())
        market_store._event(q["book_id"], (b or {}).get("status"), market_store.STATUS_DOWN,
                            user.get("id"), payload.reason)
    elif q["kind"] == "chapter_create":
        market_store.set_chapter_status(q["book_id"], int(q.get("vol") or 0),
                                        int(q.get("ch") or 0), market_store.CHAPTER_REJECTED)
    elif q["kind"] == "book_update":
        market_store.update_book_fields(q["book_id"], pending_update=0)
    market_store.decide_queue(queue_id, market_store.QUEUE_REJECTED, user.get("id"), payload.reason)
    return {"rejected": queue_id, "reason": payload.reason}


@router.post("/admin/books/{book_id}/ban")
async def ban_book(book_id: str, payload: BanRequest, user: dict = Depends(require_admin)):
    b = _book_or_404(book_id)
    market_store.update_book_fields(book_id, status=market_store.STATUS_BANNED,
                                    status_reason=payload.reason, pending_update=0,
                                    updated_at=datetime.utcnow().isoformat())
    market_store._event(book_id, b.get("status"), market_store.STATUS_BANNED, user.get("id"), payload.reason)
    return {"book_id": book_id, "status": market_store.STATUS_BANNED}


@router.post("/admin/books/{book_id}/restore")
async def restore_book(book_id: str, user: dict = Depends(require_admin)):
    b = _book_or_404(book_id)
    market_store.update_book_fields(book_id, status=market_store.STATUS_LIVE,
                                    status_reason=None, updated_at=datetime.utcnow().isoformat())
    market_store._event(book_id, b.get("status"), market_store.STATUS_LIVE, user.get("id"), "平台恢复")
    return {"book_id": book_id, "status": market_store.STATUS_LIVE}


@router.get("/admin/reports")
async def list_reports(status: str = "pending", limit: int = 50,
                       user: dict = Depends(require_admin)):
    items = market_store.list_reports(status=status, limit=limit)
    return {"items": items, "total": len(items)}


@router.post("/admin/reports/{report_id}/resolve")
async def resolve_report(report_id: str, payload: ReportDecision,
                         user: dict = Depends(require_admin)):
    r = market_store.decide_report(report_id, "resolved", user.get("id"), payload.note)
    if not r:
        raise HTTPException(404, "举报不存在")
    return r


@router.post("/admin/reports/{report_id}/dismiss")
async def dismiss_report(report_id: str, payload: ReportDecision,
                         user: dict = Depends(require_admin)):
    r = market_store.decide_report(report_id, "dismissed", user.get("id"), payload.note)
    if not r:
        raise HTTPException(404, "举报不存在")
    return r
