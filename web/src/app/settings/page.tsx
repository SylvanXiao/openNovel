'use client';

import { useEffect, useState } from 'react';
import { PlatformSidebar } from '@/components/layout/PlatformSidebar';
import { Settings, User, Palette, Cpu, Bell, Shield, ArrowRight, Check } from 'lucide-react';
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

  useEffect(() => {
    try {
      const u = localStorage.getItem('user');
      if (u) setUser((JSON.parse(u) as any).username || 'demo');
    } catch { /* ignore */ }
    api.getNotificationSettings().then((s) => {
      setChannels((prev: any) => ({ ...prev, ...s }));
    }).catch(() => { /* 设置读取失败不阻塞 */ });
  }, []);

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
                <input type="checkbox" checked={channels[c.k]} onChange={(e) => setChannels((s) => ({ ...s, [c.k]: e.target.checked }))} style={{ accentColor: '#6366f1', width: 16, height: 16 }} />
                <span style={{ fontSize: 13 }}>
                  <strong>{c.label}</strong>
                  <span style={{ color: '#999', marginLeft: 8 }}>{c.desc}</span>
                </span>
              </label>
            ))}
          </div>
          <div style={{ marginTop: 14, paddingTop: 12, borderTop: '1px solid var(--border)', display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
            <label style={{ display: 'flex', alignItems: 'center', gap: 8, cursor: 'pointer', fontSize: 13 }}>
              <input type="checkbox" checked={channels.dnd_enabled} onChange={(e) => setChannels((s) => ({ ...s, dnd_enabled: e.target.checked }))} style={{ accentColor: '#6366f1', width: 16, height: 16 }} />
              <strong>免打扰时段</strong>
            </label>
            <input type="time" value={channels.dnd_start} onChange={(e) => setChannels((s) => ({ ...s, dnd_start: e.target.value }))} disabled={!channels.dnd_enabled} style={{ padding: '4px 8px', borderRadius: 6, border: '1px solid var(--border)', fontSize: 12, background: 'var(--background)', color: 'var(--foreground)' }} />
            <span style={{ fontSize: 12, color: '#999' }}>至</span>
            <input type="time" value={channels.dnd_end} onChange={(e) => setChannels((s) => ({ ...s, dnd_end: e.target.value }))} disabled={!channels.dnd_enabled} style={{ padding: '4px 8px', borderRadius: 6, border: '1px solid var(--border)', fontSize: 12, background: 'var(--background)', color: 'var(--foreground)' }} />
            <span style={{ fontSize: 12, color: '#999' }}>时段内新事件仅站内保留，邮件 / 桌面推送自动抑制</span>
            {channels.dnd_active_now && <span style={{ fontSize: 11, color: '#fff', background: '#d97706', padding: '2px 8px', borderRadius: 999 }}>当前处于免打扰时段</span>}
          </div>
          <div style={{ marginTop: 14, display: 'flex', alignItems: 'center', gap: 12 }}>
            <button onClick={saveNoti} style={{ padding: '6px 16px', borderRadius: 8, border: 'none', background: '#6366f1', color: '#fff', cursor: 'pointer', fontSize: 12, fontWeight: 600 }}>
              保存通知设置
            </button>
            {saveTip && <span style={{ fontSize: 12, color: saveTip[1] === 'ok' ? '#059669' : '#dc2626' }}>{saveTip[0]}</span>}
          </div>
        </section>

        {/* 关于 */}
        <section style={{ border: '1px solid var(--border)', borderRadius: 14, padding: 16, background: 'var(--card)' }}>
          <h2 style={{ fontSize: 14, fontWeight: 600, margin: '0 0 12', display: 'flex', alignItems: 'center', gap: 8 }}><Shield size={15} color="#6366f1" /> 关于</h2>
          <p style={{ fontSize: 13, color: '#666', margin: 0 }}>OpenNovel AI 小说创作平台 · v1.24（前端结构化改造批四）· 数据存于本地与本平台账号。</p>
        </section>
      </main>
    </div>
  );
}
