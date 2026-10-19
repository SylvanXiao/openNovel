# Pull Request

## 变更说明
<!-- 简述改了什么、为什么 -->

## 关联 Issue
<!-- 如 Fixes #123 -->

## 检查项
- [ ] `python -m compileall -q src/` 通过
- [ ] `cd web && npx tsc --noEmit` 通过
- [ ] `python -m pytest tests/ -m "not slow"` 通过
- [ ] 未提交任何密钥 / 真实凭证
- [ ] 更新了 CHANGELOG.md（面向用户的变更）
