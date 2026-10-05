# 前端联调就绪（v1.11）

> 本文档是「原型 demo → Next.js web/ 真实数据」联调的就绪口径：后端 8003 全部端点已按 PRD 21 章契约实现并通过实测，`web/src/lib/api.ts` 已补齐全部新端点客户端。

## 一、运行形态

| 形态 | 说明 |
|---|---|
| 后端 | `python -m uvicorn src.api.main:app --host 127.0.0.1 --port 8003`（v1.11：SQLite 落库 + 定时调度线程） |
| 前端 | `web/`（Next.js），`NEXT_PUBLIC_API_URL=http://localhost:8003`（见 `web/.env.local`） |
| 原型 | `ui-design-runs/.../console/index.html`（交互验收基准，纯前端 demo 数据） |

## 二、端点对照（PRD 21 章 ↔ 后端 ↔ web client）

| 模块 | 端点 | web/src/lib/api.ts 方法 |
|---|---|---|
| 任务中心 21.3 | `POST /tasks`、`GET /projects/{id}/tasks`、`PATCH /tasks/{id}`、`POST /tasks/{id}/assign`、`DELETE /tasks/{id}` | `createTask / listTasks / updateTask / reassignTask / deleteTask` |
| 伙伴·小队 22 | `GET /partners`、`GET /squads`、`POST /squads` | `listPartners / listSquads / createSquad` |
| 能力注册 21.4 | `GET /abilities/market`、`GET /abilities`、`POST /abilities/{id}/install|enable`、`PATCH /abilities/{id}`、`DELETE /abilities/{id}` | `marketAbilities / listInstalledAbilities / installAbility / enableAbility / configureAbility / uninstallAbility` |
| 发布 21.5 | `POST /publish/books`、`POST /publish/books/{id}/down|relist`、`POST /publish/chapters/{bid}/{v}/{c}/withdraw|reissue` | `publishBook / takeDownBook / relistBook / withdrawChapter / reissueChapter` |
| 市场 21.5 | `GET /market/books?view=`、`GET /market/books/{id}`、`GET /market/books/{id}/chapters/{v}/{c}`、`POST .../follow|star`、`POST .../reviews` | `discoverBooks / bookDetail / readChapter / followBook / starBook / addReview` |
| 对话控制 21.2 | `POST /dialogs`、`POST /dialogs/{id}/stop`、`POST /dialogs/{id}/regen`、`GET /dialogs/{id}/status` | `openDialog / stopDialog / regenDialog / dialogStatus` |
| 定时任务 21.4 | `GET /schedules?project_id=`、`POST /schedules`、`PATCH /schedules/{id}`、`POST /schedules/{id}/run`、`DELETE /schedules/{id}` | `listSchedules / createSchedule / updateSchedule / runScheduleNow / deleteSchedule` |

## 三、上下文感知口径（用户锁定）

- **定时任务**：平台级（`project_id=null`，scope=platform）与项目级并存；`GET /schedules?project_id=p-xiao` 只返回「本项目 + 平台级」，不跳平台页。
- **模型**：任务创建可固化 `model/tier` 快照；对话 `regen` 可换模型；`自动调度` 为默认。
- **权限**：能力安装声明 permissions（读取/写入/外部）；撤回章读者端 410。
- **存储**：v1.11 起 tasks/abilities/publish/dialogs/schedules 全部 SQLite 持久（data/opennovel.db），重启数据保留。

## 四、联调验收清单（进行中的 UI 模块）

1. 能力市场页（原型 #marketDlg / 能力页）→ `marketAbilities + installAbility + listInstalledAbilities`（安装闭环：确认弹层 → 已安装 → 计数+1）。
2. 任务中心（工作台任务表 / 创建任务弹窗）→ `createTask + listTasks`（指派方式 伙伴·单点 / 小队·整队）。
3. 发布 → 市场闭环（发布页 → 市场发现/追更/收藏 → 详情阅读 → 书评）→ `publishBook + discoverBooks + followBook + readChapter + addReview`。
4. 对话停止/重生成 → `openDialog + stopDialog + regenDialog + dialogStatus`。
5. 定时任务（侧栏 + 项目内）→ `listSchedules(projectId) + createSchedule + runScheduleNow`（项目内仅本项目+平台级）。

## 五、已知限制（联调时注意）

- `/schedules` 调度线程为骨架：到期仅标记 last_run/next_run + 日志，真实动作（创建任务/发布检查）待接 workflow_engine。
- `chapter_content` 正文为占位（章节正文仍走项目内 `chapters/{v}/{c}/content` 等既有端点）；市场阅读读占位正文。
- 书评/追更统计为演示口径（读者数 = 追更数 + 书评数），审核状态机未启用。
