'use client';

import { useEffect, useState, useCallback } from 'react';
import { PlatformSidebar } from '@/components/layout/PlatformSidebar';
import { Bell, CheckCheck, Trash2, Clock, Timer, Package, AlertTriangle, ArrowRight, Mail } from 'lucide-react';
import { api } from '@/lib/api';

type Notice = {
  id: string;
  type: '任务' | '定时' | '发布' | '系统';
  title: string;
  body: string;
  time: string;
  read: boolean;
  target?: string;
  muted?: boolean;
  email_push?: boolean;
  desktop_push?: boolean;
  email_delivered?: string;   // sent / local / pending / failed / off
  email_error?: string;
  desktop_state?: string;     // trigger / off
};

type LocalMail = {
  id: string;
  subject: string;
  body: string;
  time: string;
  read: boolean;
};

// 通知中心：接后端 /notifications（v1.28 事件源聚合：任务 / 定时 / 发布 / 系统模型健康）
const TYPE_ICON: Record<string, { icon: any; color: string }> = {
  '任务': { icon: Clock, color: '#6366f1' },
  '定时': { icon: Timer, color: '#059669' },
  '发布': { icon: Package, color: '#d97706' },
  '系统': { icon: AlertTriangle, color: '#dc2626' },
};

function fmtTime(iso: string): string {
  if (!iso) return '—';
  const t = new Date(iso);
  if (Number.isNaN(t.getTime())) return iso;
  const diff = Date.now() - t.getTime();
  const min = Math.floor(diff / 60000);
  if (min < 1) return '刚刚';
  if (min < 60) return `${min} 分钟前`;
  const hr = Math.floor(min / 60);
  if (hr < 24) return `${hr} 小时前`;
  const day = Math.floor(hr / 24);
  if (day < 7) return `${day} 天前`;
  return `${t.getMonth() + 1}-${t.getDate()}`;
}

