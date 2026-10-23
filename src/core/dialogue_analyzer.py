# -*- coding: utf-8 -*-
"""
对话占比统计
统计章节中对话占比，优化节奏
"""
import re
from typing import Dict
from dataclasses import dataclass


@dataclass
class DialogueStats:
    """对话统计"""
    total_chars: int           # 总字数
    dialogue_chars: int         # 对话字数
    narration_chars: int        # 叙述字数
    dialogue_ratio: float        # 对话占比
    status: str                 # 状态评价


class DialogueAnalyzer:
    """
    对话占比统计
    
    功能：
    1. 统计对话占比
    2. 分析节奏是否合理
    3. 给出优化建议
    """
    
    def analyze(self, text: str) -> Dict:
        """
        分析对话占比
        
        Args:
            text: 章节文本
            
        Returns:
            分析结果
        """
        total = len(text)
        
        # 提取对话（引号内的内容）
        dialogue_pattern = r'["“](.*?)["”]'
        dialogues = re.findall(dialogue_pattern, text)
        dialogue_text = ''.join(dialogues)
        dialogue_chars = len(dialogue_text)
        
        narration_chars = total - dialogue_chars
        ratio = round(dialogue_chars / total * 100, 1) if total > 0 else 0
        
        # 评价
        if ratio > 60:
            status = "对话过多，可能缺乏叙述和描写"
        elif ratio < 20:
            status = "对话过少，可能过于沉闷"
        else:
            status = "对话比例适中，节奏良好"
        
        return {
            "total_chars": total,
            "dialogue_chars": dialogue_chars,
            "narration_chars": narration_chars,
            "dialogue_ratio": ratio,
            "dialogue_count": len(dialogues),
            "status": status,
        }
