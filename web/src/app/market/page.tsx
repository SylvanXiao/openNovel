'use client';

import { useEffect, useState, useCallback } from 'react';
import { api } from '@/lib/api';
import Link from 'next/link';
import { BookOpen, Plus, RefreshCw, Star, Eye, ArrowLeft, ArrowRight, Send } from 'lucide-react';

type Chapter = { vol: number; ch: number; title: string; status: string; published_at?: string; word_count?: number };
type Book = {
  id: string; project_id: string; title: string; author: string; genre: string; tags: string[];
  intro: string; cover?: string | null; status: string;
  stats: { followers: number; stars: number; rating: number; readers: number };
  chapters?: Chapter[]; updated_at: string; created_at?: string;
  last_ch?: string; last_ch_title?: string; last_update?: string;
  my_follow?: boolean; my_star?: boolean; reviews?: Array<{ id?: string; author: string; content: string; rating: number; mine?: boolean; created_at?: string }>;
};
type Reader = { title: string; content: string; word_count?: number; status?: string };

const TABS = ['发现', '追更', '收藏'] as const;

export default function MarketPage({ embedded }: { embedded?: boolean }) {
  const [tab, setTab] = useState<(typeof TABS)[number]>('发现');
  const [q, setQ] = useState('');
  const [list, setList] = useState<Book[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [detail, setDetail] = useState<Book | null>(null);
  const [reader, setReader] = useState<{ book: Book; vol: number; ch: number } | null>(null);
  const [readData, setReadData] = useState<Reader | null>(null);
  const [reviewText, setReviewText] = useState('');
  const [editingReviewId, setEditingReviewId] = useState<string | null>(null);
  const [editReviewText, setEditReviewText] = useState('');
  // 阅读体验：字号 / 背景（白 / 纸色护眼 / 墨绿夜读）+ 进度记忆
  const [fontSize, setFontSize] = useState(16);
  const [readerBg, setReaderBg] = useState<'white' | 'paper' | 'dark'>('paper');
  const [readPos, setReadPos] = useState<Record<string, string>>({});
  const READ_KEY = 'opennovel_market_read';

  useEffect(() => {
    try {
      setReadPos(JSON.parse(localStorage.getItem(READ_KEY) || '{}'));
    } catch { /* ignore */ }
  }, []);

  const rememberRead = (bookId: string, vol: number, ch: number) => {
    const next = { ...readPos, [bookId]: `${vol}:${ch}` };
    setReadPos(next);
    try { localStorage.setItem(READ_KEY, JSON.stringify(next)); } catch { /* ignore */ }
  };

  const readerStyle = (): { background: string; color: string } => {
    if (readerBg === 'paper') return { background: '#f7f3e8', color: 'var(--foreground)' };
    if (readerBg === 'dark') return { background: 'var(--foreground)', color: 'var(--border)' };
    return { background: '#fff', color: 'var(--foreground)' };
  };

  const load = useCallback(async () => {
    setLoading(true); setError(null);
    try {
      const view = tab === '发现' ? undefined : (tab === '追更' ? 'follow' : 'star');
      const data = await api.discoverBooks(view as any, q || undefined, page);
      setList(data.items || []);
      setTotal(data.total || 0);
    } catch (e: any) {
      setError(e.message || '加载失败（请确认后端 8003 已启动并已登录）');
    } finally {
      setLoading(false);
    }
  }, [tab, q, page]);

  useEffect(() => { load(); }, [load]);

  const loadMore = useCallback(async () => {
    if (loading || list.length >= total) return;
    setLoading(true);
    try {
      const view = tab === '发现' ? undefined : (tab === '追更' ? 'follow' : 'star');
      const data = await api.discoverBooks(view as any, q || undefined, page + 1);
      setList(prev => [...prev, ...(data.items || [])]);
      setTotal(data.total || 0);
      setPage(p => p + 1);
    } catch (e: any) {
      setError(e.message || '加载更多失败');
    } finally {
      setLoading(false);
    }
  }, [loading, list.length, total, tab, q, page]);

  const openDetail = async (id: string) => {
    try {
      setDetail(await api.bookDetail(id));
      setReader(null); setReadData(null);
    } catch (e: any) {
      setError(e.message || '详情加载失败');
    }
  };

  const toggle = async (kind: 'follow' | 'star', book: Book) => {
    // 乐观更新：先改本地状态（书卡 + 详情 + 列表），失败再回滚
    const flip = (b: Book) => {
      const next = { ...b };
      const stats = { ...(b.stats || {}) };
      if (kind === 'follow') {
        next.my_follow = !b.my_follow;
        stats.followers = Math.max(0, (stats.followers ?? 0) + (next.my_follow ? 1 : -1));
      } else {
        next.my_star = !b.my_star;
        stats.stars = Math.max(0, (stats.stars ?? 0) + (next.my_star ? 1 : -1));
      }
      next.stats = stats;
      return next;
    };
    setDetail((d) => (d ? flip(d) : d));
    setList((l) => l.map((x) => (x.id === book.id ? flip(x) : x)));
    try {
      if (kind === 'follow') {
        await api.followBook(book.id, !book.my_follow);
      } else {
        await api.starBook(book.id, !book.my_star);
      }
    } catch (e: any) {
      // 回滚
      setDetail((d) => (d ? flip(flip(d)) : d));
      setList((l) => l.map((x) => (x.id === book.id ? flip(flip(x)) : x)));
      setError(e.message || '操作失败');
    }
  };

  const openRead = async (book: Book, vol: number, ch: number) => {
    try {
      setReader({ book, vol, ch });
      setReadData(await api.readChapter(book.id, vol, ch));
      rememberRead(book.id, vol, ch);
    } catch (e: any) {
      setError((e as any).message || '章节不可读（可能已撤回，作者重发后恢复）');
      setReadData(null);
    }
  };

  const bookAction = async (kind: 'down' | 'relist', book: Book) => {
    if (kind === 'down' && !confirm('确认整书下架？读者端将不可见。')) return;
    try {
      kind === 'down' ? await api.takeDownBook(book.id) : await api.relistBook(book.id);
      await openDetail(book.id); await load();
    } catch (e: any) {
      setError(e.message || '操作失败');
    }
  };

  const chapterAction = async (kind: 'withdraw' | 'reissue', book: Book, c: Chapter) => {
    if (kind === 'withdraw' && !confirm(`确认撤回第 ${c.vol}-${c.ch} 章？读者端该章将不可读。`)) return;
    try {
      kind === 'withdraw'
        ? await api.withdrawChapter(book.id, c.vol, c.ch)
        : await api.reissueChapter(book.id, c.vol, c.ch);
      await openDetail(book.id);
    } catch (e: any) {
      setError(e.message || '操作失败');
    }
  };

  const addReview = async (book: Book) => {
    if (!reviewText.trim()) return;
    try {
      await api.addReview(book.id, reviewText, 5);
      setReviewText('');
      await openDetail(book.id);
    } catch (e: any) {
      setError(e.message || '书评发布失败');
    }
  };

  const startEditReview = (r: NonNullable<Book['reviews']>[number]) => {
    setEditingReviewId(r.id || null);
    setEditReviewText(r.content);
  };

  const saveEditReview = async (book: Book) => {
    if (!editingReviewId || !editReviewText.trim()) return;
    try {
      await api.updateReview(book.id, editingReviewId, editReviewText, 5);
      setEditingReviewId(null);
      setEditReviewText('');
      await openDetail(book.id);
    } catch (e: any) {
      setError(e.message || '书评修改失败');
    }
  };

  const deleteReview = async (book: Book, reviewId?: string) => {
    if (!reviewId) return;
    if (!window.confirm('确定删除这条书评吗？')) return;
    try {
      await api.deleteReview(book.id, reviewId);
      await openDetail(book.id);
    } catch (e: any) {
      setError(e.message || '书评删除失败');
    }
  };

  return (
    <main style={{ maxWidth: embedded ? 'none' : 1160, margin: '0 auto', padding: embedded ? '16px 8px' : '32px 20px', fontFamily: 'system-ui, -apple-system, sans-serif' }}>
      <header style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 20 }}>
        <BookOpen size={26} color="#6366f1" />
        <div>
          <h1 style={{ fontSize: 22, fontWeight: 700, margin: 0 }}>小说市场 · 本平台</h1>
          <p style={{ margin: '2px 0 0', color: 'var(--muted-foreground)', fontSize: 13 }}>发现 / 追更 / 收藏 · 完整阅读 · 发布管理（整书上架·下架、章节发布·撤回·重发）</p>
        </div>
        {!embedded && <Link href="/workspace" style={{ marginLeft: 'auto', fontSize: 13, color: 'var(--primary)' }}>← 返回工作台</Link>}
      </header>

      <div style={{ display: 'flex', gap: 8, alignItems: 'center', marginBottom: 14, flexWrap: 'wrap' }}>
        {TABS.map((t) => (
          <button key={t} onClick={() => { setTab(t); setDetail(null); }}
            style={{ padding: '6px 18px', borderRadius: 999, border: '1px solid var(--border)', fontSize: 13,
              background: tab === t ? 'var(--primary)' : 'var(--card)', color: tab === t ? 'var(--primary-foreground)' : 'var(--muted-foreground)', cursor: 'pointer', fontWeight: 600 }}>
            {t}
          </button>
        ))}
        <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="搜索 书名 / 作者 / 标签"
          style={{ flex: 1, minWidth: 200, padding: '8px 12px', borderRadius: 8, border: '1px solid #ddd', fontSize: 13 }} />
        <button onClick={load} title="刷新" style={{ padding: '8px 12px', borderRadius: 8, border: '1px solid #ddd', background: 'var(--card)', cursor: 'pointer' }}>
          <RefreshCw size={15} />
        </button>
      </div>

      {error && <p style={{ color: '#dc2626', background: '#fee2e2', padding: 10, borderRadius: 8, fontSize: 13 }}>{error}</p>}
      {loading && <p style={{ color: 'var(--muted-foreground)', fontSize: 13 }}>加载中…</p>}

      {!detail && !reader && (
        <div>
          {list.length > 0 && (
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(260px, 1fr))', gap: 14 }}>
              {list.map((b) => {
                const live = (b.chapters || []).filter((c) => c.status !== '已撤回');
                const last = live[live.length - 1];
                // v1.43：更新 / 收藏时间用后端真实字段（最新章节时间 last_update / 入库时间 created_at）
                const rel = (ts: string | undefined | null): string => {
                  if (!ts) return '—';
                  const d = new Date(ts).getTime();
                  if (Number.isNaN(d)) return '—';
                  const diff = Date.now() - d;
                  if (diff < 0) return '刚刚';
                  const m = Math.floor(diff / 60000);
                  if (m < 1) return '刚刚';
                  if (m < 60) return `${m} 分钟前`;
                  const h = Math.floor(m / 60);
                  if (h < 24) return `${h} 小时前`;
                  const dd = Math.floor(h / 24);
                  if (dd === 1) return '昨天';
                  if (dd < 7) return `${dd} 天前`;
                  return `${dd} 天前`;
                };
                const updTs = b.last_update || (b.updated_at as string) || '';
                const isNew = tab === '追更' && !!b.last_update && (Date.now() - new Date(b.last_update).getTime()) < 7 * 86400000;
                return (
                <div key={b.id} onClick={() => openDetail(b.id)} style={{ border: '1px solid #e5e7eb', borderRadius: 12, padding: 14, background: 'var(--card)', cursor: 'pointer', transition: 'box-shadow .15s', position: 'relative' }}>
                  {(tab === '追更' || tab === '收藏') && (
                    <span style={{ position: 'absolute', top: 10, right: 10, fontSize: 10, padding: '2px 8px', borderRadius: 999, color: 'var(--primary-foreground)', background: tab === '追更' ? 'var(--primary)' : '#d97706' }}>
                      {tab === '追更' ? '追更中' : '已收藏'}
                    </span>
                  )}
                  <div style={{ display: 'flex', gap: 12 }}>
                    {b.cover ? (
                      <img src={api.resolveAsset(b.cover)} alt={b.title} style={{ width: 56, height: 74, borderRadius: 8, objectFit: 'cover', flexShrink: 0, background: '#eee' }} />
                    ) : (
                      <div style={{ width: 56, height: 74, borderRadius: 8, background: 'linear-gradient(135deg,#6366f1,#8b5cf6)', display: 'flex', alignItems: 'center', justifyContent: 'center', color: 'var(--primary-foreground)', fontSize: 11, fontWeight: 700, textAlign: 'center', padding: 4, boxSizing: 'border-box' }}>
                        {b.title.slice(0, 4)}
                      </div>
                    )}
                    <div style={{ minWidth: 0 }}>
                      <strong style={{ fontSize: 15, display: 'block', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{b.title}</strong>
                      <p style={{ fontSize: 12, color: 'var(--muted-foreground)', margin: '4px 0' }}>{b.author} · {b.genre}</p>
                      <p style={{ fontSize: 11, color: 'var(--muted-foreground)', margin: 0, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{b.intro || '—'}</p>
                    </div>
                  </div>
                  <div style={{ display: 'flex', gap: 10, marginTop: 10, fontSize: 11, color: 'var(--muted-foreground)' }}>
                    <span><Eye size={11} style={{ verticalAlign: -2 }} /> {b.stats.readers ?? 0}</span>
                    <span><Star size={11} style={{ verticalAlign: -2 }} /> {b.stats.stars ?? 0}</span>
                    <span>追更 {b.stats.followers ?? 0}</span>
                    <span style={{ marginLeft: 'auto' }}>★ {b.stats.rating ?? 0}</span>
                  </div>
                  {tab !== '发现' && (
                    <div style={{ display: 'flex', alignItems: 'center', gap: 6, marginTop: 8, fontSize: 11, color: 'var(--muted-foreground)', borderTop: '1px dashed #eee', paddingTop: 8 }}>
                      {tab === '追更' ? (
                        <>
                          <span>已更新至 <b style={{ color: 'var(--primary)' }}>{live.length}</b> 章</span>
                          <span style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap', flex: 1 }}>
                            {b.last_ch && <>· 最新：{b.last_ch}{b.last_ch_title ? ` ${b.last_ch_title}` : ''}</>}
                          </span>
                          {isNew && <span style={{ fontSize: 10, background: '#fee2e2', color: '#dc2626', padding: '1px 6px', borderRadius: 999, flexShrink: 0 }}>有新更新</span>}
                          <span style={{ flexShrink: 0, color: 'var(--border)' }}>更新于 {rel(updTs)}</span>
                        </>
                      ) : (
                        <>
                          <span style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap', flex: 1 }}>
                            {b.last_ch ? `最新章节 · ${b.last_ch}` : '暂无章节'}
                          </span>
                          <span style={{ flexShrink: 0, color: 'var(--border)' }}>收藏于 {rel(b.created_at as string)}</span>
                        </>
                      )}
                    </div>
                  )}
                </div>
                );
              })}
            </div>
          )}
          {!loading && list.length > 0 && list.length < total && (
            <div style={{ textAlign: 'center', padding: '18px 0 6px' }}>
              <button onClick={loadMore} style={{ padding: '8px 20px', borderRadius: 8, border: '1px solid var(--border)', background: 'var(--card)', color: 'var(--foreground)', cursor: 'pointer', fontSize: 13 }}>
                加载更多（已显示 {list.length} / {total}）
              </button>
            </div>
          )}
          {!loading && list.length === 0 && (
            <div style={{ textAlign: 'center', padding: '60px 0', color: 'var(--muted-foreground)' }}>
              <p style={{ fontSize: 15, margin: '0 0 8px' }}>
                {tab === '追更' ? '还没有追更的作品' : tab === '收藏' ? '还没有收藏的作品' : '暂无作品'}
              </p>
              <p style={{ fontSize: 13, margin: '0 0 16px' }}>{tab === '发现' ? '切换分类或调整搜索关键词' : '去发现页逛逛，看到喜欢的作品点「追更 / 收藏」'}</p>
              {tab !== '发现' && (
                <button onClick={() => { setTab('发现'); setQ(''); }} style={{ padding: '7px 16px', borderRadius: 8, border: 'none', background: 'var(--primary)', color: 'var(--primary-foreground)', cursor: 'pointer', fontSize: 13, fontWeight: 600 }}>
                  去发现页
                </button>
              )}
            </div>
          )}
        </div>
      )}

      {detail && !reader && (
        <div style={{ border: '1px solid #e5e7eb', borderRadius: 14, padding: 20, background: 'var(--card)' }}>
          <button onClick={() => setDetail(null)} style={{ marginBottom: 14, padding: '6px 12px', borderRadius: 8, border: '1px solid #ddd', background: 'var(--card)', cursor: 'pointer', fontSize: 12, display: 'flex', alignItems: 'center', gap: 4 }}>
            <ArrowLeft size={13} /> 返回市场
          </button>
          <div style={{ display: 'flex', gap: 16 }}>
            {detail.cover ? (
              <img src={api.resolveAsset(detail.cover)} alt={detail.title} style={{ width: 120, height: 158, borderRadius: 10, objectFit: 'cover', flexShrink: 0, background: '#eee' }} />
            ) : (
              <div style={{ width: 120, height: 158, borderRadius: 10, background: 'linear-gradient(135deg,#6366f1,#8b5cf6)', display: 'flex', alignItems: 'center', justifyContent: 'center', color: 'var(--primary-foreground)', fontSize: 14, fontWeight: 700, textAlign: 'center', padding: 8, boxSizing: 'border-box', flexShrink: 0 }}>{detail.title.slice(0, 6)}</div>
            )}
            <div style={{ flex: 1 }}>
              <h2 style={{ fontSize: 20, margin: 0 }}>{detail.title}</h2>
              <p style={{ fontSize: 13, color: 'var(--muted-foreground)', margin: '6px 0' }}>{detail.author} · {detail.genre} · 状态：{detail.status}</p>
              <p style={{ fontSize: 13, color: 'var(--foreground)', margin: '4px 0' }}>{detail.intro || '暂无简介'}</p>
              <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', margin: '8px 0' }}>
                {(detail.tags || []).map((t) => <span key={t} style={{ fontSize: 11, background: 'var(--muted)', padding: '2px 8px', borderRadius: 999, color: 'var(--muted-foreground)' }}>{t}</span>)}
              </div>
              <div style={{ display: 'flex', gap: 10, marginTop: 8 }}>
                <button onClick={() => toggle('follow', detail)} style={{ padding: '7px 16px', borderRadius: 8, border: 'none', background: detail.my_follow ? 'var(--border)' : 'var(--primary)', color: detail.my_follow ? 'var(--foreground)' : 'var(--primary-foreground)', cursor: 'pointer', fontSize: 13, fontWeight: 600 }}>
                  {detail.my_follow ? '已追更' : '追更'}
                </button>
                <button onClick={() => toggle('star', detail)} style={{ padding: '7px 16px', borderRadius: 8, border: '1px solid #fbbf24', background: detail.my_star ? '#fef3c7' : 'var(--card)', color: '#92400e', cursor: 'pointer', fontSize: 13, display: 'flex', alignItems: 'center', gap: 4 }}>
                  <Star size={13} /> {detail.my_star ? '已收藏' : '收藏'}
                </button>
              </div>
            </div>
          </div>

          <h3 style={{ fontSize: 15, margin: '20px 0 10px' }}>章节目录（{detail.chapters?.length || 0}）</h3>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(240px, 1fr))', gap: 8 }}>
            {(detail.chapters || []).map((c) => {
              const isPos = readPos[detail.id] === `${c.vol}:${c.ch}`;
              return (
                <div key={`${c.vol}-${c.ch}`} style={{ display: 'flex', alignItems: 'center', gap: 8, padding: '8px 10px', border: '1px solid #e5e7eb', borderRadius: 8, background: isPos ? '#eef2ff' : 'transparent' }}>
                  <span style={{ fontSize: 12, color: 'var(--primary)', cursor: 'pointer', flex: 1 }} onClick={() => openRead(detail, c.vol, c.ch)}>
                    {c.vol}-{c.ch} {c.title}（{c.word_count ?? '—'}字）
                  </span>
                  {isPos && <span style={{ fontSize: 10, background: 'var(--primary)', color: 'var(--primary-foreground)', padding: '2px 6px', borderRadius: 999 }}>读到</span>}
                  <span style={{ fontSize: 11, color: c.status === '已撤回' ? '#dc2626' : '#059669' }}>{c.status}</span>
                  <button onClick={() => chapterAction(c.status === '已撤回' ? 'reissue' : 'withdraw', detail, c)} style={{ fontSize: 11, padding: '3px 8px', borderRadius: 6, border: '1px solid #ddd', background: 'var(--card)', cursor: 'pointer', color: 'var(--muted-foreground)' }}>
                    {c.status === '已撤回' ? '重发' : '撤回'}
                  </button>
                </div>
              );
            })}
          </div>

          {detail.status === '已上架' ? (
            <button onClick={() => bookAction('down', detail)} style={{ marginTop: 14, padding: '7px 16px', borderRadius: 8, border: '1px solid #fca5a5', background: 'var(--card)', color: '#dc2626', cursor: 'pointer', fontSize: 13 }}>
              整书下架
            </button>
          ) : (
            <button onClick={() => bookAction('relist', detail)} style={{ marginTop: 14, padding: '7px 16px', borderRadius: 8, border: 'none', background: '#059669', color: 'var(--primary-foreground)', cursor: 'pointer', fontSize: 13 }}>
              重新上架
            </button>
          )}

          <h3 style={{ fontSize: 15, margin: '20px 0 10px' }}>书评（{(detail.reviews || []).length}）</h3>
          <div style={{ display: 'flex', gap: 8, marginBottom: 10 }}>
            <input value={reviewText} onChange={(e) => setReviewText(e.target.value)} placeholder="写一条书评…"
              style={{ flex: 1, padding: '8px 12px', borderRadius: 8, border: '1px solid #ddd', fontSize: 13 }} />
            <button onClick={() => addReview(detail)} style={{ padding: '8px 14px', borderRadius: 8, border: 'none', background: 'var(--primary)', color: 'var(--primary-foreground)', cursor: 'pointer', display: 'flex', alignItems: 'center', gap: 4, fontSize: 13 }}>
              <Send size={13} /> 发布
            </button>
          </div>
          {(detail.reviews || []).map((r, i) => (
            <div key={r.id || i} style={{ background: 'var(--muted)', padding: '8px 12px', borderRadius: 8, margin: '0 0 6px', display: 'flex', alignItems: 'center', gap: 8 }}>
              {editingReviewId === r.id ? (
                <>
                  <input autoFocus value={editReviewText} onChange={(e) => setEditReviewText(e.target.value)}
                    style={{ flex: 1, padding: '6px 10px', borderRadius: 6, border: '1px solid #ddd', fontSize: 13 }} />
                  <button onClick={() => saveEditReview(detail)} style={{ padding: '4px 10px', borderRadius: 6, border: 'none', background: 'var(--primary)', color: 'var(--primary-foreground)', cursor: 'pointer', fontSize: 12 }}>保存</button>
                  <button onClick={() => setEditingReviewId(null)} style={{ padding: '4px 10px', borderRadius: 6, border: '1px solid #ddd', background: 'var(--card)', cursor: 'pointer', fontSize: 12 }}>取消</button>
                </>
              ) : (
                <>
                  <span style={{ flex: 1, fontSize: 13, color: 'var(--muted-foreground)' }}>
                    <b>{r.author}</b> ★{r.rating}：{r.content}
                  </span>
                  {r.mine && (
                    <span style={{ display: 'flex', gap: 6 }}>
                      <button onClick={() => startEditReview(r)} style={{ padding: '3px 8px', borderRadius: 6, border: '1px solid #ddd', background: 'var(--card)', cursor: 'pointer', fontSize: 11, color: 'var(--muted-foreground)' }}>编辑</button>
                      <button onClick={() => deleteReview(detail, r.id)} style={{ padding: '3px 8px', borderRadius: 6, border: '1px solid #fca5a5', background: 'var(--card)', cursor: 'pointer', fontSize: 11, color: '#dc2626' }}>删除</button>
                    </span>
                  )}
                </>
              )}
            </div>
          ))}
        </div>
      )}

      {reader && (() => {
        const bg = readerStyle();
        return (
        <div style={{ border: '1px solid #e5e7eb', borderRadius: 14, padding: 20, background: bg.background, color: bg.color }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 16 }}>
            <button onClick={() => { setReader(null); setReadData(null); }} style={{ padding: '6px 12px', borderRadius: 8, border: '1px solid #ddd', background: 'var(--card)', color: 'var(--foreground)', cursor: 'pointer', fontSize: 12, display: 'flex', alignItems: 'center', gap: 4 }}>
              <ArrowLeft size={13} /> 返回详情
            </button>
            <strong style={{ fontSize: 15 }}>{reader.book.title} · 第{reader.ch}章 {readData?.title}</strong>
            {readData?.word_count && <span style={{ fontSize: 12, color: 'var(--muted-foreground)' }}>{readData.word_count} 字</span>}
            <span style={{ marginLeft: 'auto', display: 'flex', gap: 6, alignItems: 'center' }}>
              <span style={{ display: 'flex', gap: 4, marginRight: 8 }}>
                <button onClick={() => setFontSize((s) => Math.max(13, s - 2))} title="减小字号" style={{ width: 26, height: 26, borderRadius: 6, border: '1px solid #ddd', background: 'var(--card)', color: 'var(--foreground)', cursor: 'pointer', fontSize: 11 }}>A-</button>
                <button onClick={() => setFontSize((s) => Math.min(22, s + 2))} title="增大字号" style={{ width: 26, height: 26, borderRadius: 6, border: '1px solid #ddd', background: 'var(--card)', color: 'var(--foreground)', cursor: 'pointer', fontSize: 13 }}>A+</button>
              </span>
              <span style={{ display: 'flex', gap: 4, marginRight: 8 }}>
                {(['white', 'paper', 'dark'] as const).map((b) => (
                  <button key={b} onClick={() => setReaderBg(b)} title={b === 'white' ? '白底' : b === 'paper' ? '纸色护眼' : '深色夜读'}
                    style={{ width: 22, height: 22, borderRadius: 6, border: readerBg === b ? '2px solid #6366f1' : '1px solid #ccc', cursor: 'pointer',
                      background: b === 'white' ? '#fff' : b === 'paper' ? '#f7f3e8' : 'var(--foreground)' }} />
                ))}
              </span>
              <button disabled={reader.ch <= 1} onClick={() => openRead(reader.book, reader.vol, reader.ch - 1)} style={{ padding: '6px 12px', borderRadius: 8, border: '1px solid #ddd', background: 'var(--card)', color: 'var(--foreground)', cursor: reader.ch <= 1 ? 'not-allowed' : 'pointer', opacity: reader.ch <= 1 ? .5 : 1, fontSize: 12, display: 'flex', alignItems: 'center', gap: 4 }}>
                <ArrowLeft size={12} /> 上一章
              </button>
              <button onClick={() => openRead(reader.book, reader.vol, reader.ch + 1)} style={{ padding: '6px 12px', borderRadius: 8, border: '1px solid #ddd', background: 'var(--card)', color: 'var(--foreground)', cursor: 'pointer', fontSize: 12, display: 'flex', alignItems: 'center', gap: 4 }}>
                下一章 <ArrowRight size={12} />
              </button>
            </span>
          </div>
          {readData ? (
            <div style={{ fontSize, lineHeight: 1.9, color: bg.color, whiteSpace: 'pre-wrap', maxWidth: 720 }}>
              {readData.content}
            </div>
          ) : (
            <p style={{ color: '#dc2626', fontSize: 13 }}>章节当前不可读（已撤回或加载失败）</p>
          )}
        </div>
        );
      })()}
      <footer style={{ marginTop: 40, paddingTop: 16, borderTop: '1px solid var(--border)', display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 18, fontSize: 12, color: 'var(--muted-foreground)' }}>
        <span>OpenNovel · 平台内作品版权归作者所有</span>
        <a href="/terms" style={{ color: 'inherit', textDecoration: 'none' }}>用户协议</a>
        <a href="/privacy" style={{ color: 'inherit', textDecoration: 'none' }}>隐私政策</a>
        <a href="/guidelines" style={{ color: 'inherit', textDecoration: 'none' }}>内容规范</a>
      </footer>
    </main>
  );
}
