# -*- coding: utf-8 -*-
"""
审计引擎 - 章节质量与连续性审计

功能：
1. 10维度连续性审计
2. AI痕迹规则检测
3. 题材专属规则审计
4. 生成审计报告
"""
import re
import json
from datetime import datetime
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass, field, asdict
from enum import Enum

from .genre_manager import get_genre_manager, GenreConfig


class AuditSeverity(Enum):
    """问题严重程度"""
    PASS = "pass"           # 通过
    INFO = "info"           # 提示
    WARNING = "warning"     # 警告
    ERROR = "error"         # 错误


@dataclass
class AuditIssue:
    """审计问题"""
    dimension: str          # 维度名称
    severity: AuditSeverity
    description: str        # 问题描述
    location: str = ""      # 位置（段落/行号）
    suggestion: str = ""    # 修改建议
    context: str = ""       # 相关上下文


@dataclass
class AuditResult:
    """审计结果"""
    dimension: str
    status: AuditSeverity
    score: float = 100.0
    issues: List[AuditIssue] = field(default_factory=list)
    
    def to_dict(self):
        return {
            "dimension": self.dimension,
            "status": self.status.value,
            "score": self.score,
            "issues": [
                {
                    "severity": i.severity.value,
                    "description": i.description,
                    "location": i.location,
                    "suggestion": i.suggestion
                }
                for i in self.issues
            ]
        }


@dataclass
class AuditReport:
    """审计报告"""
    chapter: int
    volume: int
    audit_time: str
    total_score: float
    dimensions: List[AuditResult]
    ai_markers: Dict[str, Any]
    summary: Dict[str, int]
    genre: str = "通用"
    genre_issues: List[Dict[str, Any]] = field(default_factory=list)
    
    def to_dict(self):
        return {
            "chapter": self.chapter,
            "volume": self.volume,
            "audit_time": self.audit_time,
            "total_score": self.total_score,
            "dimensions": [d.to_dict() for d in self.dimensions],
            "ai_markers": self.ai_markers,
            "summary": self.summary,
            "genre": self.genre,
            "genre_issues": self.genre_issues,
        }


# AI标记词库
AI_MARKERS = {
    "high_frequency": [
        # 比喻词
        "仿佛", "宛如", "恍若", "犹如", "好似", "如同",
        # 突变词
        "忽然", "突然", "猛地", "骤然", "陡然", "顷刻间",
        # 惊讶词
        "竟然", "居然", "不禁", "不由得", "忍不住",
        # 程度词
        "微微", "轻轻", "缓缓", "渐渐", "慢慢", "淡淡",
        # 常见套话
        "心中一动", "心下暗想", "不知为何", "莫名的",
    ],
    "cliche_openings": [
        "阳光透过", "阳光洒落", "晨光微露", "夕阳西下",
        "夜幕降临", "月光如水", "繁星点点",
    ],
    "formulaic_transitions": [
        "然而", "但是", "却", "可是", "不过",
        "与此同时", "就在这时", "恰在此时",
    ],
}

# 限制阈值
LIMITS = {
    "high_frequency_per_3000": 3,      # 高频词每3000字出现次数
    "cliche_opening_per_chapter": 1,    # 套路开头每章次数
    "formulaic_transition_ratio": 0.2,  # 公式化转折占比
    "paragraph_variance_min": 0.3,      # 段落长度方差最小值
}


