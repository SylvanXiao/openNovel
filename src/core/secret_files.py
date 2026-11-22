# -*- coding: utf-8 -*-
"""Docker secrets / 文件式密钥加载。

容器里不再把 API Key 与数据库密码放进 environment（docker inspect 可见），
而是由 Compose 以只读文件挂载到 /run/secrets，启动时把 ``<NAME>_FILE``
指向的内容读入进程环境，供现有 os.getenv 调用点继续工作。

约束：
- 文件必须存在且可读；缺失时直接报错，避免服务带着空密钥启动。
- 空文件视为“未配置”，不覆盖已有环境变量。
- 该模块只依赖标准库，必须在 db / 模型配置 import 之前调用。
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Dict, Iterable, List, Optional

# Compose 当前会挂载的供应商密钥；新增供应商时在这里补名字即可。
SECRET_ENV_NAMES: tuple[str, ...] = (
    "OPENAI_API_KEY",
    "DEEPSEEK_API_KEY",
    "AGNES_API_KEY",
    "NVIDIA_API_KEY",
    "SENSENOVA_API_KEY",
    "ANTHROPIC_API_KEY",
    "TOKENHUB_API_KEY",
)


def read_secret_file(path: str) -> str:
    """读取一个密钥文件并去掉结尾换行；文件为空返回空字符串。"""
    p = Path(path)
    if not p.is_file():
        raise RuntimeError(f"密钥文件不存在或不是普通文件：{path}")
    return p.read_text(encoding="utf-8-sig").strip()


def load_secret_files(names: Optional[Iterable[str]] = None) -> List[str]:
    """把 ``<NAME>_FILE`` 的内容载入 ``NAME`` 环境变量，返回已加载的名字。"""
    loaded: List[str] = []
    for name in names or SECRET_ENV_NAMES:
        path = (os.getenv(f"{name}_FILE") or "").strip()
        if not path:
            continue
        value = read_secret_file(path)
        if value:
            os.environ[name] = value
        loaded.append(name)
    return loaded


def secret_presence(names: Optional[Iterable[str]] = None) -> Dict[str, bool]:
    """只返回每个密钥是否已配置，不暴露内容，供自检日志使用。"""
    return {name: bool((os.getenv(name) or "").strip()) for name in (names or SECRET_ENV_NAMES)}
