# -*- coding: utf-8 -*-
"""
书名A/B方案工具
AI生成多个书名方案，分析优缺点，推荐最优选择
"""
import re
from typing import List, Dict, Tuple
from dataclasses import dataclass


@dataclass
class BookTitle:
    """书名方案"""
    title: str
    style: str           # 风格：爽文/文艺/悬念等
    pros: List[str]      # 优点
    cons: List[str]      # 缺点
    score: int           # 评分 1-10
    target_audience: str  # 目标读者


# 书名风格模板
TITLE_STYLES = {
    "爽文": [
        "{主角}：{金手指}",
        "从{起点}到{终点}",
        "我在{世界}{做什么}",
        "{主角}的{金手指}时代",
        "开局{金手指}",
    ],
    "悬念": [
        "{神秘元素}",
        "最后{结局}",
        "谁是{悬念}",
        "{数字}天{秘密}",
        "{时间}，{秘密}",
    ],
    "文艺": [
        "{意象}的{意象}",
        "{时间}里的{事物}",
        "{地点}的{人物}",
        "{季节}，{情感}",
        "{事物}与{事物}",
    ],
    "奇幻": [
        "{世界}：{主角}",
        "{种族}{职业}",
        "在{世界}{做什么}",
        "{主角}的{能力}",
        "穿越之{世界}",
    ],
}


# 网文常见关键词
COMMON_KEYWORDS = {
    "都市": ["都市", "职场", "商业", "都市之"],
    "仙侠": ["仙", "道", "修真", "修仙", "天劫"],
    "玄幻": ["玄幻", "大陆", "魔法", "斗气", "武魂"],
    "历史": ["明", "唐", "宋", "清", "汉", "三国"],
    "科幻": ["星际", "未来", "机甲", "宇宙", "基因"],
}


