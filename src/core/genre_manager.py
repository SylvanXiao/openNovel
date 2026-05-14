# -*- coding: utf-8 -*-
"""
题材规则系统 - 不同题材的专属创作规则

支持题材：
- 玄幻：战力体系、升级节奏
- 仙侠：修炼体系、天道规则
- 都市：年代考据、无战力
- 科幻：科技逻辑、硬核设定
- 恐怖：氛围递进、克制叙事
- 通用：最小化规则
"""
import os
import json
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field, asdict
from enum import Enum


class GenreType(Enum):
    """题材类型"""
    XUANHUAN = "玄幻"
    XIANXIA = "仙侠"
    URBAN = "都市"
    SCIFI = "科幻"
    HORROR = "恐怖"
    GENERAL = "通用"


@dataclass
class NarrativeRule:
    """叙述规则"""
    forbidden: str           # 禁止的表述
    preferred: str           # 推荐的表述
    reason: str              # 原因说明


@dataclass
class PowerLevel:
    """战力等级"""
    name: str
    rank: int
    description: str
    abilities: List[str] = field(default_factory=list)


@dataclass
class GenreConfig:
    """题材配置"""
    name: str
    genre_type: GenreType
    
    # 战力体系
    power_system_enabled: bool = False
    power_levels: List[PowerLevel] = field(default_factory=list)
    upgrade_rhythm: str = ""  # 升级节奏说明
    
    # 叙述规则
    narrative_rules: List[NarrativeRule] = field(default_factory=list)
    
    # 禁止事项
    prohibitions: List[str] = field(default_factory=list)
    
    # 疲劳词库（该题材特有的过度使用词）
    fatigue_words: List[str] = field(default_factory=list)
    
    # 审计维度权重（不同题材关注点不同）
    audit_weights: Dict[str, float] = field(default_factory=lambda: {
        "时间线": 1.0,
        "角色位置": 1.0,
        "角色行为": 1.0,
        "物品一致": 1.0,
        "信息边界": 1.0,
        "伏笔冲突": 1.0,
        "设定冲突": 1.5,  # 设定冲突默认权重更高
        "关系一致": 1.0,
        "资源合理": 1.0,
        "词汇疲劳": 1.0,
    })
    
    def to_dict(self):
        return {
            "name": self.name,
            "genre_type": self.genre_type.value,
            "power_system_enabled": self.power_system_enabled,
            "power_levels": [asdict(l) for l in self.power_levels],
            "upgrade_rhythm": self.upgrade_rhythm,
            "narrative_rules": [
                {"forbidden": r.forbidden, "preferred": r.preferred, "reason": r.reason}
                for r in self.narrative_rules
            ],
            "prohibitions": self.prohibitions,
            "fatigue_words": self.fatigue_words,
            "audit_weights": self.audit_weights,
        }
    
    @classmethod
    def from_dict(cls, data: Dict) -> 'GenreConfig':
        config = cls(
            name=data.get("name", "通用"),
            genre_type=GenreType(data.get("genre_type", "通用")),
            power_system_enabled=data.get("power_system_enabled", False),
            upgrade_rhythm=data.get("upgrade_rhythm", ""),
            prohibitions=data.get("prohibitions", []),
            fatigue_words=data.get("fatigue_words", []),
            audit_weights=data.get("audit_weights", {}),
        )
        
        # 解析战力等级
        for level_data in data.get("power_levels", []):
            config.power_levels.append(PowerLevel(
                name=level_data.get("name", ""),
                rank=level_data.get("rank", 0),
                description=level_data.get("description", ""),
                abilities=level_data.get("abilities", []),
            ))
        
        # 解析叙述规则
        for rule_data in data.get("narrative_rules", []):
            config.narrative_rules.append(NarrativeRule(
                forbidden=rule_data.get("forbidden", ""),
                preferred=rule_data.get("preferred", ""),
                reason=rule_data.get("reason", ""),
            ))
        
        return config


