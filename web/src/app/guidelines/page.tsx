'use client';

import Link from 'next/link';

export default function GuidelinesPage() {
  return (
    <main style={{ maxWidth: 760, margin: '0 auto', padding: '48px 24px', fontFamily: 'system-ui, -apple-system, sans-serif', color: '#1a1a1a', lineHeight: 1.75, fontSize: 14.5 }}>
      <Link href="/settings" style={{ fontSize: 13, color: '#6366f1', textDecoration: 'none' }}>← 返回设置</Link>
      <h1 style={{ fontSize: 24, fontWeight: 700, margin: '16px 0 4px' }}>内容规范与版权声明</h1>
      <p style={{ fontSize: 12, color: '#999', marginBottom: 24 }}>生效日期：2026-10-10 · 版本 v1.0</p>

      <h2 style={{ fontSize: 16, fontWeight: 600, marginTop: 20 }}>一、禁止发布的内容</h2>
      <p>以下内容在作品、章节、简介、标签与评论中一律禁止，平台自动审核命中即拒绝发布：</p>
      <ul style={{ paddingLeft: 22 }}>
        <li>赌博、博彩类：赌局引导、下注渠道、赌场信息等</li>
        <li>诈骗与非法集资：刷单兼职、虚假投资、跑分洗钱、传销、高利贷套路贷等</li>
        <li>色情与低俗：淫秽描写、招嫖信息、成人资源引流等</li>
        <li>暴力与违禁品：暴力犯罪细节、枪支毒品交易、制毒售毒等</li>
        <li>垃圾广告：导流加群、扫码返利、诱导私聊、站外引流等</li>
      </ul>

      <h2 style={{ fontSize: 16, fontWeight: 600, marginTop: 20 }}>二、违规处置</h2>
      <p>命中自动审核的内容将被拒绝发布，并提示涉及类别；已发布内容违规将被下架或撤回。情节严重或反复违规的账号将被限制发布功能。</p>

      <h2 style={{ fontSize: 16, fontWeight: 600, marginTop: 20 }}>三、版权声明</h2>
      <p>作者在本平台创作的作品版权归作者所有；平台获得展示与阅读服务的授权。转载他人作品需取得权利人许可，平台对用户上传内容的版权合规性不承担担保责任，权利人可通过客服通道发起投诉下架。</p>

      <h2 style={{ fontSize: 16, fontWeight: 600, marginTop: 20 }}>四、投诉与建议</h2>
      <p>如发现违规内容或版权争议，可通过平台设置页的客服通道提交处理申请，平台将在收到后核实处理。</p>
    </main>
  );
}
