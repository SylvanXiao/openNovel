# -*- coding: utf-8 -*-
"""
章节大纲生成路由
根据项目设定自动生成章节大纲
"""
import os
import logging
from typing import Optional, List

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel

from src.api.deps import project_manager, _validate_project_id, require_auth, agents
from src.core.chapter_outline_generator import ChapterOutlineGenerator

router = APIRouter(tags=["章节大纲"])

logger = logging.getLogger(__name__)

# 初始化生成器
outline_generator = ChapterOutlineGenerator()


class OutlineRequest(BaseModel):
    """生成大纲请求"""
    chapter_title: str
    main_plot: str
    characters: Optional[List[str]] = None
    volume: int = 1
    chapter: Optional[int] = None


@router.post("/projects/{project_id}/chapter-outline/generate")
async def generate_chapter_outline(project_id: str, request: OutlineRequest,
                                    user: dict = Depends(require_auth)):
    """
    生成章节大纲
    
    根据本章主要剧情，自动生成5场景结构大纲：
    1. 开场·引入 - 抓住读者
    2. 发展·推进 - 推进剧情
    3. 冲突·爆发 - 矛盾升级
    4. 高潮·精彩 - 最精彩部分
    5. 结尾·钩子 - 吸引下一章
    """
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")
    
    # 获取项目类型
    project_info = project_manager.load_project(project_id)
    genre = project_info.genre if project_info else "玄幻"
    
    # 如果没指定角色，读取项目中的角色
    characters = request.characters
    if not characters:
        characters = ["主角"]
        # 尝试从角色档案读取
        chars_dir = os.path.join(project_dir, "创作资料", "角色档案")
        if os.path.exists(chars_dir):
            char_names = []
            for filename in os.listdir(chars_dir):
                if filename.endswith('.md'):
                    name = filename.replace('.md', '')
                    # 清理前缀
                    for prefix in ['主角-', '女主-', '反派-', '配角-']:
                        if name.startswith(prefix):
                            name = name[len(prefix):]
                            break
                    char_names.append(name)
            if char_names:
                characters = char_names[:5]  # 最多取5个
    
    # 生成大纲：优先真调模型，失败或结构不合格时降级模板，并在响应里标明来源
    result = None
    generated_by = "model"
    agent = agents.get("笔墨")
    if agent is not None:
        try:
            model_result = await agent.generate_chapter_outline(
                chapter_title=request.chapter_title,
                main_plot=request.main_plot,
                characters=characters,
                genre=genre,
            )
            if not model_result.get("error"):
                result = {
                    "chapter_title": request.chapter_title,
                    "main_plot": request.main_plot,
                    "genre": genre,
                    "total_scenes": len(model_result["scenes"]),
                    "scenes": model_result["scenes"],
                    "writing_tips": model_result.get("writing_tips") or outline_generator._get_writing_tips(),
                }
            else:
                logger.warning("大纲模型生成失败，降级模板：%s", model_result.get("error"))
        except Exception as e:
            logger.warning("大纲模型生成异常，降级模板：%s", e)

    if result is None:
        generated_by = "template"
        result = outline_generator.generate_outline(
            chapter_title=request.chapter_title,
            main_plot=request.main_plot,
            characters=characters,
            genre=genre,
        )
    result["generated_by"] = generated_by
    
    # 保存大纲到文件（可选）
    if request.chapter:
        outline_dir = os.path.join(project_dir, "大纲")
        os.makedirs(outline_dir, exist_ok=True)
        outline_file = os.path.join(outline_dir, f"卷{request.volume}_第{request.chapter:03d}章_大纲.md")
        
        # 生成Markdown格式
        md_content = f"# {request.chapter_title} - 章节大纲\n\n"
        md_content += f"**主要剧情：** {request.main_plot}\n\n"
        md_content += f"**出场角色：** {', '.join(characters)}\n\n"
        md_content += "---\n\n"
        
        for scene in result["scenes"]:
            md_content += f"## 场景{scene['scene_num']}：{scene['scene_name']}\n\n"
            md_content += f"- **地点：** {scene['location']}\n"
            md_content += f"- **人物：** {', '.join(scene['characters'])}\n"
            md_content += f"- **事件：** {scene['event']}\n"
            md_content += f"- **情绪：** {scene['emotion']}\n"
            md_content += f"- **目的：** {scene['purpose']}\n\n"
        
        md_content += "---\n\n"
        md_content += "## 写作提示\n\n"
        for tip in result["writing_tips"]:
            md_content += f"- {tip}\n"
        
        with open(outline_file, 'w', encoding='utf-8') as f:
            f.write(md_content)
    
    return {
        "success": True,
        "outline": result,
        "saved_to_file": bool(request.chapter),
    }


@router.get("/projects/{project_id}/chapter-outline/{volume}/{chapter}")
async def get_chapter_outline(project_id: str, volume: int, chapter: int,
                               user: dict = Depends(require_auth)):
    """获取已保存的章节大纲"""
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    if not os.path.exists(project_dir):
        raise HTTPException(status_code=404, detail="Project not found")
    
    outline_file = os.path.join(project_dir, "大纲", f"卷{volume}_第{chapter:03d}章_大纲.md")
    
    if not os.path.exists(outline_file):
        return {
            "success": True,
            "has_outline": False,
            "content": "",
        }
    
    with open(outline_file, 'r', encoding='utf-8') as f:
        content = f.read()
    
    return {
        "success": True,
        "has_outline": True,
        "content": content,
        "volume": volume,
        "chapter": chapter,
    }


@router.delete("/projects/{project_id}/chapter-outline/{volume}/{chapter}")
async def delete_chapter_outline(project_id: str, volume: int, chapter: int,
                                  user: dict = Depends(require_auth)):
    """删除章节大纲"""
    project_id = _validate_project_id(project_id)
    project_dir = os.path.join(project_manager.projects_root, project_id)
    
    outline_file = os.path.join(project_dir, "大纲", f"卷{volume}_第{chapter:03d}章_大纲.md")
    
    if os.path.exists(outline_file):
        os.remove(outline_file)
        return {"success": True, "message": "大纲已删除"}
    
    raise HTTPException(status_code=404, detail="大纲不存在")
