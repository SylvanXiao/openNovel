# 安全策略（Security Policy）

OpenNovel 是一个本地优先（local-first）的小说创作工具，模型密钥仅保存在你本机：

- `config/agent-config.json`（已被 `.gitignore` 忽略，不入库）
- 项目根 `.env` 或 `~/.opennovel/.env`
- 浏览器 `localStorage` 仅保存登录 token，不保存密钥

## 报告安全漏洞

请勿在公开 Issue 中披露漏洞。请通过以下方式私信维护者：

- GitHub Security Advisories（首选）
- 或直接联系项目维护者（见 README）

## 已知安全边界

- 默认配置下服务仅监听 `127.0.0.1`（本机）。如需局域网/公网访问，请务必：
  1. 把 `OPENNOVEL_CORS_ORIGINS` 设为可信任来源；
  2. 在反向代理（Nginx 等）上启用 HTTPS 与鉴权；
  3. 不要直接将 8003 端口暴露到公网。
- 登录接口目前未启用速率限制（限流器已定义但未挂载），外网暴露时建议在前置代理层添加。
- 演示账号 `demo / demo123456` 仅供本地体验，部署到非本机环境请删除该账号。
