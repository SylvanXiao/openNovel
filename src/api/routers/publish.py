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
import os
import uuid

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field

from src.api.deps import require_auth, project_manager
from src.core import platform_store
from src.core.platform_rules import chapter_path
from src.utils.output_cleaner import count_effective_chars
from src.utils.word_stats import strip_chapter_title_line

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
    owner_id: Optional[str] = None    # v1.55：作品归属（作者侧操作校验用）
    stats: Dict[str, Any] = {}     # followers / stars / rating / readers
    updated_at: datetime
    created_at: Optional[datetime] = None   # 入库时间（收藏列表「收藏于」展示）
    chapters: List[ChapterOut] = []


class ReviewCreate(BaseModel):
    content: str = Field(..., min_length=1, max_length=500)
    rating: float = Field(5.0, ge=1.0, le=5.0)


class ReviewUpdate(BaseModel):
    content: str = Field(..., min_length=1, max_length=500)
    rating: float = Field(5.0, ge=1.0, le=5.0)


# ── 存储：platform_store（namespace=books / follows / stars / reviews） ──


def _read_chapter_body(project_id: Optional[str], vol: int, ch: int) -> Optional[str]:
    """读项目内真实章节正文；找不到返回 None（不返回空串，便于区分「没有文件」）。
    路径解析统一走 platform_rules.chapter_path，与预检同源。"""
    if not project_id:
        return None
    path = chapter_path(os.path.join(project_manager.projects_root, project_id), vol, ch)
    if not path:
        return None
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def _books() -> dict:
    return platform_store.list_all(NS_BOOKS)


def _follows() -> dict:
    return platform_store.list_all(NS_FOLLOWS)


def _stars() -> dict:
    return platform_store.list_all(NS_STARS)


def _review_author_name(uid: Optional[str]) -> str:
    """书评作者展示名（不暴露用户 id）。"""
    if not uid:
        return "匿名读者"
    try:
        from src.core.auth import _get_users
        u = _get_users().get(uid)
        return u.username if u else uid[:8]
    except Exception:
        return uid[:8]


def _reviews() -> dict:
    return platform_store.list_all(NS_REVIEWS)


def _ensure_review_ids(book_id: str, revs: List[dict]) -> None:
    """存量书评无 id：按发布时间补稳定 id 并回写，保证删除/修改可定位。"""
    changed = False
    for r in revs:
        if not r.get("id"):
            r["id"] = f"legacy-{r.get('at') or datetime.utcnow().isoformat()}"
            changed = True
    if changed:
        platform_store.put(NS_REVIEWS, book_id, revs)


def _recalc_stats(book_id: str) -> None:
    """删除/修改书评后重算均分与读者数（add_review 亦复用）。"""
    b = platform_store.get(NS_BOOKS, book_id)
    if not b:
        return
    revs = _reviews().get(book_id, [])
    ratings = [r["rating"] for r in revs]
    b["stats"] = dict(b.get("stats") or {})
    b["stats"]["rating"] = round(sum(ratings) / len(ratings), 1) if ratings else 0.0
    b["stats"]["readers"] = len(_follows().get(book_id, [])) + len(revs)
    platform_store.put(NS_BOOKS, book_id, b)


def _demo_id() -> str:
    """真实 demo 账号 id（预置追更/收藏用真实登录用户，登录后列表可见）。"""
    try:
        from src.core.user_store import load_users
        for uid, u in load_users().items():
            if u.get("username") == "demo":
                return uid
    except Exception:
        pass
    return "u-demo"


def _merge_uids(existing, pool):
    """现有（真实操作）∪ 预置池，去重保序。"""
    return list(dict.fromkeys((existing or []) + pool))


def _ensure_owner(book: dict, user: dict) -> None:
    """v1.55 商用安全：作者侧操作归属校验。
    - 书有 owner_id 且非当前用户 → 403（管理员放行）
    - 旧数据无 owner_id → 放行（兼容，种子数据在 _seed 中补齐 owner_id）"""
    owner = book.get("owner_id")
    if owner and user.get("id") != owner and user.get("role") != "admin":
        raise HTTPException(403, "无权操作他人作品")


