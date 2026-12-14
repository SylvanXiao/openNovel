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

> **L3 的边界要讲清楚**：文件锁保证「单次读/写不交错、不读到半截文件」，但跨请求的**读-改-写整段事务**仍未隔离——两个 worker 可能各自读到旧状态后依次写回，后者覆盖前者。要彻底消除丢失更新，仍需第 4 节阶段一（DB 行锁 / 乐观锁）。锁超时只跳过本次持久化，不阻断创作主流程。

---

## 4. JSON → DB 迁移路径

### 阶段一：把工作流状态搬进 DB（解决 L3 残留的整段事务隔离，优先级最高）

目标表：

```sql
CREATE TABLE IF NOT EXISTS workflow_states (
  state_key     TEXT PRIMARY KEY,        -- 现有 _state_key()：project:<id> / user:<uid>
  current_phase TEXT NOT NULL,
  phase_locked  INTEGER NOT NULL DEFAULT 0,
  phase_history TEXT NOT NULL,           -- JSON 数组，保持现有结构
  user_confirmations TEXT NOT NULL,      -- JSON 对象
  updated_at    TEXT NOT NULL
);
```

迁移顺序：

1. **双写**：`_persist_state()` 同时写文件与 `workflow_states` 表，文件仍为读源。
2. **校验**：后台任务逐 key 比对两边 `updated_at` / 摘要，差异告警；跑满一个发布周期。
3. **切换读源**：`_load_state_from_disk()` 改为先查 DB， miss 时回退文件；`ON CONFLICT DO UPDATE` 用 `updated_at` 做乐观锁。
4. **只读文件**：保留文件作为回滚快照，不再写入；确认稳定两个版本后删除写路径。

**验收**：两个 worker 并发修改同一 `state_key`，阶段历史条数 == 请求数，无丢失更新。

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
