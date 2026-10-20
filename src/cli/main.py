# -*- coding: utf-8 -*-
"""
OpenNovel CLI - 命令行交互界面

提供用户友好的小说创作交互体验
"""
import asyncio
import json
import os
import sys
from datetime import datetime
from typing import Optional, Dict, Any, List

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# 加载 .env（API Key、代理等环境变量），优先 ~/.opennovel/.env，再回退项目根
try:
    from dotenv import load_dotenv
    _project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    _external_env = os.path.join(os.path.expanduser("~"), ".opennovel", ".env")
    if os.path.exists(_external_env):
        load_dotenv(_external_env)
    load_dotenv(os.path.join(_project_root, ".env"))
except ImportError:
    pass

from src.core import ProjectManager, ModelManager, WorkflowEngine, Phase, ProjectStatus, MemoryManager
from src.core.secret_store import protect_credentials
from src.agents import (
    ShijianAgent, QingceAgent, RensheAgent, BimoAgent,
    JiaoshenAgent, KeyuanAgent, ShiliaoAgent
)

class Colors:
    """终端颜色"""
    HEADER = '\033[95m'
    BLUE = '\033[94m'
    CYAN = '\033[96m'
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    RED = '\033[91m'
    END = '\033[0m'
    BOLD = '\033[1m'

def clear_screen():
    """清屏"""
    os.system('cls' if os.name == 'nt' else 'clear')

def print_header():
    """打印标题"""
    print(f"\n{Colors.CYAN}{'='*60}{Colors.END}")
    print(f"{Colors.BOLD}{Colors.BLUE}    OpenNovel (AI小说家) v1.0{Colors.END}")
    print(f"{Colors.CYAN}    让每个人都能成为小说家{Colors.END}")
    print(f"{Colors.CYAN}{'='*60}{Colors.END}\n")

def print_phase(phase: str, leader: str):
    """打印当前阶段"""
    phase_names = {
        "init": "项目初始化",
        "world_building": "世界观构建",
        "character_design": "角色设计",
        "outline": "大纲规划",
        "writing": "正文撰写",
        "review": "审核修订"
    }
    print(f"\n{Colors.YELLOW}▶ 当前阶段: {phase_names.get(phase, phase)}{Colors.END}")
    print(f"{Colors.CYAN}  主导Agent: {leader}{Colors.END}\n")

def print_success(msg: str):
    print(f"{Colors.GREEN}✓ {msg}{Colors.END}")

def print_error(msg: str):
    print(f"{Colors.RED}✗ {msg}{Colors.END}")

def print_info(msg: str):
    print(f"{Colors.CYAN}  {msg}{Colors.END}")

def input_with_default(prompt: str, default: str = "") -> str:
    """带默认值的输入"""
    try:
        if default:
            result = input(f"{prompt} [{default}]: ").strip()
            return result if result else default
        return input(f"{prompt}: ").strip()
    except (KeyboardInterrupt, EOFError):
        print()  # 换行
        if default:
            print_info(f"使用默认值: {default}")
            return default
        return ""

def confirm(prompt: str, default: bool = True) -> bool:
    """确认提示"""
    try:
        default_str = "Y/n" if default else "y/N"
        result = input(f"{prompt} [{default_str}]: ").strip().lower()
        if not result:
            return default
        return result in ('y', 'yes', '是')
    except (KeyboardInterrupt, EOFError):
        print()  # 换行
        print_info(f"使用默认值: {'是' if default else '否'}")
        return default

def select_option(prompt: str, options: List[str]) -> int:
    """选择选项"""
    print(f"\n{prompt}")
    for i, opt in enumerate(options, 1):
        print(f"  {Colors.CYAN}{i}.{Colors.END} {opt}")
    while True:
        try:
            choice = input("\n请选择: ").strip()
            if not choice:
                continue  # 空输入不退出
            choice = int(choice)
            if 1 <= choice <= len(options):
                return choice - 1
            print_error(f"请输入 1-{len(options)} 之间的数字")
        except ValueError:
            print_error("请输入有效数字")
        except (KeyboardInterrupt, EOFError):
            print()  # 换行
            print_info("已取消，请重新选择或输入 'q' 退出")
            continue

