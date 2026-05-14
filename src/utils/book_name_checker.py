# -*- coding: utf-8 -*-
"""
书名唯一性检查服务

通过爬取各大小说平台搜索结果，检查书名是否已存在。
支持平台：起点中文网、番茄小说、晋江文学城、飞卢小说网
"""
import asyncio
import aiohttp
import re
from typing import Dict, List, Optional
from dataclasses import dataclass
from urllib.parse import quote


@dataclass
class PlatformResult:
    """平台检查结果"""
    platform: str
    platform_url: str
    found: bool
    matched_books: List[Dict[str, str]]
    error: Optional[str] = None


class BookNameChecker:
    """书名唯一性检查器"""
    
    PLATFORMS = {
        # ========== 主流平台 ==========
        "起点中文网": {
            "search_url": "https://www.qidian.com/so/{book_name}.html",
            "result_selector": ".book-info h4 a",
        },
        "番茄小说": {
            "search_url": "https://fanqienovel.com/search/{book_name}",
            "result_selector": ".book-name",
        },
        "晋江文学城": {
            "search_url": "https://www.jjwxc.net/search.php?kw={book_name}&t=1",
            "result_selector": ".search-result-title a",
        },
        "飞卢小说网": {
            "search_url": "https://b.faloo.com/s.html?k={book_name}",
            "result_selector": ".bookname a",
        },
        "17K小说网": {
            "search_url": "https://www.17k.com/search?keyword={book_name}",
            "result_selector": ".book-name",
        },
        "纵横中文网": {
            "search_url": "https://search.zongheng.com/s?keyword={book_name}",
            "result_selector": ".book-name",
        },
        # ========== 二次元/特色平台 ==========
        "刺猬猫": {
            "search_url": "https://www.ciweimao.com/search?keyword={book_name}",
            "result_selector": ".book-name",
        },
        "轻文轻小说": {
            "search_url": "https://www.iqing.in/search?keyword={book_name}",
            "result_selector": ".book-title",
        },
        # ========== 免费阅读平台 ==========
        "七猫免费小说": {
            "search_url": "https://www.qimao.com/search?query={book_name}",
            "result_selector": ".book-name",
        },
        "塔读文学": {
            "search_url": "https://www.tadu.com/search?keyword={book_name}",
            "result_selector": ".book-name",
        },
        "书旗小说": {
            "search_url": "https://www.shuqi.com/search?keyword={book_name}",
            "result_selector": ".book-name",
        },
        # ========== 文艺/综合平台 ==========
        "豆瓣阅读": {
            "search_url": "https://read.douban.com/search?q={book_name}",
            "result_selector": ".title a",
        },
        "知乎盐选": {
            "search_url": "https://www.zhihu.com/search?type=content&q={book_name}",
            "result_selector": ".ContentItem-title",
        },
        # ========== 移动阅读平台 ==========
        "掌阅": {
            "search_url": "https://www.ireader.com/search.php?keyword={book_name}",
            "result_selector": ".book-name",
        },
        "QQ阅读": {
            "search_url": "https://book.qq.com/search?keyword={book_name}",
            "result_selector": ".book-name",
        },
    }
    
    HEADERS = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    }
    
    def __init__(self, timeout: int = 10):
        self.timeout = aiohttp.ClientTimeout(total=timeout)
    
    async def check_platform(self, session: aiohttp.ClientSession, platform: str, book_name: str) -> PlatformResult:
        """检查单个平台"""
        config = self.PLATFORMS.get(platform)
        if not config:
            return PlatformResult(
                platform=platform,
                platform_url="",
                found=False,
                matched_books=[],
                error="平台配置不存在"
            )
        
        url = config["search_url"].format(book_name=quote(book_name, safe=''))
        
        try:
            async with session.get(url, headers=self.HEADERS) as response:
                if response.status != 200:
                    return PlatformResult(
                        platform=platform,
                        platform_url=url,
                        found=False,
                        matched_books=[],
                        error=f"HTTP {response.status}"
                    )
                
                html = await response.text(encoding='utf-8', errors='ignore')
                
                # 查找匹配的书名
                matched_books = self._extract_books(html, book_name, config["result_selector"])
                found = len(matched_books) > 0
                
                return PlatformResult(
                    platform=platform,
                    platform_url=url,
                    found=found,
                    matched_books=matched_books
                )
                
        except asyncio.TimeoutError:
            return PlatformResult(
                platform=platform,
                platform_url=url,
                found=False,
                matched_books=[],
                error="请求超时"
            )
        except Exception as e:
            return PlatformResult(
                platform=platform,
                platform_url=url,
                found=False,
                matched_books=[],
                error=str(e)
            )
    
    def _extract_books(self, html: str, book_name: str, selector: str) -> List[Dict[str, str]]:
        """从HTML中提取匹配的书名"""
        matched = []
        
        # 简单的正则匹配（实际项目中可用BeautifulSoup）
        # 查找可能的书名元素
        patterns = [
            r'<a[^>]*class="[^"]*book-name[^"]*"[^>]*>([^<]+)</a>',
            r'<a[^>]*class="[^"]*bookname[^"]*"[^>]*>([^<]+)</a>',
            r'<h4[^>]*><a[^>]*>([^<]+)</a></h4>',
            r'<span[^>]*class="[^"]*title[^"]*"[^>]*>([^<]+)</span>',
            r'《([^》]{1,50})》',
        ]
        
        for pattern in patterns:
            finds = re.findall(pattern, html, re.IGNORECASE)
            for title in finds:
                title = title.strip()
                # 检查是否与目标书名匹配（忽略空格和标点）
                normalized_title = self._normalize_name(title)
                normalized_target = self._normalize_name(book_name)
                
                if normalized_title == normalized_target or normalized_target in normalized_title:
                    if title not in [b['title'] for b in matched]:
                        matched.append({
                            "title": title,
                            "match_type": "exact" if normalized_title == normalized_target else "partial"
                        })
        
        return matched
    
    def _normalize_name(self, name: str) -> str:
        """标准化书名（去除空格、标点等）"""
        # 移除常见标点和空格
        name = re.sub(r'[\s《》【】\-\_\.\。\，\！\？]', '', name)
        return name.lower()
    
    async def check_all_platforms(self, book_name: str) -> Dict[str, PlatformResult]:
        """检查所有平台"""
        results = {}
        
        async with aiohttp.ClientSession(timeout=self.timeout) as session:
            tasks = [
                self.check_platform(session, platform, book_name)
                for platform in self.PLATFORMS.keys()
            ]
            
            platform_results = await asyncio.gather(*tasks)
            
            for result in platform_results:
                results[result.platform] = result
        
        return results
    
    async def check_book_name(self, book_name: str) -> Dict:
        """
        检查书名唯一性
        
        Returns:
            {
                "book_name": str,
                "is_unique": bool,
                "platforms_checked": int,
                "platforms_found": list,
                "results": dict,
                "suggestions": list
            }
        """
        results = await self.check_all_platforms(book_name)
        
        platforms_found = [
            platform for platform, result in results.items()
            if result.found
        ]
        
        is_unique = len(platforms_found) == 0
        
        # 生成建议
        suggestions = []
        if not is_unique:
            suggestions.append(f"书名「{book_name}」在以下平台已存在同名作品：")
            for platform in platforms_found:
                result = results[platform]
                for book in result.matched_books:
                    suggestions.append(f"  - {platform}：{book['title']} ({book['match_type']})")
            suggestions.append("\n建议：")
            suggestions.append("  1. 修改书名，添加独特前缀或后缀")
            suggestions.append("  2. 使用同义词替换部分词汇")
            suggestions.append("  3. 添加副标题区分")
        else:
            suggestions.append(f"书名「{book_name}」在所有平台均为唯一，可以使用！")
        
        return {
            "book_name": book_name,
            "is_unique": is_unique,
            "platforms_checked": len(results),
            "platforms_found": platforms_found,
            "results": {p: {"found": r.found, "matched_books": r.matched_books, "error": r.error} 
                       for p, r in results.items()},
            "suggestions": suggestions
        }
    
    async def generate_alternative_names(self, book_name: str, count: int = 5) -> List[str]:
        """生成替代书名建议"""
        alternatives = []
        
        # 常见修改策略
        prefixes = ["重生之", "穿越之", "诸天", "无限", "超级", "终极", "逆天", "绝世"]
        suffixes = ["传", "记", "录", "之路", "时代", "纪元", "传奇", "风云"]
        
        # 添加前缀
        for prefix in prefixes[:count//2]:
            alt = f"{prefix}{book_name}"
            alternatives.append(alt)
        
        # 添加后缀
        for suffix in suffixes[:count//2]:
            alt = f"{book_name}{suffix}"
            alternatives.append(alt)
        
        # 检查替代书名是否可用
        valid_alternatives = []
        for alt in alternatives[:count]:
            result = await self.check_book_name(alt)
            if result["is_unique"]:
                valid_alternatives.append(alt)
        
        return valid_alternatives


# 便捷函数
async def check_book_name_unique(book_name: str) -> Dict:
    """检查书名是否唯一"""
    checker = BookNameChecker()
    return await checker.check_book_name(book_name)


if __name__ == "__main__":
    # 测试
    async def test():
        result = await check_book_name_unique("诡秘之主")
        print(f"书名: {result['book_name']}")
        print(f"是否唯一: {result['is_unique']}")
        print(f"已存在平台: {result['platforms_found']}")
        print("\n建议:")
        for s in result['suggestions']:
            print(s)
    
    asyncio.run(test())
