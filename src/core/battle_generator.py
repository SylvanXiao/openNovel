# -*- coding: utf-8 -*-
"""
战斗场景描写生成器
根据战斗类型，生成精彩的战斗描写模板
"""
from typing import Dict, List
from dataclasses import dataclass


@dataclass
class BattleTemplate:
    """战斗模板"""
    battle_type: str           # 战斗类型
    template_text: str         # 模板文本
    key_points: List[str]      # 写作要点
    tips: List[str]            # 写作技巧


class BattleSceneGenerator:
    """
    战斗场景描写生成器
    
    支持的战斗类型：
    1. 单挑对决 - 一对一
    2. 群战混战 - 一对多/多对多
    3. 法术对决 - 法术对轰
    4. 武技对决 - 武技比拼
    """
    
    def __init__(self):
        self.templates = self._init_templates()
    
    def _init_templates(self) -> Dict[str, BattleTemplate]:
        """初始化战斗模板"""
        return {
            "duel": BattleTemplate(
                battle_type="单挑对决",
                template_text="""
【开场】
{attacker}眼神一凝，脚下猛地一踏，整个人如离弦之箭般冲向{defender}。

【交锋】
两人瞬间碰撞在一起，金铁交鸣之声响彻全场。
{attacker}一招{skill_name}直取{defender}要害，{defender}侧身闪避，同时反手一击。

【高潮】
只见{attacker}眼中精芒一闪，突然变招，{ultimate_skill}轰然爆发！
{defender}脸色大变，仓促间只能勉强抵挡。

【结尾】
烟尘散去，{winner}站在原地，{loser}倒在地上，挣扎着想要站起来却无力倒地。
                """,
                key_points=[
                    "开头要有气势，用短句加快节奏",
                    "中间要有来有回，不能一边倒",
                    "高潮要爆发绝招，给读者爽感",
                    "结尾要有结果，分出胜负",
                ],
                tips=[
                    "多用短句，增加紧张感",
                    "加入心理描写：主角的紧张/坚定",
                    "加入环境描写：地面震动/气流翻滚",
                    "动作描写要具体，不要笼统",
                ],
            ),
            "group_battle": BattleTemplate(
                battle_type="群战混战",
                template_text="""
【开场】
喊杀声震天，双方人马瞬间碰撞在一起。
{main_char}手持{weapon}，在人群中左冲右突，如入无人之境。

【混战】
四周全是敌人，{main_char}深吸一口气，浑身气势爆发。
一招{AOE_skill}横扫而出，周围数人瞬间被击飞出去。

【危机】
就在这时，{enemy_boss}从天而降，一拳轰向{main_char}！
{main_char}瞳孔骤缩，拼命侧身躲避，仍然被余波震退数步。

【反杀】
"就是现在！"
{main_char}眼中寒光一闪，抓住破绽，一招{finisher}直击{enemy_boss}要害！
                """,
                key_points=[
                    "群战要突出主角的勇猛",
                    "要有危机时刻，不能一直顺风",
                    "要有反杀时刻，给读者爽感",
                    "场面要宏大，但焦点始终在主角",
                ],
                tips=[
                    "用镜头感：远景→中景→特写",
                    "不要写太多人，聚焦几个关键角色",
                    "节奏要快，多用动词",
                    "适当加入配角的反应",
                ],
            ),
            "magic_battle": BattleTemplate(
                battle_type="法术对决",
                template_text="""
【开场】
两人相隔十丈而立，各自悬浮在空中。
{mage1}双手结印，口中念念有词，周身灵力疯狂涌动。

【对轰】
"天罡北斗阵！"
随着一声暴喝，{mage1}身前凝聚出一个巨大的法阵，无数符文流转。
{mage2}也不甘示弱，抬手就是一道{magic_skill}，光柱直冲云霄。

【碰撞】
两股力量轰然碰撞，瞬间爆发出刺眼的光芒。
整个空间都在震颤，气浪席卷四方，周围的人纷纷后退。

【决胜】
{mage1}脸色一白，显然灵力消耗巨大。
就在这时，{mage2}突然冷笑一声："你以为这就完了？"
只见她双手合十，{ultimate_magic}降临！
                """,
                key_points=[
                    "法术战要突出特效感",
                    "要有视觉冲击力",
                    "要有能量碰撞的描写",
                    "要有底牌揭晓的时刻",
                ],
                tips=[
                    "多用比喻：像什么/如同什么",
                    "描写视觉效果：光芒/颜色/形状",
                    "描写声音：轰鸣/嗡鸣/炸裂",
                    "描写环境影响：地面开裂/空气扭曲",
                ],
            ),
        }
    
    def generate_battle(self, battle_type: str, attacker: str = "主角",
                        defender: str = "敌人", **kwargs) -> Dict:
        """
        生成战斗描写
        
        Args:
            battle_type: 战斗类型（duel/group_battle/magic_battle）
            attacker: 攻方角色名
            defender: 守方角色名
            
        Returns:
            战斗描写模板
        """
        template = self.templates.get(battle_type)
        if not template:
            return {"error": f"不支持的战斗类型: {battle_type}"}
        
        # 填充模板
        text = template.template_text
        text = text.replace("{attacker}", attacker)
        text = text.replace("{defender}", defender)
        text = text.replace("{main_char}", attacker)
        text = text.replace("{enemy_boss}", defender)
        
        # 填充其他可选参数
        for key, value in kwargs.items():
            text = text.replace("{" + key + "}", str(value))
        
        return {
            "battle_type": template.battle_type,
            "template": text.strip(),
            "key_points": template.key_points,
            "tips": template.tips,
        }
    
    def list_battle_types(self) -> List[Dict]:
        """列出所有战斗类型"""
        return [
            {"id": k, "name": v.battle_type}
            for k, v in self.templates.items()
        ]
