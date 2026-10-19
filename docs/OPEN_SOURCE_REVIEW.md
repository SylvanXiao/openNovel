# OpenNovel 开源就绪评审与问题修复报告

> 评审日期：2026-10-19
> 范围：代码走查 + 后端接口冒烟测试 + 前端类型/构建检查 + 单元测试
> 目标：功能可正常使用、满足开源发布标准

---

## 一、项目概览

| 维度 | 情况 |
|---|---|
| 定位 | 多 Agent 协同的 AI 小说创作平台（FastAPI 后端 + Next.js 16 前端） |
| 规模 | 后端 ~26.7k 行 Python（16 个路由模块）；前端 ~75 个 tsx/ts；171 条 API 路径 |
| 架构 | 后端按域拆路由、SQLite 持久化、OpenAI 兼容多通道模型路由；前端 Vercel AI SDK 流式对话 |
| 测试 | 16 个测试文件，纯单元测试 51 项通过；另有依赖运行后端的集成测试 |
| CI | 已有 `.github/workflows/ci.yml`（后端编译/测试 + 前端 tsc/lint/build + Docker 构建） |

结论：**核心功能链路已验证可用**（注册/登录、项目管理、章节、设定库、版本、任务、定时任务、市场/上架、导出、通知、模型配置均可正常往返）。本轮主要修复了若干会导致**功能完全不可用或开源后首跑即崩**的缺陷。

---

## 二、已修复的问题（均已提交到工作区，未 commit）

### P0 — 功能阻断 / 首跑即崩

1. **模型配置加载失败（所有 AI 功能不可用）** `src/core/model_manager.py`、`src/core/model_router.py`
   - 症状：仓库自带的 `config/agent-config.json` 中 `proxy` 为 `null`，代码用 `api_key.startswith(...)` / `proxy.startswith(...)` 直接取值 → 抛 `AttributeError`，整份配置加载失败，`credentials` 为空，所有生成/对话返回「无可用模型」。
   - 修复：取值前统一 `(x or "")`，并把 `print` 改为 `logging`。

2. **定时任务调度线程崩溃** `src/api/routers/schedules.py`
   - 症状：`execute_action` 中 `outputs` 仅在「执行任务」分支内定义；当动作为「发布检查 / 生成灵感」时触发 `UnboundLocalError`，后台扫描线程每次到点就崩（已在运行日志中复现：`local variable 'outputs' referenced before assignment`）。
   - 修复：将 `outputs` 初始化移到分支外；并让「生成灵感」「执行任务」正确回传 `outputs` 供通知与对话流摘要使用。

3. **前端「设定档案」角色页签无法保存** `web/src/components/workspace/NewWorkspaceLayout.tsx` + `web/src/lib/api.ts` + `web/src/types/workspace.ts`
   - 症状：页签 key 用 `characters`，但后端 `/setting-archive` 的 `kind` 只接受 `character`，保存必然 400；同时 `materialsTab === 'character'` 比较永不成立，本地状态不刷新。
   - 修复：统一为单数 `character`；补齐 `Project.cover`、`WorkspaceChapter.modified_at` 等缺失类型。

4. **前端 TypeScript 类型错误导致 CI 前端红** 上述文件 + `models/page.tsx`、`new-project/page.tsx`、`PublishTab.tsx`
   - 修复：补充 `Cred` / `BookNameSuggestion` / `RowModel` 类型，共消除 16 处 TS2339/TS2353 错误（`npx tsc --noEmit` 现已 0 错误）。

### P1 — 部署 / 开放可用

5. **前端硬编码后端地址 `http://localhost:8003`**（13 个文件）
   - 症状：浏览器直连后端端口，Docker / 远程服务器部署时所有 API 失效；且 `next.config.mjs` 的 `/api` rewrite 目标写错（拼了多余 `/api` 前缀，实际永远 404）。
   - 修复：新增 `web/src/lib/apiBase.ts` 的 `API_BASE`（默认同源 `/api` 代理），统一替换所有硬编码；修正 rewrite 去掉前缀。

