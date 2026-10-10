'use client';

import Link from 'next/link';

export default function TermsPage() {
  return (
    <main style={{ maxWidth: 760, margin: '0 auto', padding: '48px 24px', fontFamily: 'system-ui, -apple-system, sans-serif', color: '#1a1a1a', lineHeight: 1.75, fontSize: 14.5 }}>
      <Link href="/settings" style={{ fontSize: 13, color: '#6366f1', textDecoration: 'none' }}>← 返回设置</Link>
      <h1 style={{ fontSize: 24, fontWeight: 700, margin: '16px 0 4px' }}>OpenNovel 用户协议</h1>
      <p style={{ fontSize: 12, color: '#999', marginBottom: 24 }}>生效日期：2026-10-10 · 版本 v1.0</p>

      <h2 style={{ fontSize: 16, fontWeight: 600, marginTop: 20 }}>一、服务说明</h2>
      <p>本平台提供 AI 辅助小说创作、章节管理、作品发布与阅读服务。使用本平台即表示您同意本协议全部条款。</p>

      <h2 style={{ fontSize: 16, fontWeight: 600, marginTop: 20 }}>二、账号与安全</h2>
      <p>您需妥善保管账号密码，账号下产生的数据与作品归属该账号。禁止注册多账号规避限制、盗用他人账号或利用平台漏洞牟利。</p>

      <h2 style={{ fontSize: 16, fontWeight: 600, marginTop: 20 }}>三、内容创作与版权</h2>
      <p>您创作的小说、设定、章节等内容的版权归您所有。您授权本平台在平台上展示、存储并提供阅读服务。您承诺创作内容不侵犯他人著作权、肖像权、名誉权等合法权益；使用 AI 生成内容时，您对发布内容的合规性与原创性承担责任。</p>

      <h2 style={{ fontSize: 16, fontWeight: 600, marginTop: 20 }}>四、禁止内容与处置</h2>
      <p>平台对发布内容进行自动审核。涉及赌博、诈骗、色情、暴力、违法违规交易、垃圾广告等违反《内容规范》的内容将被拒绝发布；已发布内容若被发现违规，平台有权下架、撤回并视情节限制账号功能。</p>

      <h2 style={{ fontSize: 16, fontWeight: 600, marginTop: 20 }}>五、知识产权与平台责任</h2>
      <p>平台界面、标识与软件本身的著作权归平台所有。平台按「现状」提供服务，不保证服务的持续可用；因不可抗力或系统维护造成的中断，平台不承担赔偿责任。</p>

      <h2 style={{ fontSize: 16, fontWeight: 600, marginTop: 20 }}>六、协议变更</h2>
      <p>平台可根据法律法规与运营需要更新本协议，更新后于本页面公示即生效。继续使用服务视为接受变更。</p>
    </main>
  );
}
