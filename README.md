# OpenNovel (AI小说家)

> AI驱动的小说创作助手，让每个人都能成为小说家
>
> Self-hosted, multi-agent AI novelist — FastAPI + Next.js. [English overview](#english-overview)

[![GitHub Pages](https://img.shields.io/badge/demo-GitHub%20Pages-5B539B?style=flat-square)](https://sylvanxiao.github.io/openNovel/)
[![Open in Codespaces](https://img.shields.io/badge/Codespaces-一键体验-24292F?style=flat-square&logo=github)](https://codespaces.new/SylvanXiao/openNovel?quickstart=1)
[![License: MIT](https://img.shields.io/badge/license-MIT-A63A2E?style=flat-square)](LICENSE)

- **展示站**：https://sylvanxiao.github.io/openNovel/ —— 产品介绍与快速入口（静态展示，非在线服务）
- **一键体验**：点上方 Codespaces 徽章，在浏览器里启动完整前后端。登录后点「一键体验示例」即可载入内容完整的示例小说《长夜将明》，**无需任何模型 Key**；想让 AI 继续创作时再配置自己的 Key（见下方说明）

## 项目简介

OpenNovel 是一个基于多AI模型协同的小说创作Agent，通过模拟专业创作团队的协作模式，帮助用户从零开始完成一部完整的小说作品。支持章节对话（AI SDK 流式）、意图识别三档策略、能力市场（技能/插件/MCP/伙伴本地挂载）、小说市场（追更/收藏/评论/阅读）、定时任务真实执行、章节版本管理、封面生成修改与发布到本平台书架。

## 核心特性

### 引导式工作流系统
- **7阶段创作流程**：构思 → 书名 → 世界观 → 角色 → 大纲 → 写作 → 审核
- **进度条可视化**：实时显示创作进度，已完成阶段可回顾
- **一键确认**：每阶段只需确认或提出修改意见，系统自动推进
- **自由对话解锁**：完成全部阶段后解锁@团队成员自由对话功能

### 对话与意图（v1.5x+）
- **AI SDK 对话**：基于 Vercel AI SDK v5（useChat）的流式对话，发送/停止/重新生成/注入设定可视化
- **意图识别三档策略**：A 完全自动 / B 敏感才确认（默认）/ C 全部确认——按能力副作用（只读/内部写入/外部写入）自动决策
- **对话自动调用技能**：模型在回复中用【能力：能力名】标注 → 按三档边界自动执行技能/插件/MCP，执行结果并入对话流

### 多Agent协作
- **专业团队模拟**：7人核心创作团队 + 4人推广运营团队
- **多模型支持**：OpenAI 兼容通道（DeepSeek / GPT / tokenhub 等可配置）
- **智能对话**：@团队成员 可直接与特定Agent对话

### 创作功能
- **章节对话面板**：正文内对话、注入项目设定库与前文章节、修订采纳
- **版本管理**：章节版本历史 / 对比 / 回滚 / 项目级版本视图
- **能力市场**：本地添加技能 / 插件 / MCP / 伙伴，运行时真实挂载执行
- **小说市场**：浏览平台作品、追更 / 收藏 / 评论、完整阅读体验（目录+上下章）
- **发布到本平台**：作品上架书架（连载更新），封面自动生成与修改
- **定时任务**：平台级/项目级任务，真实执行（生成章节写入+版本备份），执行记录→通知中心
- **通知中心**：桌面通知 + 本地邮件（可配 SMTP 真实发送），免打扰时段
- **资源管理**：角色档案、世界观设定、创作资料一键查看
- **附件上传**：支持上传参考文档
- **多格式输出**：Markdown、TXT、EPUB、PDF

## 创作团队

### 核心创作团队

| 角色 | 职责 | 阶段 |
|------|------|------|
| 流光 | 创作协调者 - 接收指令、协调团队 | 构思 |
| 世建 | 世界观架构师 - 设定背景、规则、势力 | 世界观 |
| 情策 | 剧情策划师 - 规划情节走向、伏笔、高潮 | 大纲 |
| 人设 | 角色设计师 - 塑造人物、关系、成长弧线 | 角色 |
| 笔墨 | 主笔作家 - 实际撰写正文 | 写作 |
| 校审 | 编辑校对 - 审核质量、修正问题 | 审核 |
| 科渊 | 科学顾问 - 硬核设定、技术可行性 | 咨询 |
| 史料 | 历史顾问 - 时代细节、文化背景 | 咨询 |

## 技术栈

- **后端**：Python + FastAPI + SQLite（平台数据持久化）
- **前端**：Next.js + React + TypeScript + Tailwind CSS + Vercel AI SDK v5
- **AI模型**：OpenAI 兼容通道（DeepSeek / GPT / tokenhub 等，可多通道故障转移）

## 快速开始

### 免安装体验（GitHub Codespaces）

不想在本地装 Python/Node？点 [Open in Codespaces](https://codespaces.new/SylvanXiao/openNovel?quickstart=1) 创建云端开发环境，容器会自动安装依赖。进入后：

```bash
# 1. 一键启动后端 :8003 + 前端 :3000
bash .devcontainer/start.sh
```

打开前端、注册首个账号后，在项目页点 **「一键体验示例」**，立刻载入含 3 章正文、世界观、角色档案与伏笔追踪的示例小说《长夜将明》——**这一步不需要任何模型 Key**，可以先完整逛一遍产品。

当你想让 AI 真正动笔续写时，再编辑 `.env` 填入你自己的模型 API Key（不会入库），或到前端「模型设置」页接入免费的 WorkBuddy 通道（无需 Key）。

端口 3000 会自动转发到浏览器。**注意**：Codespaces 环境关闭后数据不保留，请通过导出功能保存作品。这是开发体验环境，不是长期在线服务。

### 本地部署

> 💡 想先看效果？启动后登录，在项目页点「一键体验示例」即可载入完整示例小说，**无需先配 Key**。配置模型只是为了让 AI 继续创作。

```bash
# 1. 安装后端依赖
pip install -r requirements.txt

# 2. 配置模型通道
#   方式 A（推荐）：把密钥交给操作系统密钥环，配置文件只留引用
#   先复制示例配置：copy config\agent-config.example.json config\agent-config.json
#   再执行迁移脚本，按提示把明文 Key 写进密钥环：
python scripts/migrate_keys_to_keyring.py            # 交互式
python scripts/migrate_keys_to_keyring.py --yes      # 或直接执行
#   之后 config/agent-config.json 里形如 "@keyring:deepseek"，
#   可安全备份/同步；同用户下进程自动解密，后台服务与定时任务无需交互。
#   方式 B：环境变量占位 "${DEEPSEEK_API_KEY}" + .env（兼容旧方式，密钥仍会落盘）
copy .env.example .env
#   也可在「模型设置」页（前端 /models）在线新增/切换，保存时会自动写入密钥环。
#   （首次启动若缺少 agent-config.json，后端会自动从 example 复制一份占位配置）

# 3. 启动后端 (端口8003)
python -m uvicorn src.api.main:app --reload --host 127.0.0.1 --port 8003

# 4. 启动前端
cd web && npm install && npm run dev
```

访问 http://localhost:3000 开始使用。

首次启动后注册的**第一个账号会自动成为管理员**（无需邀请码，登录页会提示）。之后默认邀请制：管理员调用 `POST /admin/invitations` 生成邀请码，或在 `.env` 中把 `REGISTRATION_MODE` 设为 `open` 开放注册（公网部署请谨慎）。

### 一键启动（本机模式，无需 Docker）

Windows 下双击 **`start.bat`** 即可启动（开发模式：后端 8003 + 前端 3001，自动安装缺失依赖、健康检查后打开浏览器）：

```bat
start.bat           # 开发模式（uvicorn + next dev，端口 3001）
start.bat -prod     # 生产模式（uvicorn + next build + next start，端口 3001）
start.bat -stop     # 停止 8003 / 3001 上的服务
```

- 日志：后端 `data\logs\backend.log`，前端 dev `web\web-dev.log` / 生产 `web\web-server.log`
- 已检测到端口占用则跳过启动对应服务；`-prod` 首次会先 `next build`（耗时数分钟）
- 数据自动持久化于 `data\`（SQLite），并有每日 03:00 自动备份（保留 10 份）


## API端点

> 共 126 条路径定义（唯一路径约 105 条）。以下按功能模块分组。

### 认证

| 方法 | 端点 | 说明 |
|------|------|------|
| `POST` | `/auth/register` | 用户注册 |
| `POST` | `/auth/login` | 用户登录 |
| `GET` | `/auth/me` | 获取当前登录用户 |

### 基础

| 方法 | 端点 | 说明 |
|------|------|------|
| `GET` | `/` | API根路径 |
| `GET` | `/health` | 健康检查 |

### 配置

| 方法 | 端点 | 说明 |
|------|------|------|
| `GET` | `/models/config` | 获取当前模型配置 |
| `GET` | `/projects/{project_id}/models` | 获取模型配置 |
| `GET` | `/config/models` | 获取模型配置 |
| `POST` | `/models/config` | 更新模型配置 |
| `POST` | `/config/models` | 更新模型配置 |
| `GET` | `/config/agents` | 获取Agent配置 |
| `POST` | `/config/agents/{agent_name}/model` | 设置Agent使用的模型 |
| `GET` | `/model-gateway/usage` | 按用户/项目查模型调用、token 与成本 |
| `GET` | `/model-gateway/limits` | 查当前用户/项目额度 |
| `GET` | `/model-gateway/stats` | 当前用户本月模型成本汇总 |
| `PUT` | `/model-gateway/limits` | 管理员设置用户/项目/全局额度 |

### 其他

| 方法 | 端点 | 说明 |
|------|------|------|
| `POST` | `/projects/{project_id}/export` | 导出成书 |
| `GET` | `/projects/{project_id}/export/formats` | 获取支持的导出格式 |
| `GET` | `/genres` | 列出所有可用题材 |
| `GET` | `/genres/{genre_name}` | 获取题材配置 |
| `GET` | `/genres/{genre_name}/fatigue-words` | 获取题材疲劳词库 |
| `GET` | `/genres/{genre_name}/rules` | 获取题材叙述规则 |
| `POST` | `/projects/{project_id}/chapter-chat` | — |
| `POST` | `/projects/{project_id}/chapter-chat/stream` | — |
| `POST` | `/projects/{project_id}/chapter-apply` | — |
| `GET` | `/projects/{project_id}/chapters/{volume}/{chapter}/versions` | 获取章节版本列表 |
| `GET` | `/projects/{project_id}/chapters/{volume}/{chapter}/versions/{version_id}` | 获取指定版本内容 |
| `POST` | `/projects/{project_id}/chapters/{volume}/{chapter}/versions/restore` | 从指定版本恢复 |
| `GET` | `/projects/{project_id}/chapters/{volume}/{chapter}/logs` | 获取章节修改记录 |
| `GET` | `/projects/{project_id}/logs` | 获取项目所有修改记录 |
| `POST` | `/projects/{project_id}/chapters/{volume}/{chapter}/versions/cleanup` | — |
| `GET` | `/users/me/preferences` | 获取当前用户偏好设置 |
| `PUT` | `/users/me/preferences` | 更新用户偏好设置 |
| `GET` | `/projects/{project_id}/conversation-history` | 获取项目对话历史 |
| `POST` | `/projects/{project_id}/conversation-history` | 保存对话消息到历史 |
| `DELETE` | `/projects/{project_id}/conversation-history` | 清除项目对话历史 |
| `GET` | `/projects/{project_id}/team-memory` | 获取团队记忆（共享上下文） |
| `POST` | `/projects/{project_id}/team-memory` | 添加团队记忆条目 |
| `DELETE` | `/projects/{project_id}/team-memory/{memory_id}` | 删除团队记忆条目 |
| `POST` | `/projects/{project_id}/generate-image` | 调用 Agnes 图像模型生成 / 编辑图片（同步）。 |
| `POST` | `/projects/{project_id}/generate-video` | 创建 Agnes 视频生成任务（异步）。返回 video_id，随后轮询查询接口取结果。 |
| `GET` | `/projects/{project_id}/video-status/{video_id}` | 查询 Agnes 视频任务状态；status=completed 时返回视频 URL。 |

### 生成与意图

| 方法 | 端点 | 说明 |
|------|------|------|
| `POST` | `/generate-ideas` | — |
| `POST` | `/validate-idea` | — |
| `POST` | `/generate-book-names` | — |
| `POST` | `/projects/{project_id}/discuss-book-name` | — |
| `POST` | `/book-name/check` | — |
| `POST` | `/book-name/alternatives` | — |
| `POST` | `/projects/{project_id}/book-name` | 确认书名 |
| `POST` | `/projects/{project_id}/names` | 确认主角名字 |
| `POST` | `/generate-outline` | — |
| `POST` | `/generate-booknames` | — |
| `POST` | `/chat` | — |
| `POST` | `/intent/recognize` | — |

### 项目管理

| 方法 | 端点 | 说明 |
|------|------|------|
| `POST` | `/projects` | 创建新项目 |
| `GET` | `/projects` | 列出所有项目，包含实际章节字数 |
| `GET` | `/projects/{project_id}` | 获取项目详情 |
| `GET` | `/projects/{project_id}/resources` | 获取项目资源状态 |
| `GET` | `/projects/{project_id}/characters/list` | 获取角色档案列表（含内容摘要） |
| `GET` | `/projects/{project_id}/worldview` | 获取世界观设定内容 |
| `GET` | `/projects/{project_id}/idea` | 获取项目构思 |
| `GET` | `/projects/{project_id}/book-name` | 获取项目书名 |
| `GET` | `/projects/{project_id}/materials` | 获取创作资料列表 |
| `DELETE` | `/projects/{project_id}` | 删除项目 |
| `POST` | `/projects/{project_id}/chat` | 与 AI Agent 对话 |
| `GET` | `/projects/{project_id}/progress` | 获取项目进度 |

### 审核与修订

| 方法 | 端点 | 说明 |
|------|------|------|
| `POST` | `/projects/{project_id}/review` | 审核内容 |
| `POST` | `/projects/{project_id}/review-stream` | 流式审核内容 - 展示中间过程 |
| `POST` | `/projects/{project_id}/chapters/{volume}/{chapter}/revise` | — |
| `POST` | `/projects/{project_id}/chapters/{volume}/{chapter}/confirm-revision` | — |
| `POST` | `/projects/{project_id}/audit` | 审计章节 |
| `GET` | `/projects/{project_id}/review/{volume}/{chapter}` | 获取已保存的审核报告 |
| `GET` | `/projects/{project_id}/reviews` | 获取项目所有章节的审核列表 |
| `GET` | `/projects/{project_id}/review/history` | 列出审核记录历史 |
| `POST` | `/projects/{project_id}/chapter-review` | — |
| `POST` | `/projects/{project_id}/chapter-fix` | — |

### 追踪

| 方法 | 端点 | 说明 |
|------|------|------|
| `POST` | `/projects/{project_id}/consult` | — |
| `GET` | `/workflow/phase` | 获取当前阶段 |
| `POST` | `/workflow/phase/confirm` | 确认阶段完成 |
| `GET` | `/workflow/history` | 获取工作流历史 |
| `GET` | `/projects/{project_id}/tracking/status` | 获取项目追踪状态 |
| `GET` | `/projects/{project_id}/foreshadows` | 列出所有伏笔 |
| `POST` | `/projects/{project_id}/foreshadows` | 创建伏笔 |
| `POST` | `/projects/{project_id}/foreshadows/resolve` | 回收伏笔 |
| `GET` | `/projects/{project_id}/foreshadows/pending` | 获取待回收的伏笔 |
| `GET` | `/projects/{project_id}/foreshadows/chapter/{chapter}` | 获取与指定章节相关的伏笔 |
| `GET` | `/projects/{project_id}/characters` | 列出所有角色状态 |
| `POST` | `/projects/{project_id}/characters` | 初始化角色状态 |
| `PUT` | `/projects/{project_id}/characters/{name}` | 更新角色状态 |
| `POST` | `/projects/{project_id}/characters/{name}/milestone` | 添加角色里程碑 |
| `POST` | `/projects/{project_id}/characters/{name}/relationship` | 更新角色关系 |
| `GET` | `/projects/{project_id}/logs` | 列出创作日志 |
| `POST` | `/projects/{project_id}/logs` | 创建创作日志 |
| `GET` | `/projects/{project_id}/tracking/summary` | 获取追踪摘要 |

### 真相/一致性

| 方法 | 端点 | 说明 |
|------|------|------|
| `GET` | `/projects/{project_id}/truth/world-state` | 获取世界当前状态 |
| `PUT` | `/projects/{project_id}/truth/world-state` | 更新世界状态 |
| `PUT` | `/projects/{project_id}/truth/character-state` | 更新角色在世界中的状态 |
| `GET` | `/projects/{project_id}/truth/summaries` | 列出所有章节摘要 |
| `GET` | `/projects/{project_id}/truth/summaries/{volume}/{chapter}` | 获取指定章节摘要 |
| `POST` | `/projects/{project_id}/truth/summaries` | 添加章节摘要 |
| `GET` | `/projects/{project_id}/truth/resources` | 列出所有资源 |
| `POST` | `/projects/{project_id}/truth/resources` | 创建资源 |
| `PUT` | `/projects/{project_id}/truth/resources/update` | 更新资源数量 |
| `GET` | `/projects/{project_id}/truth/interactions` | 列出所有角色交互 |
| `POST` | `/projects/{project_id}/truth/interactions` | 创建角色交互记录 |
| `GET` | `/projects/{project_id}/truth/interactions/character/{name}` | 获取角色的所有交互 |
| `GET` | `/projects/{project_id}/truth/emotional-arcs` | 列出所有情感弧线 |
| `POST` | `/projects/{project_id}/truth/emotional-arcs` | 创建情感弧线记录 |
| `GET` | `/projects/{project_id}/truth/emotional-arcs/character/{name}` | 获取角色的情感弧线 |
| `POST` | `/projects/{project_id}/truth/snapshots` | 创建状态快照 |
| `GET` | `/projects/{project_id}/truth/snapshots` | 列出所有快照 |
| `GET` | `/projects/{project_id}/truth/snapshots/{volume}/{chapter}` | 获取指定章节的快照 |
| `POST` | `/projects/{project_id}/truth/snapshots/restore` | 从快照恢复状态 |
| `GET` | `/projects/{project_id}/truth/status` | 获取完整的真相文件状态 |
| `POST` | `/projects/{project_id}/truth/regenerate` | — |

### 章节与写作

| 方法 | 端点 | 说明 |
|------|------|------|
| `POST` | `/projects/{project_id}/world-building` | 构建世界观 |
| `POST` | `/projects/{project_id}/character` | 设计角色 |
| `POST` | `/projects/{project_id}/outline` | 创建大纲 |
| `GET` | `/projects/{project_id}/outline` | 获取项目大纲内容 |
| `GET` | `/projects/{project_id}/outline/list` | 获取章节规划列表 |
| `GET` | `/projects/{project_id}/chapters` | 获取章节列表，包含标题验证和无标题检测 |
| `GET` | `/projects/{project_id}/check-protagonist` | — |
| `POST` | `/projects/{project_id}/chapters/fix-titles` | — |
| `POST` | `/projects/{project_id}/chapters/fix-structure` | — |
| `GET` | `/projects/{project_id}/chapters/{volume}/{chapter}` | 获取单个章节内容 |
| `PUT` | `/projects/{project_id}/chapters/{volume}/{chapter}/title` | — |
| `PUT` | `/projects/{project_id}/chapters/{volume}/{chapter}/modify` | 修改章节内容 |
| `POST` | `/projects/{project_id}/chapters` | 撰写章节 |
| `POST` | `/projects/{project_id}/chapters/batch` | — |
| `POST` | `/projects/{project_id}/chapters/batch-sync` | — |

## 运行测试

```bash
# 后端：默认测试（含进程内端到端冒烟，无需启动服务）
python -m pytest tests/ -m "not slow and not live" -q

# 后端：实时端到端回归（需先启动后端，并准备 test/test123 账号）
OPENNOVEL_LIVE_TESTS=1 python -m pytest tests/ -m "live and not slow" -q

# 前端构建检查
cd web && npm run build
```

测试分类说明见 `tests/README.md`。

## 监控与运维

- **请求统计**：`GET /metrics`（免认证）返回进程内请求总数、按方法/状态码分布、错误率、平均延迟与慢请求（>2s）计数，供监控探针或运维脚本轮询。
- **日志与链路**：结构化格式 `时间 | 级别 | trace_id | logger | 消息`；每个响应都带 `X-Trace-Id` 与 W3C `traceparent`，用户报障时可直接提供该 ID 检索日志。详见 `docs/OBSERVABILITY.md`。
- **请求日志**：`RequestLogMiddleware` 记录每次请求的方法/路径/状态码/耗时，超 2s 的慢请求自动告警。
- **启动自动备份**：设置环境变量 `BACKUP_ON_START=1` 后，服务启动前自动执行一次数据备份（输出至 `~/.opennovel/backups`，保留最近 10 份；失败仅告警不影响启动）。

## 数据目录迁移（强烈建议，脱离同步盘）

`data/`（SQLite + 用户 JSON）与 `projects/`（全部创作项目）默认位于项目根下。若项目放在百度同步盘等网盘目录内，
SQLite WAL 文件被并发同步存在损坏风险。现已支持用环境变量把这两个目录迁到同步盘之外：

| 环境变量 | 默认值 | 说明 |
|---|---|---|
| `OPENNOVEL_DATA_DIR` | `<项目根>/data` | 数据库与用户/偏好数据目录 |
| `OPENNOVEL_PROJECTS_DIR` | `<项目根>/projects` | 创作项目目录 |

迁移步骤：

```bat
:: 1. 停止服务（start.bat -stop）
:: 2. 复制数据到同步盘之外
robocopy "%CD%\data"     "%LOCALAPPDATA%\OpenNovel\data"     /E /COPYALL
robocopy "%CD%\projects" "%LOCALAPPDATA%\OpenNovel\projects" /E /COPYALL
:: 3. 设置用户级环境变量（新开终端生效）
setx OPENNOVEL_DATA_DIR     "%LOCALAPPDATA%\OpenNovel\data"
setx OPENNOVEL_PROJECTS_DIR "%LOCALAPPDATA%\OpenNovel\projects"
:: 4. 重启并确认项目/章节数据完整后，再删除项目根下的旧 data/ 与 projects/
```

未设置环境变量时行为与之前完全一致，可随时回退。

## 数据备份

项目数据位于 `data/`（SQLite 数据库 + 用户/偏好 JSON）与 `projects/`（全部创作项目）。
两者默认在项目根下（可能被百度同步盘覆盖），数据库文件被同步盘并发同步存在损坏风险，建议定期备份到**同步盘之外**：

```bash
python scripts/backup.py                 # 备份到 ~/.opennovel/backups，保留最近 10 份
python scripts/backup.py -o D:\backup    # 指定输出目录
python scripts/backup.py --keep 20       # 调整保留份数
```

建议通过 Windows 任务计划 / cron 每周执行一次。恢复时将备份 zip 内的 `data/`、`projects/` 解压回项目根目录即可。

**恢复演练**（不碰真实数据，在临时沙箱完成备份→破坏→恢复→逐字节校验）：

```bash
python scripts/drill_restore.py                    # 一键演练，退出码 0 表示通过
python scripts/drill_restore.py --keep-sandbox D:\drill  # 保留沙箱供人工检查
```

也可手动 dry-run 后再决定：`python scripts/restore.py <zip>`（默认不改文件），确认无误后加 `--apply`。

补充：后端启动时自带每日 03:00 定时备份（`src/api/main.py`，输出到 `~/.opennovel/backups`，保留 10 份，
`BACKUP_ENABLED=0` 关闭 / `BACKUP_HOUR` / `BACKUP_KEEP` 可调）。若后端不长期运行，可双击
`scripts/setup_backup_task.bat` 注册 Windows 计划任务（每日 03:30）作为兜底。

## Docker 部署（docker-compose）

项目提供后端（FastAPI :8003）与前端（Next.js :3000）两个镜像，`docker-compose.yml` 已内置健康检查、数据卷与前后端依赖关系（前端等待后端健康后才启动）。

### 0. 一键部署脚本（推荐）

```bash
./deploy.sh             # Linux / macOS / Git Bash：引导 .env → 构建启动 → 健康检查
./deploy.sh --no-input  # 非交互模式（.env 缺失时自动从 .env.example 复制）
./deploy.sh --no-health # 跳过健康检查轮询
```

Windows 用户（PowerShell）：

```powershell
Set-ExecutionPolicy -Scope Process Bypass   # 首次运行解除执行策略限制
.\deploy.ps1
```

脚本自动完成：检查 Docker/compose → 生成并校验 `.env`（未配置密钥给出提示但不阻断）→ 生成 `secrets/` 下的 Docker secrets 文件 → `docker compose up -d --build` → 轮询后端 `/ready` 就绪后输出访问地址。

### 1. 前置条件

- 安装 Docker（Windows 用 Docker Desktop + WSL2 后端；Linux 服务器安装 docker + docker compose 插件）
- 检查：`docker --version && docker compose version`

### 2. 准备环境变量与 Docker secrets

`docker-compose.yml` 通过 Docker secrets 注入模型密钥与数据库密码（避免密钥出现在容器环境变量或 `docker inspect` 里），因此**缺少任一 secrets 文件时 `docker compose up` 会直接失败**。首次部署按下面两步准备：

```bash
cp .env.example .env
# 编辑 .env：填写 POSTGRES_PASSWORD 与至少一个模型密钥；也可以留空，启动后在「模型设置」页配置
python scripts/gen_docker_secrets.py
```

脚本会生成 `secrets/db_password.txt`（优先取 `.env` 的 `POSTGRES_PASSWORD`，占位或为空时随机生成 48 位十六进制）；把 `.env` 中非占位的模型密钥同步到 `secrets/*.txt`；其余密钥创建为空文件（空文件视为「未配置」，不影响启动）。

脚本可重复执行，且不会覆盖已存在的非空密钥。使用 `./deploy.sh` / `.\\deploy.ps1` 时会自动调用，无需手动执行；Windows 下等价命令为 `python scripts\\gen_docker_secrets.py`。

### 3. 构建并启动

```bash
docker compose up -d --build
```

首次构建会拉取 python:3.12-slim 与 node:20-alpine 基础镜像并安装依赖，耗时数分钟；之后增量构建很快。

### 4. 验证部署

```bash
docker compose ps                 # 两个服务均应为 Up (healthy)
curl http://localhost:8003/health # 后端健康检查
# 浏览器访问 http://localhost:3000（前端 /api 自动代理到 backend:8003）
docker compose logs -f backend    # 查看后端日志（结构化，含慢请求告警）
```

### 5. 数据持久化与备份

- `./projects`（创作项目）与 `./data`（SQLite `opennovel.db`、用户/偏好数据）以**卷方式挂载**进容器，删除/重建容器不丢数据
- 首次启动时后端自动把旧的 `data/users.json` / `tokens.json` / `user_projects.json` 幂等迁移进 SQLite（JSON 保留作回退）
- 容器内同样可用备份：设置 `BACKUP_ON_START=1` 后每次启动自动备份；或进入容器手动执行 `docker compose exec backend python scripts/backup.py`

### 6. 更新与回滚

```bash
git pull                          # 拉取新版本
docker compose up -d --build      # 增量重建并滚动更新
docker compose down               # 停止并移除容器（数据卷保留）
```

### 7. 常见问题

- **端口冲突**：`8003` / `3000` 被占用时报 bind 错误，修改 `docker-compose.yml` 中 `ports` 左侧宿主机端口即可（如 `"3001:3000"`）
- **密钥未生效**：模型密钥通过 `secrets/*.txt` 注入（见第 2 步）；改完 `.env` 后重新运行 `python scripts/gen_docker_secrets.py`，再 `docker compose up -d` 重建容器。也可直接在「模型设置」页填写。
- **SQLite 在挂载卷上的性能**：`data/opennovel.db` 使用 WAL 模式；Windows/WSL2 挂载场景下正常读写无碍，若部署在 NAS/NFS 等网络存储上建议把 `data/` 放到本地磁盘
- **生产环境建议**：前端 3000 端口可前置 Nginx/HTTPS 反向代理；模型密钥仅保留在服务端 `.env`，不要提交仓库

## 版本信息

- 版本：v1.63（默认分支 `main`）
- 文档更新：2026-12-03

## 安全说明

- **推荐把 API Key 存进操作系统密钥环**（Windows 凭据管理器 / macOS Keychain / Linux SecretService），配置文件里只保留 `@keyring:xxx` 引用：

  ```bash
  python scripts/migrate_keys_to_keyring.py --yes   # 迁移已有明文
  python scripts/migrate_keys_to_keyring.py --set deepseek=sk-new...  # 轮换后更新
  ```

  这样即使项目目录位于网盘同步目录下、或配置文件被打包备份，也不含真实密钥。密钥环不可用时自动降级到环境变量/明文，不会阻断启动。
- `config/agent-config.json` 与 `.env` 均已加入 `.gitignore`，不入库；请勿把真实密钥提交到仓库
- 曾误入库的 `config/agent-config.json` 已从 git 历史移除（filter-repo 重写 + force push）；如你 Fork/克隆过旧历史，建议轮换对应模型 Key
- 首个注册账号自动成为管理员（空库引导，无需邀请码）；之后默认邀请制，请及时生成邀请码或按需切换 `REGISTRATION_MODE`
- **接口限流**：全局默认 120/min（`OPENNOVEL_RATE_LIMIT_ENABLED=1` 开启）；登录/注册/令牌刷新用独立桶，默认 10/min/IP（`OPENNOVEL_AUTH_RATE_LIMIT_PER_MINUTE`），防爆破。公网部署完整基线见 [SECURITY.md](SECURITY.md)
- **对外提供在线服务**：代码不内置用户协议/隐私政策/内容标识；这些是运营方义务。如需以自己名义公开推广，请先按 [docs/LEGAL_TEMPLATES.md](docs/LEGAL_TEMPLATES.md) 交由法律顾问定稿并完成所需备案/登记

## 开源协议

本项目以 **MIT License** 开源，可自由使用、修改与分发，详见 [LICENSE](LICENSE)。

## 参与贡献

- 提交前本地自检：`python -m pytest tests/ -m "not slow"`、`cd web && npx tsc --noEmit && npm run lint`
- Bug / 功能建议请使用 `.github/ISSUE_TEMPLATE` 中的模板；PR 保持单一主题并说明验证方式
- 安全漏洞请按 [SECURITY.md](SECURITY.md) 走私下渠道，不要公开 Issue
- 参与讨论即视为同意 [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md)

## English Overview

OpenNovel (AI Novelist) is a self-hosted, multi-agent writing platform for long-form fiction. It simulates a small publishing team — a coordinating editor plus writers, reviewers and ops agents — so a solo author can go from premise to a publishable serial.

Highlights:

- **Chapter-scoped chat** with explicit context binding (previous chapters and project settings are injected, and the UI shows exactly what was injected)
- **20+ writing tools** per chapter: sensitivity scan, hook and cliffhanger scoring, foreshadowing tracking, pacing/repetition checks, chapter-card outlining, deconstruction and rewrite suggestions
- **Consistency layer**: truth-suggestion queue (character location/items/abilities/relations) with a human-approval gate before anything is written back to the setting archive; book-level health and chapter-level status views
- **Long-form workflow**: versions and rollback, scheduled tasks, notification center, export to Markdown/TXT/EPUB/PDF
- **Built-in reader market**: publish, update, withdraw and browse chapters inside the platform
- **Bring your own model**: any OpenAI-compatible endpoint, multi-provider routing, OS keyring support, Docker secrets for self-hosting

Stack: FastAPI + SQLite/PostgreSQL backend, Next.js 16 frontend, Docker Compose for deployment.

Quick start: `pip install -r requirements.txt`, copy `.env.example` to `.env`, then `uvicorn src.api.main:app --port 8003` and `cd web && npm ci && npm run dev`. For Docker, run `python scripts/gen_docker_secrets.py` before `docker compose up -d --build`. The first registered account becomes the administrator automatically.

License: MIT.

---

© 2026 OpenNovel · MIT License