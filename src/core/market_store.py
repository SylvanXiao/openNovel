# -*- coding: utf-8 -*-
"""小说市场持久层：发布快照、状态机与审核队列。

设计要点：
- 市场只读数据库内的不可变章节快照，绝不读作者项目目录；
- books 保存当前公开书目，待审内容进 moderation_queue，审核通过后才覆盖快照；
- 追更、收藏、书评、统计、举报各自独立表，列表页不聚合正文字段；
- 兼容 SQLite 与 PostgreSQL，SQL 统一使用 ? 占位符，由 src.core.db 转译。
"""
from __future__ import annotations

import hashlib
import json
import os
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

from src.core import db, platform_store
from src.core.platform_rules import chapter_path
from src.utils.output_cleaner import count_effective_chars
from src.utils.word_stats import strip_chapter_title_line

STATUS_DRAFT = "未上架"
STATUS_REVIEW = "审核中"
STATUS_LIVE = "已上架"
STATUS_DOWN = "已下架"
STATUS_REJECTED = "已驳回"
STATUS_BANNED = "违规下架"

CHAPTER_DRAFT = "未发布"
CHAPTER_REVIEW = "审核中"
CHAPTER_LIVE = "已发布"
CHAPTER_WITHDRAWN = "已撤回"
CHAPTER_REJECTED = "已驳回"

