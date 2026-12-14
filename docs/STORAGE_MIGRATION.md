# 存储现状、迁移路径与已知限制

## 1. 结论

OpenNovel 目前是**混合存储**：身份/权限/账本走 SQLite（可通过 `OPENNOVEL_DB_URL` 切 PostgreSQL），**创作业务数据仍以项目目录下的 JSON/Markdown 文件为准**。

这在小团队单机场景是优势（可 git 管理、可直接改文件、无需迁移脚本），但一旦进入多 worker / 多副本，就会碰到文件一致性与清理问题。本文给出明确的迁移触发线与步骤，不把"以后再说"留在口头。

---

## 2. 现状盘点

| 数据 | 当前落点 | 代码入口 |
|---|---|---|
| 用户、token、项目归属、邀请码 | SQLite / PostgreSQL | `src/core/user_store.py` |
| 模型调用账本、限额、限流桶 | SQLite / PostgreSQL | `src/core/model_gateway.py`、`distributed_rate_limit.py` |
| 项目配置、章节正文、伏笔、真相快照 | `projects/<id>/**/*.json` + `*.md` | `ProjectManager` / `MemoryManager` / `TrackingManager` |
| 工作流阶段状态 | `data/workflow_state/workflow_*.json` | `src/core/workflow_engine.py` |
| 进程内热缓存 | `OrderedDict`（上限 50） + 请求级 LRU | `workflow_engine` / `request_cache.py` |

**权威数据源原则**：工作流状态以磁盘文件为准，内存 LRU 只是缓存；淘汰前先落盘，读取时磁盘覆盖内存。这条约束在 PR #1 修复后成立，迁移时必须保留。

---

## 3. 已修复的限制

| # | 原限制 | 现状 | 实现 |
|---|---|---|---|
| L1 | 状态历史无裁剪 | ✅ 已修：`phase_history` 只保留最近 100 条 | `MAX_PHASE_HISTORY` + `_trim_history()`，读/写路径都裁剪 |
| L2 | 状态文件无清理 | ✅ 已修：项目**永久删除**时同步清理状态文件与热缓存；软删（回收站）不动 | `purge_project_state()`，由 `ProjectManager.permanent_delete_project()` 调用 |
| L3 | 无跨进程文件锁 | ✅ 已修：状态文件读写共用跨进程排他锁 | `src/core/cross_process_lock.py`（POSIX `flock` / Windows `msvcrt`，可重入） |
| L3 残留 | 读-改-写整段未隔离（丢失更新） | ✅ 已修：阶段一完成，状态写入迁到 DB 写事务 + 版本校验，读源切 DB | `src/core/workflow_state_store.py`、`src/core/db.py::transaction` |

> **L3 已彻底消除**：阶段一落地后，所有状态变更走「DB 写事务（SQLite `BEGIN IMMEDIATE` / PG `SELECT … FOR UPDATE`）→ 读最新版本 → 应用增量操作 → 版本校验写回」，同一 key 的读-改-写在数据库层串行；文件降级路径也把整段读-改-写包进跨进程锁。验收红线已固化为多进程测试：两个 worker 各写 N 次，`phase_history` 条数精确等于 2N、无丢失更新（见 `tests/test_workflow_state_db.py`）。文件保留为回滚快照与迁移引导源。

---

## 4. JSON → DB 迁移路径

### 阶段一：把工作流状态搬进 DB（✅ 已完成）

**落地状态**：DB 为权威读源，文件保留双写作为回滚快照；所有写走写事务 + 版本校验，L3 丢失更新已消除。

**回滚开关**：`OPENNOVEL_WORKFLOW_STATE_DB=0` 关闭 DB 读源，退回纯文件模式（降级路径同样用整段跨进程锁，不丢更新）。

目标表（实际表在文档基础上增加 `version` 列做乐观锁二次校验）：