class AuditEngine:
    """审计引擎"""
    
    DIMENSION_NAMES = [
        "时间线",
        "角色位置", 
        "角色行为",
        "物品一致",
        "信息边界",
        "伏笔冲突",
        "设定冲突",
        "关系一致",
        "资源合理",
        "词汇疲劳"
    ]
    
    def __init__(self):
        self.ai_markers = AI_MARKERS
        self.limits = LIMITS
    
    def audit_chapter(
        self,
        content: str,
        chapter: int,
        volume: int,
        world_state: Dict = None,
        previous_chapters: List[Dict] = None,
        foreshadows: List[Dict] = None,
        characters: Dict = None,
        genre: str = "通用"
    ) -> AuditReport:
        """
        审计章节
        
        Args:
            content: 章节内容
            chapter: 章节号
            volume: 卷号
            world_state: 世界状态（真相文件）
            previous_chapters: 前几章摘要
            foreshadows: 伏笔列表
            characters: 角色状态
            genre: 题材类型
            
        Returns:
            AuditReport: 审计报告
        """
        results = []
        
        # 获取题材配置
        genre_manager = get_genre_manager()
        genre_config = genre_manager.get_genre(genre)
        audit_weights = genre_config.audit_weights
        
        # 1. AI痕迹检测（规则检测，不消耗LLM）
        ai_markers_result = self._detect_ai_markers(content, genre)
        
        # 2. 10维度审计
        for dim in self.DIMENSION_NAMES:
            result = self._audit_dimension(
                dim, content, world_state, previous_chapters, 
                foreshadows, characters
            )
            # 应用题材权重
            weight = audit_weights.get(dim, 1.0)
            result.score = result.score * weight
            results.append(result)
        
        # 3. 题材专属审计
        genre_issues = self._audit_genre_rules(content, genre_config)
        
        # 计算总分（考虑权重）
        total_weight = sum(audit_weights.get(dim, 1.0) for dim in self.DIMENSION_NAMES)
        weighted_score = sum(
            r.score * audit_weights.get(r.dimension, 1.0) 
            for r in results
        )
        total_score = weighted_score / total_weight if total_weight > 0 else 0
        
        # 题材违规扣分
        genre_penalty = len(genre_issues) * 5
        total_score = max(total_score - genre_penalty, 0)
        
        # 统计摘要
        summary = {
            "pass": len([r for r in results if r.status == AuditSeverity.PASS]),
            "info": len([r for r in results if r.status == AuditSeverity.INFO]),
            "warning": len([r for r in results if r.status == AuditSeverity.WARNING]),
            "error": len([r for r in results if r.status == AuditSeverity.ERROR]),
        }
        
        return AuditReport(
            chapter=chapter,
            volume=volume,
            audit_time=datetime.now().isoformat(),
            total_score=round(total_score, 1),
            dimensions=results,
            ai_markers=ai_markers_result,
            summary=summary,
            genre=genre,
            genre_issues=genre_issues,
        )
    
    def _audit_genre_rules(self, content: str, genre_config: GenreConfig) -> List[Dict[str, Any]]:
        """审计题材专属规则"""
        issues = []
        
        # 1. 检查叙述规则
        for rule in genre_config.narrative_rules:
            if rule.forbidden in content:
                issues.append({
                    "type": "narrative_rule",
                    "forbidden": rule.forbidden,
                    "preferred": rule.preferred,
                    "reason": rule.reason,
                })
        
        # 2. 检查疲劳词
        fatigue_words = genre_config.fatigue_words
        for word in fatigue_words:
            count = content.count(word)
            if count > 2:  # 同一疲劳词出现超过2次
                issues.append({
                    "type": "fatigue_word",
                    "word": word,
                    "count": count,
                    "message": f"题材疲劳词「{word}」出现{count}次",
                })
        
        # 3. 检查禁止事项（简单关键词匹配）
        for prohibition in genre_config.prohibitions:
            # 提取关键词
            keywords = [w for w in prohibition.split() if len(w) > 1]
            for kw in keywords:
                if kw in content:
                    issues.append({
                        "type": "prohibition",
                        "rule": prohibition,
                        "keyword": kw,
                    })
                    break
        
        return issues
    def _audit_dimension(
        self,
        dimension: str,
        content: str,
        world_state: Dict,
        previous_chapters: List[Dict],
        foreshadows: List[Dict],
        characters: Dict
    ) -> AuditResult:
        """审计单个维度"""
        
        if dimension == "时间线":
            return self._audit_timeline(content, world_state, previous_chapters)
        elif dimension == "角色位置":
            return self._audit_character_location(content, characters)
        elif dimension == "角色行为":
            return self._audit_character_behavior(content, characters)
        elif dimension == "物品一致":
            return self._audit_item_consistency(content, world_state)
        elif dimension == "信息边界":
            return self._audit_info_boundary(content, characters)
        elif dimension == "伏笔冲突":
            return self._audit_foreshadow_conflict(content, foreshadows)
        elif dimension == "设定冲突":
            return self._audit_setting_conflict(content, world_state)
        elif dimension == "关系一致":
            return self._audit_relationship(content, characters)
        elif dimension == "资源合理":
            return self._audit_resource(content, world_state)
        elif dimension == "词汇疲劳":
            return self._audit_word_fatigue(content)
        
        return AuditResult(dimension=dimension, status=AuditSeverity.PASS)
    
    # ========== AI痕迹检测 ==========
    
    def _detect_ai_markers(self, content: str, genre: str = "通用") -> Dict[str, Any]:
        """检测AI痕迹"""
        word_count = len(content)
        results = {
            "word_count": word_count,
            "high_frequency": {},
            "cliche_openings": [],
            "formulaic_transitions": {},
            "paragraph_analysis": {},
            "issues": [],
            "genre_fatigue": {},
        }
        
        # 获取题材特定疲劳词
        try:
            genre_manager = get_genre_manager()
            genre_fatigue_words = genre_manager.get_fatigue_words(genre)
        except:
            genre_fatigue_words = []
        
        # 1. 高频词检测
        for marker in self.ai_markers["high_frequency"]:
            count = content.count(marker)
            if count > 0:
                results["high_frequency"][marker] = count
                
                # 检查是否超过阈值
                threshold = self.limits["high_frequency_per_3000"] * (word_count / 3000)
                if count > threshold:
                    results["issues"].append({
                        "type": "high_frequency",
                        "marker": marker,
                        "count": count,
                        "threshold": round(threshold, 1),
                        "message": f"「{marker}」出现{count}次，超过建议值{round(threshold, 1)}"
                    })
        
        # 1.5 题材疲劳词检测
        for marker in genre_fatigue_words:
            count = content.count(marker)
            if count > 0:
                results["genre_fatigue"][marker] = count
                if count > 1:
                    results["issues"].append({
                        "type": "genre_fatigue",
                        "marker": marker,
                        "count": count,
                        "genre": genre,
                        "message": f"「{marker}」在{genre}题材中出现{count}次，建议减少使用"
                    })
        
        # 2. 套路开头检测
        first_500_chars = content[:500]
        for opening in self.ai_markers["cliche_openings"]:
            if opening in first_500_chars:
                results["cliche_openings"].append(opening)
        
        if len(results["cliche_openings"]) > self.limits["cliche_opening_per_chapter"]:
            results["issues"].append({
                "type": "cliche_opening",
                "markers": results["cliche_openings"],
                "message": f"发现套路开头：{', '.join(results['cliche_openings'])}"
            })
        
        # 3. 公式化转折检测
        paragraphs = [p.strip() for p in content.split('\n\n') if p.strip()]
        transition_count = 0
        for marker in self.ai_markers["formulaic_transitions"]:
            # 检查是否在段落开头
            for p in paragraphs:
                if p.startswith(marker):
                    transition_count += 1
                    if marker not in results["formulaic_transitions"]:
                        results["formulaic_transitions"][marker] = 0
                    results["formulaic_transitions"][marker] += 1
        
        if paragraphs:
            ratio = transition_count / len(paragraphs)
            results["paragraph_analysis"]["transition_ratio"] = round(ratio, 2)
            
            if ratio > self.limits["formulaic_transition_ratio"]:
                results["issues"].append({
                    "type": "formulaic_transition",
                    "ratio": round(ratio, 2),
                    "threshold": self.limits["formulaic_transition_ratio"],
                    "message": f"公式化转折占比{round(ratio*100, 1)}%，超过建议值{self.limits['formulaic_transition_ratio']*100}%"
                })
        
        # 4. 段落长度分析
        if paragraphs:
            lengths = [len(p) for p in paragraphs]
            avg_length = sum(lengths) / len(lengths)
            variance = sum((l - avg_length) ** 2 for l in lengths) / len(lengths)
            std_dev = variance ** 0.5
            
            # 计算变异系数
            cv = std_dev / avg_length if avg_length > 0 else 0
            results["paragraph_analysis"]["avg_length"] = round(avg_length, 1)
            results["paragraph_analysis"]["std_dev"] = round(std_dev, 1)
            results["paragraph_analysis"]["cv"] = round(cv, 2)
            
            # 段落过于整齐可能是AI生成
            if cv < self.limits["paragraph_variance_min"]:
                results["issues"].append({
                    "type": "paragraph_variance",
                    "cv": round(cv, 2),
                    "threshold": self.limits["paragraph_variance_min"],
                    "message": f"段落长度变异系数{round(cv, 2)}过低，段落过于整齐"
                })
        
        return results
    
    # ========== 10维度审计实现 ==========
    
    def _audit_timeline(
        self,
        content: str,
        world_state: Dict,
        previous_chapters: List[Dict]
    ) -> AuditResult:
        """审计时间线"""
        issues = []
        score = 100.0
        
        # 提取时间相关词
        time_patterns = [
            r'(\d+年)', r'(\d+月)', r'(\d+日)', r'(\d+时)',
            r'(昨天|今天|明天|前天|后天)',
            r'(早上|中午|下午|傍晚|晚上|深夜|凌晨)',
        ]
        
        found_times = []
        for pattern in time_patterns:
            matches = re.findall(pattern, content)
            found_times.extend(matches)
        
        # 检查时间跳跃是否合理（简单规则）
        time_jump_patterns = [
            r'(\d+)年后', r'(\d+)个月后', r'(\d+)天后',
        ]
        
        for pattern in time_jump_patterns:
            matches = re.findall(pattern, content)
            for match in matches:
                try:
                    num = int(match)
                    if num > 30:  # 大跨度时间跳跃
                        issues.append(AuditIssue(
                            dimension="时间线",
                            severity=AuditSeverity.WARNING,
                            description=f"检测到大跨度时间跳跃：{match}",
                            suggestion="确认时间跳跃是否有必要，建议添加过渡描写"
                        ))
                        score -= 5
                except:
                    pass
        
        status = AuditSeverity.PASS if not issues else AuditSeverity.WARNING
        return AuditResult(
            dimension="时间线",
            status=status,
            score=max(score, 0),
            issues=issues
        )
    
    def _audit_character_location(
        self,
        content: str,
        characters: Dict
    ) -> AuditResult:
        """审计角色位置一致性"""
        issues = []
        score = 100.0
        
        # 简单规则：检测角色是否"瞬移"
        # 实际应该结合真相文件中的位置信息
        
        location_keywords = [
            "研究所", "实验室", "办公室", "家", "房间", "街道", "城市"
        ]
        
        # 检查同一位置在短时间内出现太多变化
        found_locations = []
        for loc in location_keywords:
            if loc in content:
                found_locations.append(loc)
        
        # 如果场景切换太快（没有过渡）
        if len(found_locations) > 3:
            paragraphs = content.split('\n\n')
            location_changes = 0
            for i, p in enumerate(paragraphs[1:], 1):
                prev_locs = [l for l in location_keywords if l in paragraphs[i-1]]
                curr_locs = [l for l in location_keywords if l in p]
                if prev_locs and curr_locs and set(prev_locs) != set(curr_locs):
                    location_changes += 1
            
            if location_changes > 2:
                issues.append(AuditIssue(
                    dimension="角色位置",
                    severity=AuditSeverity.INFO,
                    description=f"检测到{location_changes}次场景切换",
                    suggestion="场景切换较多，确认是否有足够的过渡描写"
                ))
                score -= 5
        
        status = AuditSeverity.PASS if not issues else AuditSeverity.INFO
        return AuditResult(
            dimension="角色位置",
            status=status,
            score=max(score, 0),
            issues=issues
        )
    
    def _audit_character_behavior(
        self,
        content: str,
        characters: Dict
    ) -> AuditResult:
        """审计角色行为一致性（OOC检测）"""
        issues = []
        score = 100.0
        
        # 检测极端情绪词（可能OOC）
        extreme_emotions = [
            "暴怒", "疯狂", "歇斯底里", "失去理智",
            "绝望", "崩溃", "彻底放弃"
        ]
        
        for emotion in extreme_emotions:
            if emotion in content:
                issues.append(AuditIssue(
                    dimension="角色行为",
                    severity=AuditSeverity.INFO,
                    description=f"检测到极端情绪表达：「{emotion}」",
                    suggestion="确认是否符合角色性格设定"
                ))
                score -= 2
        
        status = AuditSeverity.PASS if not issues else AuditSeverity.INFO
        return AuditResult(
            dimension="角色行为",
            status=status,
            score=max(score, 0),
            issues=issues
        )
    
    def _audit_item_consistency(
        self,
        content: str,
        world_state: Dict
    ) -> AuditResult:
        """审计物品一致性"""
        issues = []
        score = 100.0
        
        # 检测物品凭空出现/消失的简单规则
        item_patterns = [
            r'拿出([^，。！？]{2,10})',
            r'取出([^，。！？]{2,10})',
            r'从([^，。！？]{2,10})中取出',
        ]
        
        found_items = []
        for pattern in item_patterns:
            matches = re.findall(pattern, content)
            found_items.extend(matches)
        
        # 如果物品出现但没有前置说明
        # （实际应该对比真相文件中的物品列表）
        
        status = AuditSeverity.PASS
        return AuditResult(
            dimension="物品一致",
            status=status,
            score=score,
            issues=issues
        )
    
    def _audit_info_boundary(
        self,
        content: str,
        characters: Dict
    ) -> AuditResult:
        """审计信息边界（角色不应知道的信息）"""
        issues = []
        score = 100.0
        
        # 检测"知道"类表述
        know_patterns = [
            r'([^，。]{2,10})知道',
            r'([^，。]{2,10})明白',
            r'([^，。]{2,10})意识到',
        ]
        
        found_knowledge = []
        for pattern in know_patterns:
            matches = re.findall(pattern, content)
            found_knowledge.extend(matches)
        
        # 如果角色"知道"了不应该知道的事情
        # （需要结合真相文件判断）
        
        status = AuditSeverity.PASS
        return AuditResult(
            dimension="信息边界",
            status=status,
            score=score,
            issues=issues
        )
    
    def _audit_foreshadow_conflict(
        self,
        content: str,
        foreshadows: List[Dict]
    ) -> AuditResult:
        """审计伏笔冲突"""
        issues = []
        score = 100.0
        
        if not foreshadows:
            return AuditResult(
                dimension="伏笔冲突",
                status=AuditSeverity.PASS,
                score=100.0
            )
        
        # 检查是否有与已有伏笔矛盾的情节
        for fs in foreshadows:
            desc = fs.get("description", "")
            if desc and desc in content:
                # 检查是否在预期章节回收
                expected = fs.get("expected_chapter")
                if expected:
                    issues.append(AuditIssue(
                        dimension="伏笔冲突",
                        severity=AuditSeverity.INFO,
                        description=f"本章涉及伏笔：「{desc}」",
                        suggestion="确认是否需要在本章回收此伏笔"
                    ))
        
        status = AuditSeverity.PASS if not issues else AuditSeverity.INFO
        return AuditResult(
            dimension="伏笔冲突",
            status=status,
            score=max(score, 0),
            issues=issues
        )
    
    def _audit_setting_conflict(
        self,
        content: str,
        world_state: Dict
    ) -> AuditResult:
        """审计设定冲突"""
        issues = []
        score = 100.0
        
        # 检查是否有与世界观数据矛盾的设定
        # （需要结合真相文件）
        
        status = AuditSeverity.PASS
        return AuditResult(
            dimension="设定冲突",
            status=status,
            score=score,
            issues=issues
        )
    
    def _audit_relationship(
        self,
        content: str,
        characters: Dict
    ) -> AuditResult:
        """审计角色关系一致性"""
        issues = []
        score = 100.0
        
        # 检测关系突变
        relationship_changes = [
            "突然变得", "态度转变", "反目成仇", "化敌为友",
        ]
        
        for change in relationship_changes:
            if change in content:
                issues.append(AuditIssue(
                    dimension="关系一致",
                    severity=AuditSeverity.INFO,
                    description=f"检测到关系变化表述：「{change}」",
                    suggestion="确认关系变化是否有足够的铺垫"
                ))
                score -= 3
        
        status = AuditSeverity.PASS if not issues else AuditSeverity.INFO
        return AuditResult(
            dimension="关系一致",
            status=status,
            score=max(score, 0),
            issues=issues
        )
    
    def _audit_resource(
        self,
        content: str,
        world_state: Dict
    ) -> AuditResult:
        """审计资源合理性"""
        issues = []
        score = 100.0
        
        # 检测资源数量变化
        resource_patterns = [
            r'(\d+)两?银子', r'(\d+)金?币', r'(\d+)块?钱',
            r'(\d+)点?灵力', r'(\d+)点?魔力',
        ]
        
        for pattern in resource_patterns:
            matches = re.findall(pattern, content)
            if matches:
                for m in matches:
                    try:
                        num = int(m)
                        if num > 10000:  # 异常大的数值
                            issues.append(AuditIssue(
                                dimension="资源合理",
                                severity=AuditSeverity.INFO,
                                description=f"检测到较大资源数值：{m}",
                                suggestion="确认数值是否合理"
                            ))
                    except:
                        pass
        
        status = AuditSeverity.PASS if not issues else AuditSeverity.INFO
        return AuditResult(
            dimension="资源合理",
            status=status,
            score=max(score, 0),
            issues=issues
        )
    
    def _audit_word_fatigue(self, content: str) -> AuditResult:
        """审计词汇疲劳（重复词汇）"""
        issues = []
        score = 100.0
        
        # 使用AI痕迹检测结果
        ai_result = self._detect_ai_markers(content)
        
        # 处理高频词问题
        for issue in ai_result.get("issues", []):
            if issue["type"] == "high_frequency":
                issues.append(AuditIssue(
                    dimension="词汇疲劳",
                    severity=AuditSeverity.WARNING,
                    description=issue["message"],
                    suggestion=f"尝试替换为同义词或减少使用"
                ))
                score -= 5
        
        # 检测段落整齐问题
        if ai_result["paragraph_analysis"].get("cv", 1) < self.limits["paragraph_variance_min"]:
            issues.append(AuditIssue(
                dimension="词汇疲劳",
                severity=AuditSeverity.WARNING,
                description="段落长度过于整齐，可能影响阅读节奏",
                suggestion="适当调整段落长度，增加变化"
            ))
            score -= 10
        
        status = AuditSeverity.PASS if not issues else AuditSeverity.WARNING
        return AuditResult(
            dimension="词汇疲劳",
            status=status,
            score=max(score, 0),
            issues=issues
        )
    
    def get_quick_stats(self, content: str) -> Dict[str, Any]:
        """获取快速统计（不生成完整报告）"""
        ai_result = self._detect_ai_markers(content)
        return {
            "word_count": ai_result["word_count"],
            "ai_marker_count": len(ai_result["issues"]),
            "high_frequency_total": sum(ai_result["high_frequency"].values()),
            "has_issues": len(ai_result["issues"]) > 0
        }


# 全局实例
_audit_engine: Optional[AuditEngine] = None


def get_audit_engine() -> AuditEngine:
    """获取审计引擎实例"""
    global _audit_engine
    if _audit_engine is None:
        _audit_engine = AuditEngine()
    return _audit_engine
