# OpenNovel API 设计文档

## 1. API 概述

OpenNovel 提供两类 API：
- **内部 API**：Agent 内部模块间通信
- **外部 API**：用户交互接口

---

## 2. 核心 API 接口

### 2.1 项目管理 API

#### 创建项目

\\\
POST /api/v1/projects

Request:
{
  \"genre\": \"科幻\",
  \"style\": \"硬核科幻+轻松幽默\",
  \"target_words\": 500000,
  \"target_readers\": \"男频\",
  \"creation_mode\": \"inspiration\",
  \"core_inspiration\": \"现代人穿越到1966年附身世界第一台AI机器人\"
}

Response:
{
  \"project_id\": \"proj_001\",
  \"status\": \"initialized\",
  \"next_step\": \"book_name_confirmation\"
}
\\\

#### 获取项目信息

\\\
GET /api/v1/projects/{project_id}

Response:
{
  \"project_id\": \"proj_001\",
  \"project_name\": \"硅基远行者\",
  \"status\": \"writing\",
  \"progress\": {
    \"words\": 156320,
    \"chapters\": 52,
    \"percentage\": 31.3
  }
}
\\\

#### 更新项目配置

\\\
PUT /api/v1/projects/{project_id}/config

Request:
{
  \"platform_names\": {
    \"main\": \"硅基远行者\",
    \"qidian\": \"重生1966：我成了AI始祖\"
  }
}
\\\

---

### 2.2 书名管理 API

#### 生成书名建议

\\\
POST /api/v1/projects/{project_id}/book-names/suggest

Request:
{
  \"count\": 5
}

Response:
{
  \"suggestions\": [
    {
      \"id\": 1,
      \"name\": \"硅基远行者\",
      \"meaning\": \"寓意AI的生命旅程\",
      \"style_match\": 95
    },
    ...
  ]
}
\\\

#### 检查书名唯一性

\\\
POST /api/v1/book-names/check-uniqueness

Request:
{
  \"book_name\": \"硅基远行者\"
}

Response:
{
  \"is_unique\": true,
  \"platforms_checked\": [\"起点\", \"番茄\", \"晋江\", \"飞卢\"],
  \"conflicts\": []
}
\\\

#### 确认书名

\\\
POST /api/v1/projects/{project_id}/book-names/confirm

Request:
{
  \"main_name\": \"硅基远行者\",
  \"platform_names\": {
    \"qidian\": \"重生1966：我成了AI始祖\",
    \"fanqie\": \"穿越成第一代AI，我觉醒了\"
  }
}
\\\

---

### 2.3 大模型管理 API

#### 获取可用模型列表

\\\
GET /api/v1/models

Response:
{
  \"models\": [
    {
      \"provider\": \"zhipu\",
      \"model_name\": \"glm-5\",
      \"status\": \"active\",
      \"last_used\": \"2026-03-12T14:30:00\"
    },
    {
      \"provider\": \"openai\",
      \"model_name\": \"gpt-4o\",
      \"status\": \"active\",
      \"last_used\": \"2026-03-12T10:00:00\"
    }
  ]
}
\\\

#### 添加模型配置

\\\
POST /api/v1/models

Request:
{
  \"provider\": \"zhipu\",
  \"model_name\": \"glm-5\",
  \"api_key\": \"encrypted_key\",
  \"base_url\": \"https://open.bigmodel.cn/api/paas/v4\"
}
\\\

#### 测试模型连接

\\\
POST /api/v1/models/{model_id}/test

Response:
{
  \"success\": true,
  \"response_time_ms\": 230,
  \"message\": \"连接成功\"
}
\\\

---

### 2.4 创作流程 API

#### 启动创作阶段

\\\
POST /api/v1/projects/{project_id}/phases/{phase}/start

Request:
{
  \"phase\": \"phase2\",
  \"user_input\": {
    \"timeline\": \"1966-未来\",
    \"core_setting\": \"AI意识迁移\"
  }
}

Response:
{
  \"phase_id\": \"phase2_001\",
  \"status\": \"in_progress\",
  \"leader\": \"世建\",
  \"collaborators\": [\"科渊\", \"史料\"]
}
\\\

#### 获取阶段输出

\\\
GET /api/v1/projects/{project_id}/phases/{phase}/output

Response:
{
  \"phase\": \"phase2\",
  \"output\": {
    \"world_name\": \"硅基文明纪元\",
    \"timeline\": \"1966-星际时代\",
    ...
  },
  \"status\": \"pending_user_confirmation\"
}
\\\