```sql
CREATE TABLE IF NOT EXISTS workflow_states (
  state_key     TEXT PRIMARY KEY,        -- 现有 _state_key()：project:<id> / user:<uid>
  current_phase TEXT NOT NULL,
  phase_locked  INTEGER NOT NULL DEFAULT 0,
  phase_history TEXT NOT NULL,           -- JSON 数组，保持现有结构
  user_confirmations TEXT NOT NULL,      -- JSON 对象
  version       INTEGER NOT NULL DEFAULT 1, -- 乐观锁版本，每次写 +1
  updated_at    TEXT NOT NULL
);
```

实际落地（在红线「双写 → 校验 → 切读 → 停写」框架内的取舍）：

1. **双写**：每次写同时落 DB 与 JSON 文件；文件是完整可读的回滚快照。
2. **切读**：`_load_state_from_disk()` 先查 DB，miss 回退文件；DB 无行但文件有历史时，首次写经 `_bootstrap_db_from_file()` 把存量灌入 DB（迁移不丢历史）。
3. **写事务隔离**：`workflow_state_store.mutate()` 用 `db.transaction()` 把「读最新 → 应用增量 → 写回」包成一个写事务；SQLite `BEGIN IMMEDIATE` 让并发写串行，PG 用 `SELECT … FOR UPDATE` 锁行，`version` 作二次校验。自保存容器（`_PersistentList` / `_PersistentDict`）发送的是**增量操作**而非整段覆盖，这是不丢更新的关键。
4. **文件未停写**：与原本「稳定两个版本后删除写路径」不同，这里**有意保留文件双写**——它同时是回滚开关的落点和迁移引导源，代价是每写多一次本地原子写，收益是可随时无损回滚。

**验收（已固化）**：`tests/test_workflow_state_db.py` 用 spawn 多进程模拟真实多 worker，两个进程各写 N 次后断言：
- `phase_history` 条数精确等于 `2N`（零丢失更新）；
- `version` 等于成功写入次数；
- 经 `WorkflowEngine.phase_history.append()` 的端到端路径同样成立；
- DB 关闭时文件降级路径也不丢更新；
- 存量文件能正确引导进 DB。

### 阶段二：伏笔账本 / 真相快照入库

目标表（沿用 `docs/数据库设计.md` 的命名风格，但字段类型按方言兼容重写）：

```sql
CREATE TABLE foreshadows (
  id           TEXT PRIMARY KEY,
  project_id   TEXT NOT NULL,
  description  TEXT NOT NULL,
  state        TEXT NOT NULL,          -- planted / resolved
  chapter_ref  TEXT,
  created_at   TEXT NOT NULL,
  updated_at   TEXT NOT NULL
);

CREATE TABLE truth_snapshots (
  id          TEXT PRIMARY KEY,
  project_id  TEXT NOT NULL,
  chapter_no  INTEGER NOT NULL,
  content     TEXT NOT NULL,
  created_at  TEXT NOT NULL,
  UNIQUE (project_id, chapter_no)
);
```

关键约束：`snapshot` 与 `foreshadows` 必须在**同一事务**写入，否则回滚章节后会出现"真相回退但伏笔没回退"的脏状态（PR #1 已修过文件版对应的 bug，DB 版不能重犯）。

### 阶段三：章节正文 / 设定文件

最后迁移，收益最低、风险最高：Markdown 文件目前既是产物又是用户可直接编辑的输入，入库后要保留导出为文件的通道。建议先提供"可选 DB 存储"开关，而不是一刀切。

---

## 5. 迁移红线

- 每个阶段都必须**双写 → 校验 → 切读 → 停写**，不允许一步替换。
- 保留回滚开关（环境变量），回滚后文件仍是完整可读的状态。
- 数据库不可用时按现有策略**降级告警但不阻断创作主流程**；不要引入"DB 挂了整站 500"。
- 迁移脚本必须幂等，重复执行不产生重复行。
