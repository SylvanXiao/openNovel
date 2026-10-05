# OpenNovel 平台化研发差距清单（v1.9 立项）

> 依据：PRD 21 章 API 契约 / 22 章数据模型 / 23 章里程碑。
> 对照对象：`src/api/routers/*`（FastAPI）+ `src/core/*`。
> 结论：现有工程已覆盖约 70% 契约；缺口集中在「任务中心 / 平台能力注册 / 定时任务 / 发布与市场 / 对话控制」。

## 一、已就绪（对照 21 章契约）

| 契约组 | 端点 | 状态 |
|---|---|---|
| 认证 | `/auth/register|login|me` | ✅ 已有 |
| 项目内容 | `projects` 路由（CRUD / 章节 / 设定 / 导入导出） | ✅ 已有 |
| 章节版本 | `/chapters/{v}/{c}/versions` 列表/详情/restore/cleanup | ✅ 已有 |
| 章节对话 SSE | `/chapter-chat` + `/chapter-chat/stream` + `/chapter-apply` | ✅ 已有 |
| 会话历史 | `/conversation-history` GET/POST/DELETE | ✅ 已有 |
| 团队记忆 | `/team-memory` + `src/core/memory_manager.py` | ✅ 已有 |
| 灵感/金句 | `/generate-ideas` + `/quotes` | ✅ 已有 |
| 伏笔/人物 | `/foreshadows` + `/characters` | ✅ 已有 |
| 模型配置 | `/models/config` + `/config/agents/{name}/model` + `model_router.py` | ✅ 已有 |
| 导出/题材/偏好 | `/export` `/genres` `/users/me/preferences` | ✅ 已有 |
| 多媒体 | `/generate-image|video` + 状态轮询 | ✅ 已有 |

## 二、缺口（本次立项范围）

| # | 缺口 | 契约（PRD） | 本轮动作 | 后续动作 |
|---|---|---|---|---|
| 1 | **任务中心**（CRUD + 指派） | 21.3 任务小队 | ✅ `src/api/routers/tasks.py`（任务 CRUD、指派方式 伙伴·单点/小队·整队、reassign、定时任务归属查询、伙伴/小队列表与建队）— 已随 v1.10 实测通过（create→小队指派→项目内列表） | 接 SQLite 存储 + 接 `workflow_engine` 分派执行 |
| 2 | **平台能力注册**（技能/插件/MCP） | 21.4 平台能力 | ✅ `src/api/routers/abilities.py`：能力市场（15 项预置）/ 安装并启用 / 启停 / 配置（权限声明）/ 卸载 — 已实测（install→installed 分组列表） | 接 SQLite + 前端能力页对接 |
| 3 | **定时任务**（平台级/项目级） | 21.4 | tasks.py 已预留 `/tasks/schedules?project_id=`（项目内上下文感知） | 接调度器（复用启动备份 scheduler 模式） |
| 4 | **伙伴/小队持久化** | 22 实体 partner/squad | tasks.py 已提供内存伙伴库/小队（含组织架构占位）— 已实测（/partners /squads） | 接 SQLite + 组织架构 PATCH 端点 |
| 5 | **发布/市场**（本平台） | 21.5 发布与市场 | ✅ `src/api/routers/publish.py`：作品上架 / 整书下架 / 重新上架 / 章节撤回·重发 + 市场发现（发现·追更·收藏三视图）/ 详情（含目录）/ 章节正文（撤回章 410）/ 追更 / 收藏 / 书评（均分实时重算）— 已实测全链路 | 接 SQLite + 审核状态机 + 读者端统计聚合 |
| 6 | **对话控制**（stop / regen） | 21.2 对话中心 | ✅ `src/api/routers/dialogs.py`：新建会话 / stop（取消标记）/ regen（上下文引用卡 + 模型切换）/ 状态 — 已实测（stop→status.stop_requested=true；regen 无消息 409） | 与 `/chapter-chat/stream` 集成真实流任务句柄 |

## 三、验收口径（研发就绪判断）

- 启动：`start_backend.bat`（uvicorn 8003）可加载全部 router，`/health` 通过 ✅（v1.10 实测 `{"status":"healthy","agents_loaded":7}`）
- 契约：新端点响应结构 = 21 章契约字段（本清单文件即验收清单）— v1.10 实测：abilities 安装/启用、tasks 指派小队、market 发现·详情·追更·书评、发布撤回 410、dialogs stop/regen 全部通过
- 数据：SQLite 落库（`data/`），平台级 vs 项目级归属约束（PRD 22）— 待接
- 联调：前端 Next.js（`web/`）按 21 章端点接入；原型 `console/index.html` 为交互验收基准

## 四、下一步建议顺序

1. ~~任务中心落库（SQLite）~~ → 2. ~~对话 stop/regen~~ → 3. ~~能力注册表~~ → 4. ~~发布/市场~~ → 5. 定时调度器（未开始）→ 6. SQLite 落库 + 前端联调

> 维护：随 PRD 21-23 章演进同步更新。
