# 安全策略（Security Policy）

OpenNovel 是一个本地优先（local-first）的小说创作工具，模型密钥仅保存在你本机：

- `config/agent-config.json`（已被 `.gitignore` 忽略，不入库）
- 项目根 `.env` 或 `~/.opennovel/.env`
- 浏览器 `localStorage` 仅保存登录 token，不保存密钥

## 报告安全漏洞

请勿在公开 Issue 中披露漏洞。请通过以下方式私信维护者：

- GitHub Security Advisories（首选）
- 或直接联系项目维护者（见 README）

## 密钥存储建议

OpenNovel 是单机/自托管应用，但**单机 ≠ 无需保护密钥**：项目目录常位于网盘同步目录下，
明文密钥会被无感上传云端；历史上也出现过误提交进 Git 的事故。

推荐把 API Key 存进操作系统密钥环，配置文件只留引用：

```bash
python scripts/migrate_keys_to_keyring.py --yes      # 迁移已有明文
python scripts/migrate_keys_to_keyring.py --set deepseek=sk-new...   # 轮换后更新
```

| 存储方式 | 网盘同步 | 误提交 | 备份外传 |
|---|---|---|---|
| 明文配置文件 | 高风险 | 高风险 | 高风险 |
| 环境变量 / `.env` | 安全 | 安全 | 高风险 |
| 系统密钥环（推荐） | 安全 | 安全 | 安全 |

- 后端：`WinVaultKeyring`（Windows 凭据管理器，DPAPI）/ Keychain（macOS）/ SecretService（Linux）
- 密钥环不可用时自动降级到环境变量或明文，**不会阻断启动**
- 可用 `OPENNOVEL_KEYRING=0` 完全关闭
- 注意：密钥环防的是"文件泄露"，无法防御已获得本机用户权限的恶意程序

## 已知安全边界

- 默认配置下服务仅监听 `127.0.0.1`（本机）。如需局域网/公网访问，请务必：
  1. 把 `OPENNOVEL_CORS_ORIGINS` 设为可信任来源；
  2. 在反向代理（Nginx 等）上启用 HTTPS 与鉴权；
  3. 不要直接将 8003 端口暴露到公网。
- 接口限流默认由 `RequestLogMiddleware` 挂载（`OPENNOVEL_RATE_LIMIT_ENABLED`，全局默认 120/min/用户或 IP）。
  登录 `/auth/login`、注册 `/auth/register`、令牌刷新 `/auth/refresh` 使用**独立 `auth` 命名空间 + 更严额度**
  （`OPENNOVEL_AUTH_RATE_LIMIT_PER_MINUTE`，默认 10/min/IP），防止爆破密码挤占全局额度。
  两类桶计数相互隔离，命中时返回 429 并带 `Retry-After` / `X-RateLimit-*` 头。
- 只有确认请求一定经过可信反向代理时才设 `OPENNOVEL_TRUST_PROXY=1`；否则客户端可伪造
  `X-Forwarded-For` 绕过匿名限流。默认只认真实 TCP 对端。
- 首个注册账号自动成为管理员（空库引导）；之后默认邀请制，请及时生成邀请码或按需切换 `REGISTRATION_MODE`。
  部署到公网前请确认注册模式（`GET /auth/registration-mode` 可查当前状态）。

## 公网部署安全基线（对外服务前逐项确认）

| 项 | 要求 | 相关配置 |
|---|---|---|
| 传输加密 | 前置 Nginx/Caddy 启用 HTTPS，禁止明文 HTTP 对外 | 反代层 |
| 端口暴露 | 只开放 443/80，后端 8003 仅本机或内网可达 | `API_HOST=127.0.0.1` |
| 跨域 | 白名单填真实域名，不用 `*` | `OPENNOVEL_CORS_ORIGINS` |
| 注册 | 保持 `invite` 或 `closed`；`open` 需配套限流与审核 | `REGISTRATION_MODE` |
| 限流 | 开启全局与认证限流，按需调低 auth 额度 | `OPENNOVEL_RATE_LIMIT_ENABLED=1` |
| 代理头 | 仅在可信反代后开启 | `OPENNOVEL_TRUST_PROXY` |
| 密钥 | 放系统密钥环或 Docker secrets，不落明文进仓库/备份 | 见上节 |
| 备份 | 开启每日备份并定期做恢复演练 | `BACKUP_ENABLED=1`、`scripts/restore.py` |
| 可观测 | 收集 `/metrics`，异常凭 `X-Trace-Id` 检索日志 | `docs/OBSERVABILITY.md` |

> 说明：本项目是**自托管软件**，镜像与代码不含任何用户数据。若你以自己的名义对外提供在线服务，
> 还需自行满足所在地对生成式 AI 服务的合规要求（用户协议、隐私政策、内容安全、备案/登记等），
> 这属于运营方责任，不在本仓库代码范围内。参见 `docs/LEGAL_TEMPLATES.md`。
