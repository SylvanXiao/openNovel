# -*- coding: utf-8 -*-
"""
配角设计器
设计配角人物（女主/兄弟/师傅/敌人）
"""
from typing import Dict, List
from dataclasses import dataclass


@dataclass
class SupportingCharacter:
    """配角设计"""
    char_type: str            # 角色类型
    name: str                 # 名称
    personality: str          # 性格特点
    role: str                 # 作用定位
    relationship: str         # 与主角关系


class SupportingCharacterDesigner:
    """
    配角设计器
    
    支持的配角类型：
    1. 女主 - 女主角/红颜知己
    2. 兄弟 - 兄弟/伙伴/损友
    3. 师傅 - 师傅/导师/引路人
    4. 敌人 - 前期敌人/中期对手
    """
    
    def __init__(self):
        self.characters = self._init_characters()
    
    def _init_characters(self) -> Dict[str, SupportingCharacter]:
        return {
            "女主": SupportingCharacter(
                char_type="女主",
                name="冰山女神",
                personality="外冷内热，高冷傲娇，外表强势内心柔软",
                role="感情线女主，主角的动力和软肋",
                relationship="前期看不起主角，中期被主角吸引，后期生死相依",
            ),
            "兄弟": SupportingCharacter(
                char_type="兄弟",
                name="损友搭档",
                personality="油嘴滑舌，贪财好色，但关键时刻讲义气",
                role="搞笑担当，调节气氛，主角的忠实伙伴",
                relationship="一开始互相看不顺眼，后来成为过命的兄弟",
            ),
            "师傅": SupportingCharacter(
                char_type="师傅",
                name="隐世高人",
                personality="疯疯癫癫，看似不着调，实则深藏不露",
                role="引路人，教主角武功/知识，推动剧情",
                relationship="一开始看主角不顺眼，后来发现是可塑之才，倾囊相授",
            ),
            "敌人": SupportingCharacter(
                char_type="敌人",
                name="同门天才",
                personality="心高气傲，嫉妒心强，看不起底层弟子",
                role="前期小BOSS，给主角制造麻烦",
                relationship="一开始嘲讽主角，后来被主角打脸，怀恨在心",
            ),
        }
    
    def design_character(self, char_type: str) -> Dict:
        """
        设计配角
        
        Args:
            char_type: 角色类型
            
        Returns:
            配角设计方案
        """
        character = self.characters.get(char_type)
        if not character:
            return {"error": f"不支持的类型: {char_type}"}
        
        return {
            "char_type": character.char_type,
            "name": character.name,
            "personality": character.personality,
            "role": character.role,
            "relationship": character.relationship,
        }
    
    def list_character_types(self) -> List[Dict]:
        """列出所有配角类型"""
        return [
            {"id": k, "name": v.char_type, "personality": v.personality}
            for k, v in self.characters.items()
        ]
