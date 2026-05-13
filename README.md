# OpenNovel (AI小说家)

> AI驱动的小说创作助手，让每个人都能成为小说家

## 项目简介

OpenNovel 是一个基于多AI模型协同的小说创作Agent，通过模拟专业创作团队的协作模式，帮助用户从零开始完成一部完整的小说作品。

## 核心特性

### 引导式工作流系统
- **7阶段创作流程**：构思 → 书名 → 世界观 → 角色 → 大纲 → 写作 → 审核
- **进度条可视化**：实时显示创作进度，已完成阶段可回顾
- **一键确认**：每阶段只需确认或提出修改意见，系统自动推进
- **自由对话解锁**：完成全部阶段后解锁@团队成员自由对话功能

### 多Agent协作
- **专业团队模拟**：7人核心创作团队 + 4人推广运营团队
- **多模型支持**：GPT、DeepSeek等
- **智能对话**：@团队成员 可直接与特定Agent对话

### 创作功能
- **资源管理**：角色档案、世界观设定、创作资料一键查看
- **附件上传**：支持上传参考文档
- **多格式输出**：Markdown、TXT、EPUB、PDF

## 创作团队

### 核心创作团队

| 角色 | 职责 | 阶段 |
|------|------|------|
| 流光 | 创作协调者 - 接收指令、协调团队 | 构思 |
| 世建 | 世界观架构师 - 设定背景、规则、势力 | 世界观 |
| 情策 | 剧情策划师 - 规划情节走向、伏笔、高潮 | 大纲 |
| 人设 | 角色设计师 - 塑造人物、关系、成长弧线 | 角色 |
| 笔墨 | 主笔作家 - 实际撰写正文 | 写作 |
| 校审 | 编辑校对 - 审核质量、修正问题 | 审核 |
| 科渊 | 科学顾问 - 硬核设定、技术可行性 | 咨询 |
| 史料 | 历史顾问 - 时代细节、文化背景 | 咨询 |

## 技术栈

- **后端**：Python + FastAPI
- **前端**：Next.js + React + TypeScript + Tailwind CSS
- **AI模型**：OpenAI GPT / DeepSeek

## 快速开始

```bash
# 1. 安装后端依赖
pip install -r requirements.txt

# 2. 配置API密钥
copy .env.example .env
# 编辑 .env 填入您的API密钥
OPENAI_API_KEY=sk-your-key

# 3. 启动后端 (端口8003)
python -m uvicorn src.api.main:app --reload --host 127.0.0.1 --port 8003

# 4. 启动前端
cd web && npm install && npm run dev
```

访问 http://localhost:3000 开始使用。

## API端点

| 端点 | 方法 | 说明 |
|------|------|------|
| `/health` | GET | 健康检查 |
| `/auth/login` | POST | 用户登录 |
| `/auth/register` | POST | 用户注册 |
| `/projects` | GET/POST | 项目列表/创建 |
| `/projects/{id}/chapters` | GET | 章节列表 |
| `/projects/{id}/chat` | POST | AI对话 |
| `/projects/{id}/export` | POST | 导出书籍 |
| `/projects/{id}/audit` | POST | 审核章节 |

## 运行测试

```bash
# 后端测试
python tests/test_api.py

# 前端构建检查
cd web && npm run build
```

## 版本信息

- 版本：v1.2
- 更新日期：2026-04-27

---

© 2026 OpenNovel