# -*- coding: utf-8 -*-
"""
角色追踪路由
统计章节中角色出场情况，生成角色出场报告
"""
import os
import re
import logging
from typing import Optional, List, Dict

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel

from src.api.deps import project_manager, _validate_project_id, require_auth, get_truth_manager
from src.core.character_tracker import CharacterTracker

router = APIRouter(tags=["角色追踪"])

logger = logging.getLogger(__name__)

# 初始化追踪器
tracker = CharacterTracker()


def _load_project_characters(project_dir: str) -> List[str]:
    """从项目中加载角色列表"""
    characters = []
    
    # 从角色档案目录读取
    chars_dir = os.path.join(project_dir, "创作资料", "角色档案")
    if os.path.exists(chars_dir):
        for filename in os.listdir(chars_dir):
            if filename.endswith('.md'):
                name = filename.replace('.md', '')
                # 清理前缀
                for prefix in ['主角-', '女主-', '反派-', '配角-']:
                    if name.startswith(prefix):
                        name = name[len(prefix):]
                        break
                characters.append(name)
    
    # 从设定库/角色.md读取
    if not characters:
        role_file = os.path.join(project_dir, "设定库", "角色.md")
        if os.path.exists(role_file):
            # 简单提取名字（## 开头的行）
            with open(role_file, 'r', encoding='utf-8') as f:
                content = f.read()
            for line in content.split('\n'):
                if line.startswith('## '):
                    name = line.lstrip('#').strip()
                    if name and len(name) < 10:
                        characters.append(name)
    
    return characters


@router.post("/projects/{project_id}/characters/track")
async def track_characters(project_id: str, 
                            content: Optional[str] = None,
                            volume: Optional[int] = None,
                            chapter: Optional[int] = None,
                            custom_characters: Optional[List[str]] = None,
                            user: dict = Depends(require_auth)):
    """
    追踪章节中的角色出场
    
    可以：
    1. 传入content直接统计
    2. 指定volume+chapter读取章节文件统计
    3. 自动从项目加载角色列表
    """
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")
    
    # 获取章节内容
    text = content or ""
    if not text and volume and chapter:
        # 从文件读取
        chapter_file = None
        volume_dir = os.path.join(project_dir, "章节", f"卷{volume}")
        if os.path.exists(volume_dir):
            for filename in os.listdir(volume_dir):
                if filename.endswith('.md'):
                    match = re.match(rf'第{chapter:03d}章', filename)
                    if match:
                        chapter_file = os.path.join(volume_dir, filename)
                        break
        
        if chapter_file:
            with open(chapter_file, 'r', encoding='utf-8') as f:
                text = f.read()
    
    if not text.strip():
        raise HTTPException(status_code=400, detail="章节内容为空")
    
    # 获取角色列表
    characters = custom_characters or _load_project_characters(project_dir)
    if not characters:
        characters = ["主角"]  # 兜底
    
    # 统计
    result = tracker.track(text, characters)
    
    # 生成报告
    total_appearances = sum(r['count'] for r in result)
    main_characters = [r for r in result if r['count'] > 0]
    
    return {
        "success": True,
        "text_length": len(text),
        "total_characters": len(characters),
        "characters_appeared": len(main_characters),
        "total_appearances": total_appearances,
        "appearances": result,
        "volume": volume,
        "chapter": chapter,
    }


@router.get("/projects/{project_id}/characters/stats")
async def get_character_stats(project_id: str, user: dict = Depends(require_auth)):
    """
    获取项目整体角色出场统计
    统计所有章节中各角色的出场次数
    """
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")
    
    characters = _load_project_characters(project_dir)
    if not characters:
        return {
            "success": True,
            "characters": [],
            "message": "项目中暂无角色档案",
        }
    
    # 统计所有章节
    char_stats = {char: {"count": 0, "chapters": []} for char in characters}
    
    chapters_dir = os.path.join(project_dir, "章节")
    if os.path.exists(chapters_dir):
        for vol_name in os.listdir(chapters_dir):
            vol_path = os.path.join(chapters_dir, vol_name)
            if not os.path.isdir(vol_path):
                continue
            
            for chap_file in os.listdir(vol_path):
                if not chap_file.endswith('.md'):
                    continue
                
                chap_path = os.path.join(vol_path, chap_file)
                with open(chap_path, 'r', encoding='utf-8') as f:
                    content = f.read()
                
                # 统计每个角色在本章的出场
                for char in characters:
                    count = content.count(char)
                    if count > 0:
                        char_stats[char]["count"] += count
                        char_stats[char]["chapters"].append(f"{vol_name}/{chap_file}")
    
    # 转换为列表并排序
    result = []
    for char, stats in char_stats.items():
        result.append({
            "name": char,
            "total_appearances": stats["count"],
            "chapters_appeared": len(stats["chapters"]),
            "chapters": stats["chapters"][:10],  # 最多显示10个
        })
    
    result.sort(key=lambda x: x["total_appearances"], reverse=True)
    
    return {
        "success": True,
        "total_characters": len(characters),
        "stats": result,
    }


# ==================== R6：未揭示姓名的关键角色 ====================

class CharacterRegisterRequest(BaseModel):
    """登记一个"还没在书里揭晓姓名"的关键角色"""
    name: str
    kind: str = "未命名"          # 也可传 "职务" / "反派" 等
    aliases: List[str] = []       # 正文里的其他叫法，一并映射到 name


