# -*- coding: utf-8 -*-
"""
网络搜索工具

提供网络搜索能力，用于查证资料、获取灵感
"""
from typing import Dict, Any, List, Optional
from .tool_base import Tool, ToolResult, ToolCategory, ToolParameter
import asyncio
import json


class WebSearchTool(Tool):
    """
    网络搜索工具
    
    用于搜索网络资料，支持：
    - 事实查证
    - 资料收集
    - 灵感搜索
    """
    
    name = "web_search"
    description = "在网络上搜索信息，用于查证事实、收集资料、获取灵感"
    category = ToolCategory.WEB
    parameters = [
        ToolParameter("query", "string", "搜索查询", required=True),
        ToolParameter("num_results", "number", "返回结果数量", required=False, default=5),
        ToolParameter("search_type", "string", "搜索类型：web（网页）、news（新闻）、scholar（学术）", required=False, default="web"),
    ]
    
    async def execute(
        self, 
        query: str, 
        num_results: int = 5,
        search_type: str = "web"
    ) -> ToolResult:
        """
        执行网络搜索
        
        注意：此工具需要网络连接，实际搜索功能由外部服务提供
        """
        try:
            # 尝试导入web_search工具
            import sys
            import os
            
            # 检查是否有配置的搜索服务
            search_service = self.context.get("web_search_service")
            
            if search_service:
                # 使用配置的搜索服务
                results = await search_service.search(query, num_results)
                return ToolResult(
                    success=True,
                    data=results,
                    metadata={"query": query, "search_type": search_type}
                )
            
            # 默认：返回提示，建议使用其他方式
            return ToolResult(
                success=False,
                error="网络搜索服务未配置。请使用外部搜索或配置搜索服务。",
                data={
                    "query": query,
                    "suggestion": "可以使用搜索引擎手动搜索，或配置搜索API"
                }
            )
        
        except Exception as e:
            return ToolResult(success=False, error=str(e))


class WebFetchTool(Tool):
    """
    网页抓取工具
    
    用于抓取指定URL的内容
    """
    
    name = "web_fetch"
    description = "抓取指定网页的内容，用于获取详细信息"
    category = ToolCategory.WEB
    parameters = [
        ToolParameter("url", "string", "要抓取的网页URL", required=True),
        ToolParameter("extract_text", "boolean", "是否只提取纯文本", required=False, default=True),
    ]
    
    async def execute(self, url: str, extract_text: bool = True) -> ToolResult:
        """
        抓取网页内容
        """
        try:
            import aiohttp
            
            async with aiohttp.ClientSession() as session:
                async with session.get(url, timeout=10) as response:
                    if response.status != 200:
                        return ToolResult(
                            success=False,
                            error=f"HTTP错误: {response.status}"
                        )
                    
                    html = await response.text()
                    
                    if extract_text:
                        # 简单提取文本（移除HTML标签）
                        import re
                        text = re.sub(r'<[^>]+>', '', html)
                        text = re.sub(r'\s+', ' ', text).strip()
                        
                        return ToolResult(
                            success=True,
                            data={"text": text[:5000]},  # 截断
                            metadata={"url": url}
                        )
                    else:
                        return ToolResult(
                            success=True,
                            data={"html": html[:10000]},
                            metadata={"url": url}
                        )
        
        except ImportError:
            return ToolResult(
                success=False,
                error="aiohttp未安装，无法抓取网页"
            )
        except Exception as e:
            return ToolResult(success=False, error=str(e))


