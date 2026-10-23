# -*- coding: utf-8 -*-
"""
金手指设计器
设计主角的金手指/外挂系统（签到系统/老爷爷/系统流等）
"""
from typing import Dict, List
from dataclasses import dataclass


@dataclass
class CheatDesign:
    """金手指设计"""
    cheat_type: str            # 金手指类型
    name: str                 # 名称
    core_function: str        # 核心功能
    advantages: List[str]     # 优势
    limitations: List[str]     # 限制
    growth_curve: str         # 成长曲线


class CheatDesigner:
    """
    金手指设计器
    
    支持的金手指类型：
    1. 签到系统 - 签到就得奖励
    2. 老爷爷系统 - 戒指里有个老怪物
    3. 系统流 - 面板任务系统
    4. 重生流 - 带着记忆重生
    5. 吞噬系统 - 吞噬万物升级
    """
    
    def __init__(self):
        self.designs = self._init_designs()
    
    def _init_designs(self) -> Dict[str, CheatDesign]:
        return {
            "签到系统": CheatDesign(
                cheat_type="签到系统",
                name="全民签到系统",
                core_function="在任何地方签到就能获得奖励，地点越特殊奖励越好",
                advantages=[
                    "简单直接，读者容易理解",
                    "可扩展性强，每天都有新奖励",
                    "适合日常文，节奏舒缓",
                ],
                limitations=[
                    "容易写崩，奖励太滥就不值钱了",
                    "需要设计大量不同的签到点",
                    "缺乏紧张感，升级太顺利",
                ],
                growth_curve="线性成长，签到天数越多奖励越好",
            ),
            "老爷爷系统": CheatDesign(
                cheat_type="老爷爷系统",
                name="上古神尊传承",
                core_function="主角获得一枚上古戒指，里面住着一个上古神尊的残魂，教他修炼",
                advantages=[
                    "有师徒情，人物关系丰富",
                    "有悬念：老爷爷的身份/过去",
                    "可以解释主角为什么突然变强",
                ],
                limitations=[
                    "老爷爷太强会抢戏",
                    "需要控制老爷爷的出手时机",
                    "容易变成老爷爷带飞",
                ],
                growth_curve="阶梯式，老爷爷逐步解锁更高深的功法",
            ),
            "系统流": CheatDesign(
                cheat_type="系统流",
                name="万界任务系统",
                core_function="系统发布任务，完成任务获得奖励点，可以兑换任何东西",
                advantages=[
                    "结构清晰，有明确的目标",
                    "任务驱动剧情，不会卡文",
                    "可以设计各种奇葩任务",
                ],
                limitations=[
                    "太像游戏，缺乏真实感",
                    "任务太频繁会打断剧情",
                    "系统不能太智能，否则抢戏",
                ],
                growth_curve="指数型，任务奖励越来越丰厚",
            ),
            "重生流": CheatDesign(
                cheat_type="重生流",
                name="重生归来",
                core_function="主角带着前世的记忆重生回到过去，知道未来会发生什么",
                advantages=[
                    "有信息差优势，主角先知先觉",
                    "可以弥补前世的遗憾",
                    "读者有代入感，爽点密集",
                ],
                limitations=[
                    "需要设计前世的遗憾和仇人",
                    "蝴蝶效应要控制好",
                    "容易写崩，改变太多就不像了",
                ],
                growth_curve="先抑后扬，前期艰难，后期一路顺风",
            ),
            "吞噬系统": CheatDesign(
                cheat_type="吞噬系统",
                name="吞噬苍穹",
                core_function="主角可以吞噬任何东西转化为自身能量，万物皆可吞",
                advantages=[
                    "爽感强烈，升级快",
                    "战斗场面好看",
                    "可以吞噬各种奇葩东西",
                ],
                limitations=[
                    "容易写崩，吞噬太滥就不值钱了",
                    "需要设计吞噬的代价",
                    "缺乏策略性，就是硬吞",
                ],
                growth_curve="爆发型，关键节点突然爆发式升级",
            ),
        }
    
    def design_cheat(self, cheat_type: str) -> Dict:
        """
        设计金手指
        
        Args:
            cheat_type: 金手指类型
            
        Returns:
            金手指设计方案
        """
        design = self.designs.get(cheat_type)
        if not design:
            return {"error": f"不支持的类型: {cheat_type}"}
        
        return {
            "cheat_type": design.cheat_type,
            "name": design.name,
            "core_function": design.core_function,
            "advantages": design.advantages,
            "limitations": design.limitations,
            "growth_curve": design.growth_curve,
        }
    
    def list_cheat_types(self) -> List[Dict]:
        """列出所有金手指类型"""
        return [
            {"id": k, "name": v.cheat_type, "core_function": v.core_function}
            for k, v in self.designs.items()
        ]
