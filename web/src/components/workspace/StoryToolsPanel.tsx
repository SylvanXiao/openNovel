'use client';

import { useState } from 'react';
import { api } from '@/lib/api';

interface StoryToolsPanelProps {
  projectId: string;
  volume: number;
  chapter: number;
}

type TabKey = 'sensitive' | 'hook' | 'foreshadow' | 'stuck' | 'shuang' | 'dropout' | 'platform' | 'preview' | 'dialogue';

const TABS: { key: TabKey; label: string }[] = [
  { key: 'sensitive', label: '敏感词' },
  { key: 'hook', label: '钩子' },
  { key: 'foreshadow', label: '伏笔' },
  { key: 'stuck', label: '卡文' },
  { key: 'shuang', label: '爽点' },
  { key: 'dropout', label: '弃书' },
  { key: 'platform', label: '平台' },
  { key: 'preview', label: '预告' },
  { key: 'dialogue', label: '对话' },
];

export function StoryToolsPanel({ projectId, volume, chapter }: StoryToolsPanelProps) {
  const [activeTab, setActiveTab] = useState<TabKey>('sensitive');
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<any>(null);

  const run = async (url: string, body: any = {}) => {
    setLoading(true);
    setResult(null);
    try {
      const res = await api.post(url, body);
      setResult(res.data);
    } catch (e) {
      setResult({ error: '请求失败' });
    }
    setLoading(false);
  };

  return (
    <div className="bg-white dark:bg-gray-900 rounded-lg border border-gray-200 dark:border-gray-700 p-4">
      <h3 className="text-sm font-semibold mb-3">网文工具</h3>
      
      <div className="flex gap-1.5 mb-3 flex-wrap">
        {TABS.map(t => (
          <button
            key={t.key}
            onClick={() => setActiveTab(t.key)}
            className={`px-2.5 py-1 text-xs rounded ${activeTab === t.key ? 'bg-blue-600 text-white' : 'bg-gray-100 dark:bg-gray-800'}`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {/* 敏感词预检 */}
      {activeTab === 'sensitive' && (
        <div>
          <button onClick={() => run(`/projects/${projectId}/sensitive-check`, { volume, chapter })} disabled={loading}
            className="px-4 py-2 bg-blue-600 text-white text-sm rounded disabled:opacity-50">
            {loading ? '检查中...' : '开始检查'}
          </button>
          {result && (
            <div className="mt-3 text-xs">
              <p className="mb-1">共发现 {result.total || 0} 处问题</p>
              {result.issues && Object.entries(result.issues).map(([cat, items]: [string, any]) => (
                <div key={cat} className="mt-2">
                  <p className="font-medium">{cat}:</p>
                  {items.map((item: any, i: number) => (
                    <p key={i} className="text-gray-600 dark:text-gray-400">
                      {item.word} ({item.count}次)
                    </p>
                  ))}
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* 章末钩子 */}
      {activeTab === 'hook' && (
        <div>
          <button onClick={() => run(`/projects/${projectId}/hook-check`, { volume, chapter })} disabled={loading}
            className="px-4 py-2 bg-blue-600 text-white text-sm rounded disabled:opacity-50">
            {loading ? '分析中...' : '分析章末'}
          </button>
          {result && (
            <div className="mt-3 text-xs">
              <p>评分：{result.score}/100 ({result.level})</p>
              <div className="mt-2 space-y-1">
                <p>悬念：{result.has_suspense ? '✓' : '✗'}</p>
                <p>反转：{result.has_reversal ? '✓' : '✗'}</p>
                <p>冲突：{result.has_conflict ? '✓' : '✗'}</p>
                <p>情绪：{result.has_emotion ? '✓' : '✗'}</p>
              </div>
            </div>
          )}
        </div>
      )}

      {/* 卡文续命 */}
      {activeTab === 'stuck' && (
        <div>
          <button onClick={() => run(`/projects/${projectId}/stuck-rescue`, { volume, current_chapter: chapter })} disabled={loading}
            className="px-4 py-2 bg-blue-600 text-white text-sm rounded disabled:opacity-50">
            {loading ? '生成中...' : '给我思路'}
          </button>
          {result && result.options && (
            <div className="mt-3 text-xs space-y-2">
              {result.options.map((opt: any, i: number) => (
                <div key={i} className="p-2 bg-gray-50 dark:bg-gray-800 rounded">
                  <p className="font-medium">{opt.title}</p>
                  <p className="text-gray-600 dark:text-gray-400 mt-1">{opt.summary}</p>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* 爽点密度 */}
      {activeTab === 'shuang' && (
        <div>
          <button onClick={() => run(`/projects/${projectId}/shuang-analysis`, { volume, chapter })} disabled={loading}
            className="px-4 py-2 bg-blue-600 text-white text-sm rounded disabled:opacity-50">
            {loading ? '分析中...' : '分析爽点'}
          </button>
          {result && (
            <div className="mt-3 text-xs">
              <p>爽点密度：{result.density}/千字 ({result.level})</p>
              <div className="mt-2 space-y-1">
                {result.details && Object.entries(result.details).map(([cat, count]: [string, any]) => (
                  <p key={cat}>{cat}：{count}次</p>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {/* 弃书预判 */}
      {activeTab === 'dropout' && (
        <div>
          <button onClick={() => run(`/projects/${projectId}/dropout-analysis`, { volume, chapter })} disabled={loading}
            className="px-4 py-2 bg-blue-600 text-white text-sm rounded disabled:opacity-50">
            {loading ? '分析中...' : '弃书风险'}
          </button>
          {result && (
            <div className="mt-3 text-xs">
              <p>风险等级：{result.level} ({result.dropout_score}分)</p>
              <div className="mt-2 space-y-1">
                {result.issues && result.issues.map((iss: any, i: number) => (
                  <p key={i} className="text-orange-600">⚠ {iss.type}：{iss.desc}</p>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {/* 平台检查 */}
      {activeTab === 'platform' && (
        <div>
          <button onClick={() => run(`/projects/${projectId}/platform-check?platform=qidian`, { volume, chapter })} disabled={loading}
            className="px-4 py-2 bg-blue-600 text-white text-sm rounded disabled:opacity-50">
            {loading ? '检查中...' : '起点规则检查'}
          </button>
          {result && (
            <div className="mt-3 text-xs">
              <p>平台：{result.platform}</p>
              <p>字数：{result.total_words}</p>
              <div className="mt-2 space-y-1">
                {result.issues && result.issues.map((iss: any, i: number) => (
                  <p key={i} className="text-orange-600">⚠ {iss.type}：{iss.desc}</p>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {/* 章末预告 */}
      {activeTab === 'preview' && (
        <div>
          <button onClick={() => run(`/projects/${projectId}/chapter-preview`, { volume, chapter })} disabled={loading}
            className="px-4 py-2 bg-blue-600 text-white text-sm rounded disabled:opacity-50">
            {loading ? '生成中...' : '生成预告'}
          </button>
          {result && (
            <div className="mt-3 text-xs p-2 bg-gray-50 dark:bg-gray-800 rounded">
              <p>{result.preview}</p>
            </div>
          )}
        </div>
      )}

      {/* 对话检查 */}
      {activeTab === 'dialogue' && (
        <div>
          <button onClick={() => run(`/projects/${projectId}/dialogue-check`, { volume, chapter })} disabled={loading}
            className="px-4 py-2 bg-blue-600 text-white text-sm rounded disabled:opacity-50">
            {loading ? '检查中...' : '对话风格检查'}
          </button>
          {result && (
            <div className="mt-3 text-xs">
              <p>共 {result.total} 句对话，平均 {result.avg_len} 字</p>
              <div className="mt-2 space-y-1">
                {result.issues && result.issues.map((iss: any, i: number) => (
                  <p key={i} className="text-orange-600">⚠ {iss.type}：{iss.desc}</p>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {/* 伏笔追踪（占位） */}
      {activeTab === 'foreshadow' && (
        <div className="text-xs text-gray-500">
          伏笔追踪功能开发中...
        </div>
      )}
    </div>
  );
}
