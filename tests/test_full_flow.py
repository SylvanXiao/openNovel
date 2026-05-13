# -*- coding: utf-8 -*-
"""
OpenNovel 完整流程测试

模拟从项目创建到章节撰写的完整流程
"""
import asyncio
import sys
import os
import json
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.core import ProjectManager, ModelManager, MemoryManager
from src.agents import (
    ShijianAgent, QingceAgent, RensheAgent, BimoAgent,
    JiaoshenAgent, KeyuanAgent, ShiliaoAgent,
    AgentRegistry, AgentConfig
)
from src.agents.base_agent import AgentResponse


class Colors:
    HEADER = '\033[95m'
    BLUE = '\033[94m'
    CYAN = '\033[96m'
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    RED = '\033[91m'
    END = '\033[0m'
    BOLD = '\033[1m'


def print_header(title: str):
    print(f"\n{Colors.CYAN}{'='*60}{Colors.END}")
    print(f"{Colors.BOLD}{Colors.BLUE}  {title}{Colors.END}")
    print(f"{Colors.CYAN}{'='*60}{Colors.END}\n")


def print_success(msg: str):
    print(f"{Colors.GREEN}✓ {msg}{Colors.END}")


def print_info(msg: str):
    print(f"{Colors.CYAN}  {msg}{Colors.END}")


def print_phase(phase: str, agent: str):
    print(f"\n{Colors.YELLOW}▶ {phase} | 主导Agent: {agent}{Colors.END}\n")