# 预定义题材配置
GENRE_CONFIGS: Dict[str, GenreConfig] = {}


def _init_xuanhuan():
    """初始化玄幻题材"""
    config = GenreConfig(
        name="玄幻",
        genre_type=GenreType.XUANHUAN,
        power_system_enabled=True,
        upgrade_rhythm="每50章升级一次，每次提升一个小境界",
    )
    
    # 战力等级
    config.power_levels = [
        PowerLevel("淬体", 1, "锻体强身，气血如龙"),
        PowerLevel("开脉", 2, "打通经脉，灵力运转"),
        PowerLevel("灵海", 3, "丹田化海，灵力如潮"),
        PowerLevel("金丹", 4, "结丹凝神，法力无边"),
        PowerLevel("元婴", 5, "元婴出窍，移山填海"),
        PowerLevel("化神", 6, "神念通达，遨游天地"),
        PowerLevel("返虚", 7, "虚妄归真，超凡入圣"),
        PowerLevel("合道", 8, "合道天地，与道同存"),
    ]
    
    # 叙述规则
    config.narrative_rules = [
        NarrativeRule(
            forbidden="火元从12缕增加到24缕",
            preferred="手臂比先前有力了，握拳时指骨发紧",
            reason="避免数值化表达，用感官描写替代"
        ),
        NarrativeRule(
            forbidden="他的实力提升了10%",
            preferred="气息比之前凝实了几分",
            reason="实力提升用气势、眼神等描写"
        ),
        NarrativeRule(
            forbidden="一道剑气飞出",
            preferred="剑光如虹，破空而去",
            reason="招式描写要有画面感"
        ),
    ]
    
    # 禁止事项
    config.prohibitions = [
        "主角关键时刻心软放走敌人",
        "无意义后宫暧昧拖剧情",
        "配角戏份喧宾夺主",
        "打脸套路反复使用",
        "反派智商突然下降",
    ]
    
    # 疲劳词
    config.fatigue_words = [
        "瞳孔骤缩", "不可置信", "脸色大变",
        "倒吸一口凉气", "心中一凛", "杀意弥漫",
        "威压滔天", "气势如虹", "恐怖如斯",
    ]
    
    # 审计权重
    config.audit_weights = {
        "时间线": 1.0,
        "角色位置": 1.0,
        "角色行为": 1.0,
        "物品一致": 1.0,
        "信息边界": 1.0,
        "伏笔冲突": 1.2,
        "设定冲突": 2.0,  # 玄幻设定冲突更重要
        "关系一致": 1.0,
        "资源合理": 1.5,  # 灵石、丹药等资源
        "词汇疲劳": 1.2,
    }
    
    GENRE_CONFIGS["玄幻"] = config


def _init_xianxia():
    """初始化仙侠题材"""
    config = GenreConfig(
        name="仙侠",
        genre_type=GenreType.XIANXIA,
        power_system_enabled=True,
        upgrade_rhythm="悟道机缘，循序渐进",
    )
    
    # 战力等级
    config.power_levels = [
        PowerLevel("练气", 1, "引气入体，初窥门径"),
        PowerLevel("筑基", 2, "铸就道基，稳固根基"),
        PowerLevel("金丹", 3, "结丹凝道，法力自生"),
        PowerLevel("元婴", 4, "元婴化形，神游太虚"),
        PowerLevel("化神", 5, "元神化形，天人合一"),
        PowerLevel("炼虚", 6, "炼虚合道，参悟法则"),
        PowerLevel("大乘", 7, "功德圆满，渡劫飞升"),
    ]
    
    # 叙述规则
    config.narrative_rules = [
        NarrativeRule(
            forbidden="他修炼了一天就突破了",
            preferred="闭关三月，终于参透了这道关隘",
            reason="修仙需要时间积累"
        ),
        NarrativeRule(
            forbidden="法术威力巨大",
            preferred="灵力激荡，天地变色",
            reason="仙侠描写要有意境"
        ),
    ]
    
    # 禁止事项
    config.prohibitions = [
        "逆天改命太随意",
        "因果循环不顾",
        "天道规则前后矛盾",
        "道心不稳却屡次突破",
    ]
    
    # 疲劳词
    config.fatigue_words = [
        "道心", "天机", "因果", "劫数",
        "逆天", "飞升", "渡劫", "机缘",
    ]
    
    GENRE_CONFIGS["仙侠"] = config