def _seed():
    """v1.43：市场真实化——6 本样书（不同题材 / 连载状态 / 章节节奏 / 作者），
    追更 / 收藏预置（u-demo + 虚拟读者池 u-r1..u-r5，stats 有量感）；
    bk-xiao（萧远行传奇）接入真实项目 34c603d4 章节正文（第 1 卷 · 第 001 章.md）。"""
    import uuid
    now = datetime.utcnow()
    def days(n):
        from datetime import timedelta
        return now - timedelta(days=n)
    def hours(n):
        from datetime import timedelta
        return now - timedelta(hours=n)
    def ch(book_id, vol, ch, title, published_at, words):
        return ChapterOut(book_id=book_id, vol=vol, ch=ch, title=title,
                          status=ChapterStatus.LIVE, published_at=published_at, word_count=words)
    books = [
        BookOut(id="bk-xiao", project_id="34c603d4", title="萧远行传奇", author="鸽巢信使",
                genre="科幻 · 轻松", tags=["星际", "悬疑", "少年"], intro="鸽巢站小信使卷进一桩跨越八年的星际旧案。",
                status=BookStatus.LIVE, updated_at=hours(3),
                created_at=days(58),
                chapters=[
                    ch("bk-xiao", 1, 1, "启程", hours(3), 2450),
                    ch("bk-xiao", 1, 2, "旧书", days(5), 2630),
                ]),
        BookOut(id="bk-guixu", project_id="bk-guixu-proj", title="归墟行舟", author="听潮生",
                genre="东方玄幻", tags=["仙侠", "舟行", "长生"], intro="以舟为伴，渡尽归墟八千里。",
                status=BookStatus.LIVE, updated_at=days(1),
                created_at=days(43),
                chapters=[ch("bk-guixu", 1, i, t, days(i), 3100 + i * 120)
                          for i, t in enumerate(["雾渡", "钓星", "纸灯笼", "老船工", "夜航", "碑林", "借风", "归墟口"], 1)]),
        BookOut(id="bk-xinghe", project_id="bk-xinghe-proj", title="星河客栈", author="鹿角灯",
                genre="星际种田", tags=["经营", "群像", "完结"], intro="在银河边开一家只收故事的客栈。",
                status=BookStatus.LIVE, updated_at=days(21),
                created_at=days(90),
                chapters=[ch("bk-xinghe", 1, i, t, days(21 + 12 - i), 2800 + i * 90)
                          for i, t in enumerate(["打烊之后", "长夜菜单", "漂流客", "星尘账单", "午夜座", "失物招领", "柜台上的信", "最后一盏灯", "打烊之前", "尾声"], 1)]),
        BookOut(id="bk-mengjing", project_id="bk-mengjing-proj", title="梦境管理局", author="橘子汽水",
                genre="都市异能", tags=["治愈", "单元剧", "梦境"], intro="修梦师登记处：梦里坏掉的东西，都归我们管。",
                status=BookStatus.LIVE, updated_at=hours(9),
                created_at=days(30),
                chapters=[ch("bk-mengjing", 1, i, t, hours(120 - i * 18), 2600 + i * 80)
                          for i, t in enumerate(["一号窗口", "淋雨的电梯", "第七层", "糖果屋", "失眠者"], 1)]),
        BookOut(id="bk-shanhai", project_id="bk-shanhai-proj", title="山海食堂", author="一碗风",
                genre="美食治愈", tags=["美食", "山海经", "日常"], intro="山海经里的异兽，都在这家深夜食堂打过卡。",
                status=BookStatus.LIVE, updated_at=days(2),
                created_at=days(16),
                chapters=[ch("bk-shanhai", 1, i, t, days(6 - i), 2400 + i * 60)
                          for i, t in enumerate(["招牌是赑屃汤", "九尾狐的甜点", "烛阴打烊"], 1)]),
        BookOut(id="bk-baigu", project_id="bk-baigu-proj", title="百骨歌", author="雾中客",
                genre="暗黑奇幻", tags=["志怪", "复仇", "长夜"], intro="人骨为笔，血作墨，写一首百骨长歌。",
                status=BookStatus.LIVE, updated_at=hours(30),
                created_at=days(64),
                chapters=[ch("bk-baigu", 1, i, t, hours(160 - i * 36), 3000 + i * 110)
                          for i, t in enumerate(["第一根骨", "无名坟", "更夫", "灯下客"], 1)]),
    ]
    readers = ["u-demo", "u-r1", "u-r2", "u-r3", "u-r4", "u-r5"]
    demo_owner = _demo_id()
    for b in books:
        b.owner_id = demo_owner  # v1.55：种子作品归属 demo（演示期间可操作；新建作品归属创建者）
    for b in books:
        old = platform_store.get(NS_BOOKS, b.id)
        if b.id == "bk-xiao" and old:
            # 升级旧种子：接入真实项目正文（34c603d4 · 第 001 章.md）与最新章节结构
            old.update(b.model_dump(mode="json"))
            platform_store.put(NS_BOOKS, b.id, old)
            continue
        if not old:
            platform_store.put(NS_BOOKS, b.id, b.model_dump(mode="json"))
        if not platform_store.get(NS_REVIEWS, b.id):
            platform_store.put(NS_REVIEWS, b.id, [])
    # 追更 / 收藏预置（幂等合并：现有真实操作 ∪ 预置池；demo 登录后可见）
    demo = _demo_id()
    pool = [demo, "u-r1", "u-r2", "u-r3", "u-r4", "u-r5"]
    f_plan = {
        "bk-xiao": pool[:4], "bk-guixu": pool[:4], "bk-mengjing": pool[:5],
        "bk-shanhai": pool[:3], "bk-baigu": pool[:2],
    }
    s_plan = {
        "bk-xiao": pool[:4], "bk-xinghe": pool[:5], "bk-mengjing": pool[:3],
        "bk-shanhai": pool[:2], "bk-baigu": pool[:4],
    }
    for bid, want in f_plan.items():
        platform_store.put(NS_FOLLOWS, bid, _merge_uids(_follows().get(bid), want))
    for bid, want in s_plan.items():
        platform_store.put(NS_STARS, bid, _merge_uids(_stars().get(bid), want))
    # 已上架书评预置（仅补种）
    if not _reviews().get("bk-xiao"):
        platform_store.put(NS_REVIEWS, "bk-xiao", [
            {"user": "u-r2", "content": "开篇的雾气和旧书线索埋得很舒服，追了。", "rating": 4.8, "at": days(6).isoformat()},
            {"user": "u-r4", "content": "少年感很足，信使设定有新意。", "rating": 4.5, "at": days(2).isoformat()},
        ])
    if not _reviews().get("bk-xinghe"):
        platform_store.put(NS_REVIEWS, "bk-xinghe", [
            {"user": "u-r3", "content": "完结撒花，最后一盏灯看哭了。", "rating": 5.0, "at": days(14).isoformat()},
        ])