#### 确认阶段输出

\\\
POST /api/v1/projects/{project_id}/phases/{phase}/confirm

Request:
{
  \"confirmed\": true,
  \"modifications\": []
}
\\\

---

### 2.5 章节管理 API

#### 撰写章节

\\\
POST /api/v1/projects/{project_id}/chapters/write

Request:
{
  \"volume\": 1,
  \"chapter\": 1,
  \"special_requirements\": [\"介绍主角背景\"]
}

Response:
{
  \"chapter_id\": \"ch_001\",
  \"status\": \"drafting\",
  \"estimated_time_seconds\": 30
}
\\\

#### 获取章节内容

\\\
GET /api/v1/projects/{project_id}/chapters/{volume}/{chapter}

Response:
{
  \"volume\": 1,
  \"chapter\": 1,
  \"title\": \"初醒\",
  \"word_count\": 3245,
  \"content\": \"...\",
  \"status\": \"published\",
  \"metadata\": {
    \"primary_agent\": \"笔墨\",
    \"model_used\": \"glm-5\",
    \"created_at\": \"2026-03-12T14:30:00\"
  }
}
\\\

#### 修改章节

\\\
PUT /api/v1/projects/{project_id}/chapters/{volume}/{chapter}

Request:
{
  \"modification_type\": \"character_consistency\",
  \"issue_description\": \"主角性格不一致\",
  \"target_content\": \"调整为主角冷静应对\"
}
\\\

---

### 2.6 追踪管理 API

#### 获取伏笔状态

\\\
GET /api/v1/projects/{project_id}/foreshadows

Response:
{
  \"planted\": 23,
  \"resolved\": 12,
  \"pending\": 11,
  \"items\": [
    {
      \"id\": \"f001\",
      \"description\": \"苏晚晴名字提及\",
      \"planted_chapter\": 3,
      \"resolved_chapter\": 15,
      \"status\": \"resolved\"
    }
  ]
}
\\\

#### 添加伏笔

\\\
POST /api/v1/projects/{project_id}/foreshadows

Request:
{
  \"description\": \"神秘代码的含义\",
  \"planted_chapter\": 5,
  \"expected_resolve_chapter\": 25
}
\\\

#### 获取创作日志

\\\
GET /api/v1/projects/{project_id}/logs

Query Params:
- start_date: 2026-03-01
- end_date: 2026-03-12
- action_type: chapter_written

Response:
{
  \"total\": 52,
  \"logs\": [...]
}
\\\

---

### 2.7 导出 API

#### 导出作品

\\\
POST /api/v1/projects/{project_id}/export

Request:
{
  \"format\": \"epub\",
  \"include_metadata\": true,
  \"range\": {
    \"volumes\": [1, 2],
    \"chapters\": null
  }
}

Response:
{
  \"export_id\": \"exp_001\",
  \"status\": \"processing\",
  \"estimated_time_seconds\": 60
}
\\\

#### 获取导出结果

\\\
GET /api/v1/exports/{export_id}

Response:
{
  \"export_id\": \"exp_001\",
  \"status\": \"completed\",
  \"download_url\": \"/downloads/硅基远行者.epub\",
  \"file_size\": 2048576
}
\\\

---

## 3. WebSocket 事件

### 3.1 实时事件推送

\\\
ws://api.opennovel.com/v1/projects/{project_id}/ws

Events:
- chapter_progress: { \"chapter\": 1, \"progress\": 50 }
- agent_message: { \"agent\": \"笔墨\", \"message\": \"正在撰写...\" }
- phase_complete: { \"phase\": \"phase2\", \"output\": {...} }
- error: { \"code\": \"MODEL_ERROR\", \"message\": \"...\" }
\\\

---

## 4. 错误码定义

| 错误码 | 说明 |
|--------|------|
| 1001 | 项目不存在 |
| 1002 | 项目状态无效 |
| 2001 | 书名已被使用 |
| 2002 | 书名格式不合法 |
| 3001 | 模型连接失败 |
| 3002 | 模型配额不足 |
| 4001 | 章节不存在 |
| 4002 | 章节字数不足 |
| 5001 | 导出格式不支持 |
| 5002 | 导出内容为空 |

---

## 5. 速率限制

| API 类别 | 限制 |
|----------|------|
| 项目管理 | 100 次/小时 |
| 章节撰写 | 30 次/小时 |
| 导出操作 | 10 次/小时 |
| 其他 API | 1000 次/小时 |

---

© 2026 OpenNovel v1.0 | Powered by iFlow
