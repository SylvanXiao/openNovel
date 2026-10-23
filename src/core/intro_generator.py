# -*- coding: utf-8 -*-
"""
小说简介生成器
根据小说类型和卖点，生成吸引人的小说简介/文案
"""
from typing import Dict, List
from dataclasses import dataclass


@dataclass
class IntroTemplate:
    """简介模板"""
    style: str               # 风格
    template: str            # 模板文本
    features: List[str]      # 特点


class IntroGenerator:
    """
    小说简介生成器
    
    支持的风格：
    1. 爽文风 - 直白、爽快、突出金手指
    2. 悬念风 - 留悬念、勾起好奇心
    3. 文艺风 - 有格调、有深度
    """
    
    def __init__(self):
        self.templates = self._init_templates()
    
    def _init_templates(self) -> Dict[str, IntroTemplate]:
        return {
            "爽文": IntroTemplate(
                style="爽文风",
                template="""
{protagonist}本是一个{identity}，却意外获得了{golden_finger}！
从此，{protagonist}的人生开了挂——
{highlight1}！
{highlight2}！
{highlight3}！
且看{protagonist}如何从{start_point}，一步步踏上巅峰，成为{end_point}！
                """,
                features=[
                    "直白爽快，突出金手指",
                    "有对比：从弱到强",
                    "有爽点：三个高光时刻",
                    "有期待：最终成为什么",
                ],
            ),
            "悬念": IntroTemplate(
                style="悬念风",
                template="""
{protagonist}一直以为自己只是个普通人。
直到那一天，{mysterious_event}发生了。
他发现，这个世界远非他想象的那么简单——
{secret1}？
{secret2}？
而他身上的{golden_finger}，又究竟藏着怎样的秘密？
一切，才刚刚开始……
                """,
                features=[
                    "留悬念，勾起好奇心",
                    "有神秘事件",
                    "有未解之谜",
                    "引人入胜，想继续看",
                ],
            ),
            "文艺": IntroTemplate(
                style="文艺风",
                template="""
{protagonist}走过{journey}，见过{scene1}，也经历过{scene2}。
他曾以为，{belief}就是全部。
直到遇见{encounter}，他才明白——
原来，{truth}。
这是一个关于成长与抉择的故事。
这是{protagonist}的传说。
                """,
                features=[
                    "有格调，有深度",
                    "有文艺感",
                    "有哲理",
                    "适合精品文",
                ],
            ),
        }
    
    def generate_intro(self, style: str, protagonist: str,
                       golden_finger: str, **kwargs) -> Dict:
        """
        生成小说简介
        
        Args:
            style: 简介风格（爽文/悬念/文艺）
            protagonist: 主角名
            golden_finger: 金手指
            
        Returns:
            简介生成结果
        """
        template = self.templates.get(style)
        if not template:
            return {"error": f"不支持的风格: {style}"}
        
        text = template.template.strip()
        text = text.replace("{protagonist}", protagonist)
        text = text.replace("{golden_finger}", golden_finger)
        
        # 填充其他参数
        for key, value in kwargs.items():
            text = text.replace("{" + key + "}", str(value))
        
        return {
            "style": template.style,
            "intro": text,
            "features": template.features,
        }
    
    def list_styles(self) -> List[Dict]:
        """列出所有风格"""
        return [
            {"id": k, "name": v.style}
            for k, v in self.templates.items()
        ]