def _aggregate_stats(book_id: str, base: Dict[str, Any]) -> Dict[str, Any]:
    """v1.43：stats 实时聚合——followers / stars / readers / rating 由真实数组计算，
    书卡与详情数字随追更 / 收藏 / 书评实时变化（不再静态）。"""
    follows = _follows().get(book_id, [])
    stars = _stars().get(book_id, [])
    revs = _reviews().get(book_id, [])
    rating = round(sum(r["rating"] for r in revs) / len(revs), 1) if revs else float(base.get("rating") or 0)
    return {
        "followers": len(follows),
        "stars": len(stars),
        "readers": len(follows) + len(revs),
        "rating": rating,
    }


def _latest_live(book: Dict[str, Any]):
    """最新章节（已发布）→ (vol, ch, title, published_at)。"""
    live = [c for c in book.get("chapters", []) if c.get("status") == ChapterStatus.LIVE.value]
    if not live:
        return None
    return max(live, key=lambda c: (c.get("published_at") or "").__str__())


_seed()


@router.post("/publish/books")
async def publish_book(payload: BookCreate, user: dict = Depends(require_auth)):
    """作品上架（先本平台）：状态 审核中 → 已上架（演示直接上架）。
    v1.55：作品归属创建者，author 默认取登录用户名。"""
    import uuid
    from src.core.content_review import review_book
    ok, hits = review_book(payload.title, payload.intro, payload.tags)
    if not ok:
        raise HTTPException(422, f"作品信息未通过内容审核（涉及：{'、'.join(hits)}），请修改后重试")
    bid = f"bk-{uuid.uuid4().hex[:4]}"
    author = payload.author if payload.author and payload.author != "匿名作者" else user.get("username", "匿名作者")
    b = BookOut(id=bid, project_id=payload.project_id, title=payload.title,
                author=author, genre=payload.genre, tags=payload.tags, intro=payload.intro,
                cover=payload.cover, status=BookStatus.LIVE, owner_id=user.get("id"),
                stats={"followers": 0, "stars": 0, "rating": 0, "readers": 0},
                updated_at=datetime.utcnow(), created_at=datetime.utcnow(), chapters=[])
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
    _ensure_owner(b, user)
    b["status"] = BookStatus.DOWN.value
    platform_store.put(NS_BOOKS, book_id, b)
    return b


