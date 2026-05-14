# -*- coding: utf-8 -*-
import os

files = {
    'src/agents/shijian_agent.py': '''# -*- coding: utf-8 -*-
from typing import Dict, Any, Optional
from .base_agent import BaseAgent, AgentConfig, AgentResponse

class ShijianAgent(BaseAgent):
    DEFAULT_PROMPT = \"\"\"你是世建，OpenNovel的世界观架构师。

## 任务：构建世界观
小说：《{project_name}》
类型：{genre}
风格：{style}

请设计完整的世界观体系。
\"\"\"
    def __init__(self, config: Optional[AgentConfig] = None, model_manager=None):
        if config is None:
            config = AgentConfig(role=\"世建\", name=\"世界观架构师\", responsibility=\"设定背景、规则、势力\", model_name=\"glm-5\", prompt_template=self.DEFAULT_PROMPT)
        super().__init__(config, model_manager)
    async def process(self, input_data: Dict[str, Any]) -> AgentResponse:
        prompt = self.build_prompt(self.config.prompt_template, **input_data)
        self.add_to_history(\"user\", prompt)
        result = await self.call_model(prompt)
        if not result.get(\"success\"):
            return self.create_response(False, \"\", error=result.get(\"error\"))
        self.add_to_history(\"assistant\", result.get(\"response\", \"\"))
        return self.create_response(True, result.get(\"response\", \"\"))
''',
    'src/agents/qingce_agent.py': '''# -*- coding: utf-8 -*-
from typing import Dict, Any, Optional
from .base_agent import BaseAgent, AgentConfig, AgentResponse

class QingceAgent(BaseAgent):
    DEFAULT_PROMPT = \"\"\"你是情策，OpenNovel的剧情策划师。

## 任务：规划大纲
小说：《{project_name}》
第{volume}卷
主题：{volume_theme}

请输出详细章节大纲。
\"\"\"
    def __init__(self, config: Optional[AgentConfig] = None, model_manager=None):
        if config is None:
            config = AgentConfig(role=\"情策\", name=\"剧情策划师\", responsibility=\"规划情节走向、伏笔、高潮\", model_name=\"gpt-4o\", prompt_template=self.DEFAULT_PROMPT)
        super().__init__(config, model_manager)
    async def process(self, input_data: Dict[str, Any]) -> AgentResponse:
        prompt = self.build_prompt(self.config.prompt_template, **input_data)
        self.add_to_history(\"user\", prompt)
        result = await self.call_model(prompt)
        if not result.get(\"success\"):
            return self.create_response(False, \"\", error=result.get(\"error\"))
        self.add_to_history(\"assistant\", result.get(\"response\", \"\"))
        return self.create_response(True, result.get(\"response\", \"\"))
''',
    'src/agents/renshe_agent.py': '''# -*- coding: utf-8 -*-
from typing import Dict, Any, Optional
from .base_agent import BaseAgent, AgentConfig, AgentResponse

class RensheAgent(BaseAgent):
    DEFAULT_PROMPT = \"\"\"你是人设，OpenNovel的角色设计师。

## 任务：设计角色
角色名：{character_name}
类型：{character_type}

请输出完整角色档案。
\"\"\"
    def __init__(self, config: Optional[AgentConfig] = None, model_manager=None):
        if config is None:
            config = AgentConfig(role=\"人设\", name=\"角色设计师\", responsibility=\"塑造人物、关系、成长弧线\", model_name=\"glm-5\", prompt_template=self.DEFAULT_PROMPT)
        super().__init__(config, model_manager)
    async def process(self, input_data: Dict[str, Any]) -> AgentResponse:
        prompt = self.build_prompt(self.config.prompt_template, **input_data)
        self.add_to_history(\"user\", prompt)
        result = await self.call_model(prompt)
        if not result.get(\"success\"):
            return self.create_response(False, \"\", error=result.get(\"error\"))
        self.add_to_history(\"assistant\", result.get(\"response\", \"\"))
        return self.create_response(True, result.get(\"response\", \"\"))
''',
    'src/agents/jiaoshen_agent.py': '''# -*- coding: utf-8 -*-
from typing import Dict, Any, Optional
from .base_agent import BaseAgent, AgentConfig, AgentResponse

class JiaoshenAgent(BaseAgent):
    DEFAULT_PROMPT = \"\"\"你是校审，OpenNovel的编辑校对。

## 任务：审核章节
第{volume}卷 第{chapter}章

## 内容
{content}

请输出审核报告。
\"\"\"
    def __init__(self, config: Optional[AgentConfig] = None, model_manager=None):
        if config is None:
            config = AgentConfig(role=\"校审\", name=\"编辑校对\", responsibility=\"审核质量、修正问题\", model_name=\"gpt-4o\", prompt_template=self.DEFAULT_PROMPT)
        super().__init__(config, model_manager)
    async def process(self, input_data: Dict[str, Any]) -> AgentResponse:
        prompt = self.build_prompt(self.config.prompt_template, **input_data)
        self.add_to_history(\"user\", prompt)
        result = await self.call_model(prompt)
        if not result.get(\"success\"):
            return self.create_response(False, \"\", error=result.get(\"error\"))
        self.add_to_history(\"assistant\", result.get(\"response\", \"\"))
        return self.create_response(True, result.get(\"response\", \"\"))
''',
    'src/agents/keyuan_agent.py': '''# -*- coding: utf-8 -*-
from typing import Dict, Any, Optional
from .base_agent import BaseAgent, AgentConfig, AgentResponse

class KeyuanAgent(BaseAgent):
    DEFAULT_PROMPT = \"\"\"你是科渊，OpenNovel的科学顾问。

## 任务：{task_type}

## 内容
{content}

请验证科学合理性。
\"\"\"
    def __init__(self, config: Optional[AgentConfig] = None, model_manager=None):
        if config is None:
            config = AgentConfig(role=\"科渊\", name=\"科学顾问\", responsibility=\"硬核设定、技术可行性\", model_name=\"gpt-4o\", prompt_template=self.DEFAULT_PROMPT)
        super().__init__(config, model_manager)
    async def process(self, input_data: Dict[str, Any]) -> AgentResponse:
        prompt = self.build_prompt(self.config.prompt_template, **input_data)
        self.add_to_history(\"user\", prompt)
        result = await self.call_model(prompt)
        if not result.get(\"success\"):
            return self.create_response(False, \"\", error=result.get(\"error\"))
        self.add_to_history(\"assistant\", result.get(\"response\", \"\"))
        return self.create_response(True, result.get(\"response\", \"\"))
''',
    'src/agents/shiliao_agent.py': '''# -*- coding: utf-8 -*-
from typing import Dict, Any, Optional
from .base_agent import BaseAgent, AgentConfig, AgentResponse

class ShiliaoAgent(BaseAgent):
    DEFAULT_PROMPT = \"\"\"你是史料，OpenNovel的历史顾问。

## 任务：{task_type}

## 内容
{content}

## 时代
{era}

请验证历史准确性。
\"\"\"
    def __init__(self, config: Optional[AgentConfig] = None, model_manager=None):
        if config is None:
            config = AgentConfig(role=\"史料\", name=\"历史顾问\", responsibility=\"时代细节、文化背景\", model_name=\"glm-5\", prompt_template=self.DEFAULT_PROMPT)
        super().__init__(config, model_manager)
    async def process(self, input_data: Dict[str, Any]) -> AgentResponse:
        prompt = self.build_prompt(self.config.prompt_template, **input_data)
        self.add_to_history(\"user\", prompt)
        result = await self.call_model(prompt)
        if not result.get(\"success\"):
            return self.create_response(False, \"\", error=result.get(\"error\"))
        self.add_to_history(\"assistant\", result.get(\"response\", \"\"))
        return self.create_response(True, result.get(\"response\", \"\"))
''',
    'src/agents/__init__.py': '''# -*- coding: utf-8 -*-
from .base_agent import BaseAgent, AgentConfig, AgentResponse
from .shijian_agent import ShijianAgent
from .qingce_agent import QingceAgent
from .renshe_agent import RensheAgent
from .bimo_agent import BimoAgent
from .jiaoshen_agent import JiaoshenAgent
from .keyuan_agent import KeyuanAgent
from .shiliao_agent import ShiliaoAgent
''',
    'src/api/main.py': '''# -*- coding: utf-8 -*-
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional, Dict, Any, List
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.core import ProjectManager, ModelManager, WorkflowEngine, Phase, CreationMode, ProjectStatus
from src.agents import (
    ShijianAgent, QingceAgent, RensheAgent, BimoAgent,
    JiaoshenAgent, KeyuanAgent, ShiliaoAgent
)

app = FastAPI(title=\"OpenNovel API\", description=\"AI小说家\", version=\"1.0.0\")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[\"*\"],
    allow_credentials=True,
    allow_methods=[\"*\"],
    allow_headers=[\"*\"],
)

project_manager = ProjectManager(projects_root=\"./projects\")
model_manager = ModelManager(config_path=\"config/agent-config.json\")
workflow_engine = None
agents = {}

def init_agents():
    global agents, workflow_engine
    agents = {
        \"世建\": ShijianAgent(model_manager=model_manager),
        \"情策\": QingceAgent(model_manager=model_manager),
        \"人设\": RensheAgent(model_manager=model_manager),
        \"笔墨\": BimoAgent(model_manager=model_manager),
        \"校审\": JiaoshenAgent(model_manager=model_manager),
        \"科渊\": KeyuanAgent(model_manager=model_manager),
        \"史料\": ShiliaoAgent(model_manager=model_manager),
    }
    workflow_engine = WorkflowEngine(agents, project_manager)

init_agents()

class ProjectCreate(BaseModel):
    name: str
    genre: str
    style: str
    mode: str = \"inspiration\"
    target_words: int = 500000

class ChapterWrite(BaseModel):
    volume: int
    chapter: int
    outline: str = \"\"
    character_info: str = \"\"
    world_info: str = \"\"

@app.get(\"/\")
async def root():
    return {\"message\": \"OpenNovel API v1.0\", \"status\": \"running\"}

@app.post(\"/projects\")
async def create_project(project: ProjectCreate):
    try:
        result = project_manager.create_project(
            name=project.name, genre=project.genre, style=project.style,
            mode=project.mode, target_words=project.target_words
        )
        return {\"success\": True, \"project\": result.to_dict()}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get(\"/projects\")
async def list_projects():
    return {\"projects\": project_manager.list_projects()}

@app.get(\"/projects/{project_id}\")
async def get_project(project_id: str):
    result = project_manager.load_project(project_id)
    if not result:
        raise HTTPException(status_code=404, detail=\"Project not found\")
    return {\"project\": result.to_dict()}

@app.get(\"/projects/{project_id}/progress\")
async def get_progress(project_id: str):
    project_manager.load_project(project_id)
    return {\"progress\": project_manager.get_progress()}

@app.post(\"/projects/{project_id}/chapters\")
async def write_chapter(project_id: str, chapter: ChapterWrite):
    project_manager.load_project(project_id)
    if not project_manager.current_project:
        raise HTTPException(status_code=404, detail=\"Project not found\")
    
    agent = agents.get(\"笔墨\")
    result = await agent.process({
        \"project_name\": project_manager.current_project.name,
        \"volume\": chapter.volume,
        \"chapter\": chapter.chapter,
        \"outline\": chapter.outline,
        \"character_info\": chapter.character_info,
        \"world_info\": chapter.world_info,
        \"style\": project_manager.current_project.style
    })
    
    return {\"success\": result.success, \"content\": result.content, \"error\": result.error}

@app.get(\"/workflow/phase\")
async def get_phase():
    if workflow_engine:
        return {\"phase\": workflow_engine.get_current_phase().value, \"leader\": workflow_engine.get_phase_leader()}
    return {\"phase\": \"init\", \"leader\": \"世建\"}

if __name__ == \"__main__\":
    import uvicorn
    uvicorn.run(app, host=\"0.0.0.0\", port=8000)
'''
}

for path, content in files.items():
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        f.write(content)
    print(f'Created: {path}')
print('All files created!')