QUEUE_PENDING = "pending"
QUEUE_APPROVED = "approved"
QUEUE_REJECTED = "rejected"
QUEUE_AUTO = "auto_approved"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS books (
    id TEXT PRIMARY KEY,
    owner_id TEXT,
    project_id TEXT,
    title TEXT NOT NULL,
    author TEXT NOT NULL,
    genre TEXT,
    tags TEXT,
    intro TEXT,
    cover_url TEXT,
    status TEXT NOT NULL,
    status_reason TEXT,
    published_at TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    pending_update INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_books_status_published ON books(status, published_at DESC);
CREATE INDEX IF NOT EXISTS idx_books_owner ON books(owner_id);

CREATE TABLE IF NOT EXISTS book_chapters (
    book_id TEXT NOT NULL,
    vol INTEGER NOT NULL,
    ch INTEGER NOT NULL,
    title TEXT NOT NULL,
    content TEXT NOT NULL,
    content_ref TEXT,
    content_hash TEXT,
    snapshot_version INTEGER NOT NULL DEFAULT 1,
    word_count INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL,
    published_at TEXT,
    snapshot_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (book_id, vol, ch)
);

CREATE TABLE IF NOT EXISTS book_stats (
    book_id TEXT PRIMARY KEY,
    views INTEGER NOT NULL DEFAULT 0,
    favorites INTEGER NOT NULL DEFAULT 0,
    follows INTEGER NOT NULL DEFAULT 0,
    rating_sum REAL NOT NULL DEFAULT 0,
    rating_count INTEGER NOT NULL DEFAULT 0,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS book_follows (
    book_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (book_id, user_id)
);

CREATE TABLE IF NOT EXISTS book_stars (
    book_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (book_id, user_id)
);

CREATE TABLE IF NOT EXISTS book_reviews (
    id TEXT PRIMARY KEY,
    book_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    content TEXT NOT NULL,
    rating REAL NOT NULL,
    status TEXT NOT NULL DEFAULT 'visible',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_book_reviews_book ON book_reviews(book_id, created_at DESC);

CREATE TABLE IF NOT EXISTS moderation_queue (
    id TEXT PRIMARY KEY,
    kind TEXT NOT NULL,
    book_id TEXT NOT NULL,
    vol INTEGER,
    ch INTEGER,
    submitter_id TEXT,
    payload TEXT NOT NULL,
    status TEXT NOT NULL,
    submitted_at TEXT NOT NULL,
    reviewer_id TEXT,
    reason TEXT,
    decided_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_moderation_status ON moderation_queue(status, submitted_at);

CREATE TABLE IF NOT EXISTS book_status_events (
    id TEXT PRIMARY KEY,
    book_id TEXT NOT NULL,
    from_status TEXT,
    to_status TEXT NOT NULL,
    actor_id TEXT,
    reason TEXT,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_book_events_book ON book_status_events(book_id, created_at);

CREATE TABLE IF NOT EXISTS reports (
    id TEXT PRIMARY KEY,
    book_id TEXT NOT NULL,
    reporter_id TEXT,
    reason TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',
    created_at TEXT NOT NULL,
    decided_at TEXT,
    reviewer_id TEXT,
    decision_note TEXT
);
CREATE INDEX IF NOT EXISTS idx_reports_status ON reports(status, created_at);
"""

_schema_ready = False


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False)


def _loads(value: Any, default: Any) -> Any:
    if value is None or value == "":
        return default
    if isinstance(value, (list, dict)):
        return value
    try:
        return json.loads(value)
    except (TypeError, json.JSONDecodeError):
        return default


def init_db() -> None:
    global _schema_ready
    if _schema_ready:
        return
    db.script(_SCHEMA)
    _schema_ready = True


def _ensure() -> None:
    if not _schema_ready:
        init_db()


def _event(book_id: str, from_status: Optional[str], to_status: str,
           actor_id: Optional[str], reason: Optional[str] = None) -> None:
    db.insert_ignore(
        "book_status_events",
        ["id", "book_id", "from_status", "to_status", "actor_id", "reason", "created_at"],
        (uuid.uuid4().hex[:12], book_id, from_status, to_status, actor_id, reason, _now()),
        conflict_columns=["id"],
    )


# ── 书籍 ──

_BOOK_COLS = [
    "id", "owner_id", "project_id", "title", "author", "genre", "tags", "intro",
    "cover_url", "status", "status_reason", "published_at", "created_at",
    "updated_at", "pending_update",
]


def _book_row(row: Any) -> Dict[str, Any]:
    return {
        "id": row[0], "owner_id": row[1], "project_id": row[2], "title": row[3],
        "author": row[4], "genre": row[5], "tags": _loads(row[6], []), "intro": row[7],
        "cover": row[8], "status": row[9], "status_reason": row[10],
        "published_at": row[11], "created_at": row[12], "updated_at": row[13],
        "pending_update": bool(row[14]),
    }


_BOOK_SELECT = (
    "SELECT id, owner_id, project_id, title, author, genre, tags, intro, cover_url, "
    "status, status_reason, published_at, created_at, updated_at, pending_update FROM books "
)


def upsert_book(book: Dict[str, Any]) -> None:
    _ensure()
    db.upsert(
        "books",
        _BOOK_COLS,
        (
            book["id"], book.get("owner_id"), book.get("project_id"), book["title"],
            book.get("author") or "匿名作者", book.get("genre") or "", _json(book.get("tags") or []),
            book.get("intro") or "", book.get("cover"), book.get("status") or STATUS_DRAFT,
            book.get("status_reason"), book.get("published_at"), book["created_at"],
            book["updated_at"], 1 if book.get("pending_update") else 0,
        ),
        conflict_columns=["id"],
        update_columns=_BOOK_COLS,
    )


def get_book(book_id: str) -> Optional[Dict[str, Any]]:
    _ensure()
    row = db.fetchone(_BOOK_SELECT + "WHERE id = ?", (book_id,))
    return _book_row(row) if row else None


def update_book_fields(book_id: str, **fields: Any) -> None:
    _ensure()
    allowed = {"owner_id", "project_id", "title", "author", "genre", "tags", "intro",
               "cover_url", "status", "status_reason", "published_at", "updated_at",
               "pending_update"}
    pairs = [(k, v) for k, v in fields.items() if k in allowed]
    if not pairs:
        return
    if "tags" in fields:
        fields["tags"] = _json(fields["tags"] or [])
    sql = "UPDATE books SET " + ", ".join(f"{k}=?" for k, _ in pairs) + " WHERE id=?"
    values = [(_json(v) if k == "tags" else v) for k, v in pairs] + [book_id]
    db.execute(sql, tuple(values))


def list_books(status: Optional[str] = None, owner_id: Optional[str] = None,
               q: Optional[str] = None, page: int = 1, page_size: int = 20,
               cursor: Optional[str] = None) -> Dict[str, Any]:
    _ensure()
    where: List[str] = []
    params: List[Any] = []
    order = "created_at DESC, id DESC"
    if status:
        where.append("status = ?")
        params.append(status)
    if owner_id:
        where.append("owner_id = ?")
        params.append(owner_id)
    if q:
        where.append("(LOWER(title) LIKE ? OR LOWER(author) LIKE ? OR LOWER(intro) LIKE ?)")
        like = f"%{q.lower()}%"
        params.extend([like, like, like])
    if status == STATUS_LIVE:
        order = "published_at DESC, id DESC"
    count_where = list(where)
    count_params = list(params)
    if cursor:
        try:
            ts, bid = cursor.split("|", 1)
        except ValueError:
            ts, bid = "", ""
        if ts and bid:
            where.append("(published_at < ? OR (published_at = ? AND id < ?))")
            params.extend([ts, ts, bid])
    page = max(1, page)
    page_size = max(1, min(100, page_size))
    base = _BOOK_SELECT + ("WHERE " + " AND ".join(where) + " " if where else "")
    total_row = db.fetchone(
        "SELECT COUNT(*) FROM books " + ("WHERE " + " AND ".join(count_where) if count_where else ""),
        tuple(count_params),
    )
    rows = db.fetchall(base + f"ORDER BY {order} LIMIT ? OFFSET ?",
                       tuple(params + [page_size, (page - 1) * page_size]))
    items = [_book_row(r) for r in rows]
    next_cursor = ""
    if len(items) == page_size and items:
        next_cursor = f"{items[-1].get('published_at') or items[-1]['created_at']}|{items[-1]['id']}"
    return {"items": items, "total": int(total_row[0] if total_row else 0),
            "page": page, "page_size": page_size, "next_cursor": next_cursor}


# ── 章节快照 ──

_CHAPTER_COLS = [
    "book_id", "vol", "ch", "title", "content", "content_ref", "content_hash",
    "snapshot_version", "word_count", "status", "published_at", "snapshot_at", "updated_at",
]


def _chapter_row(row: Any, include_content: bool = True) -> Dict[str, Any]:
    item = {
        "book_id": row[0], "vol": row[1], "ch": row[2], "title": row[3],
        "content_ref": row[5], "content_hash": row[6], "snapshot_version": row[7],
        "word_count": row[8], "status": row[9], "published_at": row[10],
        "snapshot_at": row[11], "updated_at": row[12],
    }
    if include_content:
        item["content"] = row[4]
    return item


def chapters_for(book_id: str, include_content: bool = False) -> List[Dict[str, Any]]:
    _ensure()
    rows = db.fetchall(
        "SELECT book_id, vol, ch, title, content, content_ref, content_hash, "
        "snapshot_version, word_count, status, published_at, snapshot_at, updated_at "
        "FROM book_chapters WHERE book_id=? ORDER BY vol, ch", (book_id,)
    )
    return [_chapter_row(r, include_content) for r in rows]


def get_chapter(book_id: str, vol: int, ch: int, include_content: bool = True) -> Optional[Dict[str, Any]]:
    _ensure()
    row = db.fetchone(
        "SELECT book_id, vol, ch, title, content, content_ref, content_hash, "
        "snapshot_version, word_count, status, published_at, snapshot_at, updated_at "
        "FROM book_chapters WHERE book_id=? AND vol=? AND ch=?", (book_id, vol, ch)
    )
    return _chapter_row(row, include_content) if row else None


def put_chapter(book_id: str, vol: int, ch: int, title: str, content: str,
                status: str = CHAPTER_LIVE, published_at: Optional[str] = None) -> Dict[str, Any]:
    _ensure()
    now = _now()
    current = get_chapter(book_id, vol, ch, include_content=False)
    version = (current["snapshot_version"] + 1) if current else 1
    body_hash = hashlib.sha256(content.encode("utf-8")).hexdigest()
    content_ref = f"snapshot:{book_id}:{vol}:{ch}:{version}"
    words = count_effective_chars(strip_chapter_title_line(content))
    db.upsert(
        "book_chapters",
        _CHAPTER_COLS,
        (book_id, vol, ch, title, content, content_ref, body_hash, version, words,
         status, published_at or now, now, now),
        conflict_columns=["book_id", "vol", "ch"],
        update_columns=_CHAPTER_COLS,
    )
    return get_chapter(book_id, vol, ch) or {}


def set_chapter_status(book_id: str, vol: int, ch: int, status: str) -> Optional[Dict[str, Any]]:
    _ensure()
    db.execute(
        "UPDATE book_chapters SET status=?, updated_at=? WHERE book_id=? AND vol=? AND ch=?",
        (status, _now(), book_id, vol, ch),
    )
    return get_chapter(book_id, vol, ch)


# ── 统计 / 互动 ──

def _ensure_stats(book_id: str) -> None:
    db.insert_ignore(
        "book_stats", ["book_id", "views", "favorites", "follows", "rating_sum",
                       "rating_count", "updated_at"],
        (book_id, 0, 0, 0, 0, 0, _now()), conflict_columns=["book_id"],
    )


def get_stats(book_id: str) -> Dict[str, Any]:
    _ensure()
    _ensure_stats(book_id)
    row = db.fetchone(
        "SELECT views, favorites, follows, rating_sum, rating_count FROM book_stats WHERE book_id=?",
        (book_id,),
    )
    if not row:
        return {"views": 0, "favorites": 0, "follows": 0, "readers": 0, "rating": 0.0}
    rating = round(row[3] / row[4], 1) if row[4] else 0.0
    return {"views": row[0], "favorites": row[1], "follows": row[2],
            "readers": row[2] + row[4], "rating": rating,
            "rating_count": row[4]}


def increment_view(book_id: str) -> None:
    _ensure()
    _ensure_stats(book_id)
    db.execute("UPDATE book_stats SET views=views+1, updated_at=? WHERE book_id=?",
               (_now(), book_id))


def set_follow(book_id: str, user_id: str, on: bool) -> None:
    _ensure()
    _ensure_stats(book_id)
    if on:
        db.insert_ignore("book_follows", ["book_id", "user_id", "created_at"],
                         (book_id, user_id, _now()), conflict_columns=["book_id", "user_id"])
    else:
        db.execute("DELETE FROM book_follows WHERE book_id=? AND user_id=?", (book_id, user_id))
    count = db.fetchone("SELECT COUNT(*) FROM book_follows WHERE book_id=?", (book_id,))
    follows = int(count[0] if count else 0)
    db.execute("UPDATE book_stats SET follows=?, updated_at=? WHERE book_id=?",
               (follows, _now(), book_id))


def set_star(book_id: str, user_id: str, on: bool) -> None:
    _ensure()
    _ensure_stats(book_id)
    if on:
        db.insert_ignore("book_stars", ["book_id", "user_id", "created_at"],
                         (book_id, user_id, _now()), conflict_columns=["book_id", "user_id"])
    else:
        db.execute("DELETE FROM book_stars WHERE book_id=? AND user_id=?", (book_id, user_id))
    count = db.fetchone("SELECT COUNT(*) FROM book_stars WHERE book_id=?", (book_id,))
    db.execute("UPDATE book_stats SET favorites=?, updated_at=? WHERE book_id=?",
               (int(count[0] if count else 0), _now(), book_id))


def is_following(book_id: str, user_id: Optional[str]) -> bool:
    if not user_id:
        return False
    return db.fetchone("SELECT 1 FROM book_follows WHERE book_id=? AND user_id=?",
                       (book_id, user_id)) is not None


def is_starred(book_id: str, user_id: Optional[str]) -> bool:
    if not user_id:
        return False
    return db.fetchone("SELECT 1 FROM book_stars WHERE book_id=? AND user_id=?",
                       (book_id, user_id)) is not None


# ── 书评 ──

def list_reviews(book_id: str) -> List[Dict[str, Any]]:
    _ensure()
    rows = db.fetchall(
        "SELECT id, book_id, user_id, content, rating, status, created_at, updated_at "
        "FROM book_reviews WHERE book_id=? AND status='visible' ORDER BY created_at DESC",
        (book_id,),
    )
    return [{"id": r[0], "user": r[2], "content": r[3], "rating": r[4], "status": r[5],
             "at": r[6], "updated_at": r[7]} for r in rows]


def get_review(book_id: str, review_id: str) -> Optional[Dict[str, Any]]:
    _ensure()
    row = db.fetchone(
        "SELECT id, book_id, user_id, content, rating, status, created_at, updated_at "
        "FROM book_reviews WHERE book_id=? AND id=?", (book_id, review_id)
    )
    if not row:
        return None
    return {"id": row[0], "user": row[2], "content": row[3], "rating": row[4],
            "status": row[5], "at": row[6], "updated_at": row[7]}


def add_review(book_id: str, user_id: str, content: str, rating: float) -> Dict[str, Any]:
    _ensure()
    rid = uuid.uuid4().hex[:12]
    now = _now()
    db.insert_ignore(
        "book_reviews", ["id", "book_id", "user_id", "content", "rating", "status",
                         "created_at", "updated_at"],
        (rid, book_id, user_id, content, rating, "visible", now, now), conflict_columns=["id"],
    )
    _recalc_rating(book_id)
    return get_review(book_id, rid) or {}


def update_review(book_id: str, review_id: str, content: str, rating: float) -> None:
    db.execute(
        "UPDATE book_reviews SET content=?, rating=?, updated_at=? WHERE book_id=? AND id=?",
        (content, rating, _now(), book_id, review_id),
    )
    _recalc_rating(book_id)


def delete_review(book_id: str, review_id: str) -> None:
    db.execute("DELETE FROM book_reviews WHERE book_id=? AND id=?", (book_id, review_id))
    _recalc_rating(book_id)


def _recalc_rating(book_id: str) -> None:
    _ensure_stats(book_id)
    row = db.fetchone(
        "SELECT COUNT(*), COALESCE(SUM(rating),0) FROM book_reviews "
        "WHERE book_id=? AND status='visible'", (book_id,)
    )
    count = int(row[0] if row else 0)
    total = float(row[1] if row else 0)
    db.execute(
        "UPDATE book_stats SET rating_count=?, rating_sum=?, updated_at=? WHERE book_id=?",
        (count, total, _now(), book_id),
    )

# ── 审核队列 ──

def enqueue(kind: str, book_id: str, payload: Dict[str, Any], submitter_id: Optional[str],
            vol: Optional[int] = None, ch: Optional[int] = None, status: str = QUEUE_PENDING) -> Dict[str, Any]:
    _ensure()
    qid = uuid.uuid4().hex[:12]
    now = _now()
    db.insert_ignore(
        "moderation_queue",
        ["id", "kind", "book_id", "vol", "ch", "submitter_id", "payload", "status",
         "submitted_at", "reviewer_id", "reason", "decided_at"],
        (qid, kind, book_id, vol, ch, submitter_id, _json(payload), status, now,
         None, None, now if status != QUEUE_PENDING else None),
        conflict_columns=["id"],
    )
    return get_queue_item(qid) or {}


def get_queue_item(qid: str) -> Optional[Dict[str, Any]]:
    _ensure()
    row = db.fetchone(
        "SELECT id, kind, book_id, vol, ch, submitter_id, payload, status, submitted_at, "
        "reviewer_id, reason, decided_at FROM moderation_queue WHERE id=?", (qid,)
    )
    if not row:
        return None
    return {"id": row[0], "kind": row[1], "book_id": row[2], "vol": row[3], "ch": row[4],
            "submitter_id": row[5], "payload": _loads(row[6], {}), "status": row[7],
            "submitted_at": row[8], "reviewer_id": row[9], "reason": row[10],
            "decided_at": row[11]}


def list_queue(status: str = QUEUE_PENDING, limit: int = 50) -> List[Dict[str, Any]]:
    _ensure()
    rows = db.fetchall(
        "SELECT id FROM moderation_queue WHERE status=? ORDER BY submitted_at ASC LIMIT ?",
        (status, max(1, min(200, limit))),
    )
    return [get_queue_item(r[0]) or {} for r in rows]


def decide_queue(qid: str, decision: str, reviewer_id: Optional[str],
                 reason: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """写入审核决定并返回队列项；内容应用由调用方在同一流程完成。"""
    _ensure()
    db.execute(
        "UPDATE moderation_queue SET status=?, reviewer_id=?, reason=?, decided_at=? WHERE id=?",
        (decision, reviewer_id, reason, _now(), qid),
    )
    return get_queue_item(qid)


# ── 举报 ──

def create_report(book_id: str, reporter_id: str, reason: str) -> Dict[str, Any]:
    _ensure()
    rid = uuid.uuid4().hex[:12]
    now = _now()
    db.insert_ignore("reports",
                     ["id", "book_id", "reporter_id", "reason", "status", "created_at",
                      "decided_at", "reviewer_id", "decision_note"],
                     (rid, book_id, reporter_id, reason, "pending", now, None, None, None),
                     conflict_columns=["id"])
    return get_report(rid) or {}


def get_report(rid: str) -> Optional[Dict[str, Any]]:
    _ensure()
    row = db.fetchone(
        "SELECT id, book_id, reporter_id, reason, status, created_at, decided_at, "
        "reviewer_id, decision_note FROM reports WHERE id=?", (rid,)
    )
    if not row:
        return None
    return {"id": row[0], "book_id": row[1], "reporter_id": row[2], "reason": row[3],
            "status": row[4], "created_at": row[5], "decided_at": row[6],
            "reviewer_id": row[7], "decision_note": row[8]}


def list_reports(status: str = "pending", limit: int = 50) -> List[Dict[str, Any]]:
    _ensure()
    rows = db.fetchall(
        "SELECT id FROM reports WHERE status=? ORDER BY created_at ASC LIMIT ?",
        (status, max(1, min(200, limit))),
    )
    return [get_report(r[0]) or {} for r in rows]


def decide_report(rid: str, status: str, reviewer_id: Optional[str], note: Optional[str]) -> Optional[Dict[str, Any]]:
    db.execute("UPDATE reports SET status=?, reviewer_id=?, decision_note=?, decided_at=? WHERE id=?",
               (status, reviewer_id, note, _now(), rid))
    return get_report(rid)


# ── 迁移与序列化 ──

def serialize_book(book: Dict[str, Any], include_chapters: bool = True) -> Dict[str, Any]:
    item = dict(book)
    item["stats"] = get_stats(book["id"])
    chapters = chapters_for(book["id"]) if include_chapters else []
    item["chapters"] = [
        {"book_id": c["book_id"], "vol": c["vol"], "ch": c["ch"], "title": c["title"],
         "status": c["status"], "published_at": c["published_at"], "word_count": c["word_count"],
         "snapshot_version": c["snapshot_version"], "updated_at": c["updated_at"]}
        for c in chapters
    ]
    live = [c for c in item["chapters"] if c["status"] == CHAPTER_LIVE]
    last = max(live, key=lambda c: (c.get("published_at") or "")) if live else None
    item["last_ch"] = f"卷{last['vol']} · 第{last['ch']}章" if last else ""
    item["last_ch_title"] = last.get("title") or "" if last else ""
    item["last_update"] = (last.get("published_at") or "") if last else ""
    return item


def _read_project_body(project_id: Optional[str], vol: int, ch: int) -> Optional[str]:
    if not project_id:
        return None
    root = os.getenv("OPENNOVEL_PROJECTS_DIR") or os.path.join(
        os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "projects"
    )
    path = chapter_path(os.path.join(root, project_id), vol, ch)
    if not path:
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            return f.read()
    except OSError:
        return None


def migrate_from_platform_kv() -> int:
    """把旧 platform_kv 市场数据搬进规范化表，幂等；不删除旧数据。"""
    _ensure()
    moved = 0
    legacy_books = platform_store.list_all("books")
    legacy_follows = platform_store.list_all("follows")
    legacy_stars = platform_store.list_all("stars")
    legacy_reviews = platform_store.list_all("reviews")
    for bid, b in legacy_books.items():
        if not isinstance(b, dict):
            continue
        now = _now()
        existing = get_book(bid)
        if not existing:
            status = b.get("status") or STATUS_DRAFT
            if status not in (STATUS_DRAFT, STATUS_REVIEW, STATUS_LIVE, STATUS_DOWN,
                              STATUS_REJECTED, STATUS_BANNED):
                status = STATUS_DOWN
            upsert_book({
                "id": bid,
                "owner_id": b.get("owner_id"),
                "project_id": b.get("project_id"),
                "title": b.get("title") or "未命名作品",
                "author": b.get("author") or "匿名作者",
                "genre": b.get("genre") or "",
                "tags": b.get("tags") or [],
                "intro": b.get("intro") or "",
                "cover": b.get("cover"),
                "status": status,
                "status_reason": None,
                "published_at": b.get("created_at") if status == STATUS_LIVE else None,
                "created_at": b.get("created_at") or now,
                "updated_at": b.get("updated_at") or now,
                "pending_update": False,
            })
        if not chapters_for(bid):
            for c in (b.get("chapters") or []):
                vol = int(c.get("vol") or 0)
                ch = int(c.get("ch") or 0)
                if not vol or not ch:
                    continue
                body = _read_project_body(b.get("project_id"), vol, ch)
                if body and body.strip():
                    body = strip_chapter_title_line(body)
                else:
                    body = (f"（第 {vol} 卷 · 第 {ch} 章 · {c.get('title') or ''} 正文占位："
                            "迁移时项目内章节文件未找到）")
                put_chapter(bid, vol, ch, c.get("title") or f"第 {ch} 章", body,
                            status=c.get("status") or CHAPTER_LIVE,
                            published_at=c.get("published_at") or now)
        for uid in (legacy_follows.get(bid) or []):
            if uid:
                db.insert_ignore("book_follows", ["book_id", "user_id", "created_at"],
                                 (bid, uid, now), conflict_columns=["book_id", "user_id"])
        for uid in (legacy_stars.get(bid) or []):
            if uid:
                db.insert_ignore("book_stars", ["book_id", "user_id", "created_at"],
                                 (bid, uid, now), conflict_columns=["book_id", "user_id"])
        for r in (legacy_reviews.get(bid) or []):
            if not isinstance(r, dict):
                continue
            rid = r.get("id") or f"legacy-{uuid.uuid4().hex[:8]}"
            db.insert_ignore(
                "book_reviews",
                ["id", "book_id", "user_id", "content", "rating", "status", "created_at", "updated_at"],
                (rid, bid, r.get("user") or "legacy", r.get("content") or "",
                 float(r.get("rating") or 0), "visible", r.get("at") or now, now),
                conflict_columns=["id"],
            )
        _ensure_stats(bid)
        follow_count = db.fetchone("SELECT COUNT(*) FROM book_follows WHERE book_id=?", (bid,))
        star_count = db.fetchone("SELECT COUNT(*) FROM book_stars WHERE book_id=?", (bid,))
        rev = db.fetchone("SELECT COUNT(*), COALESCE(SUM(rating),0) FROM book_reviews WHERE book_id=?", (bid,))
        db.execute(
            "UPDATE book_stats SET follows=?, favorites=?, rating_count=?, rating_sum=?, "
            "updated_at=? WHERE book_id=?",
            (int(follow_count[0] if follow_count else 0), int(star_count[0] if star_count else 0),
             int(rev[0] if rev else 0), float(rev[1] if rev else 0), now, bid),
        )
        moved += 1
    return moved