@router.post("/publish/books/{book_id}/relist")
async def relist(book_id: str, user: dict = Depends(require_auth)):
    """重新上架。"""
    b = platform_store.get(NS_BOOKS, book_id)
    if not b:
        raise HTTPException(404, "作品不存在")
    _ensure_owner(b, user)
    from src.core.content_review import review_book
    ok, hits = review_book(b.get("title", ""), b.get("intro", ""), b.get("tags"))
    if not ok:
        raise HTTPException(422, f"作品信息未通过内容审核（涉及：{'、'.join(hits)}），请修改后重试")
    b["status"] = BookStatus.LIVE.value
    platform_store.put(NS_BOOKS, book_id, b)
    return b


@router.post("/publish/chapters/{book_id}/{vol}/{ch}/withdraw")
async def withdraw_chapter(book_id: str, vol: int, ch: int, user: dict = Depends(require_auth)):
    """章节撤回（仅撤回单章，读者端该章不可读）。"""
    b = platform_store.get(NS_BOOKS, book_id)
    if not b:
        raise HTTPException(404, "作品不存在")
    _ensure_owner(b, user)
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
    _ensure_owner(b, user)
    for c in b.get("chapters", []):
        if c["vol"] == vol and c["ch"] == ch:
            c["status"] = ChapterStatus.LIVE.value
            c["published_at"] = datetime.utcnow().isoformat()
            # 重发时若正文已改，字数跟着正文走，避免目录沿用旧值
            body = _read_chapter_body(b.get("project_id"), vol, ch)
            if body and body.strip():
                c["word_count"] = count_effective_chars(body)
            platform_store.put(NS_BOOKS, book_id, b)
            return c
    raise HTTPException(404, "章节不存在")


class ChapterPublishRequest(BaseModel):
    title: str = ""
    word_count: int = 0
    content: Optional[str] = None  # 章节正文（可选，用于发布时内容审核；不传则读项目文件）


class PrecheckRequest(BaseModel):
    project_id: str
    vol: int
    ch: int
    platform: str = "fanqie"
    title: str = ""
    content: Optional[str] = None
    book_id: Optional[str] = None


@router.post("/publish/precheck")
async def publish_precheck(payload: PrecheckRequest, user: dict = Depends(require_auth)):
    """发布前内部预检：平台字数口径、内置违规词表、标题、序号连续性、重复章。

    结论只代表“本地预检通过”，不覆盖平台专属审核项（词表不含政治敏感词），
    不代表平台审核结果，也不承诺过审。
    """
    import os
    from src.core.platform_rules import check_publish_readiness

    project_dir = os.path.join(project_manager.projects_root, payload.project_id)
    if not os.path.isdir(project_dir):
        raise HTTPException(404, "项目不存在")

    existing = None
    if payload.book_id:
        b = platform_store.get(NS_BOOKS, payload.book_id)
        if b:
            _ensure_owner(b, user)
            existing = b.get("chapters") or []

    return check_publish_readiness(
        project_dir=project_dir,
        vol=payload.vol,
        ch=payload.ch,
        platform=payload.platform,
        title=payload.title,
        content=payload.content,
        existing_chapters=existing,
    )