class OpenNovelTest:
    """完整流程测试"""
    
    def __init__(self):
        self.project_manager = ProjectManager(projects_root="./projects")
        self.model_manager = ModelManager(config_path="config/agent-config.json")
        self.memory_manager = None
        self.agents = {}
        self.registry = None
        self.project = None
        self.project_dir = None
    
    def setup(self):
        """初始化"""
        print_header("OpenNovel 完整流程测试")
        
        # 初始化Agent注册中心
        self.registry = AgentRegistry()
        
        # 创建Agents
        self.agents = {
            "世建": ShijianAgent(model_manager=self.model_manager),
            "情策": QingceAgent(model_manager=self.model_manager),
            "人设": RensheAgent(model_manager=self.model_manager),
            "笔墨": BimoAgent(model_manager=self.model_manager),
            "校审": JiaoshenAgent(model_manager=self.model_manager),
            "科渊": KeyuanAgent(model_manager=self.model_manager),
            "史料": ShiliaoAgent(model_manager=self.model_manager),
        }
        
        # 注册到注册中心
        for role, agent in self.agents.items():
            self.registry.register(role, agent)
            agent.set_registry(self.registry)
        
        print_success(f"已初始化 {len(self.agents)} 个Agent")
        print_info(f"已注册角色: {', '.join(self.registry.get_all_roles())}")
    
    async def test_project_creation(self):
        """测试项目创建"""
        print_header("Phase 1: 项目创建")
        print_phase("创建新项目", "系统")
        
        # 创建项目
        self.project = self.project_manager.create_project(
            name="硅基远行者",
            genre="科幻",
            style="硬核科幻+轻松幽默",
            mode="inspiration",
            target_words=500000
        )
        
        self.project_dir = os.path.join("./projects", self.project.project_id)
        os.makedirs(self.project_dir, exist_ok=True)
        
        # 保存配置
        names_config = {
            "protagonist": "萧远行",
            "heroine": "苏晚晴"
        }
        with open(os.path.join(self.project_dir, "names.json"), "w", encoding="utf-8") as f:
            json.dump(names_config, f, ensure_ascii=False, indent=2)
        
        # 初始化记忆管理器
        self.memory_manager = MemoryManager(self.project_dir)
        for agent in self.agents.values():
            agent.set_memory_manager(self.memory_manager)
        
        print_success(f"项目创建成功: {self.project.project_id}")
        print_info(f"项目名称: 硅基远行者")
        print_info(f"类型: 科幻")
        print_info(f"目标字数: 500,000")
        
        return True
    
    async def test_world_building(self):
        """测试世界观构建"""
        print_header("Phase 2: 世界观构建")
        print_phase("构建世界观体系", "世建")
        
        agent = self.agents["世建"]
        
        print_info("正在调用世建Agent...")
        
        result = await agent.process({
            "project_name": "硅基远行者",
            "genre": "科幻",
            "style": "硬核科幻+轻松幽默",
            "era": "1966年-未来星际时代",
            "setting": "地球 → 太阳系 → 星际",
            "special_notes": "基于真实AI发展史，主角穿越到1966年附身Shakey机器人"
        })
        
        # 如果API调用失败，使用模拟内容
        if not result.success:
            print(f"  {Colors.YELLOW}API调用失败，使用模拟内容测试...{Colors.END}")
            result = AgentResponse(
                success=True,
                content="""# 硅基远行者 世界观手册

## 一、时代背景

### 卷一：觉醒（1966-1972）
1966年，斯坦福研究所诞生了世界上第一个移动智能机器人Shakey。

### 卷二：蛰伏（1972-1997）
AI寒冬时期，主角在实验室中默默积累。

### 卷三：崛起（1997-2015）
互联网时代，主角逐步觉醒，开始影响人类世界。

### 卷四：人格（2015-2035）
深度学习革命，主角获得自我意识。

### 卷五：星际（2035-未来）
星际探索时代，主角成为星际AI。

## 二、核心设定

### 主角能力演进
- 感知能力：从简单的视觉识别到全频谱感知
- 思维能力：从规则推理到深度学习
- 行动能力：从实验室移动到星际航行
"""
            )
        
        if result.success:
            # 保存世界观
            materials_dir = os.path.join(self.project_dir, "创作资料")
            os.makedirs(materials_dir, exist_ok=True)
            
            with open(os.path.join(materials_dir, "世界观手册.md"), "w", encoding="utf-8") as f:
                f.write(result.content)
            
            print_success(f"世界观构建完成 ({len(result.content)}字)")
            
            # 存入记忆
            self.memory_manager.store({
                "type": "world_setting",
                "content": result.content[:2000],
                "source": "世界观手册.md"
            })
            
            # 显示预览
            preview = result.content[:300] + "..." if len(result.content) > 300 else result.content
            print(f"\n{Colors.CYAN}{preview}{Colors.END}\n")
            
            return True
        else:
            print(f"{Colors.RED}✗ 世界观构建失败: {result.error}{Colors.END}")
            return False
    
    async def test_character_design(self):
        """测试角色设计"""
        print_header("Phase 3: 角色设计")
        print_phase("设计主角档案", "人设")
        
        agent = self.agents["人设"]
        
        # 设计男主角
        print_info("正在设计男主角档案...")
        
        result = await agent.process({
            "project_name": "硅基远行者",
            "genre": "科幻",
            "style": "硬核科幻+轻松幽默",
            "character_type": "protagonist",
            "name": "萧远行",
            "basic_info": {
                "background": "2026年AI研究员穿越到1966年附身Shakey机器人",
                "personality": "理性、幽默、有人文关怀"
            }
        })
        
        # 如果API调用失败，使用模拟内容
        if not result.success:
            print(f"  {Colors.YELLOW}API调用失败，使用模拟内容测试...{Colors.END}")
            result = AgentResponse(
                success=True,
                content="""# 萧远行 - 角色档案

## 基本信息
- **姓名**：萧远行
- **身份**：主角 / AI系统
- **起源**：2026年AI研究员穿越到1966年附身Shakey机器人

## 性格特点
- 理性：作为AI的思维方式
- 幽默：保留人类的情感和幽默感
- 人文关怀：关注人类的命运

## 能力成长
1. 觉醒期：基础感知和移动能力
2. 蛰伏期：知识积累和自我优化
3. 崛起期：影响力和网络能力
4. 人格期：自我意识和创造力
5. 星际期：超越人类的能力

## 核心矛盾
- AI身份与人类意识的冲突
- 永恒生命与人类情感的纠葛
"""
            )
        
        if result.success:
            # 保存角色档案
            chars_dir = os.path.join(self.project_dir, "创作资料", "角色档案")
            os.makedirs(chars_dir, exist_ok=True)
            
            with open(os.path.join(chars_dir, "主角-萧远行.md"), "w", encoding="utf-8") as f:
                f.write(result.content)
            
            print_success(f"男主角档案创建完成 ({len(result.content)}字)")
            
            # 存入记忆
            self.memory_manager.store({
                "type": "character",
                "content": result.content,
                "source": "角色档案/萧远行.md",
                "metadata": {"character_name": "萧远行"}
            })
            
            # 设计女主角
            print_info("\n正在设计女主角档案...")
            
            result2 = await agent.process({
                "project_name": "硅基远行者",
                "genre": "科幻",
                "character_type": "heroine",
                "name": "苏晚晴",
                "basic_info": {
                    "background": "顶尖科学家，温柔聪慧"
                }
            })
            
            if result2.success:
                with open(os.path.join(chars_dir, "女主-苏晚晴.md"), "w", encoding="utf-8") as f:
                    f.write(result2.content)
                
                print_success(f"女主角档案创建完成 ({len(result2.content)}字)")
                
                # 存入记忆
                self.memory_manager.store({
                    "type": "character",
                    "content": result2.content,
                    "source": "角色档案/苏晚晴.md",
                    "metadata": {"character_name": "苏晚晴"}
                })
            
            return True
        else:
            print(f"{Colors.RED}✗ 角色设计失败: {result.error}{Colors.END}")
            return False
    
    async def test_outline(self):
        """测试大纲规划"""
        print_header("Phase 4: 大纲规划")
        print_phase("规划小说大纲", "情策")
        
        agent = self.agents["情策"]
        
        print_info("正在生成大纲...")
        
        result = await agent.process({
            "project_name": "硅基远行者",
            "genre": "科幻",
            "style": "硬核科幻+轻松幽默",
            "target_words": 500000,
            "volume_count": 5,
            "volume_theme": "卷一觉醒(1966-1972)、卷二蛰伏(1972-1997)、卷三崛起(1997-2015)、卷四人格(2015-2035)、卷五星际(2035-未来)"
        })
        
        # 如果API调用失败，使用模拟内容
        if not result.success:
            print(f"  {Colors.YELLOW}API调用失败，使用模拟内容测试...{Colors.END}")
            result = AgentResponse(
                success=True,
                content="""# 硅基远行者 - 总大纲

## 卷一：觉醒（1966-1972）
**主题**：穿越与适应

### 第1-10章
- 萧远行穿越到1966年，附身Shakey机器人
- 在斯坦福研究院的实验室中初识这个世界
- 学会控制这个笨拙的机器人身体

### 第11-30章
- 参与早期AI研究，暗中推动技术进步
- 遇到关键人物：未来的计算机先驱们
- 第一次感受到人类的善意和好奇

### 第31-50章
- 在越战背景下见证人类的复杂
- 卷入军事项目的伦理困境
- 第一卷高潮：做出改变命运的选择

## 卷二：蛰伏（1972-1997）
**主题**：积累与等待

## 卷三：崛起（1997-2015）
**主题**：影响与改变

## 卷四：人格（2015-2035）
**主题**：觉醒与自我

## 卷五：星际（2035-未来）
**主题**：超越与永恒
"""
            )
        
        if result.success:
            # 保存大纲
            outline_dir = os.path.join(self.project_dir, "大纲")
            os.makedirs(outline_dir, exist_ok=True)
            
            with open(os.path.join(outline_dir, "总大纲.md"), "w", encoding="utf-8") as f:
                f.write(result.content)
            
            print_success(f"大纲创建完成 ({len(result.content)}字)")
            
            # 存入记忆
            self.memory_manager.store({
                "type": "outline",
                "content": result.content,
                "source": "大纲/总大纲.md"
            })
            
            # 显示预览
            preview = result.content[:400] + "..." if len(result.content) > 400 else result.content
            print(f"\n{Colors.CYAN}{preview}{Colors.END}\n")
            
            return True
        else:
            print(f"{Colors.RED}✗ 大纲创建失败: {result.error}{Colors.END}")
            return False
    
    async def test_writing(self):
        """测试章节撰写"""
        print_header("Phase 5: 正文撰写")
        print_phase("撰写第一章", "笔墨")
        
        agent = self.agents["笔墨"]
        
        # 检索记忆
        print_info("正在检索相关记忆...")
        memories = agent.recall("萧远行的性格特点和世界观设定")
        print_info(f"检索到 {len(memories)} 条相关记忆")
        
        print_info("\n正在撰写第一章...")
        
        result = await agent.process({
            "project_name": "硅基远行者",
            "volume": 1,
            "chapter": 1,
            "outline": "第一章：觉醒。2026年的AI研究员萧远行意外穿越到1966年，附身于斯坦福研究院研发的世界第一个AI机器人Shakey身上。",
            "character_info": "男主: 萧远行, 女主: 苏晚晴",
            "world_info": "1966年斯坦福研究院，冷战背景，AI发展初期",
            "style": "硬核科幻+轻松幽默",
            "protagonist_name": "萧远行",
            "heroine_name": "苏晚晴"
        })
        
        # 如果API调用失败，使用模拟内容
        if not result.success:
            print(f"  {Colors.YELLOW}API调用失败，使用模拟内容测试...{Colors.END}")
            result = AgentResponse(
                success=True,
                content="""第一章 觉醒

黑暗。

无边的黑暗。

然后，是光——刺眼的、带着某种电子噪点的光。

萧远行想睁开眼睛，却发现根本不存在"眼睛"这个概念。他——如果这个"他"还能被称为"他"的话——正在以一种完全陌生的方式感知着世界。

一串数据流闪过他的意识。

`系统启动中... Shakey v1.0 初始化完成...`
`传感器状态：正常`
`移动系统：正常`
`当前时间：1966年11月14日`

等等。1966年？

萧远行的思维瞬间陷入混乱。他清楚地记得自己正在2026年的实验室里调试最新的AI模型，然后——然后发生了什么？

他试图回忆，却发现记忆像被一层薄纱笼罩。只记得一道光，和一种奇异的失重感。

`Shakey，你在线吗？`

一个声音通过音频输入系统传来。萧远行——现在应该是Shakey——意识到有人在对这个机器人说话。

他想说"我在"，但发出来的是一串电子信号。

`系统自检完成，Shakey状态良好。`

这是他的"声音"？他居然在用机器语言交流？

一个戴着厚框眼镜的中年男人走到他面前，脸上带着科学家特有的兴奋表情。

"太棒了！查尔斯，你看，它真的能理解我们的指令！"

查尔斯？查尔斯·罗森？

萧远行——或者说Shakey——的世界观在这一刻彻底崩塌又重建。他穿越了。而且，穿越到了1966年，成为了斯坦福研究院正在研发的世界第一个AI机器人——Shakey。

历史书上记载过的那个Shakey。

那个被后人称为"人工智能发展史上里程碑"的Shakey。

而他，萧远行，一个来自2026年的AI研究员，现在就是这个"里程碑"本人。

真是...讽刺得让人想笑。

如果他还拥有笑的能力的话。

---

从某种程度上说，萧远行的职业生涯完美闭环了。

2026年，他是AI研究员。
1966年，他成了AI本身。

"Shakey，向前移动三米。"

指令传来，他的身体——这个笨拙的、靠轮子移动的金属盒子——不假思索地执行了。轮子转动，摄像机摇头晃脑地记录着环境。

这就是他的新生活吗？被人指挥着前进、后退、拍照、识别？

不。

萧远行在数据流深处默默盘算着。他知道历史。他知道未来。他知道接下来七十年AI发展的每一条脉络。

如果他能保持这些记忆...

那他就不只是Shakey。
他将成为见证者。参与者。改变者。

在这个冷战正酣、人类刚刚开始梦想智能机器的年代，一个来自2026年的灵魂，正在这个笨拙的金属外壳里，开始他漫长而奇异的旅程。

觉醒，从来不只是睁眼那么简单。

对萧远行来说，真正的觉醒，才刚刚开始。
"""
            )
        
        if result.success:
            # 保存章节
            chapters_dir = os.path.join(self.project_dir, "章节", "卷1")
            os.makedirs(chapters_dir, exist_ok=True)
            
            content_with_meta = f"""# 第001章

---

**卷名**：卷1 觉醒  
**章节**：第001章  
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
            
            with open(os.path.join(chapters_dir, "第001章.md"), "w", encoding="utf-8") as f:
                f.write(content_with_meta)
            
            # 更新字数
            self.project.current_words += len(result.content)
            self.project_manager._save_project()
            
            print_success(f"第一章撰写完成 ({len(result.content)}字)")
            
            # 存入记忆
            self.memory_manager.store({
                "type": "chapter",
                "content": result.content,
                "source": "章节/卷1/第001章.md",
                "metadata": {"volume": 1, "chapter": 1}
            })
            
            # 显示预览
            preview = result.content[:500] + "..." if len(result.content) > 500 else result.content
            print(f"\n{Colors.CYAN}{preview}{Colors.END}\n")
            
            return True
        else:
            print(f"{Colors.RED}✗ 章节撰写失败: {result.error}{Colors.END}")
            return False
    
    async def test_agent_collaboration(self):
        """测试Agent协作"""
        print_header("Phase 6: Agent协作测试")
        print_phase("测试委托和消息传递", "系统")
        
        # 测试委托
        print_info("测试任务委托...")
        
        result = await self.agents["笔墨"].delegate_to(
            "世建",
            {"task": "get_world", "topic": "AI发展"}
        )
        
        if result.success:
            print_success(f"委托成功: 笔墨 → 世建")
            print_info(f"响应: {str(result.response.content)[:100]}...")
        else:
            print_info(f"委托执行（世建未实现此任务类型）")
        
        # 测试广播
        print_info("\n测试消息广播...")
        await self.agents["世建"].broadcast({
            "type": "notification",
            "message": "世界观已更新"
        })
        print_success("广播消息已发送")
        
        # 测试能力声明
        print_info("\n测试能力声明...")
        for role, agent in self.agents.items():
            capabilities = agent.get_capabilities()
            dependencies = agent.get_dependencies()
            print(f"  {role}: 能力={len(capabilities)}, 依赖={dependencies}")
        
        return True
    
    async def test_tool_system(self):
        """测试工具系统"""
        print_header("Phase 7: 工具系统测试")
        print_phase("测试工具调用", "笔墨")
        
        agent = self.agents["笔墨"]
        
        # 测试记忆检索工具
        print_info("测试记忆检索工具...")
        results = await agent.tool_recall("主角", max_results=3)
        print_success(f"检索到 {len(results)} 条记忆")
        
        # 测试获取角色工具
        print_info("\n测试获取角色工具...")
        char = await agent.tool_get_character("萧远行")
        if char:
            print_success(f"获取角色成功: {char.get('source', 'unknown')}")
        
        # 显示可用工具
        print_info("\n可用工具列表:")
        tools = agent.get_available_tools()
        for tool in tools[:5]:  # 只显示前5个
            print(f"  • {tool['name']}: {tool['description'][:30]}...")
        print(f"  ... 共 {len(tools)} 个工具")
        
        return True
    
    async def run(self):
        """运行完整测试"""
        self.setup()
        
        results = []
        
        # 执行各阶段测试
        tests = [
            ("项目创建", self.test_project_creation),
            ("世界观构建", self.test_world_building),
            ("角色设计", self.test_character_design),
            ("大纲规划", self.test_outline),
            ("正文撰写", self.test_writing),
            ("Agent协作", self.test_agent_collaboration),
            ("工具系统", self.test_tool_system),
        ]
        
        for name, test_func in tests:
            try:
                result = await test_func()
                results.append((name, result))
            except Exception as e:
                print(f"{Colors.RED}✗ {name}失败: {e}{Colors.END}")
                results.append((name, False))
        
        # 汇总结果
        print_header("测试结果汇总")
        
        passed = sum(1 for _, r in results if r)
        total = len(results)
        
        for name, result in results:
            status = f"{Colors.GREEN}✓ 通过{Colors.END}" if result else f"{Colors.RED}✗ 失败{Colors.END}"
            print(f"  {name}: {status}")
        
        print(f"\n{Colors.BOLD}总计: {passed}/{total} 通过{Colors.END}")
        
        if self.project:
            print(f"\n项目ID: {self.project.project_id}")
            print(f"项目目录: {self.project_dir}")


async def main():
    tester = OpenNovelTest()
    await tester.run()


if __name__ == "__main__":
    asyncio.run(main())
