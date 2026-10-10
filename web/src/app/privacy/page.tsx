'use client';

import Link from 'next/link';

export default function PrivacyPage() {
  return (
    <main style={{ maxWidth: 760, margin: '0 auto', padding: '48px 24px', fontFamily: 'system-ui, -apple-system, sans-serif', color: '#1a1a1a', lineHeight: 1.75, fontSize: 14.5 }}>
      <Link href="/settings" style={{ fontSize: 13, color: '#6366f1', textDecoration: 'none' }}>← 返回设置</Link>
      <h1 style={{ fontSize: 24, fontWeight: 700, margin: '16px 0 4px' }}>OpenNovel 隐私政策</h1>
      <p style={{ fontSize: 12, color: '#999', marginBottom: 24 }}>生效日期：2026-10-10 · 版本 v1.0</p>

      <h2 style={{ fontSize: 16, fontWeight: 600, marginTop: 20 }}>一、我们收集的信息</h2>
      <p>账号信息（用户名、邮箱、密码哈希）；您创作的作品与章节内容；使用记录（会话、定时任务、通知偏好）。模型调用所需的输入内容会用于生成，不用于其他目的。</p>

      <h2 style={{ fontSize: 16, fontWeight: 600, marginTop: 20 }}>二、信息的存储</h2>
      <p>数据存储于平台自建数据库（本地 SQLite / 自托管存储），按约定进行备份（每日自动备份，保留 10 份）。我们不向第三方出售您的个人数据。</p>

      <h2 style={{ fontSize: 16, fontWeight: 600, marginTop: 20 }}>三、信息的使用</h2>
      <p>用于提供创作、发布、通知等核心服务；内容审核仅以自动规则匹配方式处理，审核结果用于拦截违规内容。除法律法规要求或您主动公开的内容外，作品数据默认不对外展示。</p>

      <h2 style={{ fontSize: 16, fontWeight: 600, marginTop: 20 }}>四、您的权利</h2>
      <p>您可以随时导出、修改或删除自己的作品数据；删除项目后进入回收站，90 天后永久清除。账号注销功能上线前，可通过客服通道申请处理。</p>

      <h2 style={{ fontSize: 16, fontWeight: 600, marginTop: 20 }}>五、未成年人保护</h2>
      <p>本平台面向成年创作者。若您未满 18 周岁，请在监护人指导下使用。</p>
    </main>
  );
}
