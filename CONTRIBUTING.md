# 贡献指南（Contributing）

感谢你考虑为 OpenNovel 做贡献！

## 开发环境

```bash
# 后端（Python 3.10+）
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# 前端（Node 20+）
cd web && npm install

# 一键启动（Windows）
start.bat          # 开发模式（后端 8003 + 前端 3001）
```

## 分支与提交

- 默认开发分支为 `main`（请勿向 `v1.59-full` 等历史分支提交）。
- 提交信息用中文或英文均可，建议 `<type>: <简述>`，如 `fix: 修复定时任务 outputs 未初始化`。
- 提交前请确保：
  - 后端：`python -m compileall -q src/`
  - 前端：`cd web && npx tsc --noEmit && npm run lint`
  - 测试：`python -m pytest tests/ -m "not slow"`

## 代码约定

- 路由按域拆分放在 `src/api/routers/`，新增端点遵循既有结构。
- 前端统一通过 `src/lib/apiBase.ts` 的 `API_BASE` 访问后端，禁止在组件中硬编码 `localhost:8003`。
- 模型密钥一律走环境变量占位（`${XXX}`），不得写入任何提交文件。

## 行为准则

请阅读并遵守 [CODE_OF_CONDUCT.md](./CODE_OF_CONDUCT.md)。