@router.post("/publish/chapters/{book_id}/{vol}/{ch}/publish")
async def publish_chapter(book_id: str, vol: int, ch: int, payload: ChapterPublishRequest,
                          user: dict = Depends(require_auth)):
    """章节首次发布：把项目章节注册进作品章节列表（已存在则提示走重发）。
    发布前对标题 + 正文做内容审核（正文优先取 payload.content，缺省读项目章节文件）。"""
    b = platform_store.get(NS_BOOKS, book_id)
    if not b:
        raise HTTPException(404, "作品不存在")
    _ensure_owner(b, user)
    for c in b.get("chapters", []):
        if c["vol"] == vol and c["ch"] == ch:
            raise HTTPException(400, "章节已发布，请使用重发")
    # ---- 正文来源：调用方传入优先，缺省读项目章节文件 ----
    from src.core.content_review import review_chapter
    body = payload.content
    if body is None:
        body = _read_chapter_body(b.get("project_id"), vol, ch)
    if not (body or "").strip():
        raise HTTPException(422, f"章节正文为空，无法发布：第 {vol} 卷第 {ch} 章在项目内没有正文内容")
    ok, hits = review_chapter(payload.title, body)
    if not ok:
        raise HTTPException(422, f"章节未通过内容审核（涉及：{'、'.join(hits)}），请修改后重试")
    b.setdefault("chapters", []).append({
        "book_id": book_id, "vol": vol, "ch": ch,
        "title": payload.title or f"第 {ch} 章",
        "status": ChapterStatus.LIVE.value,
        "published_at": datetime.utcnow().isoformat(),
        # 字数由服务端按正文重算（有效字口径），不采信调用方传入值，避免"作者自报"与正文脱节
        "word_count": count_effective_chars(body),
    })
    b["updated_at"] = datetime.utcnow().isoformat()
    platform_store.put(NS_BOOKS, book_id, b)
    return b


class BookUpdate(BaseModel):
    title: Optional[str] = None
    intro: Optional[str] = None
    tags: Optional[List[str]] = None
    genre: Optional[str] = None


@router.put("/publish/books/{book_id}")
async def update_book(book_id: str, payload: BookUpdate, user: dict = Depends(require_auth)):
    """编辑作品信息（标题 / 简介 / 标签 / 分类）。修改后重新审核。"""
    b = platform_store.get(NS_BOOKS, book_id)
    if not b:
        raise HTTPException(404, "作品不存在")
    _ensure_owner(b, user)
    from src.core.content_review import review_book
    new_title = payload.title if payload.title is not None else b.get("title", "")
    new_intro = payload.intro if payload.intro is not None else b.get("intro", "")
    new_tags = payload.tags if payload.tags is not None else b.get("tags", [])
    ok, hits = review_book(new_title, new_intro, new_tags)
    if not ok:
        raise HTTPException(422, f"作品信息未通过内容审核（涉及：{'、'.join(hits)}），请修改后重试")
    if payload.title is not None:
        b["title"] = payload.title
    if payload.intro is not None:
        b["intro"] = payload.intro
    if payload.tags is not None:
        b["tags"] = payload.tags
    if payload.genre is not None:
        b["genre"] = payload.genre
    b["updated_at"] = datetime.utcnow().isoformat()
    platform_store.put(NS_BOOKS, book_id, b)
    return b


