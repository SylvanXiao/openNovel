# -*- coding: utf-8 -*-
"""
反派设计器
设计反派人物（类型/动机/能力/结局）
"""
from typing import Dict, List
from dataclasses import dataclass


@dataclass
class VillainDesign:
    """反派设计"""
    villain_type: str         # 反派类型
    name: str                 # 名称
    motivation: str           # 动机
    ability: str              # 能力特点
    relationship: str         # 与主角的关系
    ending: str               # 结局走向


class VillainDesigner:
    """
    反派设计器
    
    支持的反派类型：
    1. 天才反派 - 天赋异禀，看不起主角
    2. 阴谋家反派 - 幕后黑手，运筹帷幄
    3. 疯狂反派 - 不择手段，疯狂至极
    4. 悲情反派 - 有苦衷，令人同情
    """
    
    def __init__(self):
        self.designs = self._init_designs()
    
    def _init_designs(self) -> Dict[str, VillainDesign]:
        return {
            "天才反派": VillainDesign(
                villain_type="天才反派",
                name="天之骄子",
                motivation="天赋优越，看不起底层出身的主角，要证明自己才是最强的",
                ability="天赋异禀，修炼速度极快，背景深厚",
                relationship="前期碾压主角，中期被主角超越，后期彻底败北",
                ending="被主角打脸，证明凡人也能逆袭",
            ),
            "阴谋家反派": VillainDesign(
                villain_type="阴谋家反派",
                name="幕后黑手",
                motivation="野心勃勃，想要夺取天下/统治世界，布局多年",
                ability="智谋超群，手下众多，善于借刀杀人",
                relationship="前期隐藏在幕后，中期逐渐浮出水面，后期与主角正面对决",
                ending="阴谋被揭穿，功亏一篑",
            ),
            "疯狂反派": VillainDesign(
                villain_type="疯狂反派",
                name="毁灭者",
                motivation="经历过创伤，心理扭曲，想要毁灭一切",
                ability="实力强横，不择手段，疯起来连自己都怕",
                relationship="前期小喽啰，中期逐渐显现，后期成为最终BOSS",
                ending="被主角击杀，世界恢复和平",
            ),
            "悲情反派": VillainDesign(
                villain_type="悲情反派",
                name="可怜人",
                motivation="有不得已的苦衷，被命运逼迫走上歧途",
                ability="实力不弱，但内心矛盾",
                relationship="前期是敌人，中期揭露真相，后期可能洗白或牺牲",
                ending="临死前悔悟，令人唏嘘",
            ),
        }
    
    def design_villain(self, villain_type: str) -> Dict:
        """
        设计反派
        
        Args:
            villain_type: 反派类型
            
        Returns:
            反派设计方案
        """
        design = self.designs.get(villain_type)
        if not design:
            return {"error": f"不支持的类型: {villain_type}"}
        
        return {
            "villain_type": design.villain_type,
            "name": design.name,
            "motivation": design.motivation,
            "ability": design.ability,
            "relationship": design.relationship,
            "ending": design.ending,
        }
    
    def list_villain_types(self) -> List[Dict]:
        """列出所有反派类型"""
        return [
            {"id": k, "name": v.villain_type, "motivation": v.motivation}
            for k, v in self.designs.items()
        ]
