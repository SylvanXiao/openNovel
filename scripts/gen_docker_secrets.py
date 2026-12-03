#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成 docker-compose 需要的 secrets 文件（幂等，可重复运行）。

背景：
    docker-compose.yml 用 Docker secrets 挂载 6 个文件，缺任何一个 `docker compose up`
    都会直接失败；而这些文件按设计不入库（secrets/ 只有 README）。本脚本负责在
    首次部署时补齐它们：

    - secrets/db_password.txt   数据库密码：优先取 .env 的 POSTGRES_PASSWORD，
                                占位/为空时随机生成 48 位十六进制
    - secrets/<provider>.txt    模型密钥：优先取 .env 同名变量；为空则建空文件
                                （空文件被 src/core/secret_files.py 视为「未配置」，
                                 不会覆盖环境变量，应用仍可启动后在「模型设置」里填）

特点：
    - 只创建/补全，不覆盖已存在的非空密钥文件（避免覆盖线上已用的密钥）
    - 不打印密钥内容，只打印是否已配置
用法：
    python scripts/gen_docker_secrets.py            # 在仓库根执行
    python scripts/gen_docker_secrets.py --root .   # 指定仓库根
    python scripts/gen_docker_secrets.py --quiet
"""
from __future__ import annotations

import argparse
import os
import secrets as _secrets
import sys
from pathlib import Path

# 与 docker-compose.yml 的 secrets 声明保持一致
PROVIDER_SECRETS = {
    "OPENAI_API_KEY": "openai_api_key.txt",
    "DEEPSEEK_API_KEY": "deepseek_api_key.txt",
    "AGNES_API_KEY": "agnes_api_key.txt",
    "NVIDIA_API_KEY": "nvidia_api_key.txt",
    "SENSENOVA_API_KEY": "sensenova_api_key.txt",
}

PLACEHOLDER_HINTS = (
    "your-",
    "your_",
    "sk-your",
    "sk-ant-your",
    "placeholder",
    "change-me",
    "${",
)


def parse_env(path: Path) -> dict[str, str]:
    """解析 KEY=VALUE 形式的 .env，忽略注释；重复键取第一条。"""
    data: dict[str, str] = {}
    if not path.is_file():
        return data
    for raw in path.read_text(encoding="utf-8-sig", errors="replace").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key:
            data.setdefault(key, value)
    return data


def looks_unset(value: str) -> bool:
    """空值或占位值都算未配置。"""
    if not value:
        return True
    lowered = value.lower()
    return any(hint in lowered for hint in PLACEHOLDER_HINTS)


def read_secret(path: Path) -> str:
    if not path.is_file():
        return ""
    return path.read_text(encoding="utf-8-sig", errors="replace").strip()


def write_secret(path: Path, value: str) -> None:
    # newline="" 保证写入内容与读取一致，不带平台换行
    path.write_text(value, encoding="utf-8", newline="")
    try:
        os.chmod(path, 0o600)
    except OSError:
        # Windows 上 chmod 语义有限，忽略即可
        pass


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="生成 docker-compose 所需的 secrets 文件")
    parser.add_argument("--root", default=".", help="仓库根目录（默认当前目录）")
    parser.add_argument("--quiet", action="store_true", help="只输出错误")
    args = parser.parse_args(argv)

    root = Path(args.root).resolve()
    secrets_dir = root / "secrets"
    secrets_dir.mkdir(parents=True, exist_ok=True)
    env = parse_env(root / ".env")

    def say(msg: str) -> None:
        if not args.quiet:
            print(f"    {msg}")

    # 1) 数据库密码：绝不为空，也绝不覆盖已有非空文件
    db_path = secrets_dir / "db_password.txt"
    if not read_secret(db_path):
        candidate = env.get("POSTGRES_PASSWORD", "")
        if looks_unset(candidate):
            candidate = _secrets.token_hex(24)
            say("secrets/db_password.txt 已随机生成（48 位十六进制）")
        else:
            say("secrets/db_password.txt 已按 .env 的 POSTGRES_PASSWORD 写入")
        write_secret(db_path, candidate)
    else:
        say("secrets/db_password.txt 已存在（保留）")

    # 2) 模型密钥：仅当文件为空时，才从 .env 同步非占位值
    for env_name, filename in PROVIDER_SECRETS.items():
        path = secrets_dir / filename
        current = read_secret(path)
        if current:
            say(f"secrets/{filename} 已配置（保留）")
            continue
        value = env.get(env_name, "")
        if not looks_unset(value):
            write_secret(path, value)
            say(f"secrets/{filename} 已从 .env 的 {env_name} 同步")
        elif not path.exists():
            write_secret(path, "")
            say(f"secrets/{filename} 已创建为空文件（待配置）")
        else:
            say(f"secrets/{filename} 为空（待配置）")

    if not args.quiet:
        print("    secrets 就绪；可在「模型设置」页或 .env 配置密钥后重跑本脚本")
    return 0


if __name__ == "__main__":
    sys.exit(main())
