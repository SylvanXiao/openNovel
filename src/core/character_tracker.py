# -*- coding: utf-8 -*-
"""
人物出场统计
统计章节中人物出场次数和出场时间点
"""
import re
from typing import Dict, List
from collections import defaultdict
from dataclasses import dataclass


@dataclass
class CharacterAppearance:
    """人物出场记录"""
    name: str                  # 人物名
    count: int                 # 出场次数
    positions: List[int]        # 出场位置（字符位置）


class CharacterTracker:
    """
    人物出场统计
    
    功能：
    1. 统计人物出场次数
    2. 记录出场位置
    3. 生成出场报告
    """
    
    def track(self, text: str, characters: List[str]) -> Dict:
        """
        统计人物出场
        
        Args:
            text: 章节文本
            characters: 人物列表
            
        Returns:
            出场统计结果
        """
        results = []
        
        for char in characters:
            positions = []
            start = 0
            while True:
                idx = text.find(char, start)
                if idx == -1:
                    break
                positions.append(idx)
                start = idx + 1
            
            results.append({
                "name": char,
                "count": len(positions),
                "positions": positions[:5],  # 只保留前5个位置
            })
        
        # 按出场次数排序
        results.sort(key=lambda x: x['count'], reverse=True)
        
        return {
            "total_characters": len(characters),
            "appearances": results,
            "most_appearing": results[0]['name'] if results else None,
        }