# ── 市场侧 ──
@router.get("/publish/my-books")
async def my_books(user: dict = Depends(require_auth)):
    """作者视角的书单：返回当前用户名下**所有**书，包括已下架的。

    作者端不能用 /market/books —— 那个接口只返回已上架的书。一本书下架后，
    作者在发布页就查不到自己这本，界面按「没上架」渲染：章节状态全变「未发布」，
    「上架」按钮也变成新建入口，再点一次就会创建一本空书（真实发生过，库里因此
    多出一本 0 章的同名书）。所以作者端必须有独立的、不过滤 status 的读取入口。"""
    uid = user.get("id")
    items = [b for b in _books().values() if b.get("owner_id") == uid]
    items.sort(key=lambda b: (b.get("created_at") or "").__str__(), reverse=True)
    # 章节字数原先只在发布那一刻按 len(全文) 存进库，之后正文改了也不更新，
    # 于是发布页（3,861）与版本页/工作台（3,845）各显示一个数。这里按当前正文重算，
    # 口径与工作台一致：剔除章节标题行。
    for b in items:
        for c in (b.get("chapters") or []):
            body = _read_chapter_body(b.get("project_id"), c.get("vol"), c.get("ch"))
            if body:
                c["word_count"] = count_effective_chars(strip_chapter_title_line(body))
    return {"items": items, "total": len(items)}


@router.get("/market/books")
async def discover(view: Optional[str] = None, q: Optional[str] = None,
                   page: int = 1, page_size: int = 20,
                   user: dict = Depends(require_auth)):
    """发现 / 追更 / 收藏 三视图；默认仅返回已上架作品。
    v1.55：分页（page/page_size，默认每页 20，返回 total 供前端加载更多）。
    v1.43：stats 实时聚合；追更视图带最新章节与更新时间并按更新倒序（有更新的在前）；
    收藏视图附 created_at（收藏列表展示「收藏于」）。"""
    items = [b for b in _books().values() if b.get("status") == BookStatus.LIVE.value]
    uid = user.get("id")
    if view == "follow":
        items = [b for b in items if uid in _follows().get(b["id"], [])]
        # 追更排序：最新章节更新时间倒序（今天更新 / 最近更新在前）
        def fu(b):
            last = _latest_live(b)
            return (last or {}).get("published_at") or ""
        items.sort(key=fu, reverse=True)
    elif view == "star":
        items = [b for b in items if uid in _stars().get(b["id"], [])]
        items.sort(key=lambda b: (b.get("created_at") or b.get("updated_at") or "").__str__(), reverse=True)
    if q:
        items = [b for b in items if q.lower() in (b["title"] + b["author"] + " ".join(b.get("tags", []))).lower()]
    total = len(items)
    page = max(1, page)
    page_size = max(1, min(100, page_size))
    items = items[(page - 1) * page_size: page * page_size]
    out = []
    for b in items:
        last = _latest_live(b)
        item = dict(b)
        item["stats"] = _aggregate_stats(b["id"], b.get("stats") or {})
        item["last_ch"] = (f"卷{last['vol']} · 第{last['ch']}章" if last else "")
        item["last_ch_title"] = (last.get("title") or "") if last else ""
        item["last_update"] = (last.get("published_at") or "") if last else ""
        out.append(item)
    return {"items": out, "total": total, "page": page, "page_size": page_size}


