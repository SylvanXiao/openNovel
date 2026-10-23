# -*- coding: utf-8 -*-
"""
卡文救星
卡文时提供思路/剧情走向建议
"""
from typing import Dict, List
from dataclasses import dataclass


@dataclass
class StuckSolution:
    """卡文解决方案"""
    problem: str               # 问题类型
    solution: str              # 解决方案
    example: str               # 示例


class StuckHelper:
    """
    卡文救星
    
    解决常见卡文问题：
    1. 剧情卡住 - 不知道接下来写什么
    2. 人物卡住 - 不知道人物该怎么发展
    3. 设定卡住 - 不知道世界观怎么扩展
    """
    
    def __init__(self):
        self.solutions = self._init_solutions()
    
    def _init_solutions(self) -> Dict[str, List[StuckSolution]]:
        return {
            "剧情": [
                StuckSolution(
                    problem="不知道接下来写什么",
                    solution="引入新的冲突：让主角遇到新的敌人/新的麻烦",
                    example="主角刚解决了一个问题，突然又冒出来一个更大的麻烦",
                ),
                StuckSolution(
                    problem="剧情太平淡",
                    solution="制造意外反转：让事情突然变坏/突然变好",
                    example="主角以为一切顺利，结果突然发现是个陷阱",
                ),
                StuckSolution(
                    problem="不知道怎么推进剧情",
                    solution="让主角被迫做选择：两难选择，选哪个都有代价",
                    example="主角要么救朋友，要么救全城人，只能选一个",
                ),
            ],
            "人物": [
                StuckSolution(
                    problem="人物太扁平",
                    solution="给人物加缺点：让他不完美，有弱点",
                    example="主角虽然很强，但他怕黑/怕虫子/怕女人",
                ),
                StuckSolution(
                    problem="人物关系太简单",
                    solution="制造人物矛盾：让两个角色产生冲突",
                    example="主角和兄弟因为一个女人/一个决定闹矛盾",
                ),
                StuckSolution(
                    problem="反派太弱",
                    solution="给反派加智商：让他更聪明，更难对付",
                    example="反派不是只会嚣张，他会布局，会算计",
                ),
            ],
            "设定": [
                StuckSolution(
                    problem="世界观太小",
                    solution="扩展地图：让主角去新的地方，见新的人",
                    example="主角从新手村出发，去了大城市，见了更大的世界",
                ),
                StuckSolution(
                    problem="设定不够有趣",
                    solution="加入新设定：让世界观更丰富，更有深度",
                    example="原来这个世界有个隐藏的秘密，所有人都不知道",
                ),
                StuckSolution(
                    problem="不知道怎么升级",
                    solution="设计新的等级/新的能力：让主角有新的目标",
                    example="主角到了瓶颈，突然发现还有更高的境界",
                ),
            ],
        }
    
    def get_solution(self, problem_type: str) -> Dict:
        """
        获取卡文解决方案
        
        Args:
            problem_type: 问题类型（剧情/人物/设定）
            
        Returns:
            解决方案列表
        """
        solutions = self.solutions.get(problem_type, [])
        if not solutions:
            return {"error": f"不支持的问题类型: {problem_type}"}
        
        return {
            "problem_type": problem_type,
            "count": len(solutions),
            "solutions": [
                {
                    "problem": s.problem,
                    "solution": s.solution,
                    "example": s.example,
                }
                for s in solutions
            ],
        }
    
    def list_problem_types(self) -> List[Dict]:
        """列出所有问题类型"""
        return [
            {"id": k, "name": k, "solution_count": len(v)}
            for k, v in self.solutions.items()
        ]
