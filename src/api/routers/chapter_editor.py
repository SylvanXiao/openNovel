# -*- coding: utf-8 -*-
"""
章节编辑器路由
提供章节的增删改查和导出功能
"""
import os
import json
import re
from datetime import datetime
from typing import Optional, List, Dict

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel

from src.api.deps import project_manager, _validate_project_id, require_auth
from src.core.version_manager import VersionManager
# 字数口径与工作台/版本页对齐：剔除标题行、只数有效字符，不要用 len(content)
from src.utils.output_cleaner import count_effective_chars
from src.utils.word_stats import strip_chapter_title_line

router = APIRouter(tags=["章节编辑器"])

# 版本管理器
version_manager = VersionManager(project_manager.projects_root)


class ChapterSave(BaseModel):
    """保存章节请求"""
    title: str
    content: str


class ChapterCreate(BaseModel):
    """创建章节请求"""
    volume: int = 1
    chapter: Optional[int] = None  # 不填自动编号
    title: Optional[str] = None


def _get_chapters_dir(project_dir: str) -> str:
    """获取章节目录"""
    return os.path.join(project_dir, "章节")


def _get_volume_dir(project_dir: str, volume: int) -> str:
    """获取某卷目录"""
    return os.path.join(_get_chapters_dir(project_dir), f"卷{volume}")


def _chapter_filename(volume: int, chapter: int, title: str = None) -> str:
    """生成章节文件名"""
    if title:
        # 清理文件名中的特殊字符
        safe_title = re.sub(r'[\\/:*?"<>|]', '_', title)
        return f"第{chapter:03d}章_{safe_title}.md"
    return f"第{chapter:03d}章.md"


def _parse_chapter_filename(filename: str) -> Dict:
    """解析章节文件名"""
    match = re.match(r'第(\d+)章(?:_(.+))?\.md', filename)
    if match:
        return {
            "chapter": int(match.group(1)),
            "title": match.group(2) or ""
        }
    return {}


