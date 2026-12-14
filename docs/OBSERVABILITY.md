# OpenNovel 可观测性：trace_id 与指标

## 1. 结论

当前版本用**两条互补链路**定位问题，均不引入运行时强制依赖：

| 信号 | 入口 | 用途 | 实现 |
|---|---|---|---|
| 指标 | `GET /metrics` | 看趋势：QPS、错误率、慢请求、任务队列、模型花费 | Prometheus exposition（`src/core/metrics.py`） |
| 链路 | 响应头 `X-Trace-Id` + 日志 `trace_id` | 定位单次请求：用户报错 → 日志 → 下游调用 | W3C Trace Context（`src/core/trace_context.py`） |

---

## 2. 开源选型判定（开源优先原则）

| 候选 | 判定 | 理由 |
|---|---|---|
| W3C Trace Context 规范 | **采用** | 开放标准，`traceparent` 可被 OTel / Jaeger / Zipkin 直接识别；格式校验逻辑已实现并单测 |
| OpenTelemetry Python SDK | **只参考** | 参考其「ContextVar 传播 + Filter 注入日志」语义；当前只需请求↔日志关联，不需要 span 树与 exporter，引入 `opentelemetry-api/sdk` + FastAPI instrumentation 至少增加 4 个依赖，CI/Docker 成本大于收益 |
| Prometheus exposition | **采用** | 项目已内置，零依赖，格式通用 |

若后续要接入分布式追踪后端，可保留 `X-Trace-Id` 与 `traceparent` 契约，把 `TraceContextMiddleware` 换成 `FastAPIInstrumentor`，前端与日志侧无需改动。

---

## 3. 数据流

```text
入站请求（traceparent / X-Trace-Id）
        │
        ▼
TraceContextMiddleware（最外层）
   ├─ 复用合法 trace_id，否则新建 32-hex
   ├─ 生成新 span_id（不复用上游 span-id）
   ├─ ContextVar 绑定 → 全部日志自动带 trace_id
   └─ 响应头回写 X-Trace-Id + traceparent
        │
        ▼
CORS → AuthMiddleware → RequestLogMiddleware → 业务路由
        │
        ├─ 限流 / 401 / 未处理异常：同样带 trace_id
        └─ finally 逆序 reset，避免后台任务串台
```

**为什么中间件放在最外层？** 如果放在认证之后，401 和限流分支就没有 trace_id，恰恰是用户最需要报障的场景。

---

## 4. 使用方式

```bash
# 1) 不带 trace 头：服务端生成
curl -i http://127.0.0.1:8003/health
# X-Trace-Id: 4bf92f3577b34da6a3ce929d0e0e4736
# traceparent: 00-4bf92f...-a1b2c3d4e5f60718-01

# 2) 透传上游链路（格式非法会被忽略并新建）
curl -H 'traceparent: 00-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-01' \
     http://127.0.0.1:8003/health

# 3) 只传简短 ID 也可以
curl -H 'X-Trace-Id: abcdef0123456789abcdef0123456789' http://127.0.0.1:8003/health
```

日志格式（请求外显示为 `-`）：

```text
2026-12-14 15:48:04 | INFO    | 4bf92f3577b34da6a3ce929d0e0e4736 | src.api.main | GET /health -> 200 (3ms)
```

前端 catch 到 5xx 时可直接把响应头里的 `X-Trace-Id` 展示给用户；运维按该 ID 检索日志即可串起整条请求。

---

## 5. 边界与后续

- 目前是**单进程内关联**，不落 span 存储，没有 Jaeger/OTLP exporter。
- `trace_context.current_traceparent()` 已提供出站透传能力，但 AI 模型调用尚未接入；接入时把返回值放进 HTTP header 即可。
- 请求外的定时任务（APScheduler/job_queue worker）没有入站请求头，日志 `trace_id` 为 `-`；如需追踪后台任务，应在任务入口显式 `bind()` 一个合成 header。

相关测试：`tests/test_trace_context.py`（格式校验、透传、隔离、日志注入、401 分支）、`tests/test_e2e_smoke.py`（主链路响应头）。
