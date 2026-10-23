# -*- coding: utf-8 -*-
"""
章节大纲生成器
根据本章要点，自动生成详细的章节大纲（分场景/分小节）
"""
from typing import Dict, List
from dataclasses import dataclass


@dataclass
class SceneOutline:
    """场景大纲"""
    scene_num: int           # 场景编号
    scene_name: str          # 场景名称
    location: str           # 地点
    characters: List[str]    # 出场人物
    event: str              # 发生的事件
    emotion: str            # 情绪基调
    purpose: str            # 这个场景的目的（推进剧情/展示人物/埋下伏笔）


class ChapterOutlineGenerator:
    """
    章节大纲生成器
    
    生成结构：
    1. 开场场景 - 引入，抓住读者
    2. 发展场景 - 推进剧情
    3. 冲突场景 - 矛盾爆发
    4. 高潮场景 - 最精彩的部分
    5. 结尾场景 - 留下钩子，吸引下一章
    """
    
    def generate_outline(self, chapter_title: str, main_plot: str,
                        characters: List[str] = None,
                        genre: str = "玄幻") -> Dict:
        """
        生成章节大纲
        
        Args:
            chapter_title: 章节标题
            main_plot: 本章主要剧情
            characters: 出场角色列表
            genre: 小说类型
            
        Returns:
            完整的章节大纲
        """
        if not characters:
            characters = ["主角"]
        
        # 生成5个场景
        scenes = [
            self._opening_scene(main_plot, characters),
            self._development_scene(main_plot, characters),
            self._conflict_scene(main_plot, characters),
            self._climax_scene(main_plot, characters),
            self._ending_scene(main_plot, characters),
        ]
        
        return {
            "chapter_title": chapter_title,
            "main_plot": main_plot,
            "genre": genre,
            "total_scenes": len(scenes),
            "scenes": [self._scene_to_dict(s) for s in scenes],
            "writing_tips": self._get_writing_tips(),
        }
    
    def _opening_scene(self, plot: str, characters: List[str]) -> SceneOutline:
        """开场场景"""
        return SceneOutline(
            scene_num=1,
            scene_name="开场·引入",
            location="待定",
            characters=[characters[0]],
            event=f"主角出场，交代当前处境，引出本章主题",
            emotion="悬念/好奇",
            purpose="抓住读者注意力，快速进入剧情",
        )
    
    def _development_scene(self, plot: str, characters: List[str]) -> SceneOutline:
        """发展场景"""
        return SceneOutline(
            scene_num=2,
            scene_name="发展·推进",
            location="待定",
            characters=characters[:2],
            event=f"事件展开，人物互动，推进剧情发展",
            emotion="平静→紧张",
            purpose="交代背景，铺垫后续冲突",
        )
    
    def _conflict_scene(self, plot: str, characters: List[str]) -> SceneOutline:
        """冲突场景"""
        return SceneOutline(
            scene_num=3,
            scene_name="冲突·矛盾",
            location="待定",
            characters=characters[:3],
            event="矛盾爆发，人物之间产生冲突",
            emotion="紧张/激烈",
            purpose="制造矛盾，提升张力",
        )
    
    def _climax_scene(self, plot: str, characters: List[str]) -> SceneOutline:
        """高潮场景"""
        return SceneOutline(
            scene_num=4,
            scene_name="高潮·决战",
            location="待定",
            characters=characters[:3],
            event="本章最精彩的部分，矛盾达到顶点",
            emotion="激动/震撼",
            purpose="本章核心，给读者爽感",
        )
    
    def _ending_scene(self, plot: str, characters: List[str]) -> SceneOutline:
        """结尾场景"""
        return SceneOutline(
            scene_num=5,
            scene_name="结尾·钩子",
            location="待定",
            characters=[characters[0]],
            event="事件告一段落，但留下新的悬念",
            emotion="期待/好奇",
            purpose="留下钩子，吸引读者看下一章",
        )
    
    def _scene_to_dict(self, scene: SceneOutline) -> Dict:
        """转换为字典"""
        return {
            "scene_num": scene.scene_num,
            "scene_name": scene.scene_name,
            "location": scene.location,
            "characters": scene.characters,
            "event": scene.event,
            "emotion": scene.emotion,
            "purpose": scene.purpose,
        }
    
    def _get_writing_tips(self) -> List[str]:
        """获取写作建议"""
        return [
            "开头300字内必须出现冲突或悬念",
            "每1000字至少有一个小高潮",
            "对话占比建议30%-50%",
            "结尾必须留下钩子",
            "注意节奏：张弛有度，不要一直紧张",
        ]
