'use client';

import { useCallback, useEffect, useState } from 'react';
import { RefreshCw, UserCheck, X } from 'lucide-react';
import { api, type TruthSuggestion, type TruthSuggestionSlots } from '@/lib/api';

interface TruthSuggestionPanelProps {
  projectId: string;
}

const HINT_LABELS: Record<string, string> = {
  injury: '伤势',
  item: '道具',
  relation: '关系',
  emotion: '情绪',
};

function SlotChips({ slots }: { slots?: TruthSuggestionSlots }) {
  const location = slots?.location || '';
  const inventory = slots?.inventory ?? [];
  const abilities = slots?.abilities ?? [];
  const relations = slots?.relations ?? [];
  if (!location && !inventory.length && !abilities.length && !relations.length) return null;

  const chip = (label: string, text: string, key: string) => (
    <span key={key} className="px-1.5 py-0.5 rounded text-[10px]" style={{ color: 'var(--muted-foreground)', backgroundColor: 'var(--card)' }}>
      {label} · {text}
    </span>
  );

  return (
    <div className="flex flex-wrap gap-1.5 mb-2">
      {location && chip('位置', location, `loc-${location}`)}
      {inventory.map((i) => chip('道具', i, `inv-${i}`))}
      {abilities.map((a) => chip('能力', a, `abl-${a}`))}
      {relations.map((r) => chip('关系', `${r.target}（${r.stance}）`, `rel-${r.target}`))}
    </div>
  );
}

/**
 * 真相状态建议回填队列（P0-2）。
 * 摘要中抽出的角色变化先进待确认队列；作者逐条接受 / 驳回，接受才写入角色档案备注，
 * 不自动覆盖位置 / 道具 / 关系等手写字段。
 */
export function TruthSuggestionPanel({ projectId }: TruthSuggestionPanelProps) {
  const [items, setItems] = useState<TruthSuggestion[]>([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState('');
  const [busyId, setBusyId] = useState<string>('');

  const load = useCallback(async () => {
    if (!projectId) return;
    setLoading(true);
    setError('');
    try {
      const res = await api.getTruthSuggestions(projectId, 'pending');
      setItems(res.suggestions || []);
    } catch {
      setError('建议队列读取失败');
      setItems([]);
    } finally {
      setLoading(false);
    }
  }, [projectId]);

  useEffect(() => {
    load();
  }, [load]);

  const refresh = async () => {
    if (!projectId) return;
    setRefreshing(true);
    setError('');
    try {
      await api.refreshTruthSuggestions(projectId);
      await load();
    } catch {
      setError('刷新建议失败');
    } finally {
      setRefreshing(false);
    }
  };

  const resolve = async (id: string, action: 'accept' | 'reject') => {
    setBusyId(id);
    setError('');
    try {
      await api.resolveTruthSuggestion(projectId, id, action);
      setItems((prev) => prev.filter((s) => s.id !== id));
    } catch {
      setError('操作失败，请重试');
    } finally {
      setBusyId('');
    }
  };

  return (
    <div className="rounded-lg border p-4 mb-3" style={{ borderColor: 'var(--border)', backgroundColor: 'var(--card)' }}>
      <div className="flex items-center gap-2 mb-1">
        <UserCheck size={16} style={{ color: 'var(--primary)' }} />
        <h3 className="text-sm font-semibold" style={{ color: 'var(--foreground)' }}>真相待确认</h3>
        <span className="ml-auto text-xs" style={{ color: 'var(--muted-foreground)' }}>
          {loading ? '加载中…' : `${items.length} 条待确认`}
        </span>
        <button
          onClick={refresh}
          disabled={refreshing}
          className="text-xs inline-flex items-center gap-1 px-2 py-1 rounded disabled:opacity-50"
          style={{ color: 'var(--muted-foreground)', backgroundColor: 'var(--muted)' }}
          title="从章节摘要重新抽取建议"
        >
          <RefreshCw size={12} className={refreshing ? 'animate-spin' : ''} /> 刷新
        </button>
      </div>
      <p className="text-[10px] mb-3" style={{ color: 'var(--muted-foreground)', opacity: 0.8 }}>
        以下来自章节摘要的角色变化，需人工确认后才写入档案；备注追加进人物信息，位置/道具/能力/关系同样经确认落库，不覆盖手写设定。
      </p>

      {error && <p className="text-xs mb-2" style={{ color: '#dc2626' }}>{error}</p>}

      {!loading && items.length === 0 ? (
        <p className="text-xs opacity-60" style={{ color: 'var(--muted-foreground)' }}>
          暂无待确认的真相建议。
        </p>
      ) : (
        <div className="space-y-2">
          {items.map((s) => (
            <div key={s.id} className="p-3 rounded-lg" style={{ backgroundColor: 'var(--muted)' }}>
              <div className="flex items-center gap-2 text-xs mb-1">
                <b style={{ color: 'var(--foreground)' }}>{s.character}</b>
                <span style={{ color: 'var(--muted-foreground)' }}>第 {s.volume} 卷 · 第 {s.chapter} 章</span>
                {s.hints.map((h) => (
                  <span key={h} className="px-1.5 py-0.5 rounded text-[10px]" style={{ color: 'var(--muted-foreground)', backgroundColor: 'var(--card)' }}>
                    {HINT_LABELS[h] || h}
                  </span>
                ))}
              </div>
              <p className="text-sm leading-relaxed mb-2" style={{ color: 'var(--foreground)' }}>{s.value}</p>
              <SlotChips slots={s.slots} />
              <div className="flex gap-2">
                <button
                  onClick={() => resolve(s.id, 'accept')}
                  disabled={busyId === s.id}
                  className="text-xs px-2.5 py-1 rounded disabled:opacity-50"
                  style={{ backgroundColor: 'color-mix(in srgb, #16a34a 15%, transparent)', color: '#16a34a' }}
                >
                  接受写入
                </button>
                <button
                  onClick={() => resolve(s.id, 'reject')}
                  disabled={busyId === s.id}
                  className="text-xs inline-flex items-center gap-1 px-2.5 py-1 rounded disabled:opacity-50"
                  style={{ color: 'var(--muted-foreground)', backgroundColor: 'var(--card)' }}
                >
                  <X size={12} /> 驳回
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
