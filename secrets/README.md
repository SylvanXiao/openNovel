# Docker secrets

这个目录存放本机/服务器的密钥文件，**除本 README 外全部被 `.gitignore` 忽略**，不会进入仓库。

首次部署可直接运行 `python scripts/gen_docker_secrets.py`：它会生成 `db_password.txt`（优先取 `.env` 的 `POSTGRES_PASSWORD`，否则随机），把 `.env` 中非占位的模型密钥同步到对应文件，其余创建为空文件。脚本幂等，不会覆盖已存在的非空密钥；用 `deploy.sh` / `deploy.ps1` 部署时会自动调用。

Compose 通过 `secrets:` 把文件只读挂载到容器 `/run/secrets/<name>`，容器 environment 里只出现 `<NAME>_FILE` 路径，不出现密钥明文。启动时 `src/core/secret_files.py` 读取文件内容；数据库密码由 `src/core/db.py` 从 `OPENNOVEL_DB_PASSWORD_FILE` 直接组装连接串。

## 需要创建的文件

| 文件 | 用途 | 是否可空 |
|---|---|---|
| `db_password.txt` | PostgreSQL 密码 | 否 |
| `openai_api_key.txt` | OpenAI | 可空 |
| `deepseek_api_key.txt` | DeepSeek | 可空 |
| `agnes_api_key.txt` | Agnes 图像/视频 | 可空 |
| `nvidia_api_key.txt` | NVIDIA NIM | 可空 |
| `sensenova_api_key.txt` | SenseNova | 可空 |

空文件表示该供应商未配置，不会阻止服务启动。

## 首次创建

Linux / macOS：

```bash
mkdir -p secrets
chmod 700 secrets
printf '%s' 'replace-with-strong-db-password' > secrets/db_password.txt
printf '%s' "$OPENAI_API_KEY" > secrets/openai_api_key.txt
printf '%s' "$DEEPSEEK_API_KEY" > secrets/deepseek_api_key.txt
printf '%s' "$AGNES_API_KEY" > secrets/agnes_api_key.txt
printf '%s' "$NVIDIA_API_KEY" > secrets/nvidia_api_key.txt
printf '%s' "$SENSENOVA_API_KEY" > secrets/sensenova_api_key.txt
chmod 600 secrets/*.txt
```

Windows PowerShell：

```powershell
New-Item -ItemType Directory secrets -Force
Set-Content -NoNewline -Encoding utf8 secrets\db_password.txt 'replace-with-strong-db-password'
Set-Content -NoNewline -Encoding utf8 secrets\openai_api_key.txt $env:OPENAI_API_KEY
Set-Content -NoNewline -Encoding utf8 secrets\deepseek_api_key.txt $env:DEEPSEEK_API_KEY
Set-Content -NoNewline -Encoding utf8 secrets\agnes_api_key.txt $env:AGNES_API_KEY
Set-Content -NoNewline -Encoding utf8 secrets\nvidia_api_key.txt $env:NVIDIA_API_KEY
Set-Content -NoNewline -Encoding utf8 secrets\sensenova_api_key.txt $env:SENSENOVA_API_KEY
```

## 启动

```bash
docker compose up -d --build
docker compose ps
```

首次启动 PostgreSQL 会用 `db_password.txt` 初始化数据目录。**已有数据卷不会被新密码自动修改**，必须显式修改数据库角色密码：

```bash
docker exec -it opennovel-postgres psql -U opennovel -d opennovel \
  -c "ALTER ROLE opennovel PASSWORD 'new-strong-password';"
```

然后同步更新 `secrets/db_password.txt` 并重启后端、worker、scheduler：

```bash
docker compose up -d --force-recreate backend worker scheduler
```

## 验收

以下命令应返回空结果（不出现密码或 API Key）：

```bash
docker inspect opennovel-backend --format '{{json .Config.Env}}' | grep -E 'API_KEY=|OPENNOVEL_DB_URL='
docker inspect opennovel-postgres --format '{{json .Config.Env}}' | grep -E 'POSTGRES_PASSWORD='
```

容器内应只看到 `_FILE` 路径：

```bash
docker exec opennovel-backend env | grep -E '_FILE=|API_KEY=|OPENNOVEL_DB_URL='
```

## 轮换

1. 生成新密钥，写入对应 `secrets/*.txt`；
2. 数据库密码需先 `ALTER ROLE`，再更新文件，顺序不能反；
3. `docker compose up -d --force-recreate backend worker scheduler`；
4. 检查 `/ready` 与一次真实模型调用；
5. 旧密钥在供应商控制台作废。

## 注意

- 不要把密钥写进 `docker-compose.yml`、`.env` 后继续用 `environment:` 注入；那会让 `docker inspect` 和容器环境再次暴露。
- 本机开发仍可用 `.env`；`_FILE` 未设置时行为不变。
- `/run/secrets` 是 tmpfs，但容器默认 root 可读；生产环境应进一步使用非 root 运行用户与最小权限。
