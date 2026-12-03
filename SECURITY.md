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
- 登录接口目前未启用速率限制（限流器已定义但未挂载），外网暴露时建议在前置代理层添加。
- 首个注册账号自动成为管理员（空库引导）；之后默认邀请制，请及时生成邀请码或按需切换 `REGISTRATION_MODE`。部署到公网前请确认注册模式
