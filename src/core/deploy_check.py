# -*- coding: utf-8 -*-
"""
启动配置自检（P0-7 可部署形态）

原则：配置错了就让进程起不来，而不是起来后每个请求都报 500。
- 检查数据库可用（真实建表/读写一次）
- 检查数据目录、项目目录可写
- 检查 token 有效期、CORS 等关键配置
- 发现致命项时记录 CRITICAL 并以退出码 1 终止
- OPENNOVEL_SKIP_STARTUP_CHECK=1 可跳过（仅用于离线排障；pytest 下自动只告警不退出）
"""
import json
import os
import sys
import tempfile
from typing import List, Tuple

from src.config import DATA_DIR, PROJECTS_DIR, CONFIG_PATH, TOKEN_EXPIRE_HOURS

from src.core import db


def _writable(path: str) -> Tuple[bool, str]:
    try:
        os.makedirs(path, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=path, prefix=".write_probe_", delete=True) as f:
            f.write(b"ok")
        return True, ""
    except Exception as exc:
        return False, str(exc)


def check() -> Tuple[List[str], List[str]]:
    """返回 (errors, warnings)"""
    errors: List[str] = []
    warnings: List[str] = []

    # 数据库：连接 + 建表 + 读写探测
    try:
        info = db.healthcheck()
        warnings.append(f"数据库可用：{db.describe()}（{info['latency_ms']}ms）")
    except Exception as exc:
        errors.append(f"数据库不可用：{exc}")

    # 目录可写
    for label, path in (("数据目录", str(DATA_DIR)), ("项目目录", str(PROJECTS_DIR))):
        ok, err = _writable(path)
        if not ok:
            errors.append(f"{label}不可写：{path}（{err}）")

    # token 有效期
    if not isinstance(TOKEN_EXPIRE_HOURS, int) or TOKEN_EXPIRE_HOURS <= 0:
        errors.append(f"TOKEN_EXPIRE_HOURS 非法：{TOKEN_EXPIRE_HOURS}")

    # 模型配置文件：存在则必须是合法 JSON（缺失不阻断，模型可由入库配置提供）
    if CONFIG_PATH.exists():
        try:
            config = json.loads(CONFIG_PATH.read_text(encoding="utf-8-sig"))
            plain = [
                str(c.get("model_name") or "?")
                for c in (config.get("model_credentials") or [])
                if (c.get("api_key") or "").strip()
                and not str(c.get("api_key")).startswith("@keyring:")
                and not str(c.get("api_key")).startswith("${")
            ]
            if plain:
                warnings.append(
                    "模型密钥仍为明文（建议迁移到系统密钥环）："
                    + ", ".join(plain[:6])
                    + (" 等" if len(plain) > 6 else ""))
        except Exception as exc:
            errors.append(f"模型配置无法解析：{CONFIG_PATH}（{exc}）")

    # 模型网关表：启动时确保可创建，避免首次调用才发现数据库权限/方言问题
    try:
        from src.core import model_gateway
        model_gateway.init_db()
    except Exception as exc:
        errors.append(f"模型网关表初始化失败：{exc}")

    # 生产环境提示：CORS 仍只放行 localhost 时外网前端会被浏览器拦截
    origins = os.getenv("OPENNOVEL_CORS_ORIGINS", "")
    is_prod = os.getenv("OPENNOVEL_ENV", "").lower() in ("production", "prod")
    if is_prod and not origins.strip():
        warnings.append("OPENNOVEL_ENV=production 但未设置 OPENNOVEL_CORS_ORIGINS，"
                        "外网前端会被 CORS 拦截")

    # 密钥形态：生产环境优先 Docker secret / 文件注入，避免 docker inspect 可见
    if is_prod:
        from src.core.secret_files import SECRET_ENV_NAMES, secret_presence
        if os.getenv("OPENNOVEL_DB_URL"):
            warnings.append("OPENNOVEL_DB_URL 含数据库密码且位于 environment；"
                            "建议改用 OPENNOVEL_DB_HOST + OPENNOVEL_DB_PASSWORD_FILE")
        elif os.getenv("OPENNOVEL_DB_PASSWORD"):
            warnings.append("数据库密码仍以 environment 明文注入；建议改用 OPENNOVEL_DB_PASSWORD_FILE")
        plain_keys = [
            n for n in SECRET_ENV_NAMES
            if os.getenv(n) and not os.getenv(f"{n}_FILE")
        ]
        if plain_keys:
            warnings.append("模型密钥仍以 environment 明文注入（建议 *_FILE）："
                            + ", ".join(plain_keys))
        if not any(secret_presence().values()):
            warnings.append("未检测到任何模型供应商密钥（可稍后在设置页配置）")

    if db.dialect() == "sqlite":
        warnings.append(f"数据库方言为 SQLite（单机文件库）：{db.sqlite_path()}")
    return errors, warnings


def enforce() -> None:
    """启动时调用：打印结论，致命错误则退出"""
    import logging
    logger = logging.getLogger("opennovel.startup")
    if os.getenv("OPENNOVEL_SKIP_STARTUP_CHECK", "").lower() in ("1", "true", "yes"):
        logger.warning("已设置 OPENNOVEL_SKIP_STARTUP_CHECK，跳过启动自检")
        return

    errors, warnings = check()
    for msg in warnings:
        logger.info("配置自检：%s", msg)
    if not errors:
        logger.info("配置自检通过")
        return

    for msg in errors:
        logger.critical("配置自检失败：%s", msg)

    # pytest 收集阶段会 import src.api.main，不能让自检把测试进程杀掉
    if "pytest" in sys.modules:
        logger.warning("检测到 pytest，配置自检失败仅告警，不退出进程")
        return
    raise SystemExit(1)