@router.get("/projects/{project_id}/characters/unregistered")
async def list_unregistered_characters(project_id: str, recent: int = 5, min_chapters: int = 1,
                                       user: dict = Depends(require_auth)):
    """列出"模型认定是角色、但被泛称规则挡在角色表外"的名字。

    信号源不是正则猜词，而是章节摘要里的 characters_appeared 与角色表做差集：
    摘要说它出场了、角色表却没有它，就是被 ^灰袍 / ^黑袍 这类规则误杀的关键角色。
    """
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")

    tm = get_truth_manager(project_id)
    registered = set(tm.world_state.characters.keys())
    summaries = sorted(tm.chapter_summaries, key=lambda s: (s.volume, s.chapter))[-max(1, recent):]

    appeared: Dict[str, int] = {}
    for s in summaries:
        for n in s.characters_appeared or []:
            if not isinstance(n, str) or not n.strip():
                continue
            appeared[n.strip()] = appeared.get(n.strip(), 0) + 1

    # 正文里真实出现的次数，用来区分"只是被摘要提到"和"确实反复出场"
    def _bare_name(raw: str) -> str:
        """去掉「（声音）」「（残念）」这类括注，括注是模型补的说明，不是姓名本体"""
        return re.sub(r"[（(][^）)]*[）)]", "", raw).strip() or raw

    hits: Dict[str, int] = {}
    for s in summaries:
        try:
            f = os.path.join(project_dir, "章节", f"卷{s.volume}", f"第{s.chapter:03d}章.md")
            if os.path.exists(f):
                with open(f, "r", encoding="utf-8") as fh:
                    text = fh.read()
                for n in appeared:
                    hits[n] = hits.get(n, 0) + text.count(n)
                    bare = _bare_name(n)
                    if bare != n:
                        hits[bare] = hits.get(bare, 0) + text.count(bare)
        except Exception:
            continue

    candidates = []
    suspected = []
    from src.utils.character_entities import resolve_character_name

    for n, c in appeared.items():
        if c < min_chapters:
            continue
        # 摘要里的旧写法（如"灰布袍男子"）若已登记成别名，归一到规范名后再判断，
        # 否则候选列表会把已经能映射到角色表的名字再报一遍。
        bare = _bare_name(n)
        norm = (resolve_character_name(bare, project_dir)
                or resolve_character_name(n, project_dir)
                or bare)
        if norm in registered:
            continue
        text_hits = max(hits.get(n, 0), hits.get(bare, 0))
        row = {
            "name": n,
            "canonical": norm,
            "in_summaries": c,
            "in_text": text_hits,
        }
        # 正文一次都没出现、只存在于摘要：典型是模型把"（声音）""（残念）"这类氛围描写
        # 当成了角色。这类条目不进候选（否则用户会看到一个从未在正文登场的"人物"），
        # 但保留在 suspected 里并标明原因，供人工确认，不静默丢弃。
        if text_hits == 0:
            row["reason"] = "summary_only"
            suspected.append(row)
            continue
        candidates.append(row)
    candidates.sort(key=lambda x: (-x["in_text"], -x["in_summaries"], x["name"]))
    suspected.sort(key=lambda x: (-x["in_summaries"], x["name"]))

    return {
        "success": True,
        "characters_total": len(registered),
        "scanned_chapters": [f"卷{s.volume}第{s.chapter}章" for s in summaries],
        "candidates": candidates[:20],
        "suspected_count": len(suspected),
        "suspected": suspected[:10],
    }


@router.post("/projects/{project_id}/characters/register")
async def register_character(project_id: str, request: CharacterRegisterRequest,
                             user: dict = Depends(require_auth)):
    """把一个"未揭示姓名的关键角色"写进角色别名表并立即入册。

    这是未被命名角色进角色表的唯一通道：写进 创作资料/角色别名.json 后，
    resolve_character_name 会豁免泛称过滤，后续摘要/角色更新都能认它。
    """
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")

    from src.utils.character_entities import clean_character_name, load_alias_map
    from src.utils.atomic_io import atomic_write_json

    name = clean_character_name(request.name)
    if not name or len(name) < 2 or len(name) > 12:
        raise HTTPException(status_code=400, detail="角色名需为 2–12 个字（去括注/符号后）")
    if any(ch in name for ch in "，。！？、（）()【】《》\"'：:；; "):
        raise HTTPException(status_code=400, detail="角色名不能包含标点或空格")

    alias_file = os.path.join(project_dir, "创作资料", "角色别名.json")
    aliases = load_alias_map(project_dir)
    written = [name]
    for a in request.aliases or []:
        a = clean_character_name(a)
        if a and a != name:
            written.append(a)
    for a in written:
        aliases[a] = name
    os.makedirs(os.path.dirname(alias_file), exist_ok=True)
    atomic_write_json(alias_file, aliases)

    tm = get_truth_manager(project_id)
    state = tm.update_character_state(name, status="已出场", kind=request.kind)

    return {
        "success": bool(state),
        "registered": name,
        "aliases": written,
        "kind": request.kind,
        "characters_total": len(tm.world_state.characters),
        "error": None if state else "登记后仍被实体过滤规则丢弃，请检查名字",
    }