export default function NotificationsPage() {
  const [items, setItems] = useState<Notice[]>([]);
  const [filter, setFilter] = useState<'全部' | '任务' | '定时' | '发布' | '系统'>('全部');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  // 本地邮件通道（v1.59：无 SMTP 时邮件落本地收件箱）
  const [tab, setTab] = useState<'notices' | 'mails'>('notices');
  const [mails, setMails] = useState<LocalMail[]>([]);
  const [mailLoading, setMailLoading] = useState(false);

  const loadMails = useCallback(async () => {
    setMailLoading(true);
    try {
      const list = await api.listLocalMails();
      setMails(list.map((m) => ({ ...m, time: fmtTime(m.time) })));
    } catch { /* 本地邮件读取失败不阻塞通知 */ }
    finally { setMailLoading(false); }
  }, []);

  useEffect(() => {
    if (tab === 'mails') loadMails();
  }, [tab, loadMails]);

  const load = useCallback(async () => {
    try {
      const list = await api.listNotifications(filter === '全部' ? undefined : filter);
      setItems(list.map((n) => ({ ...n, time: fmtTime(n.time) })));
      fireDesktop(list);
      setError(null);
    } catch (e: any) {
      setError(e.message || '加载失败');
    } finally {
      setLoading(false);
    }
  }, [filter]);

  useEffect(() => { load(); }, [load]);

  // 桌面推送真实消费：desktop_state=trigger 且未读的新事件 → 浏览器 Notification API 弹窗（本地记录已弹，防重复）
  const fireDesktop = (list: Notice[]) => {
    if (typeof Notification === 'undefined' || Notification.permission !== 'granted') return;
    let fired: string[] = [];
    try { fired = JSON.parse(localStorage.getItem('opennovel-desktop-fired') || '[]'); } catch { /* ignore */ }
    let changed = false;
    for (const n of list) {
      if (n.desktop_state === 'trigger' && !n.read && !fired.includes(n.id)) {
        try {
          new Notification(`OpenNovel · ${n.title}`, { body: n.body, tag: n.id });
          fired.push(n.id);
          changed = true;
        } catch { /* 单条失败不阻塞 */ }
      }
    }
    if (changed) {
      try { localStorage.setItem('opennovel-desktop-fired', JSON.stringify(fired)); } catch { /* ignore */ }
    }
  };

  const unread = items.filter((n) => !n.read).length;

  const markAll = async () => {
    await api.readAllNotifications();
    load();
    try { window.dispatchEvent(new Event('opennovel-unread-changed')); } catch { /* ignore */ }
  };
  const markRead = async (id: string) => {
    await api.readNotification(id);
    setItems((l) => l.map((n) => (n.id === id ? { ...n, read: true } : n)));
    try { window.dispatchEvent(new Event('opennovel-unread-changed')); } catch { /* ignore */ }
  };
  const remove = async (id: string) => {
    await api.deleteNotification(id);
    setItems((l) => l.filter((n) => n.id !== id));
    try { window.dispatchEvent(new Event('opennovel-unread-changed')); } catch { /* ignore */ }
  };

  const markMailRead = async (mid: string) => {
    try { await api.readLocalMail(mid); } catch { /* ignore */ }
    setMails((l) => l.map((m) => (m.id === mid ? { ...m, read: true } : m)));
  };
  const removeMail = async (mid: string) => {
    try { await api.deleteLocalMail(mid); } catch { /* ignore */ }
    setMails((l) => l.filter((m) => m.id !== mid));
  };

  useEffect(() => {
    try { localStorage.setItem('opennovel_unread', String(unread)); } catch { /* ignore */ }
  }, [unread]);

  return (
    <div className="flex" style={{ backgroundColor: 'var(--background)', color: 'var(--foreground)', minHeight: '100vh' }}>
      <PlatformSidebar />
      <main style={{ flex: 1, minWidth: 0, maxWidth: 860, margin: '0 auto', padding: '32px 20px', width: '100%', fontFamily: 'system-ui, -apple-system, sans-serif' }}>
        <header style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 20 }}>
          <Bell size={26} color="#6366f1" />
          <div>
            <h1 style={{ fontSize: 22, fontWeight: 700, margin: 0 }}>通知中心{tab === 'notices' && unread > 0 && <span style={{ fontSize: 12, fontWeight: 600, background: '#dc2626', color: '#fff', padding: '2px 8px', borderRadius: 999, marginLeft: 8, verticalAlign: 'middle' }}>{unread} 未读</span>}</h1>
            <p style={{ margin: '2px 0 0', color: '#666', fontSize: 13 }}>{tab === 'notices' ? '任务完成 / 定时任务执行 / 发布预检 / 模型健康 · 点击跳转对应上下文' : '未配置 SMTP 时，邮件渠道事件投递到本地收件箱（可离线查看）'}</p>
          </div>
          {tab === 'notices' && unread > 0 && (
            <button onClick={markAll} style={{ marginLeft: 'auto', display: 'flex', alignItems: 'center', gap: 4, padding: '6px 12px', borderRadius: 8, border: '1px solid #ddd', background: '#fff', cursor: 'pointer', fontSize: 12 }}>
              <CheckCheck size={13} /> 全部已读
            </button>
          )}
        </header>

        <div style={{ display: 'flex', gap: 6, marginBottom: 16, flexWrap: 'wrap' }}>
          <button onClick={() => setTab('notices')}
            style={{ padding: '5px 14px', borderRadius: 999, border: '1px solid #e5e7eb', fontSize: 13, cursor: 'pointer', fontWeight: 600, display: 'flex', alignItems: 'center', gap: 5,
              background: tab === 'notices' ? '#6366f1' : '#fff', color: tab === 'notices' ? '#fff' : '#555' }}>
            <Bell size={12} /> 通知
          </button>
          <button onClick={() => setTab('mails')}
            style={{ padding: '5px 14px', borderRadius: 999, border: '1px solid #e5e7eb', fontSize: 13, cursor: 'pointer', fontWeight: 600, display: 'flex', alignItems: 'center', gap: 5,
              background: tab === 'mails' ? '#6366f1' : '#fff', color: tab === 'mails' ? '#fff' : '#555' }}>
            <Mail size={12} /> 本地邮件
          </button>
        </div>

        {tab === 'notices' && (
          <div style={{ display: 'flex', gap: 6, marginBottom: 16, flexWrap: 'wrap' }}>
            {(['全部', '任务', '定时', '发布', '系统'] as const).map((t) => (
              <button key={t} onClick={() => { setFilter(t); setLoading(true); }}
                style={{ padding: '5px 14px', borderRadius: 999, border: '1px solid #e5e7eb', fontSize: 13, cursor: 'pointer', fontWeight: 600,
                  background: filter === t ? '#6366f1' : '#fff', color: filter === t ? '#fff' : '#555' }}>
                {t}
              </button>
            ))}
          </div>
        )}

        {error && <p style={{ color: '#dc2626', background: '#fee2e2', padding: 10, borderRadius: 8, fontSize: 13 }}>{error}</p>}
        {loading && tab === 'notices' && <p style={{ color: '#666', fontSize: 13 }}>加载中…</p>}

        {tab === 'notices' && (
        <div style={{ display: 'grid', gap: 10 }}>
          {!loading && !error && items.map((n) => {
            const meta = TYPE_ICON[n.type] || TYPE_ICON['系统'];
            const Icon = meta.icon;
            const target = n.target;
            return (
              <div key={n.id} style={{ display: 'flex', gap: 12, padding: '14px 16px', border: '1px solid #e5e7eb', borderRadius: 12, background: n.read ? '#fff' : '#eef2ff', cursor: target ? 'pointer' : 'default', alignItems: 'flex-start' }}
                onClick={target ? () => { markRead(n.id); location.href = target; } : undefined}>
                <span style={{ width: 32, height: 32, borderRadius: 8, display: 'flex', alignItems: 'center', justifyContent: 'center', background: `${meta.color}1a`, color: meta.color, flexShrink: 0 }}>
                  <Icon size={15} />
                </span>
                <div style={{ flex: 1, minWidth: 0 }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
                    <strong style={{ fontSize: 14 }}>{n.title}</strong>
                    <span style={{ fontSize: 11, padding: '1px 8px', borderRadius: 999, background: '#f3f4f6', color: '#555' }}>{n.type}</span>
                    {n.muted && <span style={{ fontSize: 11, padding: '1px 8px', borderRadius: 999, background: '#fef3c7', color: '#d97706' }}>免打扰静默</span>}
                    {n.email_delivered === 'sent' && <span style={{ fontSize: 11, padding: '1px 8px', borderRadius: 999, background: '#d1fae5', color: '#059669' }}>邮件已发</span>}
                    {n.email_delivered === 'local' && <span style={{ fontSize: 11, padding: '1px 8px', borderRadius: 999, background: '#ede9fe', color: '#7c3aed' }} title="已投递到本地收件箱（未配置 SMTP）">邮件已投本地</span>}
                    {n.email_delivered === 'pending' && <span style={{ fontSize: 11, padding: '1px 8px', borderRadius: 999, background: '#f3f4f6', color: '#6b7280' }} title="本地投递失败">邮件待发</span>}
                    {n.email_delivered === 'failed' && <span style={{ fontSize: 11, padding: '1px 8px', borderRadius: 999, background: '#fee2e2', color: '#dc2626' }} title={n.email_error || 'SMTP 发送失败'}>邮件失败</span>}
                    {n.desktop_state === 'trigger' && <span style={{ fontSize: 11, padding: '1px 8px', borderRadius: 999, background: '#dbeafe', color: '#2563eb' }}>桌面推送</span>}
                    {!n.read && <span style={{ width: 7, height: 7, borderRadius: 999, background: '#dc2626' }} />}
                  </div>
                  <p style={{ fontSize: 13, color: '#555', margin: '4px 0 0', lineHeight: 1.5 }}>{n.body}</p>
                </div>
                <span style={{ fontSize: 11, color: '#999', whiteSpace: 'nowrap', display: 'flex', alignItems: 'center', gap: 8 }}>
                  {n.time}
                  {n.target && <ArrowRight size={12} />}
                  <Trash2 size={13} style={{ color: '#ccc', cursor: 'pointer' }} onClick={(e) => { e.stopPropagation(); remove(n.id); }} />
                </span>
              </div>
            );
          })}
          {!loading && !error && items.length === 0 && <p style={{ color: '#999', fontSize: 13, textAlign: 'center', padding: '40px 0' }}>暂无{filter}通知</p>}
        </div>
        )}

        {tab === 'mails' && (
        <div style={{ display: 'grid', gap: 10 }}>
          {mailLoading && <p style={{ color: '#666', fontSize: 13 }}>加载中…</p>}
          {!mailLoading && mails.map((m) => (
            <div key={m.id} style={{ display: 'flex', gap: 12, padding: '14px 16px', border: '1px solid #e5e7eb', borderRadius: 12, background: m.read ? '#fff' : '#ede9fe', alignItems: 'flex-start' }}>
              <span style={{ width: 32, height: 32, borderRadius: 8, display: 'flex', alignItems: 'center', justifyContent: 'center', background: '#7c3aed1a', color: '#7c3aed', flexShrink: 0 }}>
                <Mail size={15} />
              </span>
              <div style={{ flex: 1, minWidth: 0 }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
                  <strong style={{ fontSize: 14 }}>{m.subject}</strong>
                  <span style={{ fontSize: 11, padding: '1px 8px', borderRadius: 999, background: '#f3f4f6', color: '#6b7280' }}>本地投递</span>
                  {!m.read && <span style={{ width: 7, height: 7, borderRadius: 999, background: '#7c3aed' }} />}
                </div>
                <p style={{ fontSize: 13, color: '#555', margin: '4px 0 0', lineHeight: 1.5, whiteSpace: 'pre-wrap' }}>{m.body}</p>
              </div>
              <span style={{ fontSize: 11, color: '#999', whiteSpace: 'nowrap', display: 'flex', alignItems: 'center', gap: 8 }}>
                {m.time}
                {!m.read && <span style={{ fontSize: 11, color: '#7c3aed', cursor: 'pointer' }} onClick={() => markMailRead(m.id)}>标已读</span>}
                <Trash2 size={13} style={{ color: '#ccc', cursor: 'pointer' }} onClick={() => removeMail(m.id)} />
              </span>
            </div>
          ))}
          {!mailLoading && mails.length === 0 && <p style={{ color: '#999', fontSize: 13, textAlign: 'center', padding: '40px 0' }}>暂无本地邮件（邮件渠道开启且未配置 SMTP 时，新事件将投递到这里）</p>}
        </div>
        )}

        <p style={{ fontSize: 12, color: '#999', marginTop: 16 }}>事件源（任务 / 定时 / 发布 / 模型健康）实时聚合；邮件未配置 SMTP 时投递本地收件箱，配置后切真实发送。</p>
      </main>
    </div>
  );
}
