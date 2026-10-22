'use client';

import { useState } from 'react';
import { api } from '@/lib/api';

interface StoryToolsPanelProps {
  projectId: string;
  volume: number;
  chapter: number;
}

export function StoryToolsPanel({ projectId, volume, chapter }: StoryToolsPanelProps) {
  const [activeTab, setActiveTab] = useState<'sensitive' | 'hook' | 'foreshadow' | 'stuck'>('sensitive');
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<any>(null);

  const runSensitiveCheck = async () => {
    setLoading(true);
    try {
      const res = await api.post(`/projects/${projectId}/sensitive-check`, { volume, chapter });
      setResult(res.data);
    } catch (e) {
      setResult({ error: '检查失败' });
    }
    setLoading(false);
  };

  const runHookCheck = async () => {
    setLoading(true);
    try {
      const res = await api.post(`/projects/${projectId}/hook-check`, { volume, chapter });
      setResult(res.data);
    } catch (e) {
      setResult({ error: '检查失败' });
    }
    setLoading(false);
  };

  const runStuckRescue = async () => {
    setLoading(true);
    try {
      const res = await api.post(`/projects/${projectId}/stuck-rescue`, { volume, current_chapter: chapter });
      setResult(res.data);
    } catch (e) {
      setResult({ error: '生成失败' });
    }
    setLoading(false);
  };

  return (
    <div className="bg-white dark:bg-gray-900 rounded-lg border border-gray-200 dark:border-gray-700 p-4">
      <h3 className="text-sm font-semibold mb-3">网文工具</h3>
      
      <div className="flex gap-2 mb-3 flex-wrap">
        <button
          onClick={() => setActiveTab('sensitive')}
          className={`px-3 py-1 text-xs rounded ${activeTab === 'sensitive' ? 'bg-blue-600 text-white' : 'bg-gray-100 dark:bg-gray-800'}`}
        >
          敏感词预检
        </button>
        <button
          onClick={() => setActiveTab('hook')}
          className={`px-3 py-1 text-xs rounded ${activeTab === 'hook' ? 'bg-blue-600 text-white' : 'bg-gray-100 dark:bg-gray-800'}`}
        >
          章末钩子
        </button>
        <button
          onClick={() => setActiveTab('foreshadow')}
          className={`px-3 py-1 text-xs rounded ${activeTab === 'foreshadow' ? 'bg-blue-600 text-white' : 'bg-gray-100 dark:bg-gray-800'}`}
        >
          伏笔追踪
        </button>
        <button
          onClick={() => setActiveTab('stuck')}
          className={`px-3 py-1 text-xs rounded ${activeTab === 'stuck' ? 'bg-blue-600 text-white' : 'bg-gray-100 dark:bg-gray-800'}`}
        >
          卡文续命
        </button>
      </div>

      {activeTab === 'sensitive' && (
        <div>
          <button
            onClick={runSensitiveCheck}
            disabled={loading}
            className="px-4 py-2 bg-blue-600 text-white text-sm rounded disabled:opacity-50"
          >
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

      {activeTab === 'hook' && (
        <div>
          <button
            onClick={runHookCheck}
            disabled={loading}
            className="px-4 py-2 bg-blue-600 text-white text-sm rounded disabled:opacity-50"
          >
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

      {activeTab === 'stuck' && (
        <div>
          <button
            onClick={runStuckRescue}
            disabled={loading}
            className="px-4 py-2 bg-blue-600 text-white text-sm rounded disabled:opacity-50"
          >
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
    </div>
  );
}