class TitleGenerator:
    """书名生成器"""
    
    def __init__(self):
        self.styles = TITLE_STYLES
    
    def generate_titles(self, genre: str, style: str = "爽文",
                        protagonist: str = "", golden_finger: str = "",
                        count: int = 5) -> List[BookTitle]:
        """
        生成书名方案
        
        Args:
            genre: 小说类型（都市/仙侠/玄幻等）
            style: 书名风格（爽文/悬念/文艺/奇幻）
            protagonist: 主角名
            golden_finger: 金手指
            count: 生成数量
            
        Returns:
            书名方案列表
        """
        titles = []
        
        # 生成不同风格的书名
        for style_name in [style, "爽文", "悬念", "文艺"]:
            templates = self.styles.get(style_name, self.styles["爽文"])
            for template in templates[:2]:
                title = self._fill_template(template, genre, protagonist, golden_finger)
                if title and len(title) >= 3:
                    analysis = self._analyze_title(title, style_name, genre)
                    titles.append(BookTitle(
                        title=title,
                        style=style_name,
                        pros=analysis["pros"],
                        cons=analysis["cons"],
                        score=analysis["score"],
                        target_audience=analysis["target_audience"],
                    ))
        
        # 按评分排序
        titles.sort(key=lambda x: x.score, reverse=True)
        
        return titles[:count]
    
    def _fill_template(self, template: str, genre: str,
                      protagonist: str, golden_finger: str) -> str:
        """填充模板"""
        result = template
        
        # 替换主角
        if "{主角}" in result:
            result = result.replace("{主角}", protagonist or "我")
        
        # 替换金手指
        if "{金手指}" in result:
            result = result.replace("{金手指}", golden_finger or "系统")
        
        # 替换起点/终点
        if "{起点}" in result:
            starts = ["底层", "凡人", "废柴", "小人物"]
            import random
            result = result.replace("{起点}", random.choice(starts))
        
        if "{终点}" in result:
            ends = ["巅峰", "至尊", "传奇", "不朽"]
            import random
            result = result.replace("{终点}", random.choice(ends))
        
        # 替换世界
        if "{世界}" in result:
            worlds = {
                "仙侠": "修仙界",
                "玄幻": "魔法大陆",
                "都市": "都市",
                "科幻": "星际",
            }
            result = result.replace("{世界}", worlds.get(genre, "异世界"))
        
        # 替换做什么
        if "{做什么}" in result:
            actions = ["签到", "无敌", "成长", "逆袭"]
            import random
            result = result.replace("{做什么}", random.choice(actions))
        
        # 替换神秘元素
        if "{神秘元素}" in result:
            mysteries = ["消失的她", "第十三层", "最后的真相", "看不见的客人"]
            import random
            result = result.replace("{神秘元素}", random.choice(mysteries))
        
        # 替换结局
        if "{结局}" in result:
            endings = ["七天", "一夜", "最后一刻", "第三十天"]
            import random
            result = result.replace("{结局}", random.choice(endings))
        
        # 替换悬念
        if "{悬念}" in result:
            suspense = ["凶手", "真凶", "内鬼", "幕后黑手"]
            import random
            result = result.replace("{悬念}", random.choice(suspense))
        
        # 替换数字
        if "{数字}" in result:
            import random
            result = result.replace("{数字}", str(random.randint(3, 99)))
        
        # 替换秘密
        if "{秘密}" in result:
            secrets = ["秘密", "真相", "秘密", "秘密"]
            import random
            result = result.replace("{秘密}", random.choice(secrets))
        
        # 替换意象
        if "{意象}" in result:
            images = ["风", "雨", "云", "月", "星"]
            import random
            result = result.replace("{意象}", random.choice(images))
        
        # 替换时间
        if "{时间}" in result:
            times = ["夏天", "秋天", "那年", "二十年前"]
            import random
            result = result.replace("{时间}", random.choice(times))
        
        # 替换事物
        if "{事物}" in result:
            things = ["花", "树", "路", "桥", "城"]
            import random
            result = result.replace("{事物}", random.choice(things))
        
        # 替换地点
        if "{地点}" in result:
            places = ["小镇", "小城", "古城", "山村"]
            import random
            result = result.replace("{地点}", random.choice(places))
        
        # 替换人物
        if "{人物}" in result:
            people = ["少年", "少女", "旅人", "故人"]
            import random
            result = result.replace("{人物}", random.choice(people))
        
        # 替换季节
        if "{季节}" in result:
            seasons = ["春", "夏", "秋", "冬"]
            import random
            result = result.replace("{季节}", random.choice(seasons))
        
        # 替换情感
        if "{情感}" in result:
            emotions = ["离别", "思念", "重逢", "等待"]
            import random
            result = result.replace("{情感}", random.choice(emotions))
        
        # 替换种族
        if "{种族}" in result:
            races = ["人类", "精灵", "兽人", "龙族"]
            import random
            result = result.replace("{种族}", random.choice(races))
        
        # 替换职业
        if "{职业}" in result:
            jobs = ["法师", "骑士", "刺客", "牧师"]
            import random
            result = result.replace("{职业}", random.choice(jobs))
        
        # 替换能力
        if "{能力}" in result:
            abilities = ["异能", "魔法", "武技", "神通"]
            import random
            result = result.replace("{能力}", random.choice(abilities))
        
        return result
    
    def _analyze_title(self, title: str, style: str, genre: str) -> Dict:
        """分析书名优缺点"""
        pros = []
        cons = []
        score = 5
        target_audience = ""
        
        # 长度分析
        length = len(title)
        if 4 <= length <= 8:
            pros.append("长度适中，容易记忆")
            score += 1
        elif length < 4:
            cons.append("太短，信息量不足")
            score -= 1
        else:
            cons.append("太长，不容易记忆")
            score -= 1
        
        # 风格匹配
        if style == "爽文":
            if any(word in title for word in ["我", "系统", "签到", "无敌"]):
                pros.append("爽文元素明确，目标读者清晰")
                score += 2
                target_audience = "喜欢爽文的男性读者"
        
        if style == "悬念":
            if any(word in title for word in ["谁", "秘密", "真相", "消失"]):
                pros.append("悬念感强，吸引人点击")
                score += 2
                target_audience = "喜欢悬疑推理的读者"
        
        if style == "文艺":
            if any(word in title for word in ["的", "与", "和"]):
                pros.append("文艺感强，有格调")
                score += 1
                target_audience = "喜欢文艺小说的读者"
        
        # 重复字检查
        if len(set(title)) < len(title) * 0.7:
            cons.append("重复字较多，略显单调")
            score -= 1
        
        # 评分限制在1-10
        score = max(1, min(10, score))
        
        return {
            "pros": pros or ["简洁明了"],
            "cons": cons or ["需要更多亮点"],
            "score": score,
            "target_audience": target_audience or "大众读者",
        }
    
    def recommend_best(self, titles: List[BookTitle]) -> BookTitle:
        """推荐最优书名"""
        if not titles:
            return None
        return titles[0]
