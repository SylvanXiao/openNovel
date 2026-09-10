---
name: "provider-onboarding"
description: "Playbook to onboard a new LLM/media provider into OpenNovel (credentials, router recognition, role mapping, media API wrapping, endpoints, tests). Invoke when adding a model vendor or its image/video/LLM API."
---

# Model Provider Onboarding（通用接入套路）

把一个新的模型/媒体服务商（LLM 或 图像/视频生成）接入 OpenNovel 的可复用流程。
本会话在 Agnes（`agnes-3.0-flash` LLM + `agnes-image/video-2.5-flash`）上完整走过一遍，
本 skill 把它沉淀为「换谁都能照做」的清单 + 坑位记录。参考已存在的两个实例：
`.trae/skills/agnes-image/`、`.trae/skills/agnes-video/`。

> 原则：**永远不改现有调用链**。新增平行凭证 + 服务 + 端点；旧模型继续可用，
> 新模型缺 key 时会自动跳过并回退——这是期望的安全行为，不是 bug。

**可复制模板**（Step 5/6/7 直接照抄改占位符）：`templates/` 目录
- `media_generator.template.py` — 媒体服务骨架（同步图像 + 异步视频建任务/轮询 + 可注入 session）
- `endpoints.template.py` — FastAPI 端点块（400 未配置 / 502 上游 / poll_path）
- `media_tests.template.py` — fake-session 测试骨架（happy / 上游错 / 缺 key）

## 何时使用
- 为 7 个 Agent 角色中的某个换/新增 LLM
- 把某个厂商的图像 / 视频 / 其它生成 API 包进项目
- 用户说「接入 X 模型/厂商」「把 Y 换成 Z」「加一下 X 的出图/出视频能力」

## Step 0 — 先探明（缺啥问啥，别猜）
编码前向用户确认（不确定就问，别瞎编端点/密钥）：
- 协议：OpenAI 兼容（`/chat/completions`，`Authorization: Bearer`）还是 Anthropic（`/messages`，`x-api-key`）
- `base_url`、精确 `model_name`
- key 来源：哪个环境变量？是否已存在？
- 是否要代理（国内访问海外 API 常需 `HTTP_PROXY`；国内直连的服务不要）
- 上下文窗口 / 最大输出
- 媒体类：生成端点、同步还是异步任务、响应结构、约束（尺寸/数量/mode）

## Step 1 — 凭证 `config/agent-config.json`
往 `model_credentials` 加一条：
```json
{
  "provider": "openai",
  "model_name": "<exact-model>",
  "api_key": "${ENV_VAR}",
  "base_url": "https://.../v1",
  "proxy": "${HTTP_PROXY}",
  "status": "active"
}
```
- `api_key` 一律用 `${ENV_VAR}` 占位符，**绝不写死密钥**。
- 直连时省略 `proxy` 或留空。
- 替换旧厂商时：旧的改 `status: "inactive"` 而不是删除（可一键回滚）。
- 路由只加载「解析后 api_key 非空」的凭证；空 key 的模型自动不注册，角色回退到下一个候选。

## Step 2 — `.env`
- 新增 `ENV_VAR=`（空占位）+ 中文注释（用途、哪里领 key、要不要代理）。
- 确认 `.env` 被 git 忽略：`git check-ignore .env`。
- 启动入口（`src/api/main.py`、`src/cli/main.py`）已 `load_dotenv`，早于任何配置读取——若没有则补上（路径要上溯到**项目根**，注意 `src/` 下上溯层级）。

## Step 3 — 教会路由 `src/core/model_router.py`
在 **4 个**推断方法里都加「家族」识别（顺序是关键坑位）：
- `_infer_capabilities`（如 creative/writing/vision）
- `_infer_complexity`
- `_infer_cost_tier`
- `_infer_context_window`

**坑：子串顺序。** `agnes-3.0-flash` 里含 "flash"，会被通用规则判成 SIMPLE。
务必把「特定家族」判断放在「通用 token（flash/turbo/haiku）」**之前**：
```python
if "agnes" in name_lower:
    return TaskComplexity.COMPLEX   # 必须先于 "flash" 分支
```

## Step 4 — 角色映射
改 `role_model_mapping.<角色>` 为新模型。已确认接线：各 Agent（如
`src/agents/bimo_agent.py:112`）读 `model_manager.role_model_map.get("笔墨", ...)` 写进
AgentConfig。改映射 = 换该角色实际用的模型。