class OpenNovelCLI:
    """OpenNovel CLI 主类"""
    
    def __init__(self):
        from src.config import PROJECTS_DIR as _cli_projects_dir
        self.project_manager = ProjectManager(projects_root=str(_cli_projects_dir))
        self.model_manager = ModelManager(config_path="config/agent-config.json")
        self.memory_manager = None  # 加载项目后初始化
        self.agents = {}
        self.workflow_engine = None
        self._init_agents()
    
    def _init_agents(self):
        """初始化Agent"""
        self.agents = {
            "世建": ShijianAgent(model_manager=self.model_manager, memory_manager=self.memory_manager),
            "情策": QingceAgent(model_manager=self.model_manager, memory_manager=self.memory_manager),
            "人设": RensheAgent(model_manager=self.model_manager, memory_manager=self.memory_manager),
            "笔墨": BimoAgent(model_manager=self.model_manager, memory_manager=self.memory_manager),
            "校审": JiaoshenAgent(model_manager=self.model_manager, memory_manager=self.memory_manager),
            "科渊": KeyuanAgent(model_manager=self.model_manager, memory_manager=self.memory_manager),
            "史料": ShiliaoAgent(model_manager=self.model_manager, memory_manager=self.memory_manager),
        }
        self.workflow_engine = WorkflowEngine(self.agents, self.project_manager)
    
    def _load_project_memory(self, project_id: str):
        """加载项目记忆管理器"""
        project_dir = os.path.join(self.project_manager.projects_root, project_id)
        self.memory_manager = MemoryManager(project_dir)
        # 更新所有Agent的memory_manager
        for agent in self.agents.values():
            agent.set_memory_manager(self.memory_manager)
    
    def run(self):
        """运行CLI"""
        while True:
            try:
                clear_screen()
                print_header()
                
                # 主菜单
                options = [
                    "创建新项目",
                    "继续已有项目", 
                    "查看项目列表",
                    "设置/查看模型配置",
                    "退出"
                ]
                
                choice = select_option("请选择操作", options)
                
                if choice == 0:
                    asyncio.run(self.create_project_flow())
                elif choice == 1:
                    self.continue_project()
                elif choice == 2:
                    self.list_projects()
                elif choice == 3:
                    self.show_model_config()
                elif choice == 4:
                    print_info("感谢使用 OpenNovel!")
                    break
            except (KeyboardInterrupt, EOFError):
                print("\n")
                print_info("检测到中断信号，按 Ctrl+C 再次确认退出，或按回车继续...")
                try:
                    input()
                    continue  # 继续运行
                except (KeyboardInterrupt, EOFError):
                    print_info("感谢使用 OpenNovel!")
                    break
            except Exception as e:
                print_error(f"发生错误: {e}")
                print_info("按回车继续...")
                try:
                    input()
                except:
                    pass
    
    async def create_project_flow(self):
        """创建项目流程 - Phase 1"""
        clear_screen()
        print_header()
        print(f"{Colors.BOLD}【Phase 1: 项目初始化】{Colors.END}\n")
        
        # Step 1: 收集基础信息
        print(f"{Colors.YELLOW}━━━ 步骤 1/4: 基础信息 ━━━{Colors.END}\n")
        
        # 暂定名称（项目标识用，非正式书名）
        temp_name = input_with_default("项目名称（暂定）", "新小说项目")
        
        genres = ["科幻", "奇幻", "都市", "历史", "悬疑", "言情", "武侠", "其他"]
        genre_idx = select_option("选择小说类型", genres)
        genre = genres[genre_idx]
        
        style = input_with_default("风格描述", "硬核科幻+轻松幽默")
        
        modes = ["灵感模式 - 我有创意想法", "自动模式 - 市场调研推荐"]
        mode_idx = select_option("选择创作模式", modes)
        mode = "inspiration" if mode_idx == 0 else "auto"
        
        target_words = int(input_with_default("目标字数", "500000"))
        
        # Step 2: 创意方向（灵感模式）
        if mode == "inspiration":
            print(f"\n{Colors.YELLOW}━━━ 步骤 2/4: 创意方向 ━━━{Colors.END}\n")
            print_info("请描述你的创意想法，AI将帮你验证可行性...\n")
            idea = input_with_default("核心创意", "")
            if not idea:
                idea = "待补充"
        else:
            print(f"\n{Colors.YELLOW}━━━ 步骤 2/4: 市场调研 ━━━{Colors.END}\n")
            print_info("自动模式将根据市场趋势推荐创意方向...\n")
            idea = "市场调研待执行"
        
        # Step 3: 主角名字确认
        print(f"\n{Colors.YELLOW}━━━ 步骤 3/4: 主角名字 ━━━{Colors.END}\n")
        
        protagonist = input_with_default("男主角名字", "萧远行")
        heroine = input_with_default("女主角名字", "苏晚晴")
        
        save_pref = confirm("是否保存为永久偏好?")
        
        # Step 4: 创建项目 + 模型配置
        print(f"\n{Colors.YELLOW}━━━ 步骤 4/4: 创建项目 ━━━{Colors.END}\n")
        
        project = self.project_manager.create_project(
            name=temp_name,
            genre=genre,
            style=style,
            mode=mode,
            target_words=target_words
        )
        
        # 保存名字配置
        project_dir = os.path.join(self.project_manager.projects_root, project.project_id)
        names_config = {
            "protagonist": protagonist,
            "heroine": heroine,
            "save_as_preference": save_pref
        }
        with open(os.path.join(project_dir, "names.json"), "w", encoding="utf-8") as f:
            json.dump(names_config, f, ensure_ascii=False, indent=2)
        
        # 保存创意方向
        idea_config = {
            "mode": mode,
            "idea": idea,
            "created_at": datetime.now().isoformat()
        }
        with open(os.path.join(project_dir, "idea.json"), "w", encoding="utf-8") as f:
            json.dump(idea_config, f, ensure_ascii=False, indent=2)
        
        print_success(f"项目创建成功! ID: {project.project_id}")
        
        # 加载项目记忆
        self._load_project_memory(project.project_id)
        
        # 显示配置摘要
        print(f"\n{Colors.CYAN}{'─'*40}{Colors.END}")
        print(f"  项目ID: {Colors.CYAN}{project.project_id}{Colors.END}")
        print(f"  项目名称: {Colors.CYAN}{temp_name}（暂定）{Colors.END}")
        print(f"  类型: {Colors.CYAN}{genre}{Colors.END}")
        print(f"  风格: {Colors.CYAN}{style}{Colors.END}")
        print(f"  模式: {Colors.CYAN}{modes[mode_idx]}{Colors.END}")
        print(f"  目标字数: {Colors.CYAN}{target_words:,}字{Colors.END}")
        print(f"  男主角: {Colors.CYAN}{protagonist}{Colors.END}")
        print(f"  女主角: {Colors.CYAN}{heroine}{Colors.END}")
        print(f"  核心创意: {Colors.CYAN}{idea[:50]}{'...' if len(idea) > 50 else ''}{Colors.END}")
        
        print(f"\n  {Colors.BOLD}模型配置:{Colors.END}")
        for role, model in self.model_manager.role_model_map.items():
            print(f"    {role}: {model}")
        
        print(f"\n{Colors.CYAN}{'─'*40}{Colors.END}")
        print_info("书名将在世界观构建完成后确定\n")
        
        if confirm("确认进入世界观构建阶段?"):
            await self.world_building_flow(project.project_id)
    
    async def world_building_flow(self, project_id: str):
        """世界观构建流程"""
        clear_screen()
        print_header()
        print(f"{Colors.BOLD}【Phase 2: 世界观构建】{Colors.END}")
        print_phase("world_building", "世建")
        
        self.project_manager.load_project(project_id)
        self._load_project_memory(project_id)
        project = self.project_manager.current_project
        
        print(f"{Colors.YELLOW}━━━ 步骤 1/4: 基础设定 ━━━{Colors.END}\n")
        
        era = input_with_default("时代背景", "1966年-未来")
        setting = input_with_default("地理/环境设定", "地球-星际")
        special = input_with_default("特殊要求", "硬核科幻，基于真实AI发展史")
        
        print(f"\n{Colors.YELLOW}━━━ 步骤 2/4: AI构建世界观 ━━━{Colors.END}\n")
        print_info("世建正在构建世界观体系...\n")
        
        agent = self.agents.get("世建")
        result = await agent.process({
            "project_name": project.name,
            "genre": project.genre,
            "style": project.style,
            "era": era,
            "setting": setting,
            "special_notes": special
        })
        
        if result.success:
            # 保存世界观
            project_dir = os.path.join(self.project_manager.projects_root, project_id)
            materials_dir = os.path.join(project_dir, "创作资料")
            os.makedirs(materials_dir, exist_ok=True)
            
            with open(os.path.join(materials_dir, "世界观手册.md"), "w", encoding="utf-8") as f:
                f.write(result.content)
            
            print_success("世界观构建完成!\n")
            
            # 显示摘要
            print(f"{Colors.YELLOW}━━━ 步骤 3/4: 确认世界观 ━━━{Colors.END}\n")
            
            # 显示前500字符预览
            preview = result.content[:500] + "..." if len(result.content) > 500 else result.content
            print(f"{Colors.CYAN}{preview}{Colors.END}\n")
            
            if not confirm("确认世界观设定?"):
                return
            
            self.workflow_engine.record_confirmation(Phase.WORLD_BUILDING, True)
            print_success("世界观已锁定!")
            
            # 书名确认（世界观完成后）
            print(f"\n{Colors.YELLOW}━━━ 步骤 4/4: 确定书名 ━━━{Colors.END}\n")
            print_info("根据世界观和创意方向，现在可以确定正式书名了\n")
            
            while True:
                default_book_name = project.name
                book_name = input_with_default("正式书名", default_book_name)
                
                # 书名唯一性检查
                if confirm("是否检查书名唯一性?", default=True):
                    print_info("\n正在检查各平台书名...")
                    from src.utils.book_name_checker import check_book_name_unique
                    check_result = await check_book_name_unique(book_name)
                    
                    print()
                    if check_result["is_unique"]:
                        print_success(f"书名「{book_name}」在所有平台均唯一，可以使用！")
                    else:
                        print_error(f"书名「{book_name}」在以下平台已存在：")
                        for platform in check_result["platforms_found"]:
                            print(f"  {Colors.RED}• {platform}{Colors.END}")
                        
                        print(f"\n{Colors.YELLOW}建议：{Colors.END}")
                        for suggestion in check_result["suggestions"]:
                            print(f"  {suggestion}")
                        
                        if not confirm("\n是否继续使用此书名?"):
                            continue
                
                break
            
            # 保存书名
            book_config = {
                "main_name": book_name,
                "platform_names": {},
                "confirmed_at": datetime.now().isoformat()
            }
            with open(os.path.join(project_dir, "book_name.json"), "w", encoding="utf-8") as f:
                json.dump(book_config, f, ensure_ascii=False, indent=2)
            
            print_success(f"书名已确认: 《{book_name}》")
            
            if confirm("\n是否进入角色设计阶段?"):
                await self.character_design_flow(project_id)
        else:
            print_error(f"世界观构建失败: {result.error}")
    
    async def character_design_flow(self, project_id: str):
        """角色设计流程"""
        clear_screen()
        print_header()
        print(f"{Colors.BOLD}【Phase 3: 角色设计】{Colors.END}")
        print_phase("character_design", "人设")
        
        self.project_manager.load_project(project_id)
        self._load_project_memory(project_id)
        project = self.project_manager.current_project
        
        # 加载名字
        project_dir = os.path.join(self.project_manager.projects_root, project_id)
        names_file = os.path.join(project_dir, "names.json")
        names = {"protagonist": "萧远行", "heroine": "苏晚晴"}
        if os.path.exists(names_file):
            with open(names_file, "r", encoding="utf-8") as f:
                names = json.load(f)
        
        # 设计主角
        char_types = [
            ("protagonist", "男主角", names.get("protagonist", "萧远行")),
            ("heroine", "女主角", names.get("heroine", "苏晚晴")),
            ("antagonist", "反派", ""),
            ("supporting", "重要配角", "")
        ]
        
        agent = self.agents.get("人设")
        
        for char_type, type_name, default_name in char_types:
            print(f"\n{Colors.YELLOW}━━━ 设计: {type_name} ━━━{Colors.END}\n")
            
            if confirm(f"是否设计{type_name}?", default=(char_type in ["protagonist", "heroine"])):
                name = input_with_default(f"{type_name}名字", default_name)
                
                print_info(f"人设正在设计{type_name}档案...\n")
                
                result = await agent.process({
                    "project_name": project.name,
                    "genre": project.genre,
                    "style": project.style,
                    "character_type": char_type,
                    "name": name,
                    "basic_info": {}
                })
                
                if result.success:
                    # 保存角色档案
                    materials_dir = os.path.join(project_dir, "创作资料", "角色档案")
                    os.makedirs(materials_dir, exist_ok=True)
                    
                    filename = f"{type_name}-{name}.md"
                    with open(os.path.join(materials_dir, filename), "w", encoding="utf-8") as f:
                        f.write(result.content)
                    
                    print_success(f"{type_name}档案创建完成!")
        
        print(f"\n{Colors.YELLOW}━━━ 角色设计完成 ━━━{Colors.END}\n")
        
        if confirm("确认所有角色设定?"):
            self.workflow_engine.record_confirmation(Phase.CHARACTER_DESIGN, True)
            print_success("角色设计已锁定!")
            
            if confirm("是否进入大纲规划阶段?"):
                await self.outline_flow(project_id)
    
    async def outline_flow(self, project_id: str):
        """大纲规划流程"""
        clear_screen()
        print_header()
        print(f"{Colors.BOLD}【Phase 4: 大纲规划】{Colors.END}")
        print_phase("outline", "情策")
        
        self.project_manager.load_project(project_id)
        self._load_project_memory(project_id)
        project = self.project_manager.current_project
        
        print(f"{Colors.YELLOW}━━━ 步骤 1/2: 大纲设定 ━━━{Colors.END}\n")
        
        volume_count = int(input_with_default("卷数", "5"))
        volume_theme = input_with_default("各卷主题概述", "")
        
        print(f"\n{Colors.YELLOW}━━━ 步骤 2/2: AI生成大纲 ━━━{Colors.END}\n")
        print_info("情策正在规划大纲...\n")
        
        agent = self.agents.get("情策")
        result = await agent.process({
            "project_name": project.name,
            "genre": project.genre,
            "style": project.style,
            "target_words": project.target_words,
            "volume_count": volume_count,
            "volume_theme": volume_theme
        })
        
        if result.success:
            # 保存大纲
            project_dir = os.path.join(self.project_manager.projects_root, project_id)
            outline_dir = os.path.join(project_dir, "大纲")
            os.makedirs(outline_dir, exist_ok=True)
            
            with open(os.path.join(outline_dir, "总大纲.md"), "w", encoding="utf-8") as f:
                f.write(result.content)
            
            print_success("大纲创建完成!\n")
            
            preview = result.content[:800] + "..." if len(result.content) > 800 else result.content
            print(f"{Colors.CYAN}{preview}{Colors.END}\n")
            
            if confirm("确认大纲规划?"):
                self.workflow_engine.record_confirmation(Phase.OUTLINE, True)
                print_success("大纲已锁定!")
                
                if confirm("是否进入正文撰写阶段?"):
                    await self.writing_flow(project_id)
        else:
            print_error(f"大纲创建失败: {result.error}")
    
    async def writing_flow(self, project_id: str):
        """正文撰写流程"""
        clear_screen()
        print_header()
        print(f"{Colors.BOLD}【Phase 5: 正文撰写】{Colors.END}")
        print_phase("writing", "笔墨")
        
        self.project_manager.load_project(project_id)
        self._load_project_memory(project_id)
        project = self.project_manager.current_project
        
        project_dir = os.path.join(self.project_manager.projects_root, project_id)
        
        # 加载配置
        names = {"protagonist": "萧远行", "heroine": "苏晚晴"}
        names_file = os.path.join(project_dir, "names.json")
        if os.path.exists(names_file):
            with open(names_file, "r", encoding="utf-8") as f:
                names = json.load(f)
        
        world_info = ""
        world_file = os.path.join(project_dir, "创作资料", "世界观手册.md")
        if os.path.exists(world_file):
            with open(world_file, "r", encoding="utf-8") as f:
                world_info = f.read()
        
        outline = ""
        outline_file = os.path.join(project_dir, "大纲", "总大纲.md")
        if os.path.exists(outline_file):
            with open(outline_file, "r", encoding="utf-8") as f:
                outline = f.read()
        
        while True:
            print(f"\n{Colors.YELLOW}━━━ 章节撰写 ━━━{Colors.END}\n")
            
            volume = int(input_with_default("卷号", "1"))
            chapter = int(input_with_default("章节号", "1"))
            chapter_outline = input_with_default("本章大纲要点", "")
            
            print_info("\n笔墨正在撰写章节...\n")
            
            agent = self.agents.get("笔墨")
            result = await agent.process({
                "project_name": project.name,
                "volume": volume,
                "chapter": chapter,
                "outline": chapter_outline or outline[:1000],
                "character_info": f"男主: {names.get('protagonist')}, 女主: {names.get('heroine')}",
                "world_info": world_info[:500] if world_info else "",
                "style": project.style,
                "protagonist_name": names.get("protagonist", "萧远行"),
                "heroine_name": names.get("heroine", "苏晚晴")
            })
            
            if result.success:
                # 保存章节
                chapters_dir = os.path.join(project_dir, "章节", f"卷{volume}")
                os.makedirs(chapters_dir, exist_ok=True)
                
                content_with_meta = f"""# 第{chapter:03d}章

---

**卷名**：卷{volume}  
**章节**：第{chapter:03d}章  
**字数**：{len(result.content)}字  
**创作日期**：{datetime.now().strftime('%Y-%m-%d')}  
**状态**：待审核

---

## 正文

{result.content}

---

*本章由 **笔墨** 撰写*

*创作团队：世建、情策、人设、笔墨、校审、科渊、史料*

*生成时间：{datetime.now().isoformat()}*

---

© 2026 OpenNovel v1.0 | Powered by iFlow
"""
                
                filename = f"第{chapter:03d}章.md"
                with open(os.path.join(chapters_dir, filename), "w", encoding="utf-8") as f:
                    f.write(content_with_meta)
                
                # 更新字数
                project.current_words += len(result.content)
                self.project_manager._save_project()
                
                print_success(f"第{volume}卷第{chapter}章撰写完成! 字数: {len(result.content)}")
                
                # 显示预览
                preview = result.content[:300] + "..." if len(result.content) > 300 else result.content
                print(f"\n{Colors.CYAN}{preview}{Colors.END}\n")
                
                if not confirm("继续撰写下一章?"):
                    break
            else:
                print_error(f"撰写失败: {result.error}")
                break
    
    def continue_project(self):
        """继续已有项目"""
        projects = self.project_manager.list_projects()
        
        if not projects:
            print_error("没有找到任何项目")
            input("\n按回车继续...")
            return
        
        print(f"\n{Colors.YELLOW}已有项目:{Colors.END}\n")
        for i, p in enumerate(projects, 1):
            status_map = {
                "init": "初始化",
                "world_building": "世界观构建中",
                "character_design": "角色设计中",
                "outline": "大纲规划中",
                "writing": "撰写中",
                "review": "审核中",
                "completed": "已完成"
            }
            status = status_map.get(p.get("status", "init"), "未知")
            progress = round(p.get("current_words", 0) / p.get("target_words", 1) * 100, 1)
            print(f"  {i}. 《{p.get('name')}》 - {status} - {progress}% - ID: {p.get('project_id')}")
        
        print()
        choice = input("选择项目编号 (或输入项目ID): ").strip()
        
        try:
            idx = int(choice) - 1
            if 0 <= idx < len(projects):
                project_id = projects[idx].get("project_id")
            else:
                project_id = choice
        except ValueError:
            project_id = choice
        
        project = self.project_manager.load_project(project_id)
        if project:
            print_success(f"已加载项目: 《{project.name}》")
            # 根据状态进入对应阶段
            asyncio.run(self._resume_from_status(project_id))
        else:
            print_error("项目不存在")
        
        input("\n按回车继续...")
    
    async def _resume_from_status(self, project_id: str):
        """根据状态恢复进度"""
        project = self.project_manager.current_project
        status = project.status.value if hasattr(project.status, 'value') else str(project.status)
        
        if status == "init":
            if confirm("是否进入世界观构建阶段?"):
                await self.world_building_flow(project_id)
        elif status == "world_building":
            if confirm("是否进入角色设计阶段?"):
                await self.character_design_flow(project_id)
        elif status == "character_design":
            if confirm("是否进入大纲规划阶段?"):
                await self.outline_flow(project_id)
        elif status in ["outline", "writing"]:
            await self.writing_flow(project_id)
        else:
            print_info("项目已完成或处于其他状态")
    
    def list_projects(self):
        """列出所有项目"""
        projects = self.project_manager.list_projects()
        
        print(f"\n{Colors.YELLOW}项目列表 ({len(projects)}个):{Colors.END}\n")
        
        if not projects:
            print_info("暂无项目")
        else:
            for p in projects:
                status_map = {
                    "init": "初始化",
                    "world_building": "世界观构建中",
                    "character_design": "角色设计中",
                    "outline": "大纲规划中",
                    "writing": "撰写中",
                    "review": "审核中",
                    "completed": "已完成"
                }
                status = status_map.get(p.get("status", "init"), "未知")
                progress = round(p.get("current_words", 0) / max(p.get("target_words", 1), 1) * 100, 1)
                print(f"  • 《{p.get('name')}》")
                print(f"    类型: {p.get('genre')} | 状态: {status} | 进度: {progress}%")
                print(f"    字数: {p.get('current_words', 0):,} / {p.get('target_words', 500000):,}")
                print(f"    ID: {p.get('project_id')}\n")
        
        input("\n按回车继续...")
    
    def show_model_config(self):
        """显示和修改模型配置"""
        while True:
            clear_screen()
            print_header()
            print(f"{Colors.BOLD}【模型配置管理】{Colors.END}\n")
            
            print(f"{Colors.YELLOW}当前角色-模型映射:{Colors.END}\n")
            for role, model in self.model_manager.role_model_map.items():
                print(f"  {role}: {Colors.CYAN}{model}{Colors.END}")
            
            print(f"\n{Colors.YELLOW}可用模型列表:{Colors.END}\n")
            for model in self.model_manager.credentials.keys():
                status = self.model_manager.credentials[model].get("status", "active")
                status_color = Colors.GREEN if status == "active" else Colors.RED
                print(f"  • {model} [{status_color}{status}{Colors.END}]")
            
            print(f"\n{Colors.CYAN}{'─'*40}{Colors.END}")
            
            options = [
                "修改Agent模型映射",
                "添加新模型凭证",
                "测试模型连接",
                "返回主菜单"
            ]
            
            choice = select_option("请选择操作", options)
            
            if choice == 0:
                self._configure_model_mapping()
            elif choice == 1:
                self._add_model_credential()
            elif choice == 2:
                self._test_model_connection()
            elif choice == 3:
                break
    
    def _configure_model_mapping(self):
        """配置Agent模型映射"""
        print(f"\n{Colors.YELLOW}━━━ 修改Agent模型映射 ━━━{Colors.END}\n")
        
        # 显示Agent列表
        roles = list(self.model_manager.role_model_map.keys())
        for i, role in enumerate(roles, 1):
            current = self.model_manager.role_model_map[role]
            print(f"  {i}. {role} → {Colors.CYAN}{current}{Colors.END}")
        
        print(f"\n  0. 返回")
        
        try:
            choice = input("\n选择要修改的Agent编号: ").strip()
            if choice == "0":
                return
            
            idx = int(choice) - 1
            if 0 <= idx < len(roles):
                role = roles[idx]
                current_model = self.model_manager.role_model_map[role]
                
                # 显示可用模型
                print(f"\n{Colors.YELLOW}可用模型:{Colors.END}")
                models = list(self.model_manager.credentials.keys())
                for i, model in enumerate(models, 1):
                    marker = " ✓" if model == current_model else ""
                    print(f"  {i}. {model}{marker}")
                
                model_choice = input("\n选择新模型编号: ").strip()
                model_idx = int(model_choice) - 1
                
                if 0 <= model_idx < len(models):
                    new_model = models[model_idx]
                    self.model_manager.role_model_map[role] = new_model
                    self._save_model_config()
                    print_success(f"{role} 的模型已更新为 {new_model}")
                    
                    # 更新Agent的模型
                    if role in self.agents:
                        self.agents[role].config.model_name = new_model
                else:
                    print_error("无效的模型编号")
            else:
                print_error("无效的Agent编号")
        except ValueError:
            print_error("请输入有效数字")
        except Exception as e:
            print_error(f"操作失败: {e}")
        
        input("\n按回车继续...")
    
    def _add_model_credential(self):
        """添加新模型凭证"""
        print(f"\n{Colors.YELLOW}━━━ 添加新模型凭证 ━━━{Colors.END}\n")
        
        try:
            provider = input_with_default("Provider (iflow/openai/zhipu)", "iflow")
            model_name = input_with_default("模型名称", "")
            if not model_name:
                print_error("模型名称不能为空")
                input("\n按回车继续...")
                return
            
            api_key = input_with_default("API Key", "")
            if not api_key:
                print_error("API Key不能为空")
                input("\n按回车继续...")
                return
            
            base_url = input_with_default("Base URL", "https://apis.iflow.cn/v1")
            
            # 添加到配置
            new_cred = {
                "provider": provider,
                "model_name": model_name,
                "api_key": api_key,
                "base_url": base_url,
                "status": "active"
            }
            
            self.model_manager.credentials[model_name] = new_cred
            self._save_model_config()
            
            print_success(f"模型 {model_name} 添加成功!")
            
        except Exception as e:
            print_error(f"添加失败: {e}")
        
        input("\n按回车继续...")
    
    def _test_model_connection(self):
        """测试模型连接"""
        print(f"\n{Colors.YELLOW}━━━ 测试模型连接 ━━━{Colors.END}\n")
        
        models = list(self.model_manager.credentials.keys())
        for i, model in enumerate(models, 1):
            print(f"  {i}. {model}")
        
        try:
            choice = input("\n选择要测试的模型编号: ").strip()
            idx = int(choice) - 1
            
            if 0 <= idx < len(models):
                model_name = models[idx]
                print_info(f"正在测试 {model_name}...")
                
                import asyncio
                result = asyncio.run(self.model_manager.call_model(
                    model_name, 
                    "你好，请回复'连接成功'",
                    max_tokens=50
                ))
                
                if result.get("success"):
                    print_success(f"{model_name} 连接成功!")
                    print(f"  响应: {Colors.CYAN}{result.get('response', '')[:100]}{Colors.END}")
                else:
                    print_error(f"{model_name} 连接失败: {result.get('error')}")
            else:
                print_error("无效的模型编号")
        except ValueError:
            print_error("请输入有效数字")
        except Exception as e:
            print_error(f"测试失败: {e}")
        
        input("\n按回车继续...")
    
    def _save_model_config(self):
        """保存模型配置到文件"""
        try:
            import json
            config_path = "config/agent-config.json"
            
            with open(config_path, "r", encoding="utf-8") as f:
                config = json.load(f)
            
            # 更新模型凭证（明文 Key 写入密钥环，配置只留引用）
            config["model_credentials"] = protect_credentials(
                list(self.model_manager.credentials.values())
            )
            
            # 更新角色映射
            config["role_model_mapping"] = self.model_manager.role_model_map
            
            with open(config_path, "w", encoding="utf-8") as f:
                json.dump(config, f, ensure_ascii=False, indent=2)
            
        except Exception as e:
            print_error(f"保存配置失败: {e}")


def main():
    """主入口"""
    cli = OpenNovelCLI()
    cli.run()


if __name__ == "__main__":
    main()
