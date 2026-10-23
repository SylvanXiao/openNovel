# -*- coding: utf-8 -*-
"""
读者评论情感分析
分析读者评论的情感倾向，统计好评/差评比例
"""
import re
from typing import Dict, List, Tuple
from dataclasses import dataclass


@dataclass
class CommentAnalysis:
    """评论分析结果"""
    comment: str
    sentiment: str          # 情感：positive/negative/neutral
    score: float            # 情感分 -1到1
    keywords: List[str]     # 关键词


class SentimentAnalyzer:
    """
    读者评论情感分析器
    
    基于词典的情感分析：
    1. 好评词库
    2. 差评词库
    3. 程度副词
    4. 否定词处理
    """
    
    # 好评词库
    POSITIVE_WORDS = [
        "好看", "精彩", "精彩", "喜欢", "赞", "棒", "不错", "优秀",
        "精彩", "吸引人", "好看", "神作", "必追", "超赞", "完美",
        "爽", "过瘾", "上头", "欲罢不能", "精彩", "期待",
        "作者加油", "支持", "五星", "满分", "神来之笔",
    ]
    
    # 差评词库
    NEGATIVE_WORDS = [
        "难看", "难看", "垃圾", "烂", "差", "无聊", "拖沓", "啰嗦",
        "弃书", "毒点", "恶心", "无语", "失望", "坑", "太监",
        "不合理", "逻辑混乱", "注水", "水文", "烂尾", "烂尾",
        "难看", "难看", "差劲", "稀烂", "崩盘",
    ]
    
    # 程度副词（加强语气）
    INTENSIFIERS = [
        "非常", "特别", "超级", "极其", "十分", "相当", "很",
        "太", "真的", "真", "巨", "超",
    ]
    
    # 否定词
    NEGATORS = ["不", "没", "无", "非"]
    
    def analyze_comment(self, comment: str) -> CommentAnalysis:
        """
        分析单条评论的情感
        
        Args:
            comment: 评论文本
            
        Returns:
            评论分析结果
        """
        score = 0.0
        keywords = []
        
        comment_lower = comment.lower()
        
        # 检查好评词
        for word in self.POSITIVE_WORDS:
            if word in comment_lower:
                # 检查前面有没有否定词
                idx = comment_lower.find(word)
                has_negator = any(neg in comment_lower[max(0, idx-2):idx] for neg in self.NEGATORS)
                
                if has_negator:
                    score -= 1
                else:
                    score += 1
                    keywords.append(word)
        
        # 检查差评词
        for word in self.NEGATIVE_WORDS:
            if word in comment_lower:
                idx = comment_lower.find(word)
                has_negator = any(neg in comment_lower[max(0, idx-2):idx] for neg in self.NEGATORS)
                
                if has_negator:
                    score += 1
                else:
                    score -= 1
                    keywords.append(word)
        
        # 归一化到 -1 到 1
        if score > 0:
            sentiment = "positive"
            score_normalized = min(1.0, score / 3)
        elif score < 0:
            sentiment = "negative"
            score_normalized = max(-1.0, score / 3)
        else:
            sentiment = "neutral"
            score_normalized = 0.0
        
        return CommentAnalysis(
            comment=comment,
            sentiment=sentiment,
            score=score_normalized,
            keywords=list(set(keywords)),
        )
    
    def analyze_batch(self, comments: List[str]) -> Dict:
        """
        批量分析评论
        
        Args:
            comments: 评论列表
            
        Returns:
            统计结果
        """
        analyses = [self.analyze_comment(c) for c in comments]
        
        positive_count = sum(1 for a in analyses if a.sentiment == "positive")
        negative_count = sum(1 for a in analyses if a.sentiment == "negative")
        neutral_count = sum(1 for a in analyses if a.sentiment == "neutral")
        
        total = len(comments)
        avg_score = sum(a.score for a in analyses) / total if total > 0 else 0
        
        # 提取高频关键词
        all_keywords = []
        for a in analyses:
            all_keywords.extend(a.keywords)
        
        keyword_freq = {}
        for kw in all_keywords:
            keyword_freq[kw] = keyword_freq.get(kw, 0) + 1
        
        top_keywords = sorted(keyword_freq.items(), key=lambda x: x[1], reverse=True)[:10]
        
        # 情感等级
        if avg_score > 0.3:
            sentiment_level = "非常好评"
        elif avg_score > 0.1:
            sentiment_level = "偏好评"
        elif avg_score > -0.1:
            sentiment_level = "中性"
        elif avg_score > -0.3:
            sentiment_level = "偏差评"
        else:
            sentiment_level = "非常差评"
        
        return {
            "total_comments": total,
            "positive": positive_count,
            "negative": negative_count,
            "neutral": neutral_count,
            "positive_ratio": round(positive_count / total * 100, 1) if total > 0 else 0,
            "negative_ratio": round(negative_count / total * 100, 1) if total > 0 else 0,
            "avg_score": round(avg_score, 2),
            "sentiment_level": sentiment_level,
            "top_keywords": top_keywords,
            "analyses": [a.__dict__ for a in analyses],
        }