def _init_urban():
    """初始化都市题材"""
    config = GenreConfig(
        name="都市",
        genre_type=GenreType.URBAN,
        power_system_enabled=False,
    )
    
    # 叙述规则
    config.narrative_rules = [
        NarrativeRule(
            forbidden="他一拳打爆了汽车",
            preferred="他猛地一击，车身凹陷下去",
            reason="都市题材保持现实感"
        ),
        NarrativeRule(
            forbidden="公司市值百亿",
            preferred="公司规模在行业里数一数二",
            reason="避免过度数值化"
        ),
    ]
    
    # 禁止事项
    config.prohibitions = [
        "年代背景混乱",
        "科技水平超前",
        "法律常识错误",
        "经济常识错误",
    ]
    
    # 审计权重
    config.audit_weights = {
        "时间线": 1.5,  # 都市时间线更重要
        "角色位置": 1.2,
        "角色行为": 1.2,
        "物品一致": 1.0,
        "信息边界": 1.0,
        "伏笔冲突": 1.0,
        "设定冲突": 1.0,
        "关系一致": 1.2,
        "资源合理": 1.5,  # 金钱追踪
        "词汇疲劳": 1.0,
    }
    
    GENRE_CONFIGS["都市"] = config


def _init_scifi():
    """初始化科幻题材"""
    config = GenreConfig(
        name="科幻",
        genre_type=GenreType.SCIFI,
        power_system_enabled=False,
    )
    
    # 叙述规则
    config.narrative_rules = [
        NarrativeRule(
            forbidden="飞船瞬间跨越了100光年",
            preferred="曲率引擎启动，星图上的坐标开始闪烁",
            reason="科幻需要技术合理性"
        ),
        NarrativeRule(
            forbidden="量子纠缠通讯",
            preferred="通过量子中继站建立通讯链路",
            reason="避免科学常识错误"
        ),
    ]
    
    # 禁止事项
    config.prohibitions = [
        "违反物理定律",
        "科技水平前后矛盾",
        "太空战斗无视物理",
        "时间旅行逻辑混乱",
    ]
    
    # 疲劳词
    config.fatigue_words = [
        "量子", "纳米", "维度", "熵增",
        "奇点", "虫洞", "暗物质",
    ]
    
    # 审计权重
    config.audit_weights = {
        "时间线": 1.2,
        "角色位置": 1.0,
        "角色行为": 1.0,
        "物品一致": 1.5,
        "信息边界": 1.0,
        "伏笔冲突": 1.0,
        "设定冲突": 2.0,  # 科幻设定一致性极重要
        "关系一致": 1.0,
        "资源合理": 1.0,
        "词汇疲劳": 1.0,
    }
    
    GENRE_CONFIGS["科幻"] = config


def _init_horror():
    """初始化恐怖题材"""
    config = GenreConfig(
        name="恐怖",
        genre_type=GenreType.HORROR,
        power_system_enabled=False,
    )
    
    # 叙述规则
    config.narrative_rules = [
        NarrativeRule(
            forbidden="他吓得魂飞魄散",
            preferred="他感到后背一阵发凉，像是有什么东西贴着皮肤",
            reason="恐怖需要克制叙事"
        ),
        NarrativeRule(
            forbidden="一个鬼影冲了过来",
            preferred="暗处传来窸窣声，像是有人在靠近",
            reason="恐怖在于未知和暗示"
        ),
    ]
    
    # 禁止事项
    config.prohibitions = [
        "过度描写血腥",
        "恐怖元素过度解释",
        "氛围突然崩塌",
        "主角无敌碾压",
    ]
    
    # 疲劳词
    config.fatigue_words = [
        "阴森", "诡异", "恐怖", "毛骨悚然",
        "不寒而栗", "脊背发凉", "死一般的寂静",
    ]
    
    GENRE_CONFIGS["恐怖"] = config


