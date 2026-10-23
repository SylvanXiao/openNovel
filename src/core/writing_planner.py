# -*- coding: utf-8 -*-
"""
写作计划器
制定写作计划，目标管理，进度跟踪
"""
from typing import Dict, List
from dataclasses import dataclass
from datetime import datetime, timedelta


@dataclass
class WritingPlan:
    """写作计划"""
    plan_name: str              # 计划名称
    target_words: int           # 目标字数
    current_words: int          # 当前字数
    start_date: str             # 开始日期
    end_date: str               # 结束日期
    daily_target: int           # 每日目标
    status: str                 # 状态


class WritingPlanner:
    """
    写作计划器
    
    功能：
    1. 创建写作计划
    2. 跟踪进度
    3. 计算每日目标
    """
    
    def __init__(self):
        self.plans = []
    
    def create_plan(self, plan_name: str, target_words: int,
                     days: int = 30) -> Dict:
        """
        创建写作计划
        
        Args:
            plan_name: 计划名称
            target_words: 目标字数
            days: 计划天数
            
        Returns:
            计划详情
        """
        start_date = datetime.now()
        end_date = start_date + timedelta(days=days)
        daily_target = target_words // days
        
        plan = WritingPlan(
            plan_name=plan_name,
            target_words=target_words,
            current_words=0,
            start_date=start_date.strftime("%Y-%m-%d"),
            end_date=end_date.strftime("%Y-%m-%d"),
            daily_target=daily_target,
            status="进行中",
        )
        
        self.plans.append(plan)
        
        return {
            "plan_name": plan.plan_name,
            "target_words": plan.target_words,
            "current_words": plan.current_words,
            "progress": 0,
            "start_date": plan.start_date,
            "end_date": plan.end_date,
            "daily_target": plan.daily_target,
            "status": plan.status,
        }
    
    def update_progress(self, plan_name: str, words_written: int) -> Dict:
        """
        更新进度
        
        Args:
            plan_name: 计划名称
            words_written: 新写的字数
            
        Returns:
            更新后的计划
        """
        for plan in self.plans:
            if plan.plan_name == plan_name:
                plan.current_words += words_written
                progress = round(plan.current_words / plan.target_words * 100, 1)
                
                if plan.current_words >= plan.target_words:
                    plan.status = "已完成"
                
                return {
                    "plan_name": plan.plan_name,
                    "current_words": plan.current_words,
                    "target_words": plan.target_words,
                    "progress": progress,
                    "status": plan.status,
                }
        
        return {"error": f"未找到计划: {plan_name}"}
    
    def list_plans(self) -> List[Dict]:
        """列出所有计划"""
        return [
            {
                "plan_name": p.plan_name,
                "target_words": p.target_words,
                "current_words": p.current_words,
                "progress": round(p.current_words / p.target_words * 100, 1),
                "status": p.status,
            }
            for p in self.plans
        ]
