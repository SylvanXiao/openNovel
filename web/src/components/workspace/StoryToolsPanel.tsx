'use client';

import { useEffect, useState } from 'react';
import { api } from '@/lib/api';
import { ChapterCardEditor } from './ChapterCardEditor';

interface StoryToolsPanelProps {
  projectId: string;
  volume: number;
  chapter: number;
}

type TabKey = 'fullCheck' | 'commentAnalysis' | 'writingStats' | 'sensitive' | 'hook' | 'foreshadow' | 'stuck' | 'shuang' | 'dropout' | 'platform' | 'preview' | 'dialogue' | 'titleAnalysis' | 'sensitiveManage' | 'outlineSplit' | 'characterCheck' | 'cliff' | 'wordCheck' | 'repeatCheck' | 'immersiveCheck' | 'rewrite' | 'continuityCheck' | 'characterRelations' | 'chapterCard';

const TAB_GROUPS: { label: string; tabs: { key: TabKey; label: string }[] }[] = [
  {
    label: '一键检查',
    tabs: [
      { key: 'fullCheck', label: '🚀 综合检查' },
      { key: 'commentAnalysis', label: '💬 评论分析' },
      { key: 'writingStats', label: '📊 写作统计' },
    ],
  },
  {
    label: '基础检查',
    tabs: [
      { key: 'sensitive', label: '敏感词' },
      { key: 'hook', label: '钩子' },
      { key: 'foreshadow', label: '伏笔' },
      { key: 'cliff', label: '断章点' },
      { key: 'wordCheck', label: '字数' },
    ],
  },
  {
    label: '写作辅助',
    tabs: [
      { key: 'stuck', label: '卡文' },
      { key: 'shuang', label: '爽点' },
      { key: 'dialogue', label: '对话' },
      { key: 'preview', label: '预告' },
      { key: 'continuityCheck', label: '连贯性' },
    ],
  },
  {
    label: '优化分析',
    tabs: [
      { key: 'repeatCheck', label: '重复词' },
      { key: 'immersiveCheck', label: '代入感' },
      { key: 'characterCheck', label: '人设检查' },
      { key: 'dropout', label: '弃书' },
      { key: 'platform', label: '平台' },
    ],
  },
  {
    label: '创作工具',
    tabs: [
      { key: 'chapterCard', label: '章节卡' },
      { key: 'titleAnalysis', label: '书名分析' },
      { key: 'outlineSplit', label: '拆章' },
      { key: 'characterRelations', label: '关系图' },
      { key: 'rewrite', label: '改写' },
      { key: 'sensitiveManage', label: '词库' },
    ],
  },
];

