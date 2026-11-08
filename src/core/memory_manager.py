# -*- coding: utf-8 -*-
"""
记忆管理器 - Agent的记忆检索系统

提供多层次记忆检索能力：
- 精确检索：获取特定文件内容
- 关键词搜索：在知识库中搜索
- 智能召回：根据查询自动组合相关内容
- 工作记忆：当前任务的临时存储
"""
import os
import json
import re
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path


@dataclass
class MemoryItem:
    """记忆项"""
    source: str           # 来源文件/类型
    content: str          # 内容
    relevance: float      # 相关度 0-1
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self):
        return {
            "source": self.source,
            "content": self.content[:500] + "..." if len(self.content) > 500 else self.content,
            "relevance": self.relevance,
            "metadata": self.metadata
        }


@dataclass 
class WorkingMemory:
    """工作记忆 - 当前任务的临时存储"""
    task_id: str
    task_type: str
    context: Dict[str, Any] = field(default_factory=dict)
    retrieved_items: List[MemoryItem] = field(default_factory=list)
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    
    def add_item(self, item: MemoryItem):
        self.retrieved_items.append(item)
    
    def get_context_summary(self, max_length: int = 2000) -> str:
        """获取上下文摘要"""
        if not self.retrieved_items:
            return ""
        
        # 按相关度排序
        sorted_items = sorted(self.retrieved_items, key=lambda x: x.relevance, reverse=True)
        
        summary_parts = []
        current_length = 0
        
        for item in sorted_items:
            if current_length + len(item.content) > max_length:
                break
            summary_parts.append(f"【{item.source}】\n{item.content}")
            current_length += len(item.content)
        
        return "\n\n---\n\n".join(summary_parts)


