'use client';

import { useEffect, useState } from 'react';
import { api } from '@/lib/api';
import Link from 'next/link';
import { GitCompareArrows, History, BookOpen, ArrowLeft, RefreshCw, X } from 'lucide-react';

type ChapterVer = {
  volume: number;
  chapter: number;
  title: string;
  current_word_count: number;
  total_versions: number;
  versions: Array<{ version_id: string; created_at: string; word_count: number; is_backup?: boolean }>;
};

type DiffLine = { type: 'same' | 'added' | 'removed'; line: string };

export default function VersionsPage() {
  // 这里原来是写死的 '34c603d4'（一个不存在的项目），打开 /versions 必然报
  // "Project not found"；带 ?project= 进来也没用——首次 load 拿的还是那个假 id。
  const [projectId, setProjectId] = useState('');
  const [data, setData] = useState<{ chapters: ChapterVer[]; total_versions: number; total_words: number } | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [expanded, setExpanded] = useState<number | null>(null);
  const [fromSel, setFromSel] = useState<string | null>(null);
  const [toSel, setToSel] = useState<string | null>(null);

  const [diff, setDiff] = useState<DiffLine[] | null>(null);
  const [diffStats, setDiffStats] = useState<{ added: number; removed: number; same: number } | null>(null);
  const [diffMeta, setDiffMeta] = useState<string | null>(null);
  const [diffLoading, setDiffLoading] = useState(false);

  useEffect(() => {
    const q = new URLSearchParams(window.location.search).get('project');
    if (q) setProjectId(q);
  }, []);

  const load = async () => {
    if (!projectId) { setError(null); setData(null); return; }
    setLoading(true); setError(null); setDiff(null);
    try {
      const r = await api.listProjectVersions(projectId);
      if (!r.success) throw new Error((r as any).message || '加载失败');
      setData({ chapters: r.chapters || [], total_versions: r.total_versions || 0, total_words: r.total_words || 0 });
      setExpanded(null); setFromSel(null); setToSel(null);
    } catch (e: any) {
      setError(e.message || '加载失败');
    } finally {
      setLoading(false);
    }
  };

  // 等 URL 里的 ?project= 落到 state 之后再加载：否则首次 load 拿的是空 id，
  // 带参数进来也会空跑一次。
  useEffect(() => { load(); /* eslint-disable-next-line react-hooks/exhaustive-deps */ }, [projectId]);

  const toggleChapter = (key: number) => {
    if (expanded === key) { setExpanded(null); setFromSel(null); setToSel(null); setDiff(null); return; }
    setExpanded(key); setFromSel(null); setToSel(null); setDiff(null);
  };

  const pick = (vid: string, slot: 'from' | 'to') => {
    if (slot === 'from') setFromSel(vid);
    else setToSel(vid);
    setDiff(null);
  };

  const compare = async () => {
    if (expanded == null || !fromSel || !toSel || !data) return;
    const ch = data.chapters.find((c) => c.volume * 100 + c.chapter === expanded);
    if (!ch) return;
    setDiffLoading(true); setError(null);
    try {
      const r = await api.compareVersions(projectId, ch.volume, ch.chapter, fromSel, toSel);
      const lines = (r.diff || []) as DiffLine[];
      const st = r.stats as any;
      // 折叠超过 7 行的连续相同块：保留前 3 后 3 + 折叠提示
      const shown: DiffLine[] = [];
      let i = 0;
      while (i < lines.length) {
        if (lines[i].type !== 'same') { shown.push(lines[i]); i++; continue; }
        let j = i;
        while (j + 1 < lines.length && lines[j + 1].type === 'same') j++;
        const total = j - i + 1;
        if (total > 7) {
          for (let k = i; k < i + 3; k++) shown.push(lines[k]);
          shown.push({ type: 'same', line: `…（${total - 6} 行相同内容已折叠）` });
          for (let k = j - 2; k <= j; k++) shown.push(lines[k]);
        } else {
          for (let k = i; k <= j; k++) shown.push(lines[k]);
        }
        i = j + 1;
      }
      setDiff(shown);
      setDiffStats({ added: st?.added ?? 0, removed: st?.removed ?? 0, same: st?.same ?? 0 });
      setDiffMeta(`卷${ch.volume} 第${ch.chapter}章 · ${fromSel} → ${toSel}`);
    } catch (e: any) {
      setError('对比失败：' + (e.message || e));
    } finally {
      setDiffLoading(false);
    }
  };

  return (
    <main style={{ maxWidth: 1200, margin: '0 auto', padding: '32px 20px', fontFamily: 'system-ui, -apple-system, sans-serif' }}>
      <header style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 20 }}>
        <GitCompareArrows size={26} color="#6366f1" />
        <div>
          <h1 style={{ fontSize: 22, fontWeight: 700, margin: 0 }}>项目版本管理 · 章节版本对比</h1>
          <p style={{ margin: '2px 0 0', color: '#666', fontSize: 13 }}>项目级版本概览 → 选择任一章节的两个版本 → 行级对比</p>
        </div>
        <Link href="/workspace" style={{ marginLeft: 'auto', fontSize: 13, color: '#6366f1' }}>← 返回工作台</Link>
      </header>

      <div style={{ display: 'flex', gap: 8, marginBottom: 16, alignItems: 'center' }}>
        <input value={projectId} onChange={(e) => setProjectId(e.target.value)} placeholder="项目 ID"
          style={{ flex: 1, padding: '8px 12px', borderRadius: 8, border: '1px solid #ddd', fontSize: 13 }} />
        <button onClick={load} style={{ padding: '8px 14px', borderRadius: 8, border: 'none', background: '#6366f1', color: '#fff', cursor: 'pointer', fontWeight: 600, fontSize: 13, display: 'flex', alignItems: 'center', gap: 4 }}>
          <RefreshCw size={14} /> 加载
        </button>
      </div>

      {error && <p style={{ color: '#dc2626', background: '#fee2e2', padding: 10, borderRadius: 8, fontSize: 13 }}>{error}</p>}
      {!projectId && !loading && (
        <p style={{ color: '#666', fontSize: 13 }}>
          请填写项目 ID，或从工作台「版本」入口进来（那条链接会自动带上 project 参数）。
        </p>
      )}
      {loading && <p style={{ color: '#666', fontSize: 13 }}>加载中…</p>}

      {data && (
        <div style={{ marginBottom: 14, fontSize: 13, color: '#555', display: 'flex', gap: 16, flexWrap: 'wrap' }}>
          <span>📖 章节：<b>{data.chapters.length}</b></span>
          <span>📦 版本总数：<b>{data.total_versions}</b></span>
          <span>✍️ 当前总字数：<b>{data.total_words.toLocaleString()}</b></span>
        </div>
      )}

      {data && data.chapters.length === 0 && !loading && (
        <p style={{ color: '#999', fontSize: 13 }}>该项目暂无章节（或尚无版本记录）。</p>
      )}

      <div style={{ display: 'grid', gridTemplateColumns: '420px 1fr', gap: 16, alignItems: 'start' }}>
        <div style={{ display: 'grid', gap: 8 }}>
          {data?.chapters.map((c) => {
            const key = c.volume * 100 + c.chapter;
            const isOpen = expanded === key;
            // 正文首行常写「# 第1章」或「# 第004章 百草堂异变，丹城暗流」，
            // 标题原样拼在「卷1 第N章」后面会重复；这里只剥掉「第N章」前缀，保留真实章名
            const titleRest = (c.title || '').trim().replace(/^第\s*0*\d+\s*章\s*[·:：\-—]?\s*/, '');
            return (
              <div key={key} style={{ border: isOpen ? '1px solid #6366f1' : '1px solid #e5e7eb', borderRadius: 10, background: '#fff', overflow: 'hidden' }}>
                <div onClick={() => toggleChapter(key)} style={{ padding: '10px 12px', cursor: 'pointer', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 8, minWidth: 0 }}>
                    <BookOpen size={14} color="#6366f1" style={{ flexShrink: 0 }} />
                    <span style={{ fontSize: 13, fontWeight: 600, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                      卷{c.volume} 第{c.chapter}章{titleRest ? ` · ${titleRest}` : ''}
                    </span>
                  </div>
                  <div style={{ fontSize: 12, color: '#999', flexShrink: 0 }}>
                    {c.current_word_count.toLocaleString()} 字 · {c.total_versions} 个版本 <span style={{ color: '#6366f1' }}>{isOpen ? '▲' : '▼'}</span>
                  </div>
                </div>
                {isOpen && (
                  <div style={{ padding: '0 12px 12px', display: 'grid', gap: 6 }}>
                    <p style={{ margin: 0, fontSize: 12, color: '#6b7280' }}>选择两个版本后点「对比」：先点一个设为基础，再点一个设为对照</p>
                    {c.versions.length === 0 ? (
                      <p style={{ margin: 0, fontSize: 12, color: '#999' }}>暂无版本（写入章节 / 恢复时会自动备份）</p>
                    ) : (
                      c.versions.map((v) => (
                        <div key={v.version_id} style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 12, background: '#f9fafb', borderRadius: 8, padding: '6px 10px' }}>
                          <span style={{ fontFamily: 'monospace', fontSize: 12 }}>{v.version_id}</span>
                          <span style={{ color: '#999', marginLeft: 4 }}>{v.word_count} 字{v.is_backup ? ' · 备份' : ''}</span>
                          <div style={{ marginLeft: 'auto', display: 'flex', gap: 4 }}>
                            <button onClick={() => pick(v.version_id, 'from')}
                              style={{ padding: '2px 8px', borderRadius: 6, border: fromSel === v.version_id ? '1px solid #6366f1' : '1px solid #d1d5db', background: fromSel === v.version_id ? '#eef2ff' : '#fff', color: '#3730a3', cursor: 'pointer', fontSize: 11 }}>基础</button>
                            <button onClick={() => pick(v.version_id, 'to')}
                              style={{ padding: '2px 8px', borderRadius: 6, border: toSel === v.version_id ? '1px solid #059669' : '1px solid #d1d5db', background: toSel === v.version_id ? '#ecfdf5' : '#fff', color: '#065f46', cursor: 'pointer', fontSize: 11 }}>对照</button>
                          </div>
                        </div>
                      ))
                    )}
                    <button onClick={compare} disabled={!fromSel || !toSel || fromSel === toSel}
                      style={{ padding: '7px 12px', borderRadius: 8, border: 'none', background: !fromSel || !toSel || fromSel === toSel ? '#e5e7eb' : '#6366f1', color: !fromSel || !toSel || fromSel === toSel ? '#9ca3af' : '#fff', cursor: !fromSel || !toSel || fromSel === toSel ? 'not-allowed' : 'pointer', fontSize: 13, fontWeight: 600 }}>
                      对比版本
                    </button>
                  </div>
                )}
              </div>
            );
          })}
        </div>

        <div style={{ border: '1px solid #e5e7eb', borderRadius: 14, padding: 20, background: '#fff', minHeight: 320 }}>
          {!diff && !diffLoading && (
            <p style={{ color: '#999', fontSize: 13, margin: 0 }}>
              在左侧选择一个章节，勾选「基础 / 对照」两个版本后点击「对比版本」。
              对比视图：<span style={{ color: '#dc2626' }}>红底删除</span> · <span style={{ color: '#047857' }}>绿底新增</span> · 灰底相同（连续相同行折叠）。
            </p>
          )}
          {diffLoading && <p style={{ color: '#666', fontSize: 13 }}>对比中…</p>}
          {diffMeta && <p style={{ margin: '0 0 10px', fontSize: 13, color: '#374151', fontWeight: 600 }}>📊 {diffMeta}</p>}
          {diffStats && diff && (
            <p style={{ margin: '0 0 12px', fontSize: 12, color: '#555' }}>
              <span style={{ color: '#047857' }}>+{diffStats.added} 新增</span>
              <span style={{ marginLeft: 8, color: '#dc2626' }}>−{diffStats.removed} 删除</span>
              <span style={{ marginLeft: 8, color: '#9ca3af' }}>{diffStats.same} 相同（含折叠）</span>
            </p>
          )}
          {diff && (
            <div style={{ background: '#f9fafb', borderRadius: 10, border: '1px solid #e5e7eb', overflow: 'auto', maxHeight: 620 }}>
              {diff.map((d, i) => (
                <div key={i} style={{
                  padding: '3px 12px', fontSize: 12.5, lineHeight: 1.7, whiteSpace: 'pre-wrap', fontFamily: 'ui-monospace, monospace',
                  background: d.type === 'added' ? '#dcfce7' : d.type === 'removed' ? '#fee2e2' : 'transparent',
                  color: d.type === 'added' ? '#14532d' : d.type === 'removed' ? '#7f1d1d' : '#374151',
                  borderLeft: d.type === 'added' ? '3px solid #22c55e' : d.type === 'removed' ? '3px solid #ef4444' : '3px solid transparent',
                }}>
                  <span style={{ color: '#9ca3af', marginRight: 8, userSelect: 'none' }}>{d.type === 'added' ? '+' : d.type === 'removed' ? '−' : ' '}</span>
                  {d.line || '␣'}
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </main>
  );
}
