# OpenNovel 项目优化计划

> 生成日期: 2026-04-02
> 状态: 进行中

---

## 项目概述

OpenNovel (AI小说家) 是一个基于多AI模型协同的小说创作Agent，通过模拟专业创作团队的协作模式，帮助用户从零开始完成一部完整的小说作品。

- **版本**: v1.1
- **技术栈**: Python + FastAPI (后端) / Next.js 16 + React 19 + TypeScript (前端)
- **AI模型**: GLM-5, GPT-4o, Claude, DeepSeek (多模型协同)
- **AI团队**: 7个核心创作Agent (世建、情策、人设、笔墨、校审、科渊、史料)

---

## 优化项清单

### 🔴 P0 — CRITICAL (必须修复)

#### 1. Prompt 文件未生效
- **问题**: `prompts/` 下的 7 个 Markdown 文件仅加载到 `role_description`，从未注入实际 LLM 调用
- **影响**: 丰富的写作技巧、沟通风格、工作原则全部丢失
- **方案**: 修改 `BaseAgent` 的 prompt 组装逻辑，将 `role_description` 与任务 prompt 合并发送

#### 2. 无认证中间件
- **问题**: 所有 API 端点无保护，`get_current_user` 依赖从未使用
- **影响**: 任何人可直接创建/删除项目、写章节
- **方案**: 为所有业务端点添加 `Depends(get_current_user)`

#### 3. CORS 配置不安全
- **问题**: `allow_origins=["*"]` + `allow_credentials=True`
- **影响**: 违反 CORS 规范，存在安全风险
- **方案**: 限制为前端实际域名

#### 4. 密码哈希无盐
- **问题**: 纯 SHA-256 无 salt
- **影响**: 易受彩虹表攻击
- **方案**: 改用 bcrypt 或 argon2

#### 5. 路径遍历漏洞
- **问题**: `project_id` 直接用于 `os.path.join()`
- **影响**: 恶意输入可逃逸目录
- **方案**: 添加路径白名单校验，禁止 `..` 和特殊字符

#### 6. 零自动化测试
- **问题**: 8 个测试文件全是手动 print 脚本，无 pytest，无 CI/CD
- **影响**: 回归无保障
- **方案**: 建立 pytest 基础设施，转换关键测试

---

### 🟠 P1 — HIGH (强烈建议)

#### 7. workspace 页面 3985+ 行
- **问题**: God Component，30+ 状态变量，25+ 处理函数
- **方案**: 拆分为 useChatEngine/useWorkflowEngine hooks + 独立组件

#### 8. 数据库模块是死代码
- **问题**: `src/core/database.py` 426 行从未被使用
- **方案**: 删除或集成到现有文件存储系统

#### 9. 重复的项目创建向导
- **问题**: `projects/page.tsx` 和 `new-project/page.tsx` 功能重复
- **方案**: 保留一个，删除另一个

#### 10. 全局状态竞态条件
- **问题**: `current_project` 是单例引用，并发请求会互相干扰
- **方案**: 改为请求级别传递 project_id

#### 11. Memory leak
- **问题**: `memory_managers` 字典无限增长，每次模型调用新建 ClientSession
- **方案**: 添加 LRU 淘汰，复用 HTTP sessions

#### 12. API 响应无 schema 验证
- **问题**: 前端无 Zod/io-ts 验证
- **方案**: 添加 Zod schemas

#### 13. 硬编码配置分散
- **问题**: API URL 重复 30+ 次
- **方案**: 集中到 config 文件

#### 14. ai-team.json 内容错位
- **问题**: 描述的是软件开发团队而非小说创作 AI 团队
- **方案**: 修正为小说创作团队配置

---

### 🟡 P2 — MEDIUM (建议优化)

#### 15. Prompt 缺少 few-shot 示例
#### 16. JSON 输出格式脆弱 (笔墨 Agent)
#### 17. Self-Review 基于规则而非 LLM
#### 18. 无系统/用户消息分离
#### 19. API 文件 4100+ 行需拆分
#### 20. 无请求限流
#### 21. 前端无 SSR
#### 22. 同步文件 I/O 阻塞事件循环

---

### 🟢 P3 — LOW (锦上添花)

#### 23. 无 `.env.example`
#### 24. BOM 字符问题
#### 25. 重复 import
#### 26. 魔法数字硬编码
#### 27. 无 API 版本前缀
#### 28. 无障碍性缺失

---

## 执行进度

| 阶段 | 任务 | 状态 | 备注 |
|------|------|------|------|
| P0-1 | 修复 Prompt 加载管线 | ✅ 已完成 | `BaseAgent.call_model` 自动注入 `role_description` |
| P0-2 | 添加认证中间件 | ✅ 已完成 | `AuthMiddleware` 自动保护所有非公开端点 |
| P0-3 | 修复 CORS 配置 | ✅ 已完成 | 限制为 `localhost:3000` |
| P0-4 | 修复密码哈希 | ✅ 已完成 | bcrypt + 旧版 SHA-256 自动迁移 |
| P0-5 | 修复路径遍历漏洞 | ✅ 已完成 | 76 个端点全部添加 `_validate_project_id` |
| P0-6 | 建立测试基础设施 | ✅ 已完成 | pytest.ini + conftest.py + 11 个 auth 测试通过 |
| P1-1 | 拆分 workspace 页面 | ⬜ 待开始 | |
| P1-2 | 清理死代码和重复代码 | ⬜ 待开始 | |
| P1-3 | 修复竞态条件和 memory leak | ⬜ 待开始 | |
| P1-4 | 添加前端 Zod 验证 | ⬜ 待开始 | |
| P1-5 | 集中配置管理 | ⬜ 待开始 | |
| P2-1 | 拆分 API routers | ⬜ 待开始 | |
| P2-2 | 添加请求限流 | ⬜ 待开始 | |
| P2-3 | 修复 Prompt 问题 | ⬜ 待开始 | |

---

## 文档与实现差距

| 文档 | 实际情况 |
|------|----------|
| 数据库设计 16 张表 | API 完全使用文件存储，数据库模块未使用 |
| API 设计含 WebSocket/限流 | 实际无 WebSocket，无限流 |
| 推广运营团队 4 个 Agent | 无实现代码 |
| InkOS Truth File 系统 | 代码存在但未被前端集成 |

---

© 2026 OpenNovel | 优化计划 v1.0
