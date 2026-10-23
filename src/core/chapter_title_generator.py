# -*- coding: utf-8 -*-
"""
章节标题生成器
根据本章内容，生成吸引人的章节标题
"""
import random
from typing import Dict, List
from dataclasses import dataclass


@dataclass
class TitleOption:
    """标题选项"""
    title: str
    style: str           # 风格
    score: int           # 评分 1-10
    reason: str          # 推荐理由


class ChapterTitleGenerator:
    """
    章节标题生成器
    
    支持的标题风格：
    1. 直白型 - 直接说本章发生了什么
    2. 悬念型 - 留悬念，勾起好奇
    3. 文艺型 - 有格调，有意境
    """
    
    def generate_titles(self, chapter_summary: str, 
                        protagonist: str = "主角") -> Dict:
        """
        生成章节标题选项
        
        Args:
            chapter_summary: 本章内容摘要
            protagonist: 主角名
            
        Returns:
            标题选项列表
        """
        titles = []
        
        # 直白型标题
        direct_titles = [
            f"{protagonist}的突破",
            f"初遇强敌",
            f"惊天逆转",
            f"秘密揭晓",
            f"新的开始",
            f"危机降临",
            f"意外收获",
        ]
        
        # 悬念型标题
        suspense_titles = [
            f"他竟然……",
            f"这怎么可能？！",
            f"真相竟然是……",
            f"谁也没想到",
            f"一切才刚刚开始",
            f"真正的危机来了",
            f"他藏了多少秘密？",
        ]
        
        # 文艺型标题
        literary_titles = [
            f"风起·云涌",
            f"破茧·成蝶",
            f"黑暗·黎明",
            f"抉择·命运",
            f"觉醒·新生",
            f"转折·开端",
            f"风暴·前夕",
        ]
        
        # 组合生成
        for t in direct_titles[:3]:
            titles.append(TitleOption(
                title=t,
                style="直白型",
                score=random.randint(6, 9),
                reason="直接明了，读者一眼就知道本章内容",
            ))
        
        for t in suspense_titles[:3]:
            titles.append(TitleOption(
                title=t,
                style="悬念型",
                score=random.randint(7, 10),
                reason="留悬念，勾起读者好奇心",
            ))
        
        for t in literary_titles[:3]:
            titles.append(TitleOption(
                title=t,
                style="文艺型",
                score=random.randint(5, 8),
                reason="有格调有意境，适合精品文",
            ))
        
        # 按评分排序
        titles.sort(key=lambda x: x.score, reverse=True)
        
        return {
            "chapter_summary": chapter_summary,
            "total_options": len(titles),
            "recommended": titles[0].title,
            "options": [self._to_dict(t) for t in titles],
        }
    
    def _to_dict(self, title: TitleOption) -> Dict:
        return {
            "title": title.title,
            "style": title.style,
            "score": title.score,
            "reason": title.reason,
        }
