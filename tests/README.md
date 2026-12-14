# OpenNovel 测试目录

## 测试分类

| 类别 | 文件示例 | 是否默认 CI 运行 | 说明 |
|---|---|---|---|
| 单元 / 集成 | `test_auth.py`、`test_request_context.py`、`test_trace_context.py` | ✅ | 不依赖外部服务，使用临时 `data/` 与 `projects/` |
| 进程内端到端 | `test_e2e_smoke.py` | ✅ | `TestClient` 驱动完整 API 栈：注册 → 项目 → 章节 → 导出 → 模型列表 |
| 实时脚本（live） | `test_api.py`、`test_new_apis.py`、`test_connection.py` | ❌ 默认跳过 | 需要**已启动的后端**或外部模型 API；统一用 `live` marker 收口 |
| 手动探测脚本 | `test_models.py`、`test_full_flow.py` | ❌ 无 pytest 用例 | 直接 `python tests/xxx.py` 运行；前者需 `IFLOW_API_KEY` |

`live` 用例由 `conftest.py` 自动跳过，除非显式设置 `OPENNOVEL_LIVE_TESTS=1`。

## 运行测试

```bash
# 默认（CI 同款）
python -m pytest tests/ -m "not slow and not live" -q

# 含慢用例
python -m pytest tests/ -m "not live" -q

# 实时端到端：先启动后端，再执行
python -m uvicorn src.api.main:app --host 127.0.0.1 --port 8003
OPENNOVEL_LIVE_TESTS=1 python -m pytest tests/ -m "live and not slow" -q

# 前端
cd web && npm run build
```

默认 CI 已移除历史 `--ignore` 参数，所有测试文件都会被收集，实时用例由 `live` marker 默认跳过；新增的进程内冒烟测试必跑。GitHub Actions 另提供 `backend-live` job：在 Actions 页点 **Run workflow** 即可启动后端、种测试账号并跑 live 用例。

## 覆盖范围

- 后端认证（register / login / 多租户归属）
- 项目 API（CRUD）
- 章节 API（读写 / 审核 / 导出）
- 请求级状态隔离与工作流持久化（`test_request_context.py`）
- trace_id 生成、透传、日志注入与并发隔离（`test_trace_context.py`）
- 性能指标与限流（`test_observability_backup_rate_limit.py`）