class WikipediaSearchTool(Tool):
    """
    维基百科搜索工具
    
    专门用于搜索维基百科条目
    """
    
    name = "wikipedia_search"
    description = "搜索维基百科，获取词条信息和摘要"
    category = ToolCategory.WEB
    parameters = [
        ToolParameter("query", "string", "搜索词条", required=True),
        ToolParameter("lang", "string", "语言代码（zh/en/ja等）", required=False, default="zh"),
    ]
    
    async def execute(self, query: str, lang: str = "zh") -> ToolResult:
        """
        搜索维基百科
        """
        try:
            import aiohttp
            import json
            
            # 维基百科API
            api_url = f"https://{lang}.wikipedia.org/w/api.php"
            params = {
                "action": "query",
                "list": "search",
                "srsearch": query,
                "format": "json",
                "srlimit": 3
            }
            
            async with aiohttp.ClientSession() as session:
                async with session.get(api_url, params=params) as response:
                    data = await response.json()
            
            results = []
            for item in data.get("query", {}).get("search", []):
                results.append({
                    "title": item.get("title"),
                    "snippet": item.get("snippet", "").replace("<span class=\"searchmatch\">", "").replace("</span>", ""),
                    "pageid": item.get("pageid"),
                    "url": f"https://{lang}.wikipedia.org/wiki/{item.get('title', '').replace(' ', '_')}"
                })
            
            return ToolResult(
                success=True,
                data=results,
                metadata={"query": query, "lang": lang}
            )
        
        except Exception as e:
            return ToolResult(success=False, error=str(e))


class ScienceFactCheckTool(Tool):
    """
    科学事实核查工具
    
    用于核查科学相关的事实
    """
    
    name = "science_fact_check"
    description = "核查科学事实的准确性，适用于科幻小说的科学设定验证"
    category = ToolCategory.WEB
    parameters = [
        ToolParameter("claim", "string", "需要核查的科学声称", required=True),
        ToolParameter("field", "string", "科学领域（物理/化学/生物/天文等）", required=False, default="general"),
    ]
    
    async def execute(self, claim: str, field: str = "general") -> ToolResult:
        """
        核查科学事实
        
        注意：此工具提供框架，实际核查需要连接到知识库或搜索引擎
        """
        # 目前返回建议搜索的资源
        resources = {
            "physics": [
                "https://physics.stackexchange.com",
                "NASA技术报告",
                "arXiv物理学论文库"
            ],
            "biology": [
                "https://biology.stackexchange.com",
                "PubMed医学文献库",
                "Nature期刊"
            ],
            "astronomy": [
                "NASA官网",
                "ESA欧洲航天局",
                "arXiv天体物理学"
            ],
            "chemistry": [
                "https://chemistry.stackexchange.com",
                "PubChem化学物质数据库",
                "ACS美国化学会"
            ],
            "general": [
                "维基百科",
                "Google Scholar",
                "科学期刊数据库"
            ]
        }
        
        suggested = resources.get(field, resources["general"])
        
        return ToolResult(
            success=True,
            data={
                "claim": claim,
                "field": field,
                "suggested_resources": suggested,
                "note": "请使用wikipedia_search或web_search工具进行深入查证"
            },
            metadata={"claim": claim, "field": field}
        )


class HistoryFactCheckTool(Tool):
    """
    历史事实核查工具
    
    用于核查历史事件的准确性
    """
    
    name = "history_fact_check"
    description = "核查历史事件的准确性，适用于历史题材或穿越小说"
    category = ToolCategory.WEB
    parameters = [
        ToolParameter("event", "string", "历史事件描述", required=True),
        ToolParameter("era", "string", "历史时期", required=False, default=None),
        ToolParameter("region", "string", "地理区域", required=False, default=None),
    ]
    
    async def execute(
        self, 
        event: str, 
        era: str = None,
        region: str = None
    ) -> ToolResult:
        """
        核查历史事实
        """
        # 构建搜索建议
        search_hints = []
        
        if era:
            search_hints.append(f"时期: {era}")
        if region:
            search_hints.append(f"地区: {region}")
        
        return ToolResult(
            success=True,
            data={
                "event": event,
                "era": era,
                "region": region,
                "search_hints": search_hints,
                "suggested_actions": [
                    "使用wikipedia_search搜索相关词条",
                    "查阅史料数据库",
                    "参考专业历史文献"
                ]
            },
            metadata={"event": event}
        )