6. **依赖声明不完整 / 冗余** `requirements.txt`
   - 缺 `Pillow`（本地封面生成依赖）→「生成封面」静默失败；缺 `requests`（端到端测试依赖）→ CI 测试收集失败。
   - 移除未实际使用的 `sqlalchemy` / `aiosqlite` / `pyyaml` / `python-docx`（数据库用标准库 `sqlite3`），显著缩短安装时间。

7. **硬编码模型名 `deepseek-v4-pro-202606`** `generation.py`、`schedules.py`、`notifications.py`
   - 症状：默认首选模型写死某个具体型号，多数用户的配置里没有它，导致定时任务/意图解析等走不到正常模型；「模型健康检查」通知还写死文案。
   - 修复：首选模型改由 `OPENNOVEL_PREFERRED_MODEL` 注入或路由自动挑选；健康检查通知改为真实读取可用模型列表。

8. **CORS 仅限 localhost** `src/api/main.py`
   - 修复：支持 `OPENNOVEL_CORS_ORIGINS` 环境变量覆盖。

### P2 — 工程卫生

9. **`config/agent-config.json` 既被 `.gitignore` 忽略又入库**：用户在里面填真实密钥时不会被跟踪（安全），但首次 clone 没有该文件也能跑（有占位默认值）。建议后续改为 `config/agent-config.example.json` + 不入库，避免混淆（已写入建议，未改）。
10. **README 版本号不一致**（正文 v1.63，分支 v1.59-full），API 路径数量（126 vs 实际 171）与文档漂移——建议在开源前对齐。

---

## 三、仍需你决策/执行的事项（开源前）

| 优先级 | 事项 | 建议 |
|---|---|---|
| 高 | **仓库内含大量非源码制品已入库**：`ui-design-runs/`（197 文件）、`doc-fetch-resources/`、`draft_935bb740_folder/`、`prd_*.xml`、`测试事故记录-2026-10-12.md`、`.trae/` | 这些应移出版本库（或加入 `.gitignore` 并 `git rm --cached`）。开源仓库应保持干净。 |
| 高 | **分支混乱**：`main` 与 `v1.59-full` 相差 223 个提交；远端两分支都在 | 合并/对齐到单一默认分支 `main`，删除历史分支，避免 fork 者困惑。 |
| 中 | 登录/注册接口**未挂载速率限制**（`rate_limiter` 已定义未使用） | 外网部署前建议加 `@rate_limit`，防止爆破。 |
| 中 | 演示账号 `demo / demo123456` 写在 README | 公开发布前删除或改为首次启动随机生成。 |
| 中 | `docker-compose.yml` 未把 `config/agent-config.json` 等作为 secret 挂载 | 当前以卷挂载 `./data`、`./projects`，密钥走 `.env`，可用；建议 README 强调勿把 `.env` 提交。 |
| 低 | 关闭 `next.config.mjs` 的 `typescript.ignoreBuildErrors`（现已 0 错误，可设为 `false` 以防回归） | 建议设为 `false`。 |

---

## 四、验证结论

- 后端冒烟（真实运行 + 171 条路由）：注册/登录、项目 CRUD、章节/版本、设定库（含 `character` 保存）、任务、定时任务三动作（含此前崩溃的「发布检查/生成灵感」）、市场/上架/发布、导出、通知、模型配置——**全部 200/正常**。无鉴权访问返回 401。
- 前端：`tsc --noEmit` 0 错误；`next build` 成功产出 18 个路由。
- 单元测试：51 passed（CI 排除的 live-API 测试需在后端运行环境下执行，非代码缺陷）。

> 说明：本次验证的模型通道由本机环境变量提供（可正常生成），不依赖任何真实密钥；未提交任何凭证。
