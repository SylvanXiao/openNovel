'use client';

import { useEffect, useState } from 'react';
import { PlatformSidebar } from '@/components/layout/PlatformSidebar';
import { Bell, CheckCheck, Trash2, Clock, Timer, Package, AlertTriangle, ArrowRight } from 'lucide-react';

type Notice = {
  id: string;
  type: '任务' | '定时' | '发布' | '系统';
  title: string;
  body: string;
  time: string;
  read: boolean;
  target?: string;
};

// 通知中心：事件源（任务 / 定时 / 发布 / 伙伴）就绪后接后端；当前为本地演示数据
const MOCK: Notice[] = [
  { id: 'n1', type: '任务', title: '任务待验收', body: '「第8章初稿」已由创作小队完成，请验收产物并决定是否写入章节', time: '10 分钟前', read: false, target: '/tasks' },
  { id: 'n2', type: '定时', title: '定时任务执行成功', body: '「每日章节检查」已执行：检查 3 个章节，无阻塞项', time: '1 小时前', read: false, target: '/schedules' },
  { id: 'n3', type: '发布', title: '发布预检通过', body: '《萧远行传奇》1-2 章节预检通过（完成度 100% · 无敏感词），可发布', time: '昨天 18:32', read: true, target: '/market' },
  { id: 'n4', type: '系统', title: '模型健康降权提示', body: 'deepseek-reasoner 成功率 98.7% < 99.5%，已自动降权并提示停用', time: '昨天 09:15', read: true, target: '/models' },
  { id: 'n5', type: '发布', title: '追更读者更新提醒', body: '《萧远行传奇》更新第 2 章，128 位追更读者已收到站内通知', time: '2 天前', read: true },
  { id: 'n6', type: '任务', title: '任务阻塞提醒', body: '「世界观设定整理」阻塞：科渊伙伴模型凭证异常，已暂停等待配置', time: '3 天前', read: true, target: '/tasks' },
];

const TYPE_ICON: Record<string, { icon: any; color: string }> = {
  '任务': { icon: Clock, color: '#6366f1' },
  '定时': { icon: Timer, color: '#059669' },
  '发布': { icon: Package, color: '#d97706' },
  '系统': { icon: AlertTriangle, color: '#dc2626' },
};

export default function NotificationsPage() {
  const [items, setItems] = useState<Notice[]>(MOCK);
  const [filter, setFilter] = useState<'全部' | '任务' | '定时' | '发布' | '系统'>('全部');

  const unread = items.filter((n) => !n.read).length;
  const shown = items.filter((n) => filter === '全部' || n.type === filter);

  const markAll = () => setItems((l) => l.map((n) => ({ ...n, read: true })));
  const remove = (id: string) => setItems((l) => l.filter((n) => n.id !== id));

  useEffect(() => {
    // 未读角标同步侧栏（后续接真实事件源）
    try { localStorage.setItem('opennovel_unread', String(unread)); } catch { /* ignore */ }
  }, [unread]);

  return (
    <div className="flex" style={{ backgroundColor: 'var(--background)', color: 'var(--foreground)', minHeight: '100vh' }}>
      <PlatformSidebar />
      <main style={{ flex: 1, minWidth: 0, maxWidth: 860, margin: '0 auto', padding: '32px 20px', width: '100%', fontFamily: 'system-ui, -apple-system, sans-serif' }}>
        <header style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 20 }}>
          <Bell size={26} color="#6366f1" />
          <div>
            <h1 style={{ fontSize: 22, fontWeight: 700, margin: 0 }}>通知中心{unread > 0 && <span style={{ fontSize: 12, fontWeight: 600, background: '#dc2626', color: '#fff', padding: '2px 8px', borderRadius: 999, marginLeft: 8, verticalAlign: 'middle' }}>{unread} 未读</span>}</h1>
            <p style={{ margin: '2px 0 0', color: '#666', fontSize: 13 }}>任务完成 / 定时任务执行 / 发布预检 / 模型健康 · 点击跳转对应上下文</p>
          </div>
          {unread > 0 && (
            <button onClick={markAll} style={{ marginLeft: 'auto', display: 'flex', alignItems: 'center', gap: 4, padding: '6px 12px', borderRadius: 8, border: '1px solid #ddd', background: '#fff', cursor: 'pointer', fontSize: 12 }}>
              <CheckCheck size={13} /> 全部已读
            </button>
          )}
        </header>

        <div style={{ display: 'flex', gap: 6, marginBottom: 16, flexWrap: 'wrap' }}>
          {(['全部', '任务', '定时', '发布', '系统'] as const).map((t) => (
            <button key={t} onClick={() => setFilter(t)}
              style={{ padding: '5px 14px', borderRadius: 999, border: '1px solid #e5e7eb', fontSize: 13, cursor: 'pointer', fontWeight: 600,
                background: filter === t ? '#6366f1' : '#fff', color: filter === t ? '#fff' : '#555' }}>
              {t}
            </button>
          ))}
        </div>

        <div style={{ display: 'grid', gap: 10 }}>
          {shown.map((n) => {
            const meta = TYPE_ICON[n.type];
            const Icon = meta.icon;
            return (
              <div key={n.id} style={{ display: 'flex', gap: 12, padding: '14px 16px', border: '1px solid #e5e7eb', borderRadius: 12, background: n.read ? '#fff' : '#eef2ff', cursor: n.target ? 'pointer' : 'default', alignItems: 'flex-start' }}
                onClick={n.target ? () => { location.href = n.target; } : undefined}>
                <span style={{ width: 32, height: 32, borderRadius: 8, display: 'flex', alignItems: 'center', justifyContent: 'center', background: `${meta.color}1a`, color: meta.color, flexShrink: 0 }}>
                  <Icon size={15} />
                </span>
                <div style={{ flex: 1, minWidth: 0 }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                    <strong style={{ fontSize: 14 }}>{n.title}</strong>
                    <span style={{ fontSize: 11, padding: '1px 8px', borderRadius: 999, background: '#f3f4f6', color: '#555' }}>{n.type}</span>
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
          {shown.length === 0 && <p style={{ color: '#999', fontSize: 13, textAlign: 'center', padding: '40px 0' }}>暂无{filter}通知</p>}
        </div>

        <p style={{ fontSize: 12, color: '#999', marginTop: 16 }}>事件源（任务 / 定时 / 发布 / 伙伴）就绪后接入后端；当前为本地演示数据。</p>
      </main>
    </div>
  );
}