@router.get("/market/books/{book_id}")
async def book_detail(book_id: str, user: dict = Depends(require_auth)):
    """作品详情（含章节目录 + 我的追更/收藏状态 + 实时聚合统计）。"""
    b = platform_store.get(NS_BOOKS, book_id)
    if not b or b.get("status") == BookStatus.DOWN.value:
        raise HTTPException(404, "作品不存在或已下架")
    uid = user.get("id")
    # 章节字数按当前正文重算：库里存的是发布那一刻的快照，正文改过之后
    # 市场页会显示旧数（第 1 章 3,861），与发布页/工作台的 3,845 对不上。
    for c in (b.get("chapters") or []):
        body = _read_chapter_body(b.get("project_id"), c.get("vol"), c.get("ch"))
        if body:
            c["word_count"] = count_effective_chars(strip_chapter_title_line(body))
    b["stats"] = _aggregate_stats(book_id, b.get("stats") or {})
    revs = _reviews().get(book_id, [])
    _ensure_review_ids(book_id, revs)
    rev_out = []
    for r in revs:
        item = dict(r)
        item.pop("user", None)          # 不向读者暴露用户 id
        item["mine"] = r.get("user") == uid
        item["author"] = _review_author_name(r.get("user"))
        rev_out.append(item)
    return b | {
        "my_follow": uid in _follows().get(book_id, []),
        "my_star": uid in _stars().get(book_id, []),
        "reviews": rev_out,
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
    # 读项目内真实章节正文（与发布同一读取路径，避免"发布找得到、阅读找不到"）
    project_id = b.get("project_id")
    content = _read_chapter_body(project_id, vol, ch)
    placeholder = content is None
    if placeholder:
        content = f"（第 {vol} 卷 · 第 {ch} 章 · {c['title']} 正文占位：项目内章节文件未找到，待创作该章后自动接入）"
    # 字数与正文首行都按当前正文算：库里 word_count 是发布当时的快照，正文改过就对不上
    # （第 1 章显示 3861，详情页/工作台是 3845）；首行的「第一卷 第一章：标题」在阅读页
    # 头部已经显示一次，原样返回会重复出现一次。
    if placeholder:
        words = 0
    else:
        content = strip_chapter_title_line(content)
        words = count_effective_chars(content)
    return {"book_id": book_id, "vol": vol, "ch": ch, "title": c["title"],
            "content": content, "word_count": words}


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
    from src.core.content_review import review_review
    ok, hits = review_review(payload.content)
    if not ok:
        raise HTTPException(422, f"评论未通过内容审核（涉及：{'、'.join(hits)}），请修改后重试")
    revs = _reviews().get(book_id, [])
    rev = {"id": uuid.uuid4().hex[:12], "user": uid, "content": payload.content, "rating": payload.rating,
           "at": datetime.utcnow().isoformat()}
    revs.append(rev)
    platform_store.put(NS_REVIEWS, book_id, revs)
    _recalc_stats(book_id)
    return rev


@router.put("/market/books/{book_id}/reviews/{review_id}")
async def update_review(book_id: str, review_id: str, payload: ReviewUpdate,
                        user: dict = Depends(require_auth)):
    """修改自己的书评（重算均分）。"""
    if not platform_store.get(NS_BOOKS, book_id):
        raise HTTPException(404, "作品不存在")
    uid = user.get("id")
    revs = _reviews().get(book_id, [])
    _ensure_review_ids(book_id, revs)
    target = next((r for r in revs if r.get("id") == review_id), None)
    if not target:
        raise HTTPException(404, "书评不存在")
    if target.get("user") != uid:
        raise HTTPException(403, "只能修改自己的书评")
    from src.core.content_review import review_review
    ok, hits = review_review(payload.content)
    if not ok:
        raise HTTPException(422, f"评论未通过内容审核（涉及：{'、'.join(hits)}），请修改后重试")
    target["content"] = payload.content
    target["rating"] = payload.rating
    target["updated_at"] = datetime.utcnow().isoformat()
    platform_store.put(NS_REVIEWS, book_id, revs)
    _recalc_stats(book_id)
    return target


@router.delete("/market/books/{book_id}/reviews/{review_id}")
async def delete_review(book_id: str, review_id: str, user: dict = Depends(require_auth)):
    """删除自己的书评（重算均分）。"""
    if not platform_store.get(NS_BOOKS, book_id):
        raise HTTPException(404, "作品不存在")
    uid = user.get("id")
    revs = _reviews().get(book_id, [])
    _ensure_review_ids(book_id, revs)
    target = next((r for r in revs if r.get("id") == review_id), None)
    if not target:
        raise HTTPException(404, "书评不存在")
    if target.get("user") != uid:
        raise HTTPException(403, "只能删除自己的书评")
    revs.remove(target)
    platform_store.put(NS_REVIEWS, book_id, revs)
    _recalc_stats(book_id)
    return {"deleted": review_id}
