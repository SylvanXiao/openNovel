# P1-P2 优化实施计划

> **For agentic workers:** REQUIRED: Use superpowers:subagent-driven-development (if subagents available) or superpowers:executing-plans to implement this plan. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 完成 OpenNovel 项目 P1-P2 所有优化任务

**Architecture:**
- P1: 前端重构 (workspace拆分、死代码清理、竞态修复、Zod验证、集中配置)
- P2: 后端优化 (API拆分、限流)

**Tech Stack:** Next.js/React, FastAPI, Python, TypeScript, Zod, slowapi

---

## 任务清单

### P1-1: 拆分 workspace 页面

**目标:** 将 5861 行拆分为 hooks + 组件

**Files:**
- Modify: `web/src/app/workspace/page.tsx`
- Create: `web/src/hooks/useWorkflowEngine.ts`
- Create: `web/src/components/workspace/WorkspaceHeader.tsx`
- Create: `web/src/components/workspace/WorkspaceSidebar.tsx`
- Create: `web/src/components/workspace/WorkspaceContent.tsx`

- [ ] **Step 1: 分析 workspace/page.tsx 的状态和处理函数**

```bash
# 统计 useState 数量
rg "useState" web/src/app/workspace/page.tsx | wc -l

# 统计 useEffect 数量
rg "useEffect" web/src/app/workspace/page.tsx | wc -l
```

- [ ] **Step 2: 创建 useWorkflowEngine hook**
- [ ] **Step 3: 拆分 Header/Sidebar/Content 组件**
- [ ] **Step 4: 在 workspace/page.tsx 使用新hooks和组件**
- [ ] **Step 5: 验证功能正常**

---

### P1-2: 清理死代码和重复代码

**目标:** 删除未使用的 database.py，合并重复页面

**Files:**
- Delete: `src/core/database.py`
- Modify: `web/src/app/projects/page.tsx`
- Delete: `web/src/app/new-project/page.tsx` (保留API端点)

- [ ] **Step 1: 检查 database.py 是否被引用**

```bash
rg "database" src/api/main.py
rg "from.*database" src/
```

- [ ] **Step 2: 删除 database.py**
- [ ] **Step 3: 检查 projects/page.tsx 和 new-project/page.tsx 功能重复**
- [ ] **Step 4: 合并或删除重复页面**
- [ ] **Step 5: 提交删除**

---

### P1-3: 修复竞态条件和内存泄漏

**目标:** 添加 LRU 缓存，复用 HTTP sessions

**Files:**
- Modify: `src/core/model_manager.py`
- Modify: `src/core/memory_manager.py`

- [ ] **Step 1: 检查 model_manager 的客户端创建**

```python
# 当前问题: 每次调用创建新 session
# 修复: 使用 LRU 缓存 + 单例 session
```

- [ ] **Step 2: 在 model_manager.py 添加 LRU 缓存**
- [ ] **Step 3: 在 memory_manager.py 检查内存泄漏**
- [ ] **Step 4: 测试并发请求**

---

### P1-4: 添加前端 Zod 验证

**目标:** 在 lib/api.ts 添加 Zod schemas 验证响应

**Files:**
- Modify: `web/src/lib/api.ts`
- Create: `web/src/lib/schemas.ts`

- [ ] **Step 1: 安装 zod (检查是否已安装)**

```bash
rg "zod" web/package.json
```

- [ ] **Step 2: 创建 web/src/lib/schemas.ts 定义所有 API response schemas**
- [ ] **Step 3: 修改 api.ts 使用 zod 验证**
- [ ] **Step 4: 测试 API 调用**

---

### P1-5: 集中配置管理

**目标:** 创建 src/config.py 统一管理配置

**Files:**
- Create: `src/config.py`
- Modify: `src/api/main.py` (引用 config)

- [ ] **Step 1: 提取 main.py 中的配置常量**

```python
# 当前: 散落在各处
# 修复: 集中在 config.py
```

- [ ] **Step 2: 创建 src/config.py**
- [ ] **Step 3: 修改 main.py 引用 config**
- [ ] **Step 4: 验证运行正常**

---

### P2-1: 拆分 API routers

**目标:** 将 main.py (6161行) 拆分为多个 router

**Files:**
- Create: `src/api/routers/__init__.py`
- Create: `src/api/routers/auth.py`
- Create: `src/api/routers/projects.py`
- Create: `src/api/routers/chapters.py`
- Create: `src/api/routers/agents.py`
- Modify: `src/api/main.py` (引用 routers)

- [ ] **Step 1: 分析 main.py 的路由结构**

```bash
rg "^@app\." src/api/main.py | head -20
```

- [ ] **Step 2: 创建 routers 目录结构**
- [ ] **Step 3: 拆分 auth 相关端点到 routers/auth.py**
- [ ] **Step 4: 拆分 projects 相关端点到 routers/projects.py**
- [ ] **Step 5: 拆分 chapters 相关端点到 routers/chapters.py**
- [ ] **Step 6: 拆分 agents 相关端点到 routers/agents.py**
- [ ] **Step 7: 修改 main.py 汇总所有 routers**
- [ ] **Step 8: 测试所有端点**

---

### P2-2: 添加请求限流

**目标:** 使用 slowapi 添加全局限流

**Files:**
- Modify: `src/api/main.py`
- Create: `src/core/rate_limiter.py`

- [ ] **Step 1: 检查 slowapi 是否已安装**

```bash
rg "slowapi" requirements.txt
```

- [ ] **Step 2: 创建 rate_limiter.py**
- [ ] **Step 3: 添加限流中间件**
- [ ] **Step 4: 测试限流**

---

### P2-3: Prompt 优化 (可选)

**目标:** 添加 few-shot 示例，改进 JSON 输出

**Files:**
- Modify: `prompts/笔墨-主笔作家.md`
- Modify: `src/agents/bimo_agent.py`

- [ ] **Step 1: 检查 prompts 目录结构**
- [ ] **Step 2: 添加 few-shot 示例**
- [ ] **Step 3: 测试输出质量**

---

## 执行顺序

1. P1-5 (配置集中) - 基础工作
2. P1-4 (Zod) - 为其他重构提供类型安全
3. P1-1 (拆分 workspace) - 大工作，先做
4. P1-2 (清理死代码) - 简单清理
5. P1-3 (竞态/内存) - 后端优化
6. P2-1 (拆分 API) - 后端重构
7. P2-2 (限流) - 后端优化
8. P2-3 (可选) - 最后的优化