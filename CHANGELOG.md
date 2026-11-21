# 更新日志（Changelog）

本文件记录面向用户的重大变更。内部重构与测试调整不在此列。

## [Unreleased]

### 安全（Security）
- **密钥清理**：`config/agent-config.json`（含真实 API Key）与一次性脚本 `scripts/clean_keys.py` / `scripts/clean_history.py` 曾进入 Git 历史。现已用 `git filter-repo` 从全部 252 个提交中彻底移除 `config/agent-config.json`（含 4 把明文密钥已替换为 `sk-REDACTED`），并新增脱敏的 `config/agent-config.example.json`。
- **⚠️ 待办：请吊销并轮换以下 3 把曾出现在远端（私有仓库）历史中的密钥**——历史重写不会清除 GitHub 上已存在的旧对象：
  - `sk-7240cf35…`
  - `sk-cdda8a48…`
  - `sk-166b9778…`
  - 第 4 把 `sk-GkaM2aw0…` 仅存在于本地历史，未推送，同样建议轮换。

### 修复（Bug Fixes）
- 修复定时任务 `execute_action` 中 `outputs` 变量在未定义分支（发布检查 / 生成灵感）触发 `UnboundLocalError`，导致定时任务调度线程崩溃的问题。
- 修复模型配置加载：当 `api_key` / `proxy` 为 JSON `null` 时，`ModelManager` / `ModelRouter` 全程加载失败，导致所有 AI 功能无可用模型。
- 修复前端「设定档案」角色页签：保存时 `kind` 误传 `characters`（后端只接受 `character`），导致角色档案无法保存为 400 错误。
- 修复前端 `Cred` / `WorkspaceChapter` / `Project.cover` 等类型缺失导致的 16 处 TypeScript 类型错误（CI 前端 Type Check 红）。

### 改进（Improvements）
- **可部署形态（P0-7）**：新增 `src/core/db.py` 统一 SQLite / PostgreSQL 双后端，设置 `OPENNOVEL_DB_URL` 即切换；`user_store` / `platform_store` 的 `INSERT OR IGNORE/REPLACE`、`PRAGMA`、`executescript` 全部改为双方言写法。
- **健康检查拆分**：`/health` 只做存活检查；新增 `/ready` 真实探测数据库读写、数据/项目目录可写、模型配置可解析，任一失败返回 503（不再「进程活着就算健康」）。
- **启动自检**：新增 `src/core/deploy_check.py`，数据库不可用、目录不可写、模型配置损坏时直接退出（退出码 1），避免带病启动；`OPENNOVEL_SKIP_STARTUP_CHECK=1` 仅供排障。
- **迁移与回滚脚本**：新增 `scripts/db_migrate.py`，支持 `--dry-run` 演练、SQLite→PostgreSQL 幂等迁移与行数核对、`--export-sqlite` 回滚导出；迁移步骤见 `docs/部署与迁移.md`。已在 PostgreSQL 16.6 上完成真实迁移、重启持久化、停机 503 与恢复验证。
- **连接自愈**：PostgreSQL 报错后丢弃当前线程连接，数据库恢复后下一次请求自动重连，无需重启进程。
- **容器化**：`docker-compose.yml` 新增 `postgres:16-alpine`（健康检查 + 命名卷），后端 `depends_on: service_healthy`，healthcheck 改用 `/ready`；镜像设置 `PYTHONUNBUFFERED=1` 与 `LOG_LEVEL`，日志统一输出 stdout。
- **任务队列（P0-3）**：新增 `job_queue` 持久化队列（SQLite/PostgreSQL 通用）。HTTP 只入队，worker 执行；状态机 `queued/running/succeeded/failed/cancelled` + 进度；定时触发按「调度 id + 时间槽」幂等，手动触发连点两次复用同一 job；失败最多重试 3 次、指数退避；worker 租约超时自动回队或标失败；新增 `/jobs` 查询、统计、取消接口，以及 `scripts/run_worker.py`。
- **调度独立（P0-4）**：调度只负责扫描入队，支持独立进程 `scripts/run_scheduler.py` 与多副本（同一时间槽唯一 job）；`OPENNOVEL_SCHEDULER_IN_WEB=0` 关闭 Web 内嵌调度；compose 增加 `worker` / `scheduler` 服务。
- **补跑安全**：重启后的错过触发默认 `CATCHUP=none` 只记 skipped，不再批量补写；定时章节默认强制 `dry_run`，只有显式 `OPENNOVEL_SCHEDULE_ALLOW_WRITE=1` 才自动落盘。
- **手动执行异步化**：`POST /schedules/{id}/run` 与 `POST /tasks/{id}/run` 改为入队并返回 `job_id`，前端轮询进度/结果，不再阻塞数分钟。
- **模型网关（P0-6）**：新增 `model_usage_ledger` / `model_limits`，每次模型尝试（含重试、降级、限流、超时、失败）记录用户、项目、模型、token、耗时、成本与降级标记；非流式取供应商 `usage`，流式按字符估算。
  - 额度支持用户 / 项目 / 全局三层，调用前硬检查；超限返回 `quota_exceeded` 与明确中文原因，不再先调模型；默认 0=不限，可用 `OPENNOVEL_DEFAULT_*` 或管理员接口配置。
  - 新增 `GET /model-gateway/usage`、`/limits`、`/stats` 与 `PUT /model-gateway/limits`；普通用户只能查自己，管理员可查全量并改额度。
  - 归属打通请求上下文：鉴权绑定用户、路径或 `load_project` 绑定项目、worker 按 job 归属绑定，后台脚本归 `global`。
  - 两个调用路径（`ModelRouter` 与 `ModelManager` 直连兜底）都记账，避免直连漏成本。
- **密钥存储改为系统密钥环（推荐方式）**：新增 `src/core/secret_store.py`，API Key 默认写入 Windows 凭据管理器 / macOS Keychain / Linux SecretService，配置文件与 `.env` 中只保留 `@keyring:xxx` 引用，避免密钥随网盘同步 / 备份 / 误提交外泄。
  - 新增 `scripts/migrate_keys_to_keyring.py`：扫描明文 → 备份到项目外 `~/.opennovel/backups/` → 写入密钥环 → 改写配置为引用。支持 `--dry-run` / `--yes` / `--revert` / `--set REF=VALUE`。
  - `config/agent-config.json` 与 `.env` 中的明文保存路径（`POST /config/models`、CLI）会在落盘前自动转入密钥环。
  - 兼容与降级：`@keyring:` → `${ENV}` → 明文 三级解析；`${ENV}` 为空时自动回退同名密钥环；密钥环不可用不影响启动；`OPENNOVEL_KEYRING=0` 可关闭。
- 移除前端各组件中对后端地址 `http://localhost:8003` 的硬编码，统一收敛到 `src/lib/apiBase.ts` 的 `API_BASE`（默认同源 `/api` 代理）。
- 修正 `next.config.mjs` 的 rewrite：后端路由挂载在根路径（无 `/api` 前缀），代理时正确去掉前缀，使同一份前端构建在本地 / Docker / 远程服务器下均可工作。
- 后端 CORS 来源支持 `OPENNOVEL_CORS_ORIGINS` 环境变量，便于部署到非 localhost 域名。
- 模型首选不再硬编码 `deepseek-v4-pro-202606`，改由 `OPENNOVEL_PREFERRED_MODEL` 覆盖或路由自动挑选。
- 模型健康检查通知改为真实读取当前可用模型，不再写死文案。
- `requirements.txt` 按实际 import 精简，新增运行必需的 `Pillow`（本地封面生成）与 `requests`（端到端测试）。