@router.get("/projects/{project_id}/chapters")
async def list_chapters(project_id: str, user: dict = Depends(require_auth)):
    """获取章节列表（按卷组织）"""
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")
    
    chapters_dir = _get_chapters_dir(project_dir)
    if not os.path.exists(chapters_dir):
        return {"volumes": [], "total_chapters": 0}
    
    volumes = []
    total_chapters = 0
    
    for volume_name in sorted(os.listdir(chapters_dir)):
        volume_path = os.path.join(chapters_dir, volume_name)
        if not os.path.isdir(volume_path):
            continue
        
        volume_match = re.match(r'卷(\d+)', volume_name)
        volume_num = int(volume_match.group(1)) if volume_match else 0
        
        chapters = []
        for filename in sorted(os.listdir(volume_path)):
            if not filename.endswith('.md'):
                continue
            
            filepath = os.path.join(volume_path, filename)
            parsed = _parse_chapter_filename(filename)
            
            # 读取章节信息
            with open(filepath, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # 提取标题（第一行 # 开头）
            title = parsed.get("title", "")
            lines = content.strip().split('\n')
            if lines and lines[0].startswith('#'):
                title = lines[0].lstrip('#').strip()
            
            chapters.append({
                "chapter": parsed.get("chapter", 0),
                "title": title,
                "filename": filename,
                "word_count": count_effective_chars(strip_chapter_title_line(content)),
                "updated_at": datetime.fromtimestamp(os.path.getmtime(filepath)).isoformat(),
            })
            total_chapters += 1
        
        volumes.append({
            "volume": volume_num,
            "name": volume_name,
            "chapters": chapters,
            "chapter_count": len(chapters),
        })
    
    return {
        "volumes": volumes,
        "total_chapters": total_chapters,
    }


@router.get("/projects/{project_id}/chapters/{volume}/{chapter}")
async def get_chapter(project_id: str, volume: int, chapter: int, 
                       user: dict = Depends(require_auth)):
    """获取章节内容"""
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")
    
    volume_dir = _get_volume_dir(project_dir, volume)
    if not os.path.exists(volume_dir):
        raise HTTPException(status_code=404, detail="卷不存在")
    
    # 查找章节文件
    for filename in os.listdir(volume_dir):
        if not filename.endswith('.md'):
            continue
        parsed = _parse_chapter_filename(filename)
        if parsed.get("chapter") == chapter:
            filepath = os.path.join(volume_dir, filename)
            with open(filepath, 'r', encoding='utf-8') as f:
                content = f.read()
            
            return {
                "volume": volume,
                "chapter": chapter,
                "title": parsed.get("title", ""),
                "content": content,
                "word_count": count_effective_chars(strip_chapter_title_line(content)),
                "filename": filename,
                "updated_at": datetime.fromtimestamp(os.path.getmtime(filepath)).isoformat(),
            }
    
    raise HTTPException(status_code=404, detail="章节不存在")


@router.put("/projects/{project_id}/chapters/{volume}/{chapter}")
async def save_chapter(project_id: str, volume: int, chapter: int,
                        body: ChapterSave, user: dict = Depends(require_auth)):
    """保存章节内容"""
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")
    
    volume_dir = _get_volume_dir(project_dir, volume)
    os.makedirs(volume_dir, exist_ok=True)
    
    # 查找现有文件
    old_filename = None
    for filename in os.listdir(volume_dir):
        if not filename.endswith('.md'):
            continue
        parsed = _parse_chapter_filename(filename)
        if parsed.get("chapter") == chapter:
            old_filename = filename
            break
    
    # 新文件名
    new_filename = _chapter_filename(volume, chapter, body.title)
    new_filepath = os.path.join(volume_dir, new_filename)
    
    # 如果文件名变了，删除旧文件
    if old_filename and old_filename != new_filename:
        old_filepath = os.path.join(volume_dir, old_filename)
        if os.path.exists(old_filepath):
            # 删除前先保存旧版本
            try:
                with open(old_filepath, 'r', encoding='utf-8') as f:
                    old_content = f.read()
                version_manager.save_version(
                    project_id, volume, chapter,
                    body.title, old_content,
                    note="保存前自动快照"
                )
            except:
                pass
            os.remove(old_filepath)
    
    # 写入内容
    with open(new_filepath, 'w', encoding='utf-8') as f:
        f.write(body.content)
    
    # 自动保存版本快照（限频：只在内容变化较大时保存）
    # 这里简单处理：每次保存都保存版本，由版本管理器自动清理旧版本
    try:
        version_manager.save_version(
            project_id, volume, chapter,
            body.title, body.content,
            note="手动保存"
        )
        # 清理旧版本，只保留最近20个
        version_manager.cleanup_old_versions(project_id, volume, chapter, keep_count=20)
    except:
        pass  # 版本保存失败不影响主流程
    
    return {
        "success": True,
        "volume": volume,
        "chapter": chapter,
        "title": body.title,
        "filename": new_filename,
        # 保存后的字数也走同一口径，避免保存返回值和列表页对不上
        "word_count": count_effective_chars(strip_chapter_title_line(body.content)),
    }


@router.post("/projects/{project_id}/chapters")
async def create_chapter(project_id: str, body: ChapterCreate,
                          user: dict = Depends(require_auth)):
    """创建新章节"""
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")
    
    volume = body.volume
    volume_dir = _get_volume_dir(project_dir, volume)
    os.makedirs(volume_dir, exist_ok=True)
    
    # 自动计算章节号
    chapter = body.chapter
    if chapter is None:
        max_chapter = 0
        if os.path.exists(volume_dir):
            for filename in os.listdir(volume_dir):
                if not filename.endswith('.md'):
                    continue
                parsed = _parse_chapter_filename(filename)
                if parsed.get("chapter", 0) > max_chapter:
                    max_chapter = parsed["chapter"]
        chapter = max_chapter + 1
    
    # 创建空章节
    title = body.title or f"第{chapter}章"
    filename = _chapter_filename(volume, chapter, title)
    filepath = os.path.join(volume_dir, filename)
    
    # 如果已存在，返回错误
    if os.path.exists(filepath):
        raise HTTPException(status_code=400, detail=f"第{chapter}章已存在")
    
    # 写入空内容（带标题）
    content = f"# {title}\n\n"
    with open(filepath, 'w', encoding='utf-8') as f:
        f.write(content)
    
    return {
        "success": True,
        "volume": volume,
        "chapter": chapter,
        "title": title,
        "filename": filename,
    }


@router.delete("/projects/{project_id}/chapters/{volume}/{chapter}")
async def delete_chapter(project_id: str, volume: int, chapter: int,
                          user: dict = Depends(require_auth)):
    """删除章节"""
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")
    
    volume_dir = _get_volume_dir(project_dir, volume)
    if not os.path.exists(volume_dir):
        raise HTTPException(status_code=404, detail="卷不存在")
    
    # 查找章节文件
    for filename in os.listdir(volume_dir):
        if not filename.endswith('.md'):
            continue
        parsed = _parse_chapter_filename(filename)
        if parsed.get("chapter") == chapter:
            filepath = os.path.join(volume_dir, filename)
            os.remove(filepath)
            return {"success": True, "message": f"第{chapter}章已删除"}
    
    raise HTTPException(status_code=404, detail="章节不存在")


@router.get("/projects/{project_id}/chapters/export/txt")
async def export_chapters_txt(project_id: str, volume: Optional[int] = None,
                               user: dict = Depends(require_auth)):
    """导出章节为TXT"""
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")
    
    chapters_dir = _get_chapters_dir(project_dir)
    if not os.path.exists(chapters_dir):
        raise HTTPException(status_code=404, detail="暂无章节")
    
    # 收集所有章节内容
    all_content = []
    
    for volume_name in sorted(os.listdir(chapters_dir)):
        volume_path = os.path.join(chapters_dir, volume_name)
        if not os.path.isdir(volume_path):
            continue
        
        volume_match = re.match(r'卷(\d+)', volume_name)
        volume_num = int(volume_match.group(1)) if volume_match else 0
        
        # 如果指定了卷号，只导出该卷
        if volume is not None and volume_num != volume:
            continue
        
        all_content.append(f"\n{'='*50}\n{volume_name}\n{'='*50}\n")
        
        for filename in sorted(os.listdir(volume_path)):
            if not filename.endswith('.md'):
                continue
            
            filepath = os.path.join(volume_path, filename)
            with open(filepath, 'r', encoding='utf-8') as f:
                content = f.read()
            
            all_content.append(content)
            all_content.append("\n\n")
    
    if not all_content:
        raise HTTPException(status_code=404, detail="暂无章节内容")
    
    return {
        "success": True,
        "content": "\n".join(all_content),
        "format": "txt",
    }


# ═══════════════ 版本管理API ═══════════════

@router.get("/projects/{project_id}/chapters/{volume}/{chapter}/versions")
async def list_chapter_versions(project_id: str, volume: int, chapter: int,
                                  user: dict = Depends(require_auth)):
    """获取章节历史版本列表"""
    project_id = _validate_project_id(project_id)
    versions = version_manager.list_versions(project_id, volume, chapter)
    return {
        "success": True,
        "volume": volume,
        "chapter": chapter,
        "versions": versions,
        "total": len(versions),
    }


@router.get("/projects/{project_id}/chapters/{volume}/{chapter}/versions/{version}")
async def get_chapter_version(project_id: str, volume: int, chapter: int,
                                version: int, user: dict = Depends(require_auth)):
    """获取指定版本的章节内容"""
    project_id = _validate_project_id(project_id)
    result = version_manager.get_version(project_id, volume, chapter, version)
    if not result:
        raise HTTPException(status_code=404, detail="版本不存在")
    
    return {
        "success": True,
        "volume": volume,
        "chapter": chapter,
        "version": result,
    }


@router.post("/projects/{project_id}/chapters/{volume}/{chapter}/rollback")
async def rollback_chapter(project_id: str, volume: int, chapter: int,
                            body: dict, user: dict = Depends(require_auth)):
    """回滚到指定版本"""
    project_id = _validate_project_id(project_id)
    version = body.get("version")
    if not version:
        raise HTTPException(status_code=400, detail="缺少version参数")
    
    result = version_manager.rollback(project_id, volume, chapter, int(version))
    if not result:
        raise HTTPException(status_code=404, detail="版本不存在或回滚失败")
    
    return {
        "success": True,
        "message": f"已回滚到第{version}版",
        **result,
    }
