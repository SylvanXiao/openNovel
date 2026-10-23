# -*- coding: utf-8 -*-
"""
升级体系设计器
设计修炼等级体系（炼气/筑基/金丹...或其他体系）
"""
from typing import Dict, List
from dataclasses import dataclass


@dataclass
class LevelTier:
    """等级层级"""
    tier_name: str            # 层级名称
    levels: List[str]         # 具体等级
    ability: str              # 能力特点
    breakthrough: str         # 突破条件


class LevelSystemDesigner:
    """
    升级体系设计器
    
    支持的体系：
    1. 修仙体系 - 炼气/筑基/金丹/元婴/化神...
    2. 武侠体系 - 后天/先天/宗师/大宗师/武圣...
    3. 魔法体系 - 初级/中级/高级/魔导/圣魔...
    4. 科技体系 - 凡人/觉醒/进化/基因/基因锁...
    """
    
    def __init__(self):
        self.systems = self._init_systems()
    
    def _init_systems(self) -> Dict[str, List[LevelTier]]:
        return {
            "修仙": [
                LevelTier(
                    tier_name="凡人境",
                    levels=["炼气一层", "炼气二层", "炼气三层", "炼气四层", "炼气五层", "炼气六层", "炼气七层", "炼气八层", "炼气九层"],
                    ability="引气入体，强身健体，寿元百岁",
                    breakthrough="积累灵气，打通经脉",
                ),
                LevelTier(
                    tier_name="筑基境",
                    levels=["筑基初期", "筑基中期", "筑基后期", "筑基巅峰"],
                    ability="筑就道基，御剑飞行，寿元两百岁",
                    breakthrough="筑基丹+顿悟",
                ),
                LevelTier(
                    tier_name="金丹境",
                    levels=["金丹初期", "金丹中期", "金丹后期", "金丹巅峰"],
                    ability="结丹成婴，开山裂石，寿元五百岁",
                    breakthrough="凝结金丹，需要大量资源",
                ),
                LevelTier(
                    tier_name="元婴境",
                    levels=["元婴初期", "元婴中期", "元婴后期", "元婴巅峰"],
                    ability="元婴出窍，移山填海，寿元千岁",
                    breakthrough="碎丹成婴，九死一生",
                ),
                LevelTier(
                    tier_name="化神境",
                    levels=["化神初期", "化神中期", "化神后期", "化神巅峰"],
                    ability="神游太虚，言出法随，寿元三千岁",
                    breakthrough="感悟天地法则",
                ),
            ],
            "武侠": [
                LevelTier(
                    tier_name="后天境",
                    levels=["三流", "二流", "一流", "后天巅峰"],
                    ability="强身健体，精通武功",
                    breakthrough="勤练不辍，名师指点",
                ),
                LevelTier(
                    tier_name="先天境",
                    levels=["先天初期", "先天中期", "先天后期", "先天巅峰"],
                    ability="内力自生，百毒不侵，寿元百五",
                    breakthrough="打通任督二脉",
                ),
                LevelTier(
                    tier_name="宗师境",
                    levels=["宗师初期", "宗师中期", "宗师后期", "宗师巅峰"],
                    ability="宗师大宗，开宗立派，寿元两百",
                    breakthrough="领悟武道真意",
                ),
                LevelTier(
                    tier_name="武圣境",
                    levels=["武圣初期", "武圣中期", "武圣后期", "武圣巅峰"],
                    ability="陆地神仙，刀剑不侵，寿元五百",
                    breakthrough="天人合一",
                ),
            ],
            "魔法": [
                LevelTier(
                    tier_name="初级法师",
                    levels=["魔法学徒", "初级法师"],
                    ability="施放基础魔法",
                    breakthrough="冥想+元素亲和",
                ),
                LevelTier(
                    tier_name="中级法师",
                    levels=["中级法师", "高级法师"],
                    ability="熟练掌握元素魔法",
                    breakthrough="魔法领悟",
                ),
                LevelTier(
                    tier_name="魔导士",
                    levels=["魔导士", "大魔导士"],
                    ability="毁天灭地，飞行能力",
                    breakthrough="领域展开",
                ),
                LevelTier(
                    tier_name="圣域",
                    levels=["圣域初阶", "圣域中阶", "圣域高阶"],
                    ability="圣域强者，近神之力",
                    breakthrough="凝聚神格",
                ),
            ],
        }
    
    def design_system(self, system_type: str) -> Dict:
        """
        设计升级体系
        
        Args:
            system_type: 体系类型（修仙/武侠/魔法/科技）
            
        Returns:
            升级体系设计方案
        """
        tiers = self.systems.get(system_type)
        if not tiers:
            return {"error": f"不支持的体系: {system_type}"}
        
        return {
            "system_type": system_type,
            "total_tiers": len(tiers),
            "tiers": [
                {
                    "tier_name": t.tier_name,
                    "levels": t.levels,
                    "level_count": len(t.levels),
                    "ability": t.ability,
                    "breakthrough": t.breakthrough,
                }
                for t in tiers
            ],
        }
    
    def list_systems(self) -> List[Dict]:
        """列出所有体系"""
        return [
            {"id": k, "name": k, "tier_count": len(v)}
            for k, v in self.systems.items()
        ]
