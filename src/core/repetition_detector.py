# -*- coding: utf-8 -*-
"""
重复词检测工具
检测重复使用的词语/句子，帮助优化文风
"""
import re
from typing import Dict, List
from collections import Counter
from dataclasses import dataclass


@dataclass
class WordFrequency:
    """词频统计"""
    word: str                 # 词语
    count: int                # 出现次数
    ratio: float              # 占比


class RepetitionDetector:
    """
    重复词检测工具
    
    功能：
    1. 统计高频词
    2. 检测重复短语
    3. 给出优化建议
    """
    
    # 停用词（不统计的常用词）
    STOP_WORDS = {
        "的", "了", "是", "在", "他", "她", "它", "我", "你",
        "们", "这", "那", "就", "都", "而", "及", "与", "或",
        "一个", "没有", "我们", "你们", "他们", "这个", "那个",
    }
    
    def detect(self, text: str) -> Dict:
        """
        检测重复词
        
        Args:
            text: 待检测文本
            
        Returns:
            检测结果
        """
        # 分词（简单按2-4字词组统计）
        words = self._extract_words(text)
        
        # 过滤停用词
        filtered = [w for w in words if w not in self.STOP_WORDS and len(w) >= 2]
        
        # 统计词频
        counter = Counter(filtered)
        
        # 取top 10
        total = len(filtered) if filtered else 1
        top_words = []
        for word, count in counter.most_common(10):
            top_words.append({
                "word": word,
                "count": count,
                "ratio": round(count / total * 100, 1),
            })
        
        # 检测重复短语（连续重复）
        repeated_phrases = self._detect_repeated_phrases(text)
        
        # 生成建议
        suggestions = self._generate_suggestions(top_words, repeated_phrases)
        
        return {
            "total_chars": len(text),
            "total_words": total,
            "top_words": top_words,
            "repeated_phrases": repeated_phrases,
            "suggestions": suggestions,
        }
    
    def _extract_words(self, text: str) -> List[str]:
        """提取词语（简单2-4字词组）"""
        # 去掉标点
        clean = re.sub(r'[^\u4e00-\u9fa5]', '', text)
        
        words = []
        # 提取2字词
        for i in range(len(clean) - 1):
            words.append(clean[i:i+2])
        
        return words
    
    def _detect_repeated_phrases(self, text: str) -> List[str]:
        """检测重复短语"""
        phrases = []
        
        # 简单检测：找重复出现的3-5字词组
        clean = re.sub(r'[^\u4e00-\u9fa5]', '', text)
        
        for length in [3, 4, 5]:
            for i in range(len(clean) - length):
                phrase = clean[i:i+length]
                # 统计这个短语出现了几次
                count = clean.count(phrase)
                if count >= 3 and phrase not in phrases:
                    phrases.append(f"{phrase}(出现{count}次)")
        
        return phrases[:5]  # 最多返回5个
    
    def _generate_suggestions(self, top_words: List[Dict], 
                               repeated_phrases: List[str]) -> List[str]:
        """生成优化建议"""
        suggestions = []
        
        if top_words:
            top_word = top_words[0]
            if top_word['count'] > 10:
                suggestions.append(f"「{top_word['word']}」出现了{top_word['count']}次，建议适当替换同义词")
        
        if repeated_phrases:
            suggestions.append(f"发现{len(repeated_phrases)}个重复短语，建议改写避免重复")
        
        if not suggestions:
            suggestions.append("用词比较多样化，重复率较低")
        
        return suggestions
