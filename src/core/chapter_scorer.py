# -*- coding: utf-8 -*-
"""
章节质量评分系统
AI给章节打分：文笔、节奏、吸引力、逻辑一致性等多维度评分
"""
import re
from typing import Dict, List
from dataclasses import dataclass


@dataclass
class ChapterScore:
    """章节评分"""
    total_score: int          # 总分 1-100
    writing: int              # 文笔 1-10
    pacing: int               # 节奏 1-10
    attraction: int           # 吸引力 1-10
    logic: int                # 逻辑一致性 1-10
    dialogue: int             # 对话质量 1-10
    suggestions: List[str]    # 改进建议
    level: str                # 等级：优秀/良好/中等/待改进


class ChapterScorer:
    """
    章节质量评分器
    
    多维度评分：
    1. 文笔 - 用词、描写、句子结构
    2. 节奏 - 情节推进速度、张弛有度
    3. 吸引力 - 开头钩子、章末悬念
    4. 逻辑一致性 - 前后矛盾、人物行为合理性
    5. 对话质量 - 对话自然度、个性化
    """
    
    def score_chapter(self, text: str, chapter_title: str = "") -> ChapterScore:
        """
        给章节打分
        
        Args:
            text: 章节文本
            chapter_title: 章节标题
            
        Returns:
            章节评分结果
        """
        # 文笔评分
        writing_score = self._score_writing(text)
        
        # 节奏评分
        pacing_score = self._score_pacing(text)
        
        # 吸引力评分
        attraction_score = self._score_attraction(text)
        
        # 逻辑评分
        logic_score = self._score_logic(text)
        
        # 对话评分
        dialogue_score = self._score_dialogue(text)
        
        # 总分
        scores = [writing_score, pacing_score, attraction_score, logic_score, dialogue_score]
        total = sum(scores) * 2  # 转成百分制
        
        # 等级
        if total >= 90:
            level = "优秀"
        elif total >= 75:
            level = "良好"
        elif total >= 60:
            level = "中等"
        else:
            level = "待改进"
        
        # 改进建议
        suggestions = self._generate_suggestions(scores, text)
        
        return ChapterScore(
            total_score=total,
            writing=writing_score,
            pacing=pacing_score,
            attraction=attraction_score,
            logic=logic_score,
            dialogue=dialogue_score,
            suggestions=suggestions,
            level=level,
        )
    
    def _score_writing(self, text: str) -> int:
        """文笔评分"""
        score = 6
        
        # 句子长度变化（避免全是长句或短句）
        sentences = re.split(r'[。！？]', text)
        sentences = [s.strip() for s in sentences if s.strip()]
        
        if len(sentences) > 0:
            avg_len = sum(len(s) for s in sentences) / len(sentences)
            # 平均句子长度15-30字最佳
            if 15 <= avg_len <= 30:
                score += 1
            elif avg_len < 10 or avg_len > 50:
                score -= 1
        
        # 描写词丰富度
        description_words = ["看", "听", "闻", "感", "想", "说", "走", "跑"]
        found = sum(1 for w in description_words if w in text)
        if found >= 5:
            score += 1
        
        # 检查是否有太多重复词
        words = text.split()
        if len(words) > 0:
            unique_ratio = len(set(words)) / len(words)
            if unique_ratio > 0.7:
                score += 1
        
        return max(1, min(10, score))
    
    def _score_pacing(self, text: str) -> int:
        """节奏评分"""
        score = 6
        
        # 段落数量（太少说明节奏慢）
        paragraphs = text.split('\n\n')
        paragraphs = [p.strip() for p in paragraphs if p.strip()]
        
        if len(paragraphs) >= 10:
            score += 1
        elif len(paragraphs) < 5:
            score -= 1
        
        # 对话占比（对话多节奏快）
        dialogue_lines = [l for l in text.split('\n') if '"' in l or '"' in l or '"' in l]
        if len(paragraphs) > 0:
            dialogue_ratio = len(dialogue_lines) / len(paragraphs)
            if 0.2 <= dialogue_ratio <= 0.5:
                score += 1
        
        return max(1, min(10, score))
    
    def _score_attraction(self, text: str) -> int:
        """吸引力评分"""
        score = 6
        
        # 开头是否有钩子（前100字是否吸引人）
        opening = text[:200]
        hook_words = ["突然", "忽然", "就在这时", "没想到", "竟然", "居然"]
        if any(w in opening for w in hook_words):
            score += 2
        
        # 结尾是否有悬念（最后100字）
        ending = text[-200:]
        suspense_words = ["？", "……", "？？", "！", "？！"]
        if any(w in ending for w in suspense_words):
            score += 1
        
        return max(1, min(10, score))
    
    def _score_logic(self, text: str) -> int:
        """逻辑一致性评分（简化版）"""
        score = 7  # 默认给高分，因为简化版很难检测逻辑问题
        
        # 检查明显的时间矛盾
        time_words = ["今天", "明天", "昨天", "刚才", "现在", "未来"]
        found = [w for w in time_words if w in text]
        if len(found) <= 3:
            score += 1
        
        return max(1, min(10, score))
    
    def _score_dialogue(self, text: str) -> int:
        """对话质量评分"""
        score = 6
        
        # 对话数量
        dialogue_count = text.count('"') + text.count('"') + text.count('"')
        dialogue_pairs = dialogue_count // 2
        
        if dialogue_pairs >= 5:
            score += 1
        
        # 对话是否有动作描写
        action_after_dialogue = len(re.findall(r'"[^"]*"[^。！？]*[。！？]', text))
        if action_after_dialogue >= 3:
            score += 1
        
        return max(1, min(10, score))
    
    def _generate_suggestions(self, scores: List[int], text: str) -> List[str]:
        """生成改进建议"""
        suggestions = []
        
        writing, pacing, attraction, logic, dialogue = scores
        
        if writing < 6:
            suggestions.append("建议丰富描写，增加感官细节（视觉/听觉/嗅觉）")
        
        if pacing < 6:
            suggestions.append("建议增加段落分割，加入更多对话，加快节奏")
        
        if attraction < 6:
            suggestions.append("建议开头设置钩子（悬念/冲突/意外），结尾留悬念")
        
        if dialogue < 6:
            suggestions.append("建议增加对话，并在对话中加入动作和表情描写")
        
        if not suggestions:
            suggestions.append("整体质量不错，继续保持！")
        
        return suggestions
