# -*- coding: utf-8 -*-
import os

files = {
    'src/core/project_manager.py': '''# -*- coding: utf-8 -*-
import json
import os
from datetime import datetime
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict
from enum import Enum
import uuid

class ProjectStatus(Enum):
    INIT = "init"
    WORLD_BUILDING = "world_building"
    CHARACTER_DESIGN = "character_design"
    OUTLINE = "outline"
    WRITING = "writing"
    REVIEW = "review"
    COMPLETED = "completed"

class CreationMode(Enum):
    AUTO = "auto"
    INSPIRATION = "inspiration"

@dataclass
class ProjectInfo:
    project_id: str
    name: str
    genre: str
    style: str
    mode: CreationMode
    status: ProjectStatus
    created_at: str
    updated_at: str
    target_words: int = 500000
    current_words: int = 0
    def to_dict(self):
        d = asdict(self)
        d["mode"] = self.mode.value
        d["status"] = self.status.value
        return d
    @classmethod
    def from_dict(cls, d):
        d = d.copy()
        d["mode"] = CreationMode(d["mode"])
        d["status"] = ProjectStatus(d["status"])
        return cls(**d)

class ProjectManager:
    def __init__(self, projects_root="./projects"):
        self.projects_root = projects_root
        self.current_project = None
        self.world_settings = {}
        self.characters = []
        self.volumes = []
        os.makedirs(projects_root, exist_ok=True)
    def create_project(self, name, genre, style, mode="inspiration", target_words=500000):
        project_id = str(uuid.uuid4())[:8]
        now = datetime.now().isoformat()
        self.current_project = ProjectInfo(
            project_id=project_id, name=name, genre=genre, style=style,
            mode=CreationMode(mode), status=ProjectStatus.INIT,
            created_at=now, updated_at=now, target_words=target_words
        )
        project_dir = os.path.join(self.projects_root, project_id)
        os.makedirs(project_dir, exist_ok=True)
        self._save_project()
        return self.current_project
    def _save_project(self):
        if self.current_project:
            project_dir = os.path.join(self.projects_root, self.current_project.project_id)
            project_file = os.path.join(project_dir, "project.json")
            with open(project_file, "w", encoding="utf-8") as f:
                json.dump(self.current_project.to_dict(), f, ensure_ascii=False, indent=2)
    def load_project(self, project_id):
        project_file = os.path.join(self.projects_root, project_id, "project.json")
        if not os.path.exists(project_file):
            return None
        with open(project_file, "r", encoding="utf-8") as f:
            self.current_project = ProjectInfo.from_dict(json.load(f))
        return self.current_project
    def update_status(self, status):
        if self.current_project:
            self.current_project.status = status
            self.current_project.updated_at = datetime.now().isoformat()
            self._save_project()
    def get_progress(self):
        if not self.current_project:
            return {}
        return {
            "project_id": self.current_project.project_id,
            "name": self.current_project.name,
            "status": self.current_project.status.value,
            "current_words": self.current_project.current_words,
            "target_words": self.current_project.target_words,
            "progress": round(self.current_project.current_words / self.current_project.target_words * 100, 2)
        }
    def list_projects(self):
        projects = []
        if not os.path.exists(self.projects_root):
            return projects
        for pid in os.listdir(self.projects_root):
            pf = os.path.join(self.projects_root, pid, "project.json")
            if os.path.exists(pf):
                with open(pf, "r", encoding="utf-8") as f:
                    projects.append(json.load(f))
        return projects
''',
    'src/core/model_manager.py': '''# -*- coding: utf-8 -*-
import json
import aiohttp
from typing import Dict, List, Optional, Any

class ModelManager:
    def __init__(self, config_path="config/agent-config.json"):
        self.config = {}
        self.credentials = {}
        self.role_model_map = {}
        self._load_config(config_path)
    def _load_config(self, config_path):
        try:
            with open(config_path, "r", encoding="utf-8") as f:
                self.config = json.load(f)
            self.credentials = {c["model_name"]: c for c in self.config.get("model_credentials", [])}
            self.role_model_map = self.config.get("role_model_mapping", {})
        except Exception as e:
            print(f"Load config error: {e}")
    def get_model_for_role(self, role: str) -> str:
        return self.role_model_map.get(role, "glm-5")
    async def call_model(self, model_name: str, prompt: str, **kwargs) -> Dict[str, Any]:
        cred = self.credentials.get(model_name)
        if not cred:
            return {"success": False, "error": f"No credentials for {model_name}"}
        provider = cred.get("provider", "zhipu")
        try:
            if provider == "zhipu":
                return await self._call_zhipu(cred, prompt, **kwargs)
            elif provider == "openai":
                return await self._call_openai(cred, prompt, **kwargs)
            else:
                return {"success": False, "error": f"Unknown provider: {provider}"}
        except Exception as e:
            return {"success": False, "error": str(e)}
    async def _call_zhipu(self, cred, prompt, **kwargs):
        url = "https://open.bigmodel.cn/api/paas/v4/chat/completions"
        headers = {"Authorization": f"Bearer {cred['api_key']}", "Content-Type": "application/json"}
        data = {"model": cred["model_name"], "messages": [{"role": "user", "content": prompt}]}
        async with aiohttp.ClientSession() as session:
            async with session.post(url, json=data, headers=headers) as resp:
                result = await resp.json()
                if "choices" in result:
                    return {"success": True, "response": result["choices"][0]["message"]["content"]}
                return {"success": False, "error": str(result)}
    async def _call_openai(self, cred, prompt, **kwargs):
        url = "https://api.openai.com/v1/chat/completions"
        headers = {"Authorization": f"Bearer {cred['api_key']}", "Content-Type": "application/json"}
        data = {"model": cred["model_name"], "messages": [{"role": "user", "content": prompt}]}
        async with aiohttp.ClientSession() as session:
            async with session.post(url, json=data, headers=headers) as resp:
                result = await resp.json()
                if "choices" in result:
                    return {"success": True, "response": result["choices"][0]["message"]["content"]}
                return {"success": False, "error": str(result)}
''',
    'src/core/workflow_engine.py': '''# -*- coding: utf-8 -*-
from typing import Dict, Any, Optional, List
from enum import Enum

class Phase(Enum):
    INIT = "init"
    WORLD_BUILDING = "world_building"
    CHARACTER_DESIGN = "character_design"
    OUTLINE = "outline"
    WRITING = "writing"
    REVIEW = "review"

class WorkflowEngine:
    PHASE_ORDER = [Phase.INIT, Phase.WORLD_BUILDING, Phase.CHARACTER_DESIGN, Phase.OUTLINE, Phase.WRITING, Phase.REVIEW]
    PHASE_LEADERS = {
        Phase.INIT: "世建",
        Phase.WORLD_BUILDING: "世建",
        Phase.CHARACTER_DESIGN: "人设",
        Phase.OUTLINE: "情策",
        Phase.WRITING: "笔墨",
        Phase.REVIEW: "校审"
    }
    def __init__(self, agents: Dict[str, Any], project_manager: Any):
        self.agents = agents
        self.project_manager = project_manager
        self.current_phase = Phase.INIT
        self.history: List[Dict[str, Any]] = []
    def get_current_phase(self) -> Phase:
        return self.current_phase
    def advance_phase(self) -> bool:
        idx = self.PHASE_ORDER.index(self.current_phase)
        if idx < len(self.PHASE_ORDER) - 1:
            self.current_phase = self.PHASE_ORDER[idx + 1]
            return True
        return False
    def get_phase_leader(self) -> str:
        return self.PHASE_LEADERS.get(self.current_phase, "世建")
''',
    'src/core/__init__.py': '''# -*- coding: utf-8 -*-
from .project_manager import ProjectManager, ProjectInfo, ProjectStatus, CreationMode
from .model_manager import ModelManager
from .workflow_engine import WorkflowEngine, Phase
''',
    'src/agents/base_agent.py': '''# -*- coding: utf-8 -*-
from abc import ABC, abstractmethod
from typing import Dict, Any, Optional, List
from dataclasses import dataclass

@dataclass
class AgentConfig:
    role: str
    name: str
    responsibility: str
    model_name: str = "glm-5"
    prompt_template: str = ""

@dataclass
class AgentResponse:
    success: bool
    content: str
    error: Optional[str] = None
    metadata: Dict[str, Any] = None
    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}

class BaseAgent(ABC):
    def __init__(self, config: AgentConfig, model_manager=None):
        self.config = config
        self.model_manager = model_manager
        self.conversation_history: List[Dict[str, str]] = []
    @abstractmethod
    async def process(self, input_data: Dict[str, Any]) -> AgentResponse:
        pass
    def build_prompt(self, template: str, **kwargs) -> str:
        return template.format(**kwargs)
    def add_to_history(self, role: str, content: str) -> None:
        self.conversation_history.append({"role": role, "content": content})
    def clear_history(self) -> None:
        self.conversation_history = []
    async def call_model(self, prompt: str) -> Dict[str, Any]:
        if self.model_manager:
            return await self.model_manager.call_model(self.config.model_name, prompt)
        return {"success": False, "error": "No model manager configured"}
    def create_response(self, success: bool, content: str, error: str = None) -> AgentResponse:
        return AgentResponse(success=success, content=content, error=error)
''',
    'src/agents/bimo_agent.py': '''# -*- coding: utf-8 -*-
from typing import Dict, Any, Optional
from .base_agent import BaseAgent, AgentConfig, AgentResponse

class BimoAgent(BaseAgent):
    DEFAULT_PROMPT = """你是笔墨，OpenNovel的主笔作家。你负责撰写小说正文。

## 当前任务
撰写《{project_name}》第{volume}卷 第{chapter}章

## 大纲参考
{outline}

## 角色设定
{character_info}

## 世界观设定
{world_info}

## 撰写要求
1. 字数要求：不少于2000字
2. 风格要求：{style}
3. 每章要有钩子
4. 注意伏笔埋设

请撰写正文：
"""
    def __init__(self, config: Optional[AgentConfig] = None, model_manager=None):
        if config is None:
            config = AgentConfig(role="笔墨", name="主笔作家", responsibility="撰写正文", model_name="glm-5", prompt_template=self.DEFAULT_PROMPT)
        super().__init__(config, model_manager)
    
    async def process(self, input_data: Dict[str, Any]) -> AgentResponse:
        prompt = self.build_prompt(self.config.prompt_template, **input_data)
        self.add_to_history("user", prompt)
        result = await self.call_model(prompt)
        if not result.get("success"):
            return self.create_response(False, "", error=result.get("error"))
        self.add_to_history("assistant", result.get("response", ""))
        return self.create_response(True, result.get("response", ""))
'''
}

for path, content in files.items():
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        f.write(content)
    print(f'Created: {path}')
print('All files created!')