class MemoryManager:
    """
    记忆管理器
    
    为Agent提供统一的记忆检索接口，支持：
    1. 世界观检索
    2. 角色档案检索
    3. 大纲检索
    4. 已有章节检索
    5. 伏笔/角色状态检索
    6. 智能组合检索
    """
    
    def __init__(self, project_dir: str):
        self.project_dir = project_dir
        self.materials_dir = os.path.join(project_dir, "创作资料")
        self.outline_dir = os.path.join(project_dir, "大纲")
        self.chapters_dir = os.path.join(project_dir, "章节")
        self.tracking_dir = os.path.join(project_dir, "追踪表")
        
        # 工作记忆缓存
        self._working_memories: Dict[str, WorkingMemory] = {}
        
        # 内容缓存（避免重复读取）
        self._cache: Dict[str, str] = {}
        
    # ========== 基础检索方法 ==========
    
    def get_world_setting(self, topic: str = None) -> Optional[MemoryItem]:
        """
        获取世界观设定
        
        Args:
            topic: 可选的主题关键词，如"时代"、"势力"、"力量体系"
        """
        world_file = os.path.join(self.materials_dir, "世界观手册.md")
        
        if not os.path.exists(world_file):
            return None
        
        content = self._read_file(world_file)
        
        if topic:
            # 尝试定位到相关章节
            section = self._extract_section(content, topic)
            if section:
                return MemoryItem(
                    source="世界观手册",
                    content=section,
                    relevance=0.9,
                    metadata={"topic": topic}
                )
        
        return MemoryItem(
            source="世界观手册",
            content=content,
            relevance=0.7,
            metadata={}
        )
    
    def get_character(self, name: str) -> Optional[MemoryItem]:
        """
        获取角色档案
        
        Args:
            name: 角色名字
        """
        char_dir = os.path.join(self.materials_dir, "角色档案")
        
        if not os.path.exists(char_dir):
            return None
        
        # 尝试多种文件名格式
        possible_names = [
            f"{name}.md",
            f"主角-{name}.md",
            f"女主-{name}.md",
            f"配角-{name}.md",
            f"反派-{name}.md",
        ]
        
        for filename in possible_names:
            filepath = os.path.join(char_dir, filename)
            if os.path.exists(filepath):
                content = self._read_file(filepath)
                return MemoryItem(
                    source=f"角色档案-{name}",
                    content=content,
                    relevance=1.0,
                    metadata={"character_name": name}
                )
        
        # 在所有档案中搜索
        for filename in os.listdir(char_dir):
            if filename.endswith('.md'):
                filepath = os.path.join(char_dir, filename)
                content = self._read_file(filepath)
                if name in content:
                    return MemoryItem(
                        source=f"角色档案",
                        content=content,
                        relevance=0.8,
                        metadata={"character_name": name, "file": filename}
                    )
        
        return None
    
    def get_all_characters(self) -> List[MemoryItem]:
        """获取所有角色档案"""
        char_dir = os.path.join(self.materials_dir, "角色档案")
        
        if not os.path.exists(char_dir):
            return []
        
        characters = []
        for filename in os.listdir(char_dir):
            if filename.endswith('.md'):
                filepath = os.path.join(char_dir, filename)
                content = self._read_file(filepath)
                characters.append(MemoryItem(
                    source=f"角色档案",
                    content=content,
                    relevance=0.6,
                    metadata={"file": filename}
                ))
        
        return characters
    
    def get_outline(self, volume: int = None) -> Optional[MemoryItem]:
        """
        获取大纲
        
        Args:
            volume: 卷号，None则返回总大纲
        """
        if volume:
            outline_file = os.path.join(self.outline_dir, f"卷{volume}大纲.md")
        else:
            outline_file = os.path.join(self.outline_dir, "总大纲.md")
        
        if not os.path.exists(outline_file):
            # 尝试总大纲
            outline_file = os.path.join(self.outline_dir, "总大纲.md")
        
        if not os.path.exists(outline_file):
            return None
        
        content = self._read_file(outline_file)
        return MemoryItem(
            source="大纲",
            content=content,
            relevance=0.8,
            metadata={"volume": volume}
        )
    
    def get_chapter(self, volume: int, chapter: int) -> Optional[MemoryItem]:
        """
        获取特定章节
        
        Args:
            volume: 卷号
            chapter: 章节号
        """
        chapter_file = os.path.join(
            self.chapters_dir, 
            f"卷{volume}", 
            f"第{chapter:03d}章.md"
        )
        
        if not os.path.exists(chapter_file):
            return None
        
        content = self._read_file(chapter_file)
        
        # 提取正文部分
        body = self._extract_chapter_body(content)
        
        return MemoryItem(
            source=f"第{volume}卷第{chapter}章",
            content=body or content,
            relevance=0.9,
            metadata={"volume": volume, "chapter": chapter}
        )
    
    def get_recent_chapters(self, count: int = 3, before_volume: int = None, before_chapter: int = None) -> List[MemoryItem]:
        """
        获取最近的章节（用于保持连贯性）
        
        Args:
            count: 获取章节数
            before_volume: 在此卷之前
            before_chapter: 在此章之前
        """
        chapters = self._list_all_chapters()
        
        if not chapters:
            return []
        
        # 排序
        chapters.sort(key=lambda x: (x[0], x[1]))
        
        # 找到截止位置
        if before_volume and before_chapter:
            cutoff_idx = -1
            for i, (v, c) in enumerate(chapters):
                if v == before_volume and c == before_chapter:
                    cutoff_idx = i
                    break
            if cutoff_idx > 0:
                chapters = chapters[:cutoff_idx]
        
        # 取最近的N章
        recent = chapters[-count:] if len(chapters) >= count else chapters
        
        results = []
        for vol, ch in recent:
            item = self.get_chapter(vol, ch)
            if item:
                results.append(item)
        
        return results
    
    def get_foreshadows(self, status: str = None) -> List[MemoryItem]:
        """
        获取伏笔信息
        
        Args:
            status: 状态过滤 (planted/resolved/pending)，None则返回全部
        """
        foreshadow_file = os.path.join(self.tracking_dir, "伏笔追踪.json")
        
        if not os.path.exists(foreshadow_file):
            return []
        
        try:
            with open(foreshadow_file, "r", encoding="utf-8") as f:
                data = json.load(f)
        except:
            return []
        
        results = []
        for fid, fdata in data.get("foreshadows", {}).items():
            if status and fdata.get("status") != status:
                continue
            
            content = f"【伏笔{fid}】{fdata.get('description', '')}\n"
            content += f"埋设章节：第{fdata.get('planted_chapter', '?')}章\n"
            if fdata.get("resolved_chapter"):
                content += f"回收章节：第{fdata.get('resolved_chapter')}章\n"
            content += f"状态：{fdata.get('status', 'unknown')}\n"
            content += f"重要度：{fdata.get('importance', 'medium')}"
            
            results.append(MemoryItem(
                source="伏笔追踪表",
                content=content,
                relevance=0.7,
                metadata={"foreshadow_id": fid, "status": fdata.get("status")}
            ))
        
        return results
    
    def get_pending_foreshadows(self) -> List[MemoryItem]:
        """获取待回收的伏笔"""
        return self.get_foreshadows(status="planted")
    
    def get_character_states(self) -> List[MemoryItem]:
        """获取角色当前状态"""
        state_file = os.path.join(self.tracking_dir, "角色状态.json")
        
        if not os.path.exists(state_file):
            return []
        
        try:
            with open(state_file, "r", encoding="utf-8") as f:
                data = json.load(f)
        except:
            return []
        
        results = []
        for name, state in data.get("characters", {}).items():
            content = f"【{name}】\n"
            content += f"当前位置：{state.get('location', '未知')}\n"
            content += f"能力：{', '.join(state.get('abilities', []))}\n"
            content += f"成长阶段：{state.get('development_stage', '初始')}\n"
            
            if state.get("relationships"):
                content += "关系：\n"
                for target, rel in state["relationships"].items():
                    content += f"  - {target}: {rel}\n"
            
            results.append(MemoryItem(
                source="角色状态",
                content=content,
                relevance=0.8,
                metadata={"character_name": name}
            ))
        
        return results
    
    # ========== 智能检索方法 ==========
    
    def search(self, query: str, max_results: int = 5) -> List[MemoryItem]:
        """
        关键词搜索
        
        在所有知识库文件中搜索包含关键词的内容
        """
        results = []
        
        # 搜索世界观
        world = self.get_world_setting()
        if world and query.lower() in world.content.lower():
            world.relevance = self._calculate_relevance(query, world.content)
            results.append(world)
        
        # 搜索角色档案
        for char in self.get_all_characters():
            if query.lower() in char.content.lower():
                char.relevance = self._calculate_relevance(query, char.content)
                results.append(char)
        
        # 搜索大纲
        outline = self.get_outline()
        if outline and query.lower() in outline.content.lower():
            outline.relevance = self._calculate_relevance(query, outline.content)
            results.append(outline)
        
        # 搜索最近的章节
        for chapter in self.get_recent_chapters(count=10):
            if query.lower() in chapter.content.lower():
                chapter.relevance = self._calculate_relevance(query, chapter.content)
                results.append(chapter)
        
        # 按相关度排序，返回top N
        results.sort(key=lambda x: x.relevance, reverse=True)
        return results[:max_results]
    
    def recall(self, query: str, context: Dict[str, Any] = None) -> List[MemoryItem]:
        """
        智能召回 - 根据查询自动组合相关内容
        
        这是Agent最常用的方法，会根据查询语义自动判断需要哪些信息
        
        Args:
            query: 查询描述，如"萧远行第一次见到苏晚晴的场景"
            context: 额外上下文，如当前卷号、章节号
            
        Returns:
            相关记忆项列表
        """
        results = []
        context = context or {}
        
        # 1. 分析查询，提取关键实体
        entities = self._extract_entities(query)
        
        # 2. 根据实体类型决定检索策略
        character_names = entities.get("characters", [])
        topics = entities.get("topics", [])
        
        # 3. 检索角色档案
        for name in character_names:
            char = self.get_character(name)
            if char:
                results.append(char)
        
        # 4. 检索世界观
        for topic in topics:
            world = self.get_world_setting(topic)
            if world:
                results.append(world)
        
        # 5. 如果有章节上下文，检索前后章节
        current_volume = context.get("volume")
        current_chapter = context.get("chapter")
        
        if current_volume and current_chapter:
            # 获取前几章用于连贯性
            for chapter in self.get_recent_chapters(
                count=2, 
                before_volume=current_volume, 
                before_chapter=current_chapter
            ):
                results.append(chapter)
        
        # 6. 检索待回收伏笔
        pending_foreshadows = self.get_pending_foreshadows()
        results.extend(pending_foreshadows)
        
        # 7. 检索角色当前状态
        for name in character_names:
            for state in self.get_character_states():
                if name in state.content:
                    results.append(state)
                    break
        
        # 8. 去重并排序
        seen = set()
        unique_results = []
        for item in results:
            key = (item.source, item.content[:100])
            if key not in seen:
                seen.add(key)
                unique_results.append(item)
        
        return unique_results
    
    # ========== 工作记忆管理 ==========
    
    def create_working_memory(self, task_id: str, task_type: str, context: Dict[str, Any] = None) -> WorkingMemory:
        """
        创建工作记忆
        
        Args:
            task_id: 任务ID
            task_type: 任务类型 (write_chapter, design_character, etc.)
            context: 初始上下文
        """
        memory = WorkingMemory(
            task_id=task_id,
            task_type=task_type,
            context=context or {}
        )
        self._working_memories[task_id] = memory
        return memory
    
    def get_working_memory(self, task_id: str) -> Optional[WorkingMemory]:
        """获取工作记忆"""
        return self._working_memories.get(task_id)
    
    def add_to_working_memory(self, task_id: str, item: MemoryItem) -> bool:
        """向工作记忆添加内容"""
        memory = self._working_memories.get(task_id)
        if memory:
            memory.add_item(item)
            return True
        return False
    
    def store(self, data: Dict[str, Any]) -> bool:
        """
        存储记忆项到文件系统
        
        Args:
            data: 包含以下字段：
                - type: 类型 (character, world_setting, outline, chapter, foreshadow)
                - content: 内容
                - source: 来源标识
                - metadata: 可选元数据
                
        Returns:
            是否存储成功
        """
        try:
            item_type = data.get("type", "unknown")
            content = data.get("content", "")
            source = data.get("source", "")
            metadata = data.get("metadata", {})
            
            if not content:
                return False
            
            # 根据类型确定存储路径
            if item_type == "character":
                char_name = metadata.get("character_name", "unknown")
                save_dir = os.path.join(self.materials_dir, "角色档案")
                filename = f"{char_name}.md"
            elif item_type == "world_setting":
                save_dir = self.materials_dir
                filename = "世界观手册.md"
            elif item_type == "outline":
                save_dir = self.outline_dir
                filename = "总大纲.md"
            elif item_type == "chapter":
                volume = metadata.get("volume", 1)
                chapter = metadata.get("chapter", 1)
                save_dir = os.path.join(self.chapters_dir, f"卷{volume}")
                filename = f"第{chapter:03d}章.md"
            elif item_type == "foreshadow":
                save_dir = self.tracking_dir
                filename = "伏笔追踪.md"
            else:
                save_dir = self.materials_dir
                filename = source or f"{item_type}.md"
            
            # 确保目录存在
            os.makedirs(save_dir, exist_ok=True)
            
            # 写入文件
            filepath = os.path.join(save_dir, filename)
            with open(filepath, "w", encoding="utf-8") as f:
                f.write(content)
            
            # 清除缓存，确保下次读取最新内容
            self._cache.pop(filepath, None)
            
            return True
            
        except Exception as e:
            print(f"存储记忆失败: {e}")
            return False
    
    def clear_working_memory(self, task_id: str = None):
        """清除工作记忆"""
        if task_id:
            self._working_memories.pop(task_id, None)
        else:
            self._working_memories.clear()
    
    # ========== 辅助方法 ==========
    
    def _read_file(self, filepath: str) -> str:
        """读取文件（带缓存）"""
        if filepath in self._cache:
            return self._cache[filepath]
        
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                content = f.read()
            self._cache[filepath] = content
            return content
        except Exception as e:
            return ""
    
    def _extract_section(self, content: str, topic: str) -> Optional[str]:
        """从Markdown中提取特定章节"""
        # 查找包含topic的标题
        lines = content.split('\n')
        section_lines = []
        in_section = False
        section_level = 0
        
        for i, line in enumerate(lines):
            if line.startswith('#'):
                # 这是一个标题
                current_level = len(line) - len(line.lstrip('#'))
                
                if topic.lower() in line.lower():
                    in_section = True
                    section_level = current_level
                    section_lines.append(line)
                elif in_section and current_level <= section_level:
                    # 遇到同级或更高级标题，结束当前章节
                    break
            elif in_section:
                section_lines.append(line)
        
        return '\n'.join(section_lines) if section_lines else None
    
    def _extract_chapter_body(self, content: str) -> Optional[str]:
        """从章节文件中提取正文部分"""
        # 查找 ## 正文 标记
        match = re.search(r'##\s*正文\s*\n(.+?)(?=\n---|\n##|$)', content, re.DOTALL)
        if match:
            return match.group(1).strip()
        return content
    
    def _list_all_chapters(self) -> List[Tuple[int, int]]:
        """列出所有章节"""
        chapters = []
        
        if not os.path.exists(self.chapters_dir):
            return chapters
        
        for volume_name in os.listdir(self.chapters_dir):
            volume_path = os.path.join(self.chapters_dir, volume_name)
            if not os.path.isdir(volume_path):
                continue
            
            # 解析卷号
            vol_match = re.search(r'卷(\d+)', volume_name)
            if not vol_match:
                continue
            volume = int(vol_match.group(1))
            
            # 遍历章节
            for chapter_file in os.listdir(volume_path):
                if not chapter_file.endswith('.md'):
                    continue
                
                ch_match = re.search(r'第(\d+)章', chapter_file)
                if ch_match:
                    chapter = int(ch_match.group(1))
                    chapters.append((volume, chapter))
        
        return chapters
    
    def _extract_entities(self, query: str) -> Dict[str, List[str]]:
        """
        从查询中提取实体
        
        简单实现：基于关键词匹配
        """
        result = {
            "characters": [],
            "topics": []
        }
        
        # 常见角色名（可以从names.json加载）
        # P0-1：去除硬编码的具体旧名，保留通用角色位，具体名字由项目 names.json 提供
        character_keywords = ["主角", "女主", "反派", "男主角", "女主角", "重要配角"]
        topic_keywords = ["时代", "势力", "力量", "世界观", "设定", "AI", "科技"]
        
        query_lower = query.lower()
        
        for char in character_keywords:
            if char in query:
                result["characters"].append(char)
        
        for topic in topic_keywords:
            if topic in query:
                result["topics"].append(topic)
        
        return result
    
    def _calculate_relevance(self, query: str, content: str) -> float:
        """计算相关度"""
        query_words = set(query.lower().split())
        content_lower = content.lower()
        
        matches = sum(1 for word in query_words if word in content_lower)
        
        if matches == 0:
            return 0.1
        
        return min(1.0, matches / len(query_words) * 0.8 + 0.2)
    
    def clear_cache(self):
        """清除文件缓存"""
        self._cache.clear()
    
    def get_project_summary(self) -> Dict[str, Any]:
        """获取项目摘要"""
        chapters = self._list_all_chapters()
        
        return {
            "has_world_setting": os.path.exists(os.path.join(self.materials_dir, "世界观手册.md")),
            "has_outline": os.path.exists(os.path.join(self.outline_dir, "总大纲.md")),
            "character_count": len(self.get_all_characters()),
            "chapter_count": len(chapters),
            "latest_chapter": chapters[-1] if chapters else None,
            "foreshadow_stats": {
                "pending": len(self.get_pending_foreshadows()),
                "total": len(self.get_foreshadows())
            }
        }
