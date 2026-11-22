'use client';

import { useEffect, useState } from 'react';
import { PlatformSidebar } from '@/components/layout/PlatformSidebar';
import { Settings, User, Users, Palette, Cpu, Bell, Shield, Mail, ArrowRight, Check } from 'lucide-react';
import { useAppStore } from '@/store';
import { THEME_STORAGE_KEY } from '@/store';
import { api } from '@/lib/api';

type ThemeOption = { key: 'minimal' | 'cyberpunk' | 'book' | 'dark'; label: string; desc: string; swatch: string };

const THEMES: ThemeOption[] = [
  { key: 'minimal', label: '极简浅色', desc: '明亮 · 低干扰', swatch: '#fafafa' },
  { key: 'dark', label: '深色', desc: '夜间 · 护眼', swatch: '#1a1a1a' },
  { key: 'cyberpunk', label: '赛博朋克', desc: '霓虹 · 高能', swatch: '#0d0221' },
  { key: 'book', label: '纸书', desc: '米黄 · 阅读', swatch: '#f7f3e8' },
];

// 完整设置页：账号 / 外观 / 模型 / 通知 / 关于（对齐豆包工作「设置」模块）
export default function SettingsPage() {
  const theme = useAppStore((s: any) => s.theme);
  const setTheme = useAppStore((s: any) => s.setTheme);
  const [user, setUser] = useState('demo');
  const [channels, setChannels] = useState<any>({ email: false, desktop: false, inapp: true, dnd_enabled: false, dnd_start: '22:00', dnd_end: '08:00', dnd_active_now: false });
  const [saveTip, setSaveTip] = useState<[string, 'ok' | 'err'] | null>(null);
  const [mail, setMail] = useState<any>({ enabled: false, smtp_host: '', smtp_port: 587, smtp_user: '', smtp_pass: '', from_addr: '', to_addr: '' });
  const [mailTip, setMailTip] = useState<[string, 'ok' | 'err'] | null>(null);
  const [notiPerm, setNotiPerm] = useState<string>(() => (typeof Notification !== 'undefined' ? Notification.permission : 'unsupported'));
  const [isAdmin, setIsAdmin] = useState(false);
  const [invites, setInvites] = useState<any[]>([]);
  const [inviteDays, setInviteDays] = useState(7);
  const [inviteNote, setInviteNote] = useState('');
  const [inviteTip, setInviteTip] = useState<[string, 'ok' | 'err'] | null>(null);
  const [modQueue, setModQueue] = useState<any[]>([]);
  const [reports, setReports] = useState<any[]>([]);
  const [modTip, setModTip] = useState<[string, 'ok' | 'err'] | null>(null);

  useEffect(() => {
    try {
      const u = localStorage.getItem('user');
      if (u) {
        const parsed = JSON.parse(u);
        setUser(parsed.username || 'demo');
        setIsAdmin(parsed.role === 'admin');
      }
    } catch { /* ignore */ }
    api.getNotificationSettings().then((s) => {
      setChannels((prev: any) => ({ ...prev, ...s }));
    }).catch(() => { /* 设置读取失败不阻塞 */ });
    api.getMailSettings().then((m) => {
      setMail((prev: any) => ({ ...prev, ...m }));
    }).catch(() => { /* 邮件配置读取失败不阻塞 */ });
  }, []);

  useEffect(() => {
    if (!isAdmin) return;
    api.listInvitations().then((r) => setInvites(r.items || [])).catch(() => { /* 列表失败不阻塞设置页 */ });
  }, [isAdmin]);

  const loadModeration = async () => {
    try {
      const [q, r] = await Promise.all([api.moderationQueue('pending', 50), api.adminReports('pending', 50)]);
      setModQueue(q.items || []);
      setReports(r.items || []);
    } catch (e: any) {
      setModTip([e.message || '读取审核队列失败', 'err']);
    }
  };

  useEffect(() => {
    if (!isAdmin) return;
    loadModeration();
  }, [isAdmin]);

  const approveItem = async (id: string) => {
    try {
      await api.approveModeration(id);
      setModTip(['已通过并生效', 'ok']);
      await loadModeration();
    } catch (e: any) {
      setModTip([e.message || '通过失败', 'err']);
    }
  };

  const rejectItem = async (id: string) => {
    const reason = window.prompt('请输入驳回原因（会展示给作者）');
    if (!reason || !reason.trim()) return;
    try {
      await api.rejectModeration(id, reason.trim());
      setModTip(['已驳回', 'ok']);
      await loadModeration();
    } catch (e: any) {
      setModTip([e.message || '驳回失败', 'err']);
    }
  };

  const resolveReport = async (id: string) => {
    try {
      await api.resolveReport(id, '管理员已处理');
      setModTip(['举报已标记处理', 'ok']);
      await loadModeration();
    } catch (e: any) {
      setModTip([e.message || '处理失败', 'err']);
    }
  };

  const dismissReport = async (id: string) => {
    try {
      await api.dismissReport(id, '举报不成立');
      setModTip(['举报已驳回', 'ok']);
      await loadModeration();
    } catch (e: any) {
      setModTip([e.message || '驳回失败', 'err']);
    }
  };

  const loadInvites = async () => {
    try {
      const r = await api.listInvitations();
      setInvites(r.items || []);
    } catch (e: any) {
      setInviteTip([e.message || '读取邀请码失败', 'err']);
    }
  };

  const genInvite = async () => {
    try {
      const r = await api.createInvitation({ expires_in_days: inviteDays, note: inviteNote || undefined });
      setInviteTip([`已生成 ${r.invitation.code}（有效期 ${inviteDays} 天，一码一用）`, 'ok']);
      setInviteNote('');
      await loadInvites();
    } catch (e: any) {
      setInviteTip([e.message || '生成失败', 'err']);
    }
  };

  const revokeInvite = async (code: string) => {
    try {
      await api.revokeInvitation(code);
      setInviteTip([`已作废 ${code}`, 'ok']);
      await loadInvites();
    } catch (e: any) {
      setInviteTip([e.message || '作废失败', 'err']);
    }
  };

  const saveNoti = async () => {
    try {
      const r = await api.saveNotificationSettings({
        email: !!channels.email,
        desktop: !!channels.desktop,
        inapp: !!channels.inapp,
        dnd_enabled: !!channels.dnd_enabled,
        dnd_start: channels.dnd_start,
        dnd_end: channels.dnd_end,
      });
      setChannels((prev: any) => ({ ...prev, ...r }));
      setSaveTip(['已保存，分发规则即时生效', 'ok']);
    } catch (e: any) {
      setSaveTip([e.message || '保存失败', 'err']);
    }
  };

  const toggleDesktop = async (on: boolean) => {
    if (on && typeof Notification !== 'undefined' && Notification.permission === 'default') {
      const p = await Notification.requestPermission();
      setNotiPerm(p);
    }
    setChannels((s: any) => ({ ...s, desktop: on }));
  };

  const saveMail = async () => {
    try {
      const r = await api.saveMailSettings({
        enabled: !!mail.enabled,
        smtp_host: mail.smtp_host,
        smtp_port: Number(mail.smtp_port) || 587,
        smtp_user: mail.smtp_user,
        smtp_pass: mail.smtp_pass,
        from_addr: mail.from_addr,
        to_addr: mail.to_addr,
      });
      setMail((prev: any) => ({ ...prev, ...r }));
      setMailTip(['已保存 SMTP 配置，新事件将真实发送邮件', 'ok']);
    } catch (e: any) {
      setMailTip([e.message || '保存失败', 'err']);
    }
  };

  const testMail = async () => {
    if (!mail.enabled || !mail.smtp_host || !mail.to_addr) {
      setMailTip(['请先启用并填写服务器 / 收件人', 'err']);
      return;
    }
    setMailTip(['正在发送测试邮件…', 'ok']);
    try {
      const r = await api.testMailSettings();
      setMailTip([r.ok ? `测试邮件已发送至 ${r.to}，请查收` : `发送失败：${r.error || '未知错误'}`, r.ok ? 'ok' : 'err']);
    } catch (e: any) {
      setMailTip([`发送失败：${e.message || '未知错误'}`, 'err']);
    }
  };

  const pick = (k: ThemeOption['key']) => {
    setTheme(k);
    try { localStorage.setItem(THEME_STORAGE_KEY, k); } catch { /* ignore */ }
  };

  return (
    <div className="flex" style={{ backgroundColor: 'var(--background)', color: 'var(--foreground)', minHeight: '100vh' }}>
      <PlatformSidebar />
      <main style={{ flex: 1, minWidth: 0, maxWidth: 820, margin: '0 auto', padding: '32px 20px', width: '100%', fontFamily: 'system-ui, -apple-system, sans-serif' }}>
        <header style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 24 }}>
          <Settings size={26} color="#6366f1" />
          <div>
            <h1 style={{ fontSize: 22, fontWeight: 700, margin: 0 }}>设置</h1>
            <p style={{ margin: '2px 0 0', color: '#666', fontSize: 13 }}>账号 / 外观 / 模型 / 通知</p>
          </div>
        </header>

        {/* 账号 */}
        <section style={{ border: '1px solid var(--border)', borderRadius: 14, padding: 16, marginBottom: 16, background: 'var(--card)' }}>
          <h2 style={{ fontSize: 14, fontWeight: 600, margin: '0 0 12', display: 'flex', alignItems: 'center', gap: 8 }}><User size={15} color="#6366f1" /> 账号</h2>
          <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
            <span style={{ width: 44, height: 44, borderRadius: '50%', display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: 17, fontWeight: 700, color: '#fff', background: 'var(--primary)' }}>
              {user.slice(0, 1).toUpperCase()}
            </span>
            <div style={{ flex: 1 }}>
              <strong style={{ fontSize: 15 }}>{user}</strong>
              <p style={{ fontSize: 12, color: '#888', margin: '2px 0 0' }}>个人账号 · 数据与作品归属本账号</p>
            </div>
            <button style={{ padding: '6px 12px', borderRadius: 8, border: '1px solid #ddd', background: '#fff', cursor: 'pointer', fontSize: 12 }}>编辑资料</button>
          </div>
        </section>

        {/* 外观：四主题选择（对齐豆包工作外观设置） */}
        <section style={{ border: '1px solid var(--border)', borderRadius: 14, padding: 16, marginBottom: 16, background: 'var(--card)' }}>
          <h2 style={{ fontSize: 14, fontWeight: 600, margin: '0 0 12', display: 'flex', alignItems: 'center', gap: 8 }}><Palette size={15} color="#6366f1" /> 外观</h2>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(150px, 1fr))', gap: 10 }}>
            {THEMES.map((t) => (
              <button key={t.key} onClick={() => pick(t.key)}
                style={{ border: theme === t.key ? '2px solid #6366f1' : '1px solid #e5e7eb', borderRadius: 12, padding: 0, background: '#fff', cursor: 'pointer', overflow: 'hidden', textAlign: 'left' }}>
                <div style={{ height: 52, background: t.swatch, borderBottom: '1px solid #eee', position: 'relative' }}>
                  <span style={{ position: 'absolute', top: 6, right: 6, width: 16, height: 16, borderRadius: '50%', background: '#6366f1', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
                    {theme === t.key && <Check size={10} color="#fff" />}
                  </span>
                </div>
                <div style={{ padding: '8px 10px' }}>
                  <strong style={{ fontSize: 13 }}>{t.label}</strong>
                  <p style={{ fontSize: 11, color: '#999', margin: '2px 0 0' }}>{t.desc}</p>
                </div>
              </button>
            ))}
          </div>
        </section>

        {/* 模型 */}
        <section style={{ border: '1px solid var(--border)', borderRadius: 14, padding: 16, marginBottom: 16, background: 'var(--card)' }}>
          <h2 style={{ fontSize: 14, fontWeight: 600, margin: '0 0 12', display: 'flex', alignItems: 'center', gap: 8 }}><Cpu size={15} color="#6366f1" /> 模型</h2>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            <p style={{ fontSize: 13, color: '#666', flex: 1, margin: 0 }}>管理模型供应商、API Key 与伙伴角色映射；自动调度按场景选择模型。</p>
            <button onClick={() => { location.href = '/models'; }} style={{ padding: '6px 12px', borderRadius: 8, border: 'none', background: '#6366f1', color: '#fff', cursor: 'pointer', fontSize: 12, display: 'flex', alignItems: 'center', gap: 4 }}>
              模型管理 <ArrowRight size={12} />
            </button>
          </div>
        </section>

        {/* 通知：渠道 + 免打扰时段（后端真实分发依据） */}
        <section style={{ border: '1px solid var(--border)', borderRadius: 14, padding: 16, marginBottom: 16, background: 'var(--card)' }}>
          <h2 style={{ fontSize: 14, fontWeight: 600, margin: '0 0 12', display: 'flex', alignItems: 'center', gap: 8 }}><Bell size={15} color="#6366f1" /> 通知</h2>
          <div style={{ display: 'grid', gap: 10 }}>
            {([
              { k: 'email', label: '邮件通知', desc: '任务完成 / 定时结果推送至绑定邮箱' },
              { k: 'desktop', label: '桌面推送', desc: '浏览器常驻时桌面弹窗提醒（需授权）' },
              { k: 'inapp', label: '站内通知', desc: '通知中心展示新事件（关闭后不再生成站内通知）' },
            ] as const).map((c) => (
              <label key={c.k} style={{ display: 'flex', alignItems: 'center', gap: 10, cursor: 'pointer' }}>
                <input type="checkbox" checked={channels[c.k]} onChange={(e) => (c.k === 'desktop' ? toggleDesktop(e.target.checked) : setChannels((s: any) => ({ ...s, [c.k]: e.target.checked })))} style={{ accentColor: '#6366f1', width: 16, height: 16 }} />
                <span style={{ fontSize: 13 }}>
                  <strong>{c.label}</strong>
                  <span style={{ color: '#999', marginLeft: 8 }}>{c.desc}</span>
                </span>
              </label>
            ))}
          </div>
          <div style={{ marginTop: 14, paddingTop: 12, borderTop: '1px solid var(--border)', display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
            <label style={{ display: 'flex', alignItems: 'center', gap: 8, cursor: 'pointer', fontSize: 13 }}>
              <input type="checkbox" checked={channels.dnd_enabled} onChange={(e) => setChannels((s: any) => ({ ...s, dnd_enabled: e.target.checked }))} style={{ accentColor: '#6366f1', width: 16, height: 16 }} />
              <strong>免打扰时段</strong>
            </label>
            <input type="time" value={channels.dnd_start} onChange={(e) => setChannels((s: any) => ({ ...s, dnd_start: e.target.value }))} disabled={!channels.dnd_enabled} style={{ padding: '4px 8px', borderRadius: 6, border: '1px solid var(--border)', fontSize: 12, background: 'var(--background)', color: 'var(--foreground)' }} />
            <span style={{ fontSize: 12, color: '#999' }}>至</span>
            <input type="time" value={channels.dnd_end} onChange={(e) => setChannels((s: any) => ({ ...s, dnd_end: e.target.value }))} disabled={!channels.dnd_enabled} style={{ padding: '4px 8px', borderRadius: 6, border: '1px solid var(--border)', fontSize: 12, background: 'var(--background)', color: 'var(--foreground)' }} />
            <span style={{ fontSize: 12, color: '#999' }}>时段内新事件仅站内保留，邮件 / 桌面推送自动抑制</span>
            {channels.dnd_active_now && <span style={{ fontSize: 11, color: '#fff', background: '#d97706', padding: '2px 8px', borderRadius: 999 }}>当前处于免打扰时段</span>}
          </div>
          <div style={{ marginTop: 14, display: 'flex', alignItems: 'center', gap: 12 }}>
            <button onClick={saveNoti} style={{ padding: '6px 16px', borderRadius: 8, border: 'none', background: '#6366f1', color: '#fff', cursor: 'pointer', fontSize: 12, fontWeight: 600 }}>
              保存通知设置
            </button>
            {saveTip && <span style={{ fontSize: 12, color: saveTip[1] === 'ok' ? '#059669' : '#dc2626' }}>{saveTip[0]}</span>}
          </div>
          <div style={{ marginTop: 10, fontSize: 12, color: '#999' }}>
            桌面推送权限：<strong>{notiPerm === 'granted' ? '已授权（新事件将弹出系统通知）' : notiPerm === 'denied' ? '已拒绝（浏览器屏蔽）' : notiPerm === 'default' ? '未授权（开启桌面推送时请求）' : '当前环境不支持'}</strong>
          </div>
        </section>

        {/* 邮件推送（SMTP 真实发送通道；未配置时仅站内通知） */}
        <section style={{ border: '1px solid var(--border)', borderRadius: 14, padding: 16, marginBottom: 16, background: 'var(--card)' }}>
          <h2 style={{ fontSize: 14, fontWeight: 600, margin: '0 0 12', display: 'flex', alignItems: 'center', gap: 8 }}><Mail size={15} color="#6366f1" /> 邮件推送（SMTP）<span style={{ fontSize: 11, fontWeight: 400, color: '#999' }}>配置服务器后真实发送；未配置时仅站内通知</span></h2>
          <div style={{ display: 'grid', gap: 10 }}>
            <label style={{ display: 'flex', alignItems: 'center', gap: 10, cursor: 'pointer' }}>
              <input type="checkbox" checked={mail.enabled} onChange={(e) => setMail((s: any) => ({ ...s, enabled: e.target.checked }))} style={{ accentColor: '#6366f1', width: 16, height: 16 }} />
              <span style={{ fontSize: 13 }}><strong>启用 SMTP 邮件发送</strong></span>
            </label>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10 }}>
              {([
                { k: 'smtp_host', label: 'SMTP 服务器', ph: 'smtp.example.com' },
                { k: 'smtp_port', label: '端口', ph: '587' },
                { k: 'smtp_user', label: '账号', ph: 'user@example.com' },
                { k: 'smtp_pass', label: '密码 / 授权码', ph: '******' },
                { k: 'from_addr', label: '发件人', ph: 'user@example.com' },
                { k: 'to_addr', label: '收件人', ph: 'me@example.com' },
              ] as const).map((f) => (
                <label key={f.k} style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
                  <span style={{ fontSize: 11.5, color: '#666' }}>{f.label}</span>
                  <input value={mail[f.k]} placeholder={f.ph} onChange={(e) => setMail((s: any) => ({ ...s, [f.k]: e.target.value }))} style={{ padding: '6px 10px', borderRadius: 6, border: '1px solid var(--border)', fontSize: 12.5, background: 'var(--background)', color: 'var(--foreground)' }} />
                </label>
              ))}
            </div>
          </div>
          <div style={{ marginTop: 14, display: 'flex', alignItems: 'center', gap: 12 }}>
            <button onClick={saveMail} style={{ padding: '6px 16px', borderRadius: 8, border: 'none', background: '#6366f1', color: '#fff', cursor: 'pointer', fontSize: 12, fontWeight: 600 }}>
              保存 SMTP 配置
            </button>
            <button onClick={testMail} style={{ padding: '6px 16px', borderRadius: 8, border: '1px solid var(--border)', background: 'transparent', color: 'var(--foreground)', cursor: 'pointer', fontSize: 12, fontWeight: 500 }}>
              发送测试邮件
            </button>
            <button onClick={() => { location.href = '/notifications'; }} style={{ padding: '6px 16px', borderRadius: 8, border: '1px solid var(--border)', background: 'transparent', color: 'var(--foreground)', cursor: 'pointer', fontSize: 12, fontWeight: 500, display: 'flex', alignItems: 'center', gap: 4 }}>
              查看本地收件箱 <ArrowRight size={12} />
            </button>
            {mailTip && <span style={{ fontSize: 12, color: mailTip[1] === 'ok' ? '#059669' : '#dc2626' }}>{mailTip[0]}</span>}
          </div>
        </section>

        {/* 邀请码管理（仅管理员） */}
        {isAdmin && (
          <section style={{ border: '1px solid var(--border)', borderRadius: 14, padding: 16, marginBottom: 16, background: 'var(--card)' }}>
            <h2 style={{ fontSize: 14, fontWeight: 600, margin: '0 0 12', display: 'flex', alignItems: 'center', gap: 8 }}>
              <Users size={15} color="#6366f1" /> 邀请码管理
              <span style={{ fontSize: 11, fontWeight: 400, color: '#999' }}>邀请制下新用户凭码注册，一码一用</span>
            </h2>
            <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
              <label style={{ fontSize: 12, color: '#666' }}>
                有效期
                <input type="number" min={1} max={90} value={inviteDays} onChange={(e) => setInviteDays(Number(e.target.value) || 7)}
                  style={{ width: 64, marginLeft: 6, padding: '5px 8px', borderRadius: 6, border: '1px solid var(--border)', background: 'var(--background)', color: 'var(--foreground)' }} />
                天
              </label>
              <input value={inviteNote} onChange={(e) => setInviteNote(e.target.value)} placeholder="备注（可选，如：给作者 A"
                style={{ flex: 1, minWidth: 160, padding: '6px 10px', borderRadius: 6, border: '1px solid var(--border)', fontSize: 12.5, background: 'var(--background)', color: 'var(--foreground)' }} />
              <button onClick={genInvite} style={{ padding: '6px 16px', borderRadius: 8, border: 'none', background: '#6366f1', color: '#fff', cursor: 'pointer', fontSize: 12, fontWeight: 600 }}>
                生成邀请码
              </button>
              <button onClick={loadInvites} style={{ padding: '6px 12px', borderRadius: 8, border: '1px solid var(--border)', background: 'transparent', color: 'var(--foreground)', cursor: 'pointer', fontSize: 12 }}>
                刷新
              </button>
            </div>
            {inviteTip && <p style={{ fontSize: 12, margin: '10px 0 0', color: inviteTip[1] === 'ok' ? '#059669' : '#dc2626', wordBreak: 'break-all' }}>{inviteTip[0]}</p>}
            <div style={{ marginTop: 12, display: 'grid', gap: 6 }}>
              {invites.length === 0 ? (
                <p style={{ fontSize: 12, color: '#999', margin: 0 }}>还没有邀请码。</p>
              ) : invites.map((inv) => {
                const stateLabel: Record<string, string> = { unused: '未使用', used: '已使用', revoked: '已作废', expired: '已过期', missing: '不存在' };
                const color = inv.state === 'unused' ? '#059669' : inv.state === 'used' ? '#6366f1' : '#999';
                return (
                  <div key={inv.code} style={{ display: 'flex', alignItems: 'center', gap: 10, padding: '8px 10px', border: '1px solid var(--border)', borderRadius: 8, fontSize: 12, flexWrap: 'wrap' }}>
                    <code style={{ fontWeight: 700, letterSpacing: 0.5 }}>{inv.code}</code>
                    <span style={{ color, fontWeight: 600 }}>{stateLabel[inv.state] || inv.state}</span>
                    <span style={{ color: '#999' }}>有效期至 {inv.expires_at ? new Date(inv.expires_at).toLocaleString() : '不限'}</span>
                    {inv.note && <span style={{ color: '#666' }}>备注：{inv.note}</span>}
                    {inv.state === 'unused' && (
                      <button onClick={() => revokeInvite(inv.code)} style={{ marginLeft: 'auto', padding: '3px 10px', borderRadius: 6, border: '1px solid #dc2626', background: 'transparent', color: '#dc2626', cursor: 'pointer', fontSize: 11 }}>
                        作废
                      </button>
                    )}
                  </div>
                );
              })}
            </div>
          </section>
        )}

        {/* 市场审核（仅管理员） */}
        {isAdmin && (
          <section style={{ border: '1px solid var(--border)', borderRadius: 14, padding: 16, marginBottom: 16, background: 'var(--card)' }}>
            <h2 style={{ fontSize: 14, fontWeight: 600, margin: '0 0 12', display: 'flex', alignItems: 'center', gap: 8 }}>
              <Shield size={15} color="#6366f1" /> 市场审核
              <span style={{ fontSize: 11, fontWeight: 400, color: '#999' }}>manual 模式下新书 / 章节 / 改稿在此人工过审</span>
              <button onClick={loadModeration} style={{ marginLeft: 'auto', padding: '3px 10px', borderRadius: 6, border: '1px solid var(--border)', background: 'transparent', color: 'var(--foreground)', cursor: 'pointer', fontSize: 11 }}>刷新</button>
            </h2>
            {modTip && <p style={{ fontSize: 12, margin: '0 0 10px', color: modTip[1] === 'ok' ? '#059669' : '#dc2626' }}>{modTip[0]}</p>}
            <div style={{ display: 'grid', gap: 6 }}>
              {modQueue.length === 0 ? (
                <p style={{ fontSize: 12, color: '#999', margin: 0 }}>暂无待审条目。</p>
              ) : modQueue.map((q) => {
                const kindLabel: Record<string, string> = {
                  book_create: '新书上架', book_relist: '重新上架', book_update: '作品信息更新',
                  chapter_create: '章节首发', chapter_update: '章节更新',
                };
                return (
                  <div key={q.id} style={{ display: 'flex', alignItems: 'center', gap: 8, padding: '8px 10px', border: '1px solid var(--border)', borderRadius: 8, fontSize: 12, flexWrap: 'wrap' }}>
                    <span style={{ fontWeight: 600, color: '#6366f1' }}>{kindLabel[q.kind] || q.kind}</span>
                    <span>《{q.book || q.book_id}》</span>
                    {q.vol != null && <span>卷{q.vol} · 第{q.ch}章</span>}
                    <span style={{ color: '#666', maxWidth: 260, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{q.title || ''}</span>
                    {q.word_count ? <span style={{ color: '#999' }}>{q.word_count} 字</span> : null}
                    <span style={{ marginLeft: 'auto', display: 'flex', gap: 6 }}>
                      <button onClick={() => approveItem(q.id)} style={{ padding: '3px 10px', borderRadius: 6, border: 'none', background: '#059669', color: '#fff', cursor: 'pointer', fontSize: 11 }}>通过</button>
                      <button onClick={() => rejectItem(q.id)} style={{ padding: '3px 10px', borderRadius: 6, border: '1px solid #dc2626', background: 'transparent', color: '#dc2626', cursor: 'pointer', fontSize: 11 }}>驳回</button>
                    </span>
                  </div>
                );
              })}
            </div>
            <h3 style={{ fontSize: 13, fontWeight: 600, margin: '16px 0 8px' }}>待处理举报</h3>
            <div style={{ display: 'grid', gap: 6 }}>
              {reports.length === 0 ? (
                <p style={{ fontSize: 12, color: '#999', margin: 0 }}>暂无待处理举报。</p>
              ) : reports.map((r) => (
                <div key={r.id} style={{ display: 'flex', alignItems: 'center', gap: 8, padding: '8px 10px', border: '1px solid var(--border)', borderRadius: 8, fontSize: 12, flexWrap: 'wrap' }}>
                  <span style={{ fontWeight: 600 }}>{r.book_id}</span>
                  <span style={{ color: '#666', flex: 1, minWidth: 160 }}>{r.reason}</span>
                  <span style={{ color: '#999' }}>{r.created_at ? new Date(r.created_at).toLocaleString() : ''}</span>
                  <button onClick={() => resolveReport(r.id)} style={{ padding: '3px 10px', borderRadius: 6, border: 'none', background: '#059669', color: '#fff', cursor: 'pointer', fontSize: 11 }}>已处理</button>
                  <button onClick={() => dismissReport(r.id)} style={{ padding: '3px 10px', borderRadius: 6, border: '1px solid var(--border)', background: 'transparent', color: 'var(--foreground)', cursor: 'pointer', fontSize: 11 }}>不成立</button>
                </div>
              ))}
            </div>
          </section>
        )}

        {/* 关于 */}
        <section style={{ border: '1px solid var(--border)', borderRadius: 14, padding: 16, background: 'var(--card)' }}>
          <h2 style={{ fontSize: 14, fontWeight: 600, margin: '0 0 12', display: 'flex', alignItems: 'center', gap: 8 }}><Shield size={15} color="#6366f1" /> 关于与法律</h2>
          <p style={{ fontSize: 13, color: '#666', margin: '0 0 12' }}>OpenNovel AI 小说创作平台 · 数据存于本地与本平台账号。</p>
          <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
            {([
              { label: '用户协议', href: '/terms' },
              { label: '隐私政策', href: '/privacy' },
              { label: '内容规范 · 版权声明', href: '/guidelines' },
            ]).map((l) => (
              <button key={l.href} onClick={() => { location.href = l.href; }} style={{ padding: '6px 12px', borderRadius: 8, border: '1px solid var(--border)', background: 'transparent', color: 'var(--foreground)', cursor: 'pointer', fontSize: 12, display: 'flex', alignItems: 'center', gap: 4 }}>
                {l.label} <ArrowRight size={12} />
              </button>
            ))}
          </div>
        </section>
      </main>
    </div>
  );
}
