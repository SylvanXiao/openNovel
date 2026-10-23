# -*- coding: utf-8 -*-
"""
爽点设计器
设计爽点/高潮情节模板（打脸/逆袭/扮猪吃虎等）
"""
from typing import Dict, List
from dataclasses import dataclass


@dataclass
class CoolPoint:
    """爽点设计"""
    point_type: str           # 爽点类型
    name: str                 # 名称
    scenario: str             # 场景
    rhythm: str               # 节奏
    tips: List[str]            # 写作技巧


class CoolPointDesigner:
    """
    爽点设计器
    
    支持的爽点类型：
    1. 打脸爽点 - 反派嘲讽→主角展现实力→反派震惊
    2. 逆袭爽点 - 主角低谷→突然爆发→逆转局面
    3. 扮猪吃虎 - 主角隐藏实力→被看不起→突然爆发→全场震惊
    4. 装逼爽点 - 主角深藏不露→关键时刻露一手→众人膜拜
    5. 美女青睐 - 美女看不起主角→被主角实力吸引→倒追主角
    """
    
    def __init__(self):
        self.points = self._init_points()
    
    def _init_points(self) -> Dict[str, CoolPoint]:
        return {
            "打脸": CoolPoint(
                point_type="打脸爽点",
                name="当面打脸",
                scenario="反派嘲讽主角是废物，结果主角展现实力，反派当场傻眼",
                rhythm="先抑后扬：先让反派嚣张，再让主角打脸",
                tips=[
                    "反派要足够嚣张，打脸才够爽",
                    "反差要大：从被看不起到被震惊",
                    "围观群众的反应很重要",
                    "打脸要干脆利落，不要拖泥带水",
                ],
            ),
            "逆袭": CoolPoint(
                point_type="逆袭爽点",
                name="绝地逆袭",
                scenario="主角陷入绝境，看似必败，结果突然爆发，逆转局面",
                rhythm="先抑后扬：先把主角逼到绝路，再绝地反击",
                tips=[
                    "绝境要真的绝，逆袭才够爽",
                    "要有转折：谁也没想到的反转",
                    "爆发要突然，给读者惊喜",
                    "结尾要霸气：主角一句话镇住全场",
                ],
            ),
            "扮猪吃虎": CoolPoint(
                point_type="扮猪吃虎",
                name="深藏不露",
                scenario="主角隐藏实力，被所有人看不起，结果关键时刻突然爆发，全场震惊",
                rhythm="先抑后扬：先让所有人嘲笑，再让所有人震惊",
                tips=[
                    "隐藏要自然，不要太刻意",
                    "看不起主角的人越多，爆发越爽",
                    "爆发时机要选好：最关键的时刻",
                    "爆发后的反差要大：从废物到大神",
                ],
            ),
            "装逼": CoolPoint(
                point_type="装逼爽点",
                name="深藏功与名",
                scenario="主角深藏不露，别人都以为他是普通人，结果关键时刻露一手，众人膜拜",
                rhythm="先抑后扬：先让别人以为主角普通，再展示实力",
                tips=[
                    "装逼要低调，不要太刻意",
                    "要有高手认出主角的不凡",
                    "众人的反应要夸张：震惊/膜拜/敬畏",
                    "主角要淡定：风轻云淡，仿佛理所当然",
                ],
            ),
            "美女青睐": CoolPoint(
                point_type="美女青睐",
                name="美女倒追",
                scenario="美女看不起主角，结果被主角实力/才华吸引，主动倒追",
                rhythm="先抑后扬：先让美女高傲，再让她被折服",
                tips=[
                    "美女要足够高傲，倒追才够爽",
                    "转变要自然：从看不起到欣赏到迷恋",
                    "其他男角色的嫉妒反应很重要",
                    "主角要淡定：不是刻意撩，而是自然吸引",
                ],
            ),
        }
    
    def design_point(self, point_type: str) -> Dict:
        """
        设计爽点
        
        Args:
            point_type: 爽点类型
            
        Returns:
            爽点设计方案
        """
        point = self.points.get(point_type)
        if not point:
            return {"error": f"不支持的类型: {point_type}"}
        
        return {
            "point_type": point.point_type,
            "name": point.name,
            "scenario": point.scenario,
            "rhythm": point.rhythm,
            "tips": point.tips,
        }
    
    def list_point_types(self) -> List[Dict]:
        """列出所有爽点类型"""
        return [
            {"id": k, "name": v.point_type, "scenario": v.scenario}
            for k, v in self.points.items()
        ]