export function StoryToolsPanel({ projectId, volume, chapter }: StoryToolsPanelProps) {
  const [activeTab, setActiveTab] = useState<TabKey>('fullCheck');
  const [loading, setLoading] = useState(false);
  // 按 tab 保存结果：所有工具共用一份 result 时，切到另一个工具会看到上一个工具的数据，
  // 界面上就会出现"平台："后面空白这种看不出所以然的状态。
  const [results, setResults] = useState<Record<string, any>>({});
  const result: any = results[activeTab] ?? null;
  // 对话式AI追问状态
  const [chatMessages, setChatMessages] = useState<{role: 'user' | 'assistant', content: string}[]>([]);
  const [chatInput, setChatInput] = useState('');
  const [chatLoading, setChatLoading] = useState(false);
  // 评论分析状态
  const [commentInput, setCommentInput] = useState('');
  const [commentResult, setCommentResult] = useState<any>(null);
  const [commentLoading, setCommentLoading] = useState(false);
  // 写作统计状态
  const [writingStats, setWritingStats] = useState<any>(null);
  const [statsLoading, setStatsLoading] = useState(false);
  // 书名分析 / 拆章的表单：此前下拉和输入框都不受控，点按钮永远提交硬编码的
  // 「末世 / qidian / 主角穿越到异世界」，用户选什么都无效
  const [titleGenre, setTitleGenre] = useState('');
  const [titlePlatform, setTitlePlatform] = useState('qidian');
  const [outlineText, setOutlineText] = useState('');
  const [outlineRhythm, setOutlineRhythm] = useState('three-chapter');
  // 人设检查的角色名：输入框此前是 defaultValue，按钮却写死 character_name: '主角'
  const [charName, setCharName] = useState('');
  // 改写原文：textarea 此前也是 defaultValue，三个按钮提交的是写死的示例句
  const [rewriteText, setRewriteText] = useState('');

  useEffect(() => {
    let alive = true;
    api.request<{ genre?: string }>(`/projects/${projectId}`)
      .then((p) => { if (alive && p?.genre) setTitleGenre(p.genre); })
      .catch(() => {});
    return () => { alive = false; };
  }, [projectId]);

  // api.request 直接返回 JSON body，原先取 res.data 一律拿到 undefined，
  // 面板里所有工具的结果都显示不出来（不只是伏笔）。
  const run = async (url: string, body: any = {}, method: "POST" | "GET" = "POST") => {
    const tabKey = activeTab; // 结果写回发起时的 tab，避免切走以后串到别的工具里
    setLoading(true);
    setResults(prev => ({ ...prev, [tabKey]: null }));
    try {
      // 90 秒超时：模型类工具会等模型返回，限流时可能很久不响应；
      // 不设超时就会永远停在"检查中..."，作者以为功能坏了。
      const res = await api.request<any>(url, {
        method,
        ...(method === "POST" ? { body: JSON.stringify(body || {}) } : {}),
        timeout: 90000,
      } as any);
      setResults(prev => ({ ...prev, [tabKey]: res }));
    } catch (e: any) {
      setResults(prev => ({ ...prev, [tabKey]: { error: e?.message || '请求失败' } }));
    } finally {
      setLoading(false);
    }
  };

  // 自动运行综合检查
  const runFullCheck = () => {
    run(`/projects/${projectId}/full-check`, { volume, chapter });
  };

  // 发送对话追问
  const sendChat = async () => {
    if (!chatInput.trim() || chatLoading) return;
    const userMsg = chatInput.trim();
    setChatInput('');
    setChatMessages(prev => [...prev, { role: 'user', content: userMsg }]);
    setChatLoading(true);
    try {
      const res = await api.post<any>(`/projects/${projectId}/ai-chat`, {
        volume,
        chapter,
        messages: [...chatMessages, { role: 'user', content: userMsg }]
      });
      setChatMessages(prev => [...prev, { role: 'assistant', content: res?.reply || res?.data?.reply || '（本轮未返回内容）' }]);
    } catch (e) {
      setChatMessages(prev => [...prev, { role: 'assistant', content: '抱歉，网络出错了，请稍后再试' }]);
    }
    setChatLoading(false);
  };

  // 运行评论分析
  const runCommentAnalysis = async () => {
    const comments = commentInput.split('\n').filter(c => c.trim());
    if (comments.length === 0 || commentLoading) return;
    setCommentLoading(true);
    setCommentResult(null);
    try {
      const res = await api.post(`/projects/${projectId}/comment-analysis`, {
        comments
      }) as any;
      // 同上：api.post 直接返回 body，取 res.data 会拿到 undefined，分析结果永远不显示
      setCommentResult(res || null);
    } catch (e: any) {
      setCommentResult({ error: e?.message || '请求失败' });
    }
    setCommentLoading(false);
  };

  // 加载写作统计
  const loadWritingStats = async () => {
    if (statsLoading) return;
    setStatsLoading(true);
    try {
      // api.request 直接返回 body，取 res.data 会拿到 undefined，
      // 结果就是按钮点完永远空白（这里漏了和 run() 同一处修正）
      const res = await api.request(`/projects/${projectId}/writing-stats`) as any;
      setWritingStats(res || null);
    } catch (e: any) {
      setWritingStats({ error: e?.message || '统计加载失败' });
    }
    setStatsLoading(false);
  };

  return (
    <div className="bg-[var(--card)] rounded-lg border border-[var(--border)] p-4">
      <h3 className="text-sm font-semibold mb-3">网文工具</h3>
      
      {/* 分组标签页 */}
      <div className="space-y-2 mb-3">
        {TAB_GROUPS.map(group => (
          <div key={group.label}>
            <div className="text-xs text-gray-500 mb-1">{group.label}</div>
            <div className="flex gap-1.5 flex-wrap">
              {group.tabs.map(t => (
                <button
                  key={t.key}
                  onClick={() => setActiveTab(t.key)}
                  className={`px-2.5 py-1 text-xs rounded ${activeTab === t.key ? 'bg-blue-600 text-white' : 'bg-gray-100 dark:bg-gray-800'}`}
                >
                  {t.label}
                </button>
              ))}
            </div>
          </div>
        ))}
      </div>

      {/* 工具请求失败统一提示：以前只有少数 tab 自己判断 error，其余失败就是一片空白 */}
      {result && result.error && (
        <div className="px-2 py-1.5 rounded text-xs bg-red-50 text-red-700 dark:bg-red-900/20 dark:text-red-300">
          ❌ {result.error}
        </div>
      )}

      {/* 模型建议统一渲染：后端 7 个工具都会返回 ai_suggestion/ai_error，
          但界面此前一个都没渲染，模型就算答了作者也看不到。
          连贯性有自己的 ai_analysis 块，这里避免重复。 */}
      {(result?.ai_advice || result?.ai_suggestion) && (
        <div className="px-2 py-1.5 rounded text-xs bg-blue-50 text-blue-900 dark:bg-blue-900/20 dark:text-blue-200">
          <p className="font-medium mb-1">编辑建议</p>
          <p className="whitespace-pre-wrap leading-relaxed">{result.ai_advice || result.ai_suggestion}</p>
        </div>
      )}
      {/* 只有真的带建议字段的工具（对话/重复词/人设/改写等）才用这条文案。
          拆章、书名这类工具没有建议字段，ai_error 是「没拆出/没生成」的原因，
          由它们自己的空态红字说明；否则同一句错误会在面板里出现两遍，还扣错帽子。 */}
      {result?.ai_error && (result?.ai_suggestion !== undefined || result?.ai_advice !== undefined) && !result?.ai_analysis && (
        <div className="px-2 py-1.5 rounded text-xs bg-amber-50 text-amber-800 dark:bg-amber-900/20 dark:text-amber-200">
          编辑建议未返回：{result.ai_error}
        </div>
      )}

      {/* 章节卡：本章该写什么 / 不许写什么 */}
      {activeTab === 'chapterCard' && (
        <ChapterCardEditor projectId={projectId} volume={volume} chapter={chapter} />
      )}

      {/* 🚀 一键综合检查 */}
      {activeTab === 'fullCheck' && (
        <div>
          <button onClick={runFullCheck} disabled={loading}
            className="w-full px-4 py-2.5 bg-gradient-to-r from-blue-600 to-purple-600 text-white text-sm rounded-lg disabled:opacity-50 font-medium">
            {loading ? '⏳ 综合检查中...' : '🚀 一键综合检查'}
          </button>
          {result && !result.error && (
            <div className="mt-4 space-y-3">
              {/* 综合评分卡片 */}
              <div className="bg-gradient-to-r from-blue-50 to-purple-50 dark:from-blue-900/20 dark:to-purple-900/20 rounded-lg p-4 text-center">
                <p className="text-3xl font-bold text-blue-600">{result.score}</p>
                <p className="text-sm text-gray-600 mt-1">本章质量评分</p>
                <span className={`inline-block mt-2 px-3 py-1 text-xs rounded-full ${
                  result.level === '优秀' ? 'bg-green-100 text-green-700' :
                  result.level === '良好' ? 'bg-blue-100 text-blue-700' :
                  result.level === '一般' ? 'bg-yellow-100 text-yellow-700' :
                  'bg-red-100 text-red-700'
                }`}>
                  {result.level}
                </span>
              </div>

              {/* 基本信息 */}
              <div className="grid grid-cols-3 gap-2 text-center text-xs">
                <div className="bg-[var(--muted)] rounded p-2">
                  <p className="text-[var(--muted-foreground)]">字符数</p>
                  <p className="font-medium">{result.total_chars || 0}</p>
                </div>
                <div className="bg-gray-50 dark:bg-gray-800 rounded p-2">
                  <p className="text-gray-500">问题数</p>
                  <p className="font-medium">{result.issues_count || 0}</p>
                </div>
                <div className="bg-gray-50 dark:bg-gray-800 rounded p-2">
                  <p className="text-gray-500">AI建议</p>
                  <p className="font-medium">{result.is_ai ? '✅' : '❌'}</p>
                </div>
              </div>

              {/* 问题列表 */}
              {result.issues && result.issues.length > 0 && (
                <div>
                  <p className="text-xs font-medium mb-2">发现的问题：</p>
                  <div className="space-y-1.5">
                    {result.issues.map((issue: any, i: number) => (
                      <div key={i} className={`flex items-start gap-2 text-xs p-2 rounded ${
                        issue.level === 'warn' ? 'bg-red-50 dark:bg-red-900/20' : 'bg-yellow-50 dark:bg-yellow-900/20'
                      }`}>
                        <span>{issue.level === 'warn' ? '⚠️' : '💡'}</span>
                        <div>
                          <p className="font-medium">{issue.type}</p>
                          <p className="text-gray-600 dark:text-gray-400">{issue.desc}</p>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* AI改进建议 */}
              {result.ai_advice && (
                <div className="bg-purple-50 dark:bg-purple-900/20 rounded-lg p-3">
                  <p className="text-xs font-medium mb-2">🤖 AI 改进建议：</p>
                  <p className="text-xs text-gray-700 dark:text-gray-300 whitespace-pre-line">{result.ai_advice}</p>
                </div>
              )}

              {/* 💬 对话式追问 */}
              {result && !result.error && (
                <div className="border-t pt-3">
                  <p className="text-xs font-medium mb-2">💬 对建议不满意？继续追问：</p>
                  
                  {/* 对话历史 */}
                  {chatMessages.length > 0 && (
                    <div className="space-y-2 mb-3 max-h-48 overflow-y-auto">
                      {chatMessages.map((msg, i) => (
                        <div key={i} className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}>
                          <div className={`max-w-[80%] p-2 rounded-lg text-xs ${
                            msg.role === 'user' 
                              ? 'bg-blue-600 text-white' 
                              : 'bg-gray-100 dark:bg-gray-800'
                          }`}>
                            <p className="whitespace-pre-line">{msg.content}</p>
                          </div>
                        </div>
                      ))}
                      {chatLoading && (
                        <div className="flex justify-start">
                          <div className="bg-gray-100 dark:bg-gray-800 p-2 rounded-lg text-xs">
                            正在思考...
                          </div>
                        </div>
                      )}
                    </div>
                  )}

                  {/* 快速提问按钮 */}
                  <div className="flex gap-1.5 flex-wrap mb-2">
                    {['这个钩子不够爽，再改改', '还是不够燃，再加强', '给我写3个更炸的钩子', '这段对话太假了，怎么改？'].map(q => (
                      <button
                        key={q}
                        onClick={() => { setChatInput(q); }}
                        className="px-2 py-1 text-xs bg-gray-100 dark:bg-gray-800 rounded hover:bg-gray-200"
                      >
                        {q}
                      </button>
                    ))}
                  </div>

                  {/* 输入框 */}
                  <div className="flex gap-2">
                    <input
                      type="text"
                      value={chatInput}
                      onChange={(e) => setChatInput(e.target.value)}
                      onKeyDown={(e) => e.key === 'Enter' && sendChat()}
                      placeholder="输入你的问题..."
                      className="flex-1 px-3 py-2 text-xs border rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
                      disabled={chatLoading}
                    />
                    <button
                      onClick={sendChat}
                      disabled={!chatInput.trim() || chatLoading}
                      className="px-4 py-2 bg-blue-600 text-white text-xs rounded-lg disabled:opacity-50"
                    >
                      发送
                    </button>
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {/* 💬 评论分析 */}
      {activeTab === 'commentAnalysis' && (
        <div>
          <p className="text-xs text-gray-600 dark:text-gray-400 mb-2">
            粘贴读者评论（每行一条），AI自动分析好评率、喜欢点、吐槽点和期待方向
          </p>
          <textarea
            value={commentInput}
            onChange={(e) => setCommentInput(e.target.value)}
            placeholder={"读者1：这章太爽了！\n读者2：作者加油，期待后续！\n读者3：节奏有点慢，希望快点进入主线..."}
            className="w-full h-32 px-3 py-2 text-xs border rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500 mb-3"
          />
          <button onClick={runCommentAnalysis} disabled={commentLoading || !commentInput.trim()}
            className="px-4 py-2 bg-gradient-to-r from-green-600 to-teal-600 text-white text-sm rounded-lg disabled:opacity-50">
            {commentLoading ? '⏳ 分析中...' : '🔍 开始分析'}
          </button>

          {commentResult && !commentResult.error && (
            <div className="mt-4 space-y-3">
              {commentResult.is_ai === false && commentResult.ai_error && (
                <div className="px-2 py-1.5 rounded text-xs bg-amber-50 text-amber-800 dark:bg-amber-900/20 dark:text-amber-200">
                  AI 分析未返回：{commentResult.ai_error}。下面是按关键词统计出来的好评率，喜欢点/吐槽点/期待方向需要重试才有。
                </div>
              )}
              {/* 好评率卡片 */}
              <div className="bg-gradient-to-r from-green-50 to-teal-50 dark:from-green-900/20 dark:to-teal-900/20 rounded-lg p-4 text-center">
                <p className="text-3xl font-bold text-green-600">{commentResult.positive_rate}%</p>
                <p className="text-sm text-gray-600 mt-1">好评率</p>
                <p className="text-xs text-gray-500 mt-1">{commentResult.summary}</p>
              </div>

              {/* 喜欢的点 */}
              {commentResult.likes && commentResult.likes.length > 0 && (
                <div className="bg-green-50 dark:bg-green-900/20 rounded-lg p-3">
                  <p className="text-xs font-medium mb-2">👍 读者最喜欢：</p>
                  {commentResult.likes.map((item: string, i: number) => (
                    <p key={i} className="text-xs text-gray-700 dark:text-gray-300 mb-1">• {item}</p>
                  ))}
                </div>
              )}

              {/* 吐槽的点 */}
              {commentResult.dislikes && commentResult.dislikes.length > 0 && (
                <div className="bg-red-50 dark:bg-red-900/20 rounded-lg p-3">
                  <p className="text-xs font-medium mb-2">👎 读者最吐槽：</p>
                  {commentResult.dislikes.map((item: string, i: number) => (
                    <p key={i} className="text-xs text-gray-700 dark:text-gray-300 mb-1">• {item}</p>
                  ))}
                </div>
              )}

              {/* 读者期待 */}
              {commentResult.suggestions && commentResult.suggestions.length > 0 && (
                <div className="bg-blue-50 dark:bg-blue-900/20 rounded-lg p-3">
                  <p className="text-xs font-medium mb-2">🎯 读者最想看：</p>
                  {commentResult.suggestions.map((item: string, i: number) => (
                    <p key={i} className="text-xs text-gray-700 dark:text-gray-300 mb-1">• {item}</p>
                  ))}
                </div>
              )}
            </div>
          )}
          {commentResult && commentResult.error && (
            <p className="mt-3 text-xs text-red-500">❌ {commentResult.error}</p>
          )}
        </div>
      )}

      {/* 📊 写作统计 */}
      {activeTab === 'writingStats' && (
        <div>
          <button onClick={loadWritingStats} disabled={statsLoading}
            className="px-4 py-2 bg-gradient-to-r from-purple-600 to-pink-600 text-white text-sm rounded-lg disabled:opacity-50 mb-4">
            {statsLoading ? '⏳ 统计中...' : '📊 加载写作统计'}
          </button>

          {writingStats?.error && (
            <p className="mb-3 text-xs text-red-500">❌ {writingStats.error}</p>
          )}
          {writingStats && !writingStats.error && (
            <div className="space-y-3">
              {/* 核心指标卡片 */}
              <div className="grid grid-cols-2 gap-2">
                <div className="bg-blue-50 dark:bg-blue-900/20 rounded-lg p-3 text-center">
                  <p className="text-2xl font-bold text-blue-600">{writingStats.today_words}</p>
                  <p className="text-xs text-gray-600 mt-1">今日字数</p>
                </div>
                <div className="bg-green-50 dark:bg-green-900/20 rounded-lg p-3 text-center">
                  <p className="text-2xl font-bold text-green-600">{writingStats.streak_days}天</p>
                  <p className="text-xs text-gray-600 mt-1">连续写作</p>
                </div>
                <div className="bg-purple-50 dark:bg-purple-900/20 rounded-lg p-3 text-center">
                  <p className="text-2xl font-bold text-purple-600">{writingStats.week_words}</p>
                  <p className="text-xs text-gray-600 mt-1">近 7 天字数</p>
                </div>
                <div className="bg-orange-50 dark:bg-orange-900/20 rounded-lg p-3 text-center">
                  <p className="text-2xl font-bold text-orange-600">{writingStats.avg_daily}</p>
                  <p className="text-xs text-gray-600 mt-1">近 7 天日均</p>
                </div>
              </div>

              {/* 更多信息 */}
              <div className="bg-gray-50 dark:bg-gray-800 rounded-lg p-3 text-xs space-y-1">
                <p>📚 总章节数：{writingStats.total_chapters}</p>
                <p>📝 总字数：{writingStats.total_words}</p>
                <p>⏰ 最佳写作时段：{writingStats.best_hour}:00</p>
              </div>

              {/* 最近7天柱状图（简单版） */}
              {writingStats.daily_stats && writingStats.daily_stats.length > 0 && (
                <div className="bg-gray-50 dark:bg-gray-800 rounded-lg p-3">
                  <p className="text-xs font-medium mb-2">最近7天写作量：</p>
                  <div className="flex items-end gap-1.5 h-24">
                    {writingStats.daily_stats.map((day: any, i: number) => {
                      const maxWords = Math.max(...writingStats.daily_stats.map((d: any) => d.words), 1);
                      const height = Math.max((day.words / maxWords) * 80, 4);
                      return (
                        <div key={i} className="flex-1 flex flex-col items-center">
                          <div 
                            className="w-full bg-blue-500 rounded-t"
                            style={{ height: `${height}px` }}
                            title={`${day.date}: ${day.words}字`}
                          />
                          <p className="text-xs text-gray-500 mt-1">{day.date.slice(5)}</p>
                        </div>
                      );
                    })}
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      )}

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
                {result.details && Object.entries(result.details).map(([cat, count]: [string, any]) => {
                  const hits = result.matched?.[cat];
                  return (
                    <p key={cat}>
                      {cat}：{count}次
                      {Array.isArray(hits) && hits.length > 0 && (
                        <span className="text-gray-500 dark:text-gray-400">（{hits.join('、')}）</span>
                      )}
                    </p>
                  );
                })}
              </div>
              {result.basis && (
                <p className="mt-2 text-[11px] text-gray-500 dark:text-gray-400 leading-relaxed">{result.basis}</p>
              )}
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

      {/* 伏笔追踪 */}
      {activeTab === 'foreshadow' && (
        <div>
          {/* 后端是 GET /projects/{id}/foreshadowing（单数）。原先点"查看"发的却是 POST /foreshadows（复数），
              命中创建接口 → 422，列表永远出不来。 */}
          <button onClick={() => run(`/projects/${projectId}/foreshadowing`, {}, "GET")} disabled={loading}
            className="px-4 py-2 bg-blue-600 text-white text-sm rounded disabled:opacity-50">
            {loading ? '加载中...' : '查看伏笔列表'}
          </button>
          {result && result.error && (
            <div className="mt-3 px-2 py-1.5 rounded text-xs bg-red-50 text-red-700">读取伏笔失败：{result.error}</div>
          )}
          {result && result.foreshadowing && (
            <div className="mt-3 text-xs space-y-2">
              {result.stats && (
                <p className="text-gray-500">
                  共 {result.stats.total} 条 · 已埋设未回收 {result.stats.planted} · 已回收 {result.stats.payoff}
                </p>
              )}
              {result.foreshadowing.length === 0 && <p className="text-gray-500">暂无伏笔记录</p>}
              {result.foreshadowing.map((fs: any) => (
                <div key={fs.id} className="p-2 bg-gray-50 dark:bg-gray-800 rounded">
                  <div className="flex justify-between gap-2">
                    <span className="font-medium flex-1">{fs.description || '（无描述）'}</span>
                    <span className={`px-1.5 rounded text-xs shrink-0 ${fs.status === 'planted' ? 'bg-yellow-100 text-yellow-700' : fs.status === 'payoff' ? 'bg-green-100 text-green-700' : 'bg-gray-100 text-gray-500'}`}>
                      {fs.status === 'planted' ? '已埋设·待回收' : fs.status === 'payoff' ? '已回收' : fs.status || '未知'}
                    </span>
                  </div>
                  <p className="text-gray-400 mt-1 text-[10px]">
                    {fs.planted_chapter ? `第${fs.planted_chapter}章埋下` : '埋设章节未记录'}
                    {fs.importance ? ` · 重要度 ${fs.importance}` : ''}
                    {fs.payoff_chapter ? ` · 第${fs.payoff_chapter}章回收` : ''}
                  </p>
                  {fs.notes && <p className="text-gray-500 mt-1">{fs.notes}</p>}
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* F01 - 竞品书名分析 */}
      {activeTab === 'titleAnalysis' && (
        <div>
          <div className="mb-3 space-y-2">
            <div>
              <label className="text-xs text-gray-500">题材</label>
              <select value={titleGenre} onChange={(e) => setTitleGenre(e.target.value)}
                className="w-full mt-1 px-2 py-1 text-xs border rounded dark:bg-gray-800 dark:border-gray-700">
                {titleGenre && <option value={titleGenre}>{titleGenre}</option>}
                {['玄幻', '都市', '末世', '系统', '重生', '仙侠', '悬疑'].filter(g => g !== titleGenre).map(g => (
                  <option key={g} value={g}>{g}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="text-xs text-gray-500">平台</label>
              <select value={titlePlatform} onChange={(e) => setTitlePlatform(e.target.value)}
                className="w-full mt-1 px-2 py-1 text-xs border rounded dark:bg-gray-800 dark:border-gray-700">
                <option value="qidian">起点中文网</option>
                <option value="fanqie">番茄小说</option>
                <option value="jjwxc">晋江文学城</option>
              </select>
            </div>
          </div>
          <button onClick={() => run(`/title-analysis`, { genre: titleGenre || '玄幻', platform: titlePlatform })} disabled={loading}
            className="px-4 py-2 bg-blue-600 text-white text-sm rounded disabled:opacity-50">
            {loading ? '分析中...' : '开始分析'}
          </button>
          {result && (
            <div className="mt-3 text-xs space-y-3">
              <div>
                <p className="font-medium mb-1">爆款书名公式：</p>
                <div className="space-y-1">
                  {result.formulas && result.formulas.map((f: string, i: number) => (
                    <p key={i} className="px-2 py-1 bg-blue-50 dark:bg-blue-900/20 rounded text-blue-700 dark:text-blue-300">{f}</p>
                  ))}
                </div>
              </div>
              <div>
                <p className="font-medium mb-1">推荐书名：</p>
                {(!result.titles || result.titles.length === 0) && (
                  <p className="text-red-500">未生成书名{result.ai_error ? `：${result.ai_error}` : '（模型没有返回内容）'}</p>
                )}
                <div className="space-y-2">
                  {result.titles && result.titles.map((t: any, i: number) => (
                    <div key={i} className="p-2 bg-gray-50 dark:bg-gray-800 rounded">
                      <div className="flex justify-between items-center">
                        <p className="font-medium">{t.name}</p>
                        <span className="px-1.5 bg-yellow-100 text-yellow-700 rounded text-[10px]">⭐{t.score}分</span>
                      </div>
                      <p className="text-gray-600 dark:text-gray-400 mt-1">
                        <span className="px-1.5 bg-blue-100 text-blue-700 rounded text-[10px]">{t.type}</span>
                      </p>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}
        </div>
      )}

      {/* F02 - 大纲自动拆章 */}
      {activeTab === 'outlineSplit' && (
        <div>
          <div className="mb-3 space-y-2">
            <div>
              <label className="text-xs text-gray-500">卷级大纲（300字以内）</label>
              <textarea 
                value={outlineText}
                onChange={(e) => setOutlineText(e.target.value)}
                className="w-full mt-1 px-2 py-1 text-xs border rounded dark:bg-gray-800 dark:border-gray-700"
                rows={3}
                placeholder="输入你的卷级大纲..."
              />
            </div>
            <div>
              <label className="text-xs text-gray-500">节奏模式</label>
              <select value={outlineRhythm} onChange={(e) => setOutlineRhythm(e.target.value)}
                className="w-full mt-1 px-2 py-1 text-xs border rounded dark:bg-gray-800 dark:border-gray-700">
                <option value="three-chapter">三章一小爽</option>
                <option value="big-chapter">十章一大爽</option>
                <option value="slow-fast">前慢后快</option>
              </select>
            </div>
          </div>
          <button onClick={() => run(`/outline-split`, { outline: outlineText.trim(), rhythm: outlineRhythm })} disabled={loading || !outlineText.trim()}
            className="px-4 py-2 bg-blue-600 text-white text-sm rounded disabled:opacity-50">
            {loading ? '拆章中...' : '开始拆章'}
          </button>
          {result && (
            <div className="mt-3 text-xs space-y-2">
              <p>共拆出 {result.total_chapters} 章（节奏：{result.rhythm}）</p>
              {(!result.chapters || result.chapters.length === 0) && (
                <p className="text-red-500">未拆出章节{result.ai_error ? `：${result.ai_error}` : '（模型没有返回可解析的章节）'}</p>
              )}
              <div className="space-y-1 max-h-60 overflow-y-auto">
                {result.chapters && result.chapters.slice(0, 10).map((ch: any, i: number) => (
                  <div key={i} className="p-2 bg-gray-50 dark:bg-gray-800 rounded">
                    <p className="font-medium">{ch.title}</p>
                    <div className="mt-1 space-y-0.5">
                      {ch.nodes && ch.nodes.map((n: string, j: number) => (
                        <p key={j} className="text-gray-600 dark:text-gray-400 text-[10px]">· {n}</p>
                      ))}
                    </div>
                  </div>
                ))}
                {result.chapters && result.chapters.length > 10 && (
                  <p className="text-gray-400 text-center">... 还有 {result.chapters.length - 10} 章</p>
                )}
              </div>
            </div>
          )}
        </div>
      )}

      {/* F03 - 角色人设一致性检查 */}
      {activeTab === 'characterCheck' && (
        <div>
          <div className="mb-3">
            <label className="text-xs text-gray-500">角色名称</label>
            <input 
              type="text"
              value={charName}
              onChange={(e) => setCharName(e.target.value)}
              className="w-full mt-1 px-2 py-1 text-xs border rounded dark:bg-gray-800 dark:border-gray-700"
              placeholder="输入角色名（默认：主角）"
            />
          </div>
          <button onClick={() => run(`/projects/${projectId}/character-check`, { volume, chapter, character_name: charName.trim() || '主角' })} disabled={loading}
            className="px-4 py-2 bg-blue-600 text-white text-sm rounded disabled:opacity-50">
            {loading ? '检查中...' : '检查人设一致性'}
          </button>
          {result && (
            <div className="mt-3 text-xs space-y-2">
              <p>共发现 {result.total_issues} 个可能的 OOC 问题</p>
              <div className="space-y-2">
                {result.issues && result.issues.map((iss: any, i: number) => (
                  <div key={i} className="p-2 bg-yellow-50 dark:bg-yellow-900/20 rounded">
                    <div className="flex justify-between">
                      <span className="font-medium text-yellow-700 dark:text-yellow-300">⚠ {iss.type}</span>
                      <span className="text-gray-500 text-[10px]">「{iss.word}」</span>
                    </div>
                    <p className="text-gray-600 dark:text-gray-400 mt-1">{iss.desc}</p>
                    <p className="text-gray-500 mt-1 text-[10px] bg-gray-100 dark:bg-gray-800 px-1 py-0.5 rounded">上下文：...{iss.context}...</p>
                  </div>
                ))}
                {result.total_issues === 0 && (
                  <p className="text-gray-600 dark:text-gray-400">
                    未发现关键词级 OOC 迹象（本次只做了关键词匹配，不等于人设没问题{result.is_ai ? '；AI 评价见下' : '；AI 评价未返回'}）
                  </p>
                )}
              </div>
            </div>
          )}
        </div>
      )}

      {/* F04 - 断章点智能推荐 */}
      {activeTab === 'cliff' && (
        <div>
          <button onClick={() => run(`/projects/${projectId}/cliff-recommend`, { volume, chapter })} disabled={loading}
            className="px-4 py-2 bg-blue-600 text-white text-sm rounded disabled:opacity-50">
            {loading ? '分析中...' : '分析最佳断章点'}
          </button>
          {result && (
            <div className="mt-3 text-xs space-y-3">
              <div className="p-2 bg-gray-50 dark:bg-gray-800 rounded">
                <p>当前章节字数：{result.total_chars} 字</p>
                <p className="mt-1">
                  当前结尾追读率预测：
                  <span className={`px-1.5 rounded text-[10px] ml-1 ${
                    result.current_retention_prediction === '高' ? 'bg-green-100 text-green-700' :
                    result.current_retention_prediction === '中' ? 'bg-yellow-100 text-yellow-700' :
                    'bg-red-100 text-red-700'
                  }`}>
                    {result.current_retention_prediction}
                  </span>
                </p>
              </div>
              {result.recommendations && result.recommendations.length > 0 && (
                <div>
                  <p className="font-medium mb-1">推荐断章点：</p>
                  <div className="space-y-2">
                    {result.recommendations.map((r: any, i: number) => (
                      <div key={i} className="p-2 bg-blue-50 dark:bg-blue-900/20 rounded">
                        <div className="flex justify-between items-center">
                          <span className="font-medium">#{i + 1} 位置 {r.position} 字</span>
                          <div className="space-x-1">
                            {r.types && r.types.map((t: string, j: number) => (
                              <span key={j} className="px-1.5 bg-blue-100 text-blue-700 rounded text-[10px]">{t}</span>
                            ))}
                          </div>
                        </div>
                        <p className="text-gray-600 dark:text-gray-400 mt-1">{r.preview}</p>
                      </div>
                    ))}
                  </div>
                </div>
              )}
              {(!result.recommendations || result.recommendations.length === 0) && (
                <p className="text-gray-500">未找到明显的断章点，建议在冲突或悬念处结束本章</p>
              )}
            </div>
          )}
        </div>
      )}

      {/* F05 - 章节字数自适应推荐 */}
      {activeTab === 'wordCheck' && (
        <div>
          <div className="mb-3">
            <label className="text-xs text-gray-500">发布平台</label>
            <select className="w-full mt-1 px-2 py-1 text-xs border rounded dark:bg-gray-800 dark:border-gray-700">
              <option value="qidian">起点中文网</option>
              <option value="fanqie">番茄小说</option>
              <option value="jjwxc">晋江文学城</option>
              <option value="zhihu">知乎盐选</option>
            </select>
          </div>
          <button onClick={() => run(`/projects/${projectId}/word-check?platform=qidian`, { volume, chapter })} disabled={loading}
            className="px-4 py-2 bg-blue-600 text-white text-sm rounded disabled:opacity-50">
            {loading ? '检查中...' : '检查字数'}
          </button>
          {result && (
            <div className="mt-3 text-xs space-y-2">
              <div className="p-2 bg-gray-50 dark:bg-gray-800 rounded">
                <p>平台：{result.platform}</p>
                <p className="mt-1">当前字数：{result.current_words} 字</p>
                <p className="text-gray-500 mt-1">
                  建议区间：{result.min_words} - {result.max_words} 字（最佳 {result.best_words} 字）
                </p>
              </div>
              <div className={`p-2 rounded ${
                result.status === '最佳' ? 'bg-green-50 dark:bg-green-900/20' :
                result.status === '适中' ? 'bg-blue-50 dark:bg-blue-900/20' :
                result.status === '不足' ? 'bg-yellow-50 dark:bg-yellow-900/20' :
                'bg-red-50 dark:bg-red-900/20'
              }`}>
                <p className="font-medium">
                  状态：
                  <span className={`px-1.5 rounded text-[10px] ml-1 ${
                    result.status === '最佳' ? 'bg-green-100 text-green-700' :
                    result.status === '适中' ? 'bg-blue-100 text-blue-700' :
                    result.status === '不足' ? 'bg-yellow-100 text-yellow-700' :
                    'bg-red-100 text-red-700'
                  }`}>
                    {result.status}
                  </span>
                </p>
                <p className="text-gray-600 dark:text-gray-400 mt-1">{result.suggestion}</p>
                {result.best_end_paragraph && (
                  <p className="text-gray-500 mt-1 text-[10px]">建议在第 {result.best_end_paragraph} 段附近结束</p>
                )}
              </div>
            </div>
          )}
        </div>
      )}

      {/* F06 - 重复用词检测 */}
      {activeTab === 'repeatCheck' && (
        <div>
          <button onClick={() => run(`/projects/${projectId}/repeat-check`, { volume, chapter })} disabled={loading}
            className="px-4 py-2 bg-blue-600 text-white text-sm rounded disabled:opacity-50">
            {loading ? '检测中...' : '检测重复用词'}
          </button>
          {result && (
            <div className="mt-3 text-xs space-y-3">
              <div>
                <p className="font-medium mb-1">高频词（≥2次）：</p>
                <div className="space-y-1">
                  {result.high_freq_words && result.high_freq_words.map((w: any, i: number) => (
                    <div key={i} className="flex justify-between p-1.5 bg-yellow-50 dark:bg-yellow-900/20 rounded">
                      <span>「{w.word}」</span>
                      <span className="text-yellow-700 dark:text-yellow-300">{w.count} 次</span>
                    </div>
                  ))}
                  {(!result.high_freq_words || result.high_freq_words.length === 0) && (
                    <p className="text-green-600">✅ 未发现高频词</p>
                  )}
                </div>
              </div>
              {result.high_freq_patterns && result.high_freq_patterns.length > 0 && (
                <div>
                  <p className="font-medium mb-1">高频句式（≥3次）：</p>
                  <div className="space-y-1">
                    {result.high_freq_patterns.map((p: any, i: number) => (
                      <div key={i} className="flex justify-between p-1.5 bg-orange-50 dark:bg-orange-900/20 rounded">
                        <span>{p.pattern}</span>
                        <span className="text-orange-700 dark:text-orange-300">{p.count} 次</span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {/* F07 - 读者代入感检测 */}
      {activeTab === 'immersiveCheck' && (
        <div>
          <button onClick={() => run(`/projects/${projectId}/immersive-check`, { volume, chapter })} disabled={loading}
            className="px-4 py-2 bg-blue-600 text-white text-sm rounded disabled:opacity-50">
            {loading ? '分析中...' : '分析代入感'}
          </button>
          {result && (
            <div className="mt-3 text-xs space-y-3">
              <div className="p-2 bg-gray-50 dark:bg-gray-800 rounded">
                <p>代入感评分：
                  <span className={`px-1.5 rounded text-[10px] ml-1 ${
                    result.immersive_score >= 80 ? 'bg-green-100 text-green-700' :
                    result.immersive_score >= 60 ? 'bg-yellow-100 text-yellow-700' :
                    'bg-red-100 text-red-700'
                  }`}>
                    {result.immersive_score} 分（{result.level}）
                  </span>
                </p>
                {result.basis && (
                  <p className="mt-1 text-[11px] text-gray-500 dark:text-gray-400 leading-relaxed">{result.basis}</p>
                )}
              </div>
              {result.issues && result.issues.length > 0 ? (
                <div className="space-y-2">
                  <p className="font-medium">可能的吐槽点：</p>
                  {result.issues.map((iss: any, i: number) => (
                    <div key={i} className="p-2 bg-red-50 dark:bg-red-900/20 rounded">
                      <p className="font-medium text-red-700 dark:text-red-300">⚠ {iss.type}（{iss.count}次）</p>
                      <p className="text-gray-600 dark:text-gray-400 mt-1">{iss.desc}</p>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-gray-600 dark:text-gray-400">未命中装逼 / 圣母 / 降智三组词——这只是关键词匹配的结果，不代表读者一定不出戏。</p>
              )}
            </div>
          )}
        </div>
      )}

      {/* F08 - 多视角改写 */}
      {activeTab === 'rewrite' && (
        <div>
          <div className="mb-3">
            <label className="text-xs text-gray-500">原文片段</label>
            <textarea 
              value={rewriteText}
              onChange={(e) => setRewriteText(e.target.value)}
              className="w-full mt-1 px-2 py-1 text-xs border rounded dark:bg-gray-800 dark:border-gray-700"
              rows={3}
              placeholder="粘贴需要改写的段落..."
            />
          </div>
          <div className="flex gap-2 mb-3">
            <button onClick={() => run(`/rewrite`, { text: rewriteText, mode: 'hot' })} disabled={loading || !rewriteText.trim()}
              className="px-3 py-1.5 bg-orange-600 text-white text-xs rounded disabled:opacity-50">
              🔥 更燃
            </button>
            <button onClick={() => run(`/rewrite`, { text: rewriteText, mode: 'sad' })} disabled={loading || !rewriteText.trim()}
              className="px-3 py-1.5 bg-blue-600 text-white text-xs rounded disabled:opacity-50">
              💔 更虐
            </button>
            <button onClick={() => run(`/rewrite`, { text: rewriteText, mode: 'cool' })} disabled={loading || !rewriteText.trim()}
              className="px-3 py-1.5 bg-purple-600 text-white text-xs rounded disabled:opacity-50">
              ✨ 更爽
            </button>
          </div>
          {result && (
            <div className="mt-3 text-xs space-y-2">
              <div className="p-2 bg-gray-50 dark:bg-gray-800 rounded">
                <p className="font-medium mb-1">改写结果（{result.mode}）：</p>
                {result.rewritten
                  ? <p className="text-gray-700 dark:text-gray-300 leading-relaxed">{result.rewritten}</p>
                  : <p className="text-red-500">未改写{result.ai_error ? `：${result.ai_error}` : '（模型没有返回内容）'}</p>}
              </div>
            </div>
          )}
        </div>
      )}

      {/* N05 - 章节连贯性检查 */}
      {activeTab === 'continuityCheck' && (
        <div>
          <button onClick={() => run(`/projects/${projectId}/continuity-check`, { volume, chapter })} disabled={loading}
            className="px-4 py-2 bg-blue-600 text-white text-sm rounded disabled:opacity-50">
            {loading ? '检查中...' : '检查连贯性'}
          </button>
          {result && (
            <div className="mt-3 text-xs space-y-2">
              <p className="text-gray-500">对比第 {result.prev_chapter} 章和第 {result.current_chapter} 章</p>
              {result.issues && result.issues.length > 0 ? (
                <div className="space-y-2">
                  <p className="font-medium">发现 {result.total_issues} 个问题：</p>
                  {result.issues.map((iss: any, i: number) => (
                    <div key={i} className="p-2 rounded" style={{
                      backgroundColor: iss.severity === 'warn' ? '#fef3c7' : '#dbeafe'
                    }}>
                      <p className="font-medium" style={{
                        color: iss.severity === 'warn' ? '#92400e' : '#1e40af'
                      }}>
                        {iss.severity === 'warn' ? '⚠️' : 'ℹ️'} {iss.type}
                      </p>
                      <p className="text-gray-600 mt-1">{iss.desc}</p>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-green-600">✅ 连贯性良好，未发现明显问题</p>
              )}
              {result.ai_analysis ? (
                <div className="p-2 rounded bg-amber-50 dark:bg-amber-900/20">
                  <p className="font-medium text-amber-800 dark:text-amber-300">编辑视角建议</p>
                  <p className="text-gray-700 dark:text-gray-300 mt-1 whitespace-pre-wrap">{result.ai_analysis}</p>
                </div>
              ) : (
                <p className="text-red-500">编辑视角建议未返回：{result.ai_error || '模型本轮没有输出'}</p>
              )}
            </div>
          )}
        </div>
      )}

      {/* N04 - 角色关系图谱 */}
      {activeTab === 'characterRelations' && (
        <div>
          <button onClick={() => run(`/projects/${projectId}/character-relations`, {}, "GET")} disabled={loading}
            className="px-4 py-2 bg-blue-600 text-white text-sm rounded disabled:opacity-50">
            {loading ? '加载中...' : '查看角色关系'}
          </button>
          {result && (
            <div className="mt-3 text-xs space-y-3">
              <div>
                <p className="font-medium mb-1">角色列表：</p>
                <div className="space-y-1">
                  {Object.entries(result.characters || {}).map(([name, info]: [string, any]) => (
                    <div key={name} className="p-2 bg-gray-50 dark:bg-gray-800 rounded">
                      <span className="font-medium">{name}</span>
                      <span className="ml-2 text-gray-500">（{info.role}）</span>
                      <p className="text-gray-600 dark:text-gray-400 mt-0.5">{info.description}</p>
                    </div>
                  ))}
                </div>
              </div>
              <div>
                <p className="font-medium mb-1">关系图谱：</p>
                <div className="space-y-1">
                  {(result.relations || []).map((rel: any, i: number) => (
                    <div key={i} className="p-2 bg-blue-50 dark:bg-blue-900/20 rounded">
                      <span className="font-medium">{rel.from}</span>
                      <span className="mx-2 text-blue-600">—{rel.type}→</span>
                      <span className="font-medium">{rel.to}</span>
                      <p className="text-gray-600 dark:text-gray-400 mt-0.5">{rel.description}</p>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}
        </div>
      )}

      {/* 敏感词管理 */}
      {activeTab === 'sensitiveManage' && (
        <div>
          <button onClick={() => run(`/sensitive-words`, {}, "GET")} disabled={loading}
            className="px-4 py-2 bg-blue-600 text-white text-sm rounded disabled:opacity-50">
            {loading ? '加载中...' : '查看敏感词库'}
          </button>
          {result && (
            <div className="mt-3 text-xs space-y-2">
              {Object.entries(result).map(([cat, words]: [string, any]) => (
                <div key={cat} className="p-2 bg-gray-50 dark:bg-gray-800 rounded">
                  <p className="font-medium mb-1">{cat} ({words.length}个)</p>
                  <div className="flex flex-wrap gap-1">
                    {words.map((w: string, i: number) => (
                      <span key={i} className="px-1.5 bg-red-50 text-red-600 rounded text-[10px]">{w}</span>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