def _init_general():
    """初始化通用题材"""
    config = GenreConfig(
        name="通用",
        genre_type=GenreType.GENERAL,
        power_system_enabled=False,
    )
    
    # 最小化规则
    config.narrative_rules = []
    config.prohibitions = [
        "角色行为前后矛盾",
        "情节逻辑不通",
    ]
    config.fatigue_words = []
    
    GENRE_CONFIGS["通用"] = config


def init_all_genres():
    """初始化所有题材配置"""
    _init_xuanhuan()
    _init_xianxia()
    _init_urban()
    _init_scifi()
    _init_horror()
    _init_general()


# 初始化
init_all_genres()


class GenreManager:
    """题材管理器"""
    
    def __init__(self, config_dir: str = "templates/genres"):
        self.config_dir = config_dir
        self.custom_configs: Dict[str, GenreConfig] = {}
        self._load_custom_configs()
    
    def _load_custom_configs(self):
        """加载自定义题材配置"""
        if os.path.exists(self.config_dir):
            for filename in os.listdir(self.config_dir):
                if filename.endswith(".json"):
                    filepath = os.path.join(self.config_dir, filename)
                    try:
                        with open(filepath, "r", encoding="utf-8") as f:
                            data = json.load(f)
                            config = GenreConfig.from_dict(data)
                            self.custom_configs[config.name] = config
                    except Exception as e:
                        print(f"Failed to load genre config {filename}: {e}")
    
    def get_genre(self, genre_name: str) -> GenreConfig:
        """获取题材配置"""
        # 优先返回自定义配置
        if genre_name in self.custom_configs:
            return self.custom_configs[genre_name]
        
        # 返回预定义配置
        if genre_name in GENRE_CONFIGS:
            return GENRE_CONFIGS[genre_name]
        
        # 返回通用配置
        return GENRE_CONFIGS["通用"]
    
    def list_genres(self) -> List[str]:
        """列出所有可用题材"""
        genres = list(GENRE_CONFIGS.keys())
        genres.extend([k for k in self.custom_configs.keys() if k not in genres])
        return genres
    
    def save_custom_genre(self, config: GenreConfig):
        """保存自定义题材配置"""
        os.makedirs(self.config_dir, exist_ok=True)
        filepath = os.path.join(self.config_dir, f"{config.name}.json")
        
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(config.to_dict(), f, ensure_ascii=False, indent=2)
        
        self.custom_configs[config.name] = config
    
    def get_fatigue_words(self, genre_name: str) -> List[str]:
        """获取题材疲劳词库"""
        config = self.get_genre(genre_name)
        return config.fatigue_words
    
    def get_narrative_rules(self, genre_name: str) -> List[NarrativeRule]:
        """获取叙述规则"""
        config = self.get_genre(genre_name)
        return config.narrative_rules
    
    def get_audit_weights(self, genre_name: str) -> Dict[str, float]:
        """获取审计权重"""
        config = self.get_genre(genre_name)
        return config.audit_weights
    
    def check_prohibition(self, genre_name: str, content: str) -> List[str]:
        """检查是否违反禁止事项"""
        config = self.get_genre(genre_name)
        violations = []
        
        for prohibition in config.prohibitions:
            # 简单关键词检查（实际可用LLM做语义检查）
            keywords = prohibition.split()
            for kw in keywords:
                if kw in content:
                    violations.append(prohibition)
                    break
        
        return violations


# 全局实例
_genre_manager: Optional[GenreManager] = None


def get_genre_manager() -> GenreManager:
    """获取题材管理器实例"""
    global _genre_manager
    if _genre_manager is None:
        _genre_manager = GenreManager()
    return _genre_manager
