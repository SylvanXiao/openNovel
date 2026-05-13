# OpenNovel 测试目录

本目录包含 OpenNovel 项目的测试文件。

## 测试结构

```
tests/
├── api/               # API 端点测试
│   └── test_api.py    # Python后端API测试
└── unit/             # 单元测试
    └── test_auth.py # 认证模块测试
```

## 运行测试

```bash
# Python后端测试
python -m pytest tests/ -v

# 前端测试
cd web && npm test
```

## 测试覆盖

- 后端认证 (login/register)
- 项目API (CRUD)
- 章节API (读写/审核)
- 导出功能