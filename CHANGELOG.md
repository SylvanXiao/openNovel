# 更新日志（Changelog）

本文件记录面向用户的重大变更。内部重构与测试调整不在此列。

## [Unreleased]

### 修复（Bug Fixes）
- 修复定时任务 `execute_action` 中 `outputs` 变量在未定义分支（发布检查 / 生成灵感）触发 `UnboundLocalError`，导致定时任务调度线程崩溃的问题。
- 修复模型配置加载：当 `api_key` / `proxy` 为 JSON `null` 时，`ModelManager` / `ModelRouter` 全程加载失败，导致所有 AI 功能无可用模型。
- 修复前端「设定档案」角色页签：保存时 `kind` 误传 `characters`（后端只接受 `character`），导致角色档案无法保存为 400 错误。
- 修复前端 `Cred` / `WorkspaceChapter` / `Project.cover` 等类型缺失导致的 16 处 TypeScript 类型错误（CI 前端 Type Check 红）。

### 改进（Improvements）
- 移除前端各组件中对后端地址 `http://localhost:8003` 的硬编码，统一收敛到 `src/lib/apiBase.ts` 的 `API_BASE`（默认同源 `/api` 代理）。
- 修正 `next.config.mjs` 的 rewrite：后端路由挂载在根路径（无 `/api` 前缀），代理时正确去掉前缀，使同一份前端构建在本地 / Docker / 远程服务器下均可工作。
- 后端 CORS 来源支持 `OPENNOVEL_CORS_ORIGINS` 环境变量，便于部署到非 localhost 域名。
- 模型首选不再硬编码 `deepseek-v4-pro-202606`，改由 `OPENNOVEL_PREFERRED_MODEL` 覆盖或路由自动挑选。
- 模型健康检查通知改为真实读取当前可用模型，不再写死文案。
- `requirements.txt` 按实际 import 精简，新增运行必需的 `Pillow`（本地封面生成）与 `requests`（端到端测试）。
