'use client';

// 真相文件面板（从 workspace/page.tsx 拆分）
import { useState, useEffect } from 'react';
import { Loader2, Brain, RefreshCw, Globe, User, Target } from 'lucide-react';
import { API_URL } from './workspaceUtils';

export function TruthFilePanel({ projectId }: { projectId?: string }) {
  const [truthData, setTruthData] = useState<{
    world_state: any;
    summaries: any[];
    resources: any;
    interactions: any;
    emotional_arcs: any;
    snapshots: any[];
  } | null>(null);
  const [loading, setLoading] = useState(false);
  const [regenerating, setRegenerating] = useState(false);
  const [activeTab, setActiveTab] = useState<'state' | 'summaries' | 'hooks' | 'matrix'>('state');

  useEffect(() => {
    if (projectId) {
      loadTruthData();
    }
  }, [projectId]);

  const loadTruthData = async () => {
    if (!projectId) return;
    setLoading(true);
    try {
      const response = await fetch(`${API_URL}/projects/${projectId}/truth/status`);
      if (response.ok) {
        const data = await response.json();
        setTruthData(data);
      }
    } catch (error) {
      console.error('加载真相文件失败:', error);
    } finally {
      setLoading(false);
    }
  };

  const regenerateTruthData = async () => {
    if (!projectId) return;
    setRegenerating(true);
    try {
      const response = await fetch(`${API_URL}/projects/${projectId}/truth/regenerate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ start_volume: 1, start_chapter: 1, max_chapters: 0 }),
      });
      if (response.ok) {
        const result = await response.json();
        console.log('刷新真相数据结果:', result);
        // 重新加载数据
        await loadTruthData();
      }
    } catch (error) {
      console.error('刷新真相数据失败:', error);
    } finally {
      setRegenerating(false);
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center py-8">
        <Loader2 className="w-6 h-6 animate-spin" style={{ color: 'var(--primary)' }} />
      </div>
    );
  }

  if (!truthData) {
    return (
      <div className="text-center py-8" style={{ color: 'var(--muted-foreground)' }}>
        <Brain size={32} className="mx-auto mb-2 opacity-50" />
        <p className="text-sm">暂无真相文件数据</p>
        <p className="text-xs mt-1">开始创作后将自动生成</p>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {/* 操作按钮 */}
      <div className="flex justify-between items-center">
        {/* 子标签 */}
        <div className="flex gap-2 text-xs">
        {[
          { id: 'state', label: '世界状态' },
          { id: 'summaries', label: '章节摘要' },
          { id: 'hooks', label: '伏笔追踪' },
          { id: 'matrix', label: '角色矩阵' },
        ].map((tab) => (
          <button
            key={tab.id}
            onClick={() => setActiveTab(tab.id as any)}
            className="px-2 py-1 rounded transition-colors"
            style={{
              backgroundColor: activeTab === tab.id ? 'var(--primary)' : 'var(--muted)',
              color: activeTab === tab.id ? 'white' : 'var(--foreground)',
            }}
          >
            {tab.label}
          </button>
        ))}
        </div>
        {/* 刷新按钮 */}
        <button
          onClick={regenerateTruthData}
          disabled={regenerating}
          className="flex items-center gap-1 px-2 py-1 text-xs rounded transition-colors disabled:opacity-50"
          style={{
            backgroundColor: 'var(--primary)',
            color: 'white',
          }}
          title="重新生成所有章节的真相数据"
        >
          {regenerating ? (
            <>
              <Loader2 size={12} className="animate-spin" />
              <span>处理中...</span>
            </>
          ) : (
            <>
              <RefreshCw size={12} />
              <span>刷新数据</span>
            </>
          )}
        </button>
      </div>

      {/* 世界状态 */}
      {activeTab === 'state' && (
        <div className="space-y-3">
          <div className="p-3 rounded-lg" style={{ backgroundColor: 'var(--muted)' }}>
            <h4 className="text-sm font-medium mb-2 flex items-center gap-2">
              <Globe size={14} style={{ color: 'var(--primary)' }} />
              当前世界
            </h4>
            <div className="text-xs space-y-1" style={{ color: 'var(--muted-foreground)' }}>
              <p>时间：{truthData.world_state?.world_time || '未设定'}</p>
              <p>地点：{truthData.world_state?.world_location || '未设定'}</p>
              <p>当前章节：第{truthData.world_state?.current_chapter || 0}章</p>
            </div>
          </div>

          {/* 角色状态 */}
          <div className="p-3 rounded-lg" style={{ backgroundColor: 'var(--muted)' }}>
            <h4 className="text-sm font-medium mb-2 flex items-center gap-2">
              <User size={14} style={{ color: 'var(--primary)' }} />
              角色状态
            </h4>
            <div className="space-y-2">
              {Object.entries(truthData.world_state?.characters || {}).slice(0, 5).map(([name, state]: [string, any]) => (
                <div key={name} className="text-xs p-2 rounded" style={{ backgroundColor: 'var(--background)' }}>
                  <div className="font-medium">{name}</div>
                  <div style={{ color: 'var(--muted-foreground)' }}>
                    {state.location && `📍 ${state.location}`}
                    {state.status && ` · ${state.status}`}
                  </div>
                </div>
              ))}
              {Object.keys(truthData.world_state?.characters || {}).length === 0 && (
                <p className="text-xs" style={{ color: 'var(--muted-foreground)' }}>暂无角色状态</p>
              )}
            </div>
          </div>
        </div>
      )}

      {/* 章节摘要 */}
      {activeTab === 'summaries' && (
        <div className="space-y-3">
          <div className="flex items-center justify-between text-xs">
            <span style={{ color: 'var(--muted-foreground)' }}>
              共 {((truthData.summaries as any)?.total) || 0} 章摘要
            </span>
          </div>
          <div className="space-y-2 max-h-96 overflow-y-auto">
            {(((truthData.summaries as any)?.latest) ? [(truthData.summaries as any).latest] : []).map((summary: any, idx: number) => (
              <div key={idx} className="p-3 rounded-lg" style={{ backgroundColor: 'var(--muted)' }}>
                <div className="font-medium text-sm mb-2">
                  第{summary.volume}卷 第{summary.chapter}章
                </div>
                {summary.characters_appeared?.length > 0 && (
                  <div className="text-xs mb-1" style={{ color: 'var(--muted-foreground)' }}>
                    出场：{summary.characters_appeared.join('、')}
                  </div>
                )}
                {summary.key_events?.length > 0 && (
                  <div className="text-xs space-y-1">
                    {summary.key_events.slice(0, 3).map((event: string, i: number) => (
                      <p key={i}>• {event}</p>
                    ))}
                  </div>
                )}
                <div className="text-xs mt-2" style={{ color: 'var(--muted-foreground)' }}>
                  字数：{summary.word_count?.toLocaleString() || 0}
                </div>
              </div>
            ))}
            {(!(truthData.summaries as any)?.latest) && (
              <p className="text-xs text-center py-4" style={{ color: 'var(--muted-foreground)' }}>
                暂无章节摘要
              </p>
            )}
          </div>
        </div>
      )}

      {/* 伏笔追踪 */}
      {activeTab === 'hooks' && (
        <div className="space-y-3">
          <div className="p-3 rounded-lg" style={{ backgroundColor: 'var(--muted)' }}>
            <h4 className="text-sm font-medium mb-2 flex items-center gap-2">
              <Target size={14} style={{ color: 'var(--primary)' }} />
              伏笔统计
            </h4>
            <div className="grid grid-cols-3 gap-2 text-center text-xs">
              <div>
                <div className="text-lg font-bold" style={{ color: 'var(--primary)' }}>
                  {(truthData.interactions as any)?.total || 0}
                </div>
                <div style={{ color: 'var(--muted-foreground)' }}>总计</div>
              </div>
              <div>
                <div className="text-lg font-bold text-yellow-500">
                  {(truthData.emotional_arcs?.by_character && Object.values(truthData.emotional_arcs.by_character).reduce((a: number, b: any) => a + b, 0)) || 0}
                </div>
                <div style={{ color: 'var(--muted-foreground)' }}>待回收</div>
              </div>
              <div>
                <div className="text-lg font-bold text-green-500">
                  {Math.round((((truthData.interactions as any)?.total || 0) - ((truthData.emotional_arcs?.by_character && Object.values(truthData.emotional_arcs.by_character).reduce((a: number, b: any) => a + b, 0)) || 0)) / Math.max((truthData.interactions as any)?.total || 1, 1) * 100)}%
                </div>
                <div style={{ color: 'var(--muted-foreground)' }}>回收率</div>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* 角色矩阵 */}
      {activeTab === 'matrix' && (
        <div className="space-y-3">
          <div className="p-3 rounded-lg" style={{ backgroundColor: 'var(--muted)' }}>
            <h4 className="text-sm font-medium mb-2 flex items-center gap-2">
              <User size={14} style={{ color: 'var(--primary)' }} />
              角色交互矩阵
            </h4>
            <div className="text-xs space-y-2">
              {Object.entries((truthData.interactions as any)?.matrix || {}).slice(0, 5).map(([char1, relations]: [string, any]) => (
                <div key={char1} className="p-2 rounded" style={{ backgroundColor: 'var(--background)' }}>
                  <div className="font-medium">{char1}</div>
                  <div className="flex flex-wrap gap-1 mt-1">
                    {Object.entries(relations).slice(0, 4).map(([char2, count]: [string, any]) => (
                      <span key={char2} className="px-1 rounded text-xs" style={{ backgroundColor: 'var(--muted)' }}>
                        {char2}: {count}次
                      </span>
                    ))}
                  </div>
                </div>
              ))}
              {Object.keys((truthData.interactions as any)?.matrix || {}).length === 0 && (
                <p style={{ color: 'var(--muted-foreground)' }}>暂无交互记录</p>
              )}
            </div>
          </div>
        </div>
      )}

      {/* 快照信息 */}
      {(truthData.snapshots as any)?.total > 0 && (
        <div className="p-3 rounded-lg text-xs" style={{ backgroundColor: 'var(--muted)' }}>
          <div className="flex items-center justify-between">
            <span style={{ color: 'var(--muted-foreground)' }}>
              📦 状态快照：{(truthData.snapshots as any).total} 个
            </span>
            <span style={{ color: 'var(--muted-foreground)' }}>
              最新：第{(truthData.snapshots as any).latest?.chapter}章
            </span>
          </div>
        </div>
      )}
    </div>
  );
}