## Step 5 —（有生成 API 才做）封装媒体 【模板: templates/media_generator.template.py】
新建 `src/core/media_generator.py`（或聚焦的服务），严格照厂商文档：
- 一个类：`__init__` 读 `ENV_VAR` + base_url；`session` 可注入（供测试 mock）。
- 同步媒体（图像）：构造精确端点/请求体，返回解析结果；非 200 抛 `MediaError`。
- 异步媒体（视频）：**建任务 + 轮询**两个方法，绝不在请求里阻塞等视频；返回 `task_id`，
  另设状态端点轮询。
- 响应结构做防御式解析（`video_id` 可能在顶层或嵌套）。
- `_root()` 助手：去掉 base_url 末尾的 `/v1`，好让非 `/v1` 路径（如 `GET /agnesapi`）落在网关根。
- 在 `src/core/__init__.py` 导出该类 + 错误类型。

## Step 6 — 暴露端点 `src/api/main.py` 【模板: templates/endpoints.template.py】
每个能力加 FastAPI 路由（统一挂在 `/projects/{project_id}/...`，做格式校验 + 鉴权）：
- 未配置 key → HTTP 400（明确文案）
- 上游失败（`MediaError`）→ HTTP 502
- 异步任务 → 返回 `task_id` + 客户端轮询用的 `poll_path`
- 请求 Pydantic 模型照抄厂商参数 + 约束（数量上限、必填项、mode 规则）。

## Step 7 — 测试 `tests/test_*.py`（不打真实网络）【模板: templates/media_tests.template.py】
用 fake session mock aiohttp 传输层：
```python
class FakeSession:
    def post(self, url, json=None, headers=None): ...   # 返回 async ctx -> resp(.status, .json())
    def get(self, url, headers=None): ...
```
覆盖：各能力 happy path、参数约束（数量/必填）、上游非 200、**缺 key** 路径
（缺 key 用例用 `monkeypatch.delenv("ENV_VAR")`，避免环境里已有的 key 干扰断言）。

## Step 8 — 验证
1. `python -c "import src.api.main"` 导入干净、路由已注册。
2. `ModelRouter(...).select_model(role="<角色>")` 命中新模型；被停用的旧模型不在 `router.models`。
3. 离线测试全绿。
4. 若环境里有真 key，做一次**真实端到端**（图像是强信号；视频可能 `503 queue_full` 属上游临时限流，非你的 bug）。
5. `git check-ignore .env` 再确认密钥没进仓库。

## Step 9 — 提交
按阶段一个 conventional commit。信息模板：
`feat: <厂商> <模型> (as <角色>) + built-in <媒体> generation`，
正文列：config 变更、路由识别、媒体服务+端点、.env(gitignored)、测试。

## 坑位日志（本会话踩过）
- **子串顺序**：家族 token 要在 flash/turbo/haiku 之前判断。
- **生成器塞不进 dict**：流式必须用 `StreamingResponse` 直出；媒体则用「建任务+轮询」而非流式。
- **代理 vs 直连**：国内网关多不需要代理；海外才要 `HTTP_PROXY`。测试打本机 8003 时设 `NO_PROXY=localhost,127.0.0.1`，否则系统代理会劫持 127.0.0.1。
- **百度同步盘**：前端若接 UI，`next.config.ts` 会触发 SWC `errno -4094`，坚持用 `.mjs`。
- **别删旧厂商**：改 `status:"inactive"`，留回滚余地。
- **load_dotenv 路径**：`src/` 下上溯到项目根，层级数容易写错（`src/api` 要上溯 3 层、`src/cli` 上溯 3 层），写错会静默读不到 `.env`。

## 快速清单
- [ ] 探明：协议 / base_url / model / key 环境变量 / 是否代理
- [ ] agent-config.json 增凭证（替换则旧者置 inactive）
- [ ] .env 增占位 + 确认 gitignore
- [ ] router 4 个 infer 方法，家族先于通用 token
- [ ] role_model_mapping 指到新模型
- [ ]（媒体）media_generator + `__init__` 导出
- [ ]（媒体）端点：400 未配置 / 502 上游 / 异步 poll_path
- [ ] fake-session 测试，含 monkeypatch 缺 key
- [ ] 验证导入 + 路由 + 选择 + 离线测试
- [ ] 有 key 则真跑一次端到端
- [ ] 按阶段提交
