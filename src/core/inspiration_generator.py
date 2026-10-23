# -*- coding: utf-8 -*-
"""
灵感生成器
生成写作灵感/创意点子
"""
import random
from typing import Dict, List
from dataclasses import dataclass


@dataclass
class Inspiration:
    """灵感点子"""
    title: str                # 标题
    description: str          # 描述
    category: str             # 分类


class InspirationGenerator:
    """
    灵感生成器
    
    生成各类写作灵感：
    1. 剧情灵感 - 新的剧情走向
    2. 人物灵感 - 新的人物设定
    3. 设定灵感 - 新的世界观设定
    """
    
    def __init__(self):
        self.inspirations = self._init_inspirations()
    
    def _init_inspirations(self) -> Dict[str, List[Dict]]:
        return {
            "剧情": [
                {
                    "title": "主角发现自己是个替身",
                    "description": "主角发现自己一直是别人的影子，他要走出自己的路",
                },
                {
                    "title": "时间循环",
                    "description": "主角被困在同一天，不断重复，他要找到打破循环的方法",
                },
                {
                    "title": "背叛与复仇",
                    "description": "主角被最信任的人背叛，他要忍辱负重，东山再起",
                },
                {
                    "title": "身份之谜",
                    "description": "主角不知道自己的真实身份，随着剧情推进，身世之谜逐渐揭晓",
                },
                {
                    "title": "末日求生",
                    "description": "世界突然末日降临，主角要在废墟中生存下去",
                },
            ],
            "人物": [
                {
                    "title": "亦正亦邪的主角",
                    "description": "主角不是好人也不是坏人，他只做自己认为对的事",
                },
                {
                    "title": "反派变成好人",
                    "description": "反派主角，他曾经是坏人，后来改邪归正",
                },
                {
                    "title": "老年主角",
                    "description": "主角是个老人，他要在晚年重新开始",
                },
                {
                    "title": "小孩主角",
                    "description": "主角是个小孩，但他有着超越年龄的智慧",
                },
            ],
            "设定": [
                {
                    "title": "灵气复苏",
                    "description": "现代社会突然灵气复苏，修仙者重现人间",
                },
                {
                    "title": "游戏世界",
                    "description": "整个世界变成一个游戏，所有人都在玩一个真实的游戏",
                },
                {
                    "title": "修仙科技",
                    "description": "修仙和科技结合，飞剑变成飞行器，丹药变成药物",
                },
                {
                    "title": "万族林立",
                    "description": "世界上有各种种族，人类只是其中之一",
                },
            ],
        }
    
    def generate(self, category: str = None, count: int = 3) -> Dict:
        """
        生成灵感
        
        Args:
            category: 灵感分类（剧情/人物/设定），不填则随机
            count: 生成数量
            
        Returns:
            灵感列表
        """
        if not category:
            category = random.choice(list(self.inspirations.keys()))
        
        pool = self.inspirations.get(category, [])
        if not pool:
            return {"error": f"不支持的分类: {category}"}
        
        selected = random.sample(pool, min(count, len(pool)))
        
        return {
            "category": category,
            "count": len(selected),
            "inspirations": selected,
        }
