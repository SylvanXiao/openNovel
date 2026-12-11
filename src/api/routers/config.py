# -*- coding: utf-8 -*-
"""
模型配置路由（从 main.py 按域拆分生成，勿手改头部）
"""
import sys
import os
import json
import re
import asyncio
import logging
from collections import OrderedDict
from datetime import datetime
from typing import Optional, Dict, Any, List

from fastapi import APIRouter, HTTPException, BackgroundTasks, Depends, Request, Header
from fastapi.responses import StreamingResponse, JSONResponse
from pydantic import BaseModel

from src.core import (
    ProjectManager, ModelManager, WorkflowEngine,
    Phase, PhaseResult, CreationMode, ProjectStatus, MemoryManager,
    MediaGenerator, MediaError,
)
from src.core.secret_store import protect_credentials, resolve_secret
from src.api.deps import (
    project_manager, model_manager, media_generator,
    workflow_engine, agents, memory_managers,
    get_memory_manager, _validate_project_id, require_auth, require_admin,
    assert_project_access, get_tracking_manager, get_truth_manager,
)
from src.core.auth import (
    UserRegister, UserLogin, User,
    register_user, login_user, get_user_by_token, add_project_to_user,
)
from src.agents import (
    ShijianAgent, QingceAgent, RensheAgent, BimoAgent,
    JiaoshenAgent, KeyuanAgent, ShiliaoAgent,
)

router = APIRouter(tags=["模型配置"])

from src.api.deps import PROJECT_ROOT

CONFIG_PATH = os.path.join(PROJECT_ROOT, "config", "agent-config.json")

class ModelConfigRequest(BaseModel):
    """模型配置请求"""
    role_model_mapping: Optional[Dict[str, str]] = None

class ModelCredential(BaseModel):
    """模型凭证"""
    provider: str
    model_name: str
    api_key: str = ""
    base_url: str = ""
    status: str = "active"
    context_window: Optional[int] = None
    max_output_tokens: Optional[int] = None
    input_types: Optional[List[str]] = None
    capabilities: Optional[List[str]] = None
    proxy: Optional[str] = None

class RoleModelMapping(BaseModel):
    """角色模型映射"""
    role: str
    model: str

class ModelConfigUpdate(BaseModel):
    """模型配置更新请求"""
    credentials: Optional[List[ModelCredential]] = None
    role_mapping: Optional[Dict[str, str]] = None

class ModelTestRequest(BaseModel):
    """模型连通性测试请求"""
    provider: str
    model_name: str
    base_url: str
    api_key: str = ""

class FetchModelsRequest(BaseModel):
    """获取供应商可用模型列表请求"""
    provider: str
    base_url: str
    api_key: str = ""
    model_name: str = ""

def _build_test_request(provider: str, base_url: str, model_name: str, api_key: str):
    """按供应商协议构建最小连通性测试请求 (url, headers, body)"""
    if provider == "anthropic":
        url = f"{base_url.rstrip('/')}/messages"
        headers = {"x-api-key": api_key, "anthropic-version": "2023-06-01", "Content-Type": "application/json"}
        body = {"model": model_name, "messages": [{"role": "user", "content": "ping"}], "max_tokens": 1}
    elif provider == "gemini":
        url = f"{base_url.rstrip('/')}/v1beta/models/{model_name}:generateContent"
        headers = {"x-goog-api-key": api_key, "Content-Type": "application/json"}
        body = {"contents": [{"role": "user", "parts": [{"text": "ping"}]}], "generationConfig": {"maxOutputTokens": 1}}
    else:
        url = f"{base_url.rstrip('/')}/chat/completions"
        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        body = {"model": model_name, "messages": [{"role": "user", "content": "ping"}], "max_tokens": 1}
    return url, headers, body

@router.get("/models/config")
async def get_role_model_config(user: dict = Depends(require_admin)):
    """获取角色→模型映射与可用模型（管理员）"""
    return {
        "success": True,
        "role_model_mapping": model_manager.role_model_map,
        "available_models": model_manager.get_available_models()
    }

@router.get("/models/available")
async def list_available_models(user: dict = Depends(require_auth)):
    """普通用户可读的「可用模型名」列表（只读，不含任何凭证）。

    对话页需要模型下拉选项，但 /models/config 含凭证映射、属管理员端点。
    这里单独暴露名称子集，避免普通用户拿到 403 或读到敏感配置。
    """
    return {
        "success": True,
        "available_models": [m for m in model_manager.get_available_models() if m],
    }


@router.get("/projects/{project_id}/models")
async def get_project_model_config(project_id: str, user: dict = Depends(require_admin)):
    """获取项目模型配置（管理员 + 项目归属校验）"""
    project_id = _validate_project_id(project_id)
    assert_project_access(user, project_id)
    return {
        "role_model_mapping": model_manager.role_model_map,
        "available_models": list(model_manager.credentials.keys())
    }

@router.get("/config/models")
async def get_raw_model_config(user: dict = Depends(require_admin)):
    """获取含凭证的原始模型配置（管理员，含 api_key 解析）"""
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            config = json.load(f)
        
        # 解析 api_key：把 @keyring:xxx 引用解析成真实 key（本地应用，用户自己用）
        creds = config.get("model_credentials", [])
        for c in creds:
            raw = c.get("api_key") or ""
            if raw:
                c["api_key"] = resolve_secret(raw, warn_plaintext=False)
        
        return {
            "success": True,
            "credentials": creds,
            "role_mapping": config.get("role_model_mapping", {}),
            "available_models": list(model_manager.credentials.keys())
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/models/config")
async def update_models_config_alias(request: ModelConfigRequest, user: dict = Depends(require_admin)):
    """更新模型配置（兼容旧路径）。

    原实现把配置路径写成相对路径 config/agent-config.json（依赖进程 cwd），工作目录一变就
    读不到/写到别处；这里改用已定义的 CONFIG_PATH（绝对路径），并补上鉴权。
    """
    global model_manager

    if request.role_model_mapping:
        model_manager.role_model_map.update(request.role_model_mapping)
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8-sig") as f:
                config = json.load(f)
            config["role_model_mapping"] = model_manager.role_model_map
            with open(CONFIG_PATH, "w", encoding="utf-8") as f:
                json.dump(config, f, ensure_ascii=False, indent=2)
            return {"success": True, "role_model_mapping": model_manager.role_model_map}
        except Exception as e:
            return {"success": False, "error": str(e)}

    return {"success": True}

@router.post("/config/models")
async def update_model_config(request: ModelConfigUpdate, user: dict = Depends(require_admin)):
    """更新模型配置"""
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            config = json.load(f)
        
        if request.credentials:
            # 明文 Key 先写入系统密钥环，配置文件只保留 @keyring: 引用
            config["model_credentials"] = protect_credentials(
                [c.model_dump() for c in request.credentials]
            )
        
        if request.role_mapping:
            config["role_model_mapping"] = request.role_mapping
        
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(config, f, ensure_ascii=False, indent=2)
        
        # 重新加载并同步（见函数内注释）
        _reload_model_manager()
        return {"success": True, "message": "配置已更新"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


def _reload_model_manager():
    """重建模型管理器，并同步到 deps 全局单例与已初始化的 Agent。

    只重建本模块变量是不够的：Agent 在 init_agents 时绑定了旧实例，
    会让「页面显示新供应商已生效、生成却仍走旧通道」。返回新实例。
    """
    global model_manager
    model_manager = ModelManager(config_path=CONFIG_PATH)
    try:
        from src.api import deps as _deps
        _deps.model_manager = model_manager
        for _agent in _deps.agents.values():
            if hasattr(_agent, "model_manager"):
                _agent.model_manager = model_manager
    except Exception as _e:  # noqa: BLE001
        logging.getLogger(__name__).warning("模型配置热更新同步 Agent 失败：%s", _e)
    return model_manager


@router.post("/config/models/test")
async def test_model_config(request: ModelTestRequest, user: dict = Depends(require_admin)):
    """模型连通性测试：向供应商发送最小请求验证 key/base_url/model 是否可用"""
    import aiohttp
    try:
        key = request.api_key
        if key.startswith("${") and key.endswith("}"):
            key = os.environ.get(key[2:-1], "")
        if not key:
            return {"success": False, "message": "未配置 API Key，无法测试"}
        url, headers, body = _build_test_request(request.provider, request.base_url, request.model_name, key)
        timeout = aiohttp.ClientTimeout(total=15)
        async with aiohttp.ClientSession(timeout=timeout, trust_env=True) as session:
            async with session.post(url, headers=headers, json=body) as resp:
                text = (await resp.text())[:300]
                if resp.status in (200, 201):
                    return {"success": True, "message": f"{request.provider} / {request.model_name} 连接成功", "status": resp.status}
                return {"success": False, "message": f"连接失败 HTTP {resp.status}: {text}"}
    except asyncio.TimeoutError:
        return {"success": False, "message": "连接超时（15 秒）"}
    except Exception as e:
        return {"success": False, "message": f"连接失败: {str(e)[:200]}"}


@router.post("/config/models/available")
async def fetch_available_models(request: FetchModelsRequest, user: dict = Depends(require_admin)):
    """动态拉取供应商可用模型列表（OpenAI 兼容 /v1/models）"""
    import aiohttp
    try:
        key = request.api_key
        if key.startswith("${") and key.endswith("}"):
            key = os.environ.get(key[2:-1], "")
        if not key:
            return {"success": False, "message": "未配置 API Key"}

        base = request.base_url.rstrip("/")
        # Gemini 用自己的 models 接口
        if request.provider == "gemini":
            url = f"https://generativelanguage.googleapis.com/v1beta/models?key={key}"
            headers = {}
        elif request.provider == "anthropic":
            # Anthropic 用 x-api-key 认证，不是 Bearer
            url = f"{base}/models"
            headers = {
                "x-api-key": key,
                "anthropic-version": "2023-06-01",
            }
        else:
            url = f"{base}/models"
            headers = {"Authorization": f"Bearer {key}"}

        timeout = aiohttp.ClientTimeout(total=15)
        async with aiohttp.ClientSession(timeout=timeout, trust_env=True) as session:
            async with session.get(url, headers=headers) as resp:
                text = await resp.text()
                if resp.status not in (200, 201):
                    return {"success": False, "message": f"获取失败 HTTP {resp.status}: {text[:200]}"}
                import json as _json
                data = _json.loads(text)
                # OpenAI / Anthropic 格式：data.data[].id
                # Gemini 格式：data.models[].name
                models = []
                if "data" in data and isinstance(data["data"], list):
                    models = [m.get("id", "") for m in data["data"] if m.get("id")]
                elif "models" in data and isinstance(data["models"], list):
                    models = [m.get("name", "").split("/")[-1] for m in data["models"] if m.get("name")]
                # 过滤掉嵌入/审核/视觉类模型（只保留文本生成）
                exclude_keywords = ["embed", "guard", "retriev", "moderation", "safety"]
                filtered = [m for m in models if not any(k in m.lower() for k in exclude_keywords)]
                return {"success": True, "models": filtered, "total": len(filtered)}
    except asyncio.TimeoutError:
        return {"success": False, "message": "获取超时（15 秒）"}
    except Exception as e:
        return {"success": False, "message": f"获取失败: {str(e)[:200]}"}

@router.get("/config/agents")
async def get_agent_config(user: dict = Depends(require_admin)):
    """获取Agent配置"""
    return {
        "success": True,
        "agents": [
            {"id": "shijian", "name": "世建", "role": "世界观架构师", "model": model_manager.role_model_map.get("世建", "default")},
            {"id": "qingce", "name": "情策", "role": "剧情策划师", "model": model_manager.role_model_map.get("情策", "default")},
            {"id": "renshe", "name": "人设", "role": "角色设计师", "model": model_manager.role_model_map.get("人设", "default")},
            {"id": "bimo", "name": "笔墨", "role": "主笔作家", "model": model_manager.role_model_map.get("笔墨", "default")},
            {"id": "jiaoshen", "name": "校审", "role": "编辑校对", "model": model_manager.role_model_map.get("校审", "default")},
            {"id": "keyuan", "name": "科渊", "role": "科学顾问", "model": model_manager.role_model_map.get("科渊", "default")},
            {"id": "shiliao", "name": "史料", "role": "历史顾问", "model": model_manager.role_model_map.get("史料", "default")},
        ]
    }

@router.post("/config/agents/{agent_name}/model")
async def set_agent_model(agent_name: str, model_name: str, user: dict = Depends(require_admin)):
    """设置Agent使用的模型"""
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            config = json.load(f)
        
        if "role_model_mapping" not in config:
            config["role_model_mapping"] = {}
        
        config["role_model_mapping"][agent_name] = model_name
        
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(config, f, ensure_ascii=False, indent=2)
        
        # 重新加载
        global model_manager
        model_manager = ModelManager(config_path=CONFIG_PATH)
        
        return {"success": True, "agent": agent_name, "model": model_name}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
