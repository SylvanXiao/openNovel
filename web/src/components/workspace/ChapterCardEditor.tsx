'use client';

import { useCallback, useEffect, useState } from 'react';
import { api } from '@/lib/api';

interface Beat {
  no: number;
  scene: string;
  who: string[];
  event: string;
  purpose: string;
}

interface ChapterCard {
  volume: number;
  chapter: number;
  title: string;
  opening_state: string;
  goal: string;
  beats: Beat[];
  must_include: string[];
  forbidden: {
    already_happened: string[];
    words: string[];
    new_characters: boolean;
  };
  ending_at: string;
  continuity_refs: number[];
  target_words: number;
}

interface ChapterCardEditorProps {
  projectId: string;
  volume: number;
  chapter: number;
}

function emptyCard(volume: number, chapter: number): ChapterCard {
  return {
    volume,
    chapter,
    title: '',
    opening_state: '',
    goal: '',
    beats: [{ no: 1, scene: '', who: [], event: '', purpose: '' }],
    must_include: [],
    forbidden: { already_happened: [], words: [], new_characters: true },
    ending_at: '',
    continuity_refs: [],
    target_words: 0,
  };
}

const inputCls =
  'w-full rounded border border-gray-300 bg-white px-2 py-1.5 text-xs text-gray-900 ' +
  'dark:border-gray-600 dark:bg-gray-800 dark:text-gray-100 focus:outline-none focus:ring-2 focus:ring-blue-500';

const labelCls = 'mb-1 block text-xs font-medium text-gray-700 dark:text-gray-300';

export function ChapterCardEditor({ projectId, volume, chapter }: ChapterCardEditorProps) {
  // 面板跟着 editingChapter 走，但下一章往往还没有正文、列表里点不到，
  // 所以这里允许手填章号，给「还没写的那一章」提前建卡。
  const [chapterNo, setChapterNo] = useState(chapter);
  const [chapterInput, setChapterInput] = useState(String(chapter));
  const [card, setCard] = useState<ChapterCard>(() => emptyCard(volume, chapter));
  const [exists, setExists] = useState(false);
  const [cardPath, setCardPath] = useState('');
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<{ kind: 'ok' | 'err'; text: string } | null>(null);
  const [preview, setPreview] = useState('');
  const [showPreview, setShowPreview] = useState(false);
  const [saveToFile, setSaveToFile] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [genResult, setGenResult] = useState<null | {
    kind: 'ok' | 'err';
    message: string;
    title?: string;
    words?: number;
    attempts?: number;
    cardIssues: Array<{ type: string; detail: string; context?: string }>;
    needsReview?: boolean;
    warnings?: string[];
    endingReason?: string;
    saved?: boolean;
  }>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setMessage(null);
    try {
      const res = await api.request<any>(
        `/projects/${projectId}/chapter-card/${volume}/${chapterNo}`
      );
      setExists(Boolean(res?.exists));
      setCardPath(res?.path || '');
      setPreview(res?.outline_preview || '');
      setCard(res?.card ? (res.card as ChapterCard) : emptyCard(volume, chapterNo));
    } catch (e: any) {
      setMessage({ kind: 'err', text: `读取失败：${e?.message || '网络错误'}` });
      setCard(emptyCard(volume, chapterNo));
    }
    setLoading(false);
  }, [projectId, volume, chapterNo]);

  useEffect(() => {
    setChapterNo(chapter);
    setChapterInput(String(chapter));
  }, [chapter]);

  useEffect(() => {
    load();
  }, [load]);

  const update = (patch: Partial<ChapterCard>) => {
    setCard(prev => ({ ...prev, ...patch }));
    setMessage(null);
  };

  const updateBeat = (index: number, patch: Partial<Beat>) => {
    setCard(prev => {
      const beats = prev.beats.map((b, i) => (i === index ? { ...b, ...patch } : b));
      return { ...prev, beats };
    });
  };

  const addBeat = () => {
    setCard(prev => ({
      ...prev,
      beats: [
        ...prev.beats,
        { no: prev.beats.length + 1, scene: '', who: [], event: '', purpose: '' },
      ],
    }));
  };

  const removeBeat = (index: number) => {
    setCard(prev => {
      const beats = prev.beats
        .filter((_, i) => i !== index)
        .map((b, i) => ({ ...b, no: i + 1 }));
      return { ...prev, beats };
    });
  };

  const save = async () => {
    setSaving(true);
    setMessage(null);
    try {
      const res = await api.request<any>(
        `/projects/${projectId}/chapter-card/${volume}/${chapterNo}`,
        { method: 'PUT', body: JSON.stringify({ card }) }
      );
      setCard(res.card as ChapterCard);
      setExists(true);
      setPreview(res.outline_preview || '');
      setMessage({ kind: 'ok', text: `已保存到 ${String(res.path || '').replace(/\\/g, '/')}` });
    } catch (e: any) {
      setMessage({ kind: 'err', text: `保存失败：${e?.message || '未知错误'}` });
    }
    setSaving(false);
  };

  /**
   * 按本章卡生成整章。默认只生成不落盘；勾选「写入章节文件」才 save=true。
   * 422 的 detail 是 {message, attempts, card_issues}，走 _apiError 后能取到原件。
   */
  const generate = async () => {
    setGenerating(true);
    setGenResult(null);
    try {
      const res = await api.request<any>(
        `/projects/${projectId}/chapters/${volume}/${chapterNo}/auto-chapter`,
        {
          method: 'POST',
          body: JSON.stringify({ save: saveToFile, overwrite: saveToFile, score: false, summarize: true }),
          timeout: 600000,
        } as any
      );
      setGenResult({
        kind: 'ok',
        message: res?.saved ? `已写入章节文件：${res.saved_to_chapter}` : '仅生成演练，未落盘',
        title: res?.title || '',
        words: res?.word_count,
        attempts: res?.attempts,
        cardIssues: res?.card_issues || [],
        needsReview: Boolean(res?.needs_review),
        warnings: (res?.quality_warnings || []).map((w: any) => `${w.type}: ${w.detail || ''}`),
        endingReason: res?.ending_check?.reason,
        saved: Boolean(res?.saved),
      });
    } catch (e: any) {
      const d = e?.detail;
      setGenResult({
        kind: 'err',
        message: e?.message || '生成失败',
        attempts: d?.attempts,
        cardIssues: d?.card_issues || [],
        needsReview: d?.needs_review ?? undefined,
        warnings: (d?.quality_warnings || []).map((w: any) => `${w.type}: ${w.detail || ''}`),
        endingReason: d?.ending_check?.reason,
      });
    }
    setGenerating(false);
  };

  if (loading) {
    return <div className="text-xs text-gray-500 py-6">读取章节卡…</div>;
  }

  return (
    <div className="space-y-3">
      <div className="flex items-start justify-between gap-2">
        <div>
          <div className="mb-1 flex items-center gap-1.5 text-xs">
            <span className="text-gray-600 dark:text-gray-400">第</span>
            <input
              type="number"
              min={1}
              className="w-14 rounded border border-gray-300 bg-white px-1 py-0.5 text-xs text-gray-900 dark:border-gray-600 dark:bg-gray-800 dark:text-gray-100"
              value={chapterInput}
              onChange={e => setChapterInput(e.target.value)}
              onBlur={() => {
                const n = Number(chapterInput);
                if (Number.isInteger(n) && n >= 1) setChapterNo(n);
                else setChapterInput(String(chapterNo));
              }}
              onKeyDown={e => {
                if (e.key === 'Enter') {
                  const n = Number(chapterInput);
                  if (Number.isInteger(n) && n >= 1) setChapterNo(n);
                  else setChapterInput(String(chapterNo));
                }
              }}
              aria-label="章节卡章号"
            />
            <span className="text-gray-600 dark:text-gray-400">
              章 · 第 {volume} 卷（可填还没写的那一章，提前建卡）
            </span>
          </div>
          <p className="text-xs text-gray-600 dark:text-gray-400">
            {exists ? '本章已有章节卡' : '本章还没有章节卡'}
            {cardPath ? ` · ${cardPath.replace(/\\/g, '/')}` : ''}
          </p>
          <p className="mt-0.5 text-xs text-gray-500">
            保存后，「AI 整章生成」在没有显式提纲时直接用它；禁写项命中会直接判废稿，不覆盖已有正文。
          </p>
        </div>
        <button
          type="button"
          onClick={load}
          className="shrink-0 rounded border border-gray-300 px-2 py-1 text-xs dark:border-gray-600"
        >
          重新读取
        </button>
      </div>

      <div>
        <label className={labelCls} htmlFor="cc-title">本章标题</label>
        <input
          id="cc-title"
          className={inputCls}
          value={card.title}
          onChange={e => update({ title: e.target.value })}
          placeholder="留空则由模型定，或写死标题"
        />
      </div>

      <div>
        <label className={labelCls} htmlFor="cc-opening">承接上章（上一章停在哪儿）</label>
        <textarea
          id="cc-opening"
          className={inputCls}
          rows={2}
          value={card.opening_state}
          onChange={e => update({ opening_state: e.target.value })}
        />
      </div>

      <div>
        <label className={labelCls} htmlFor="cc-goal">
          本章目标 <span className="text-red-500">*</span>
        </label>
        <textarea
          id="cc-goal"
          className={inputCls}
          rows={3}
          value={card.goal}
          onChange={e => update({ goal: e.target.value })}
          placeholder="一句话说清本章要达成什么，不写过程"
        />
      </div>

      <div>
        <label className={labelCls} htmlFor="cc-must">必须出现（逗号分隔）</label>
        <input
          id="cc-must"
          className={inputCls}
          value={card.must_include.join('，')}
          onChange={e =>
            update({
              must_include: e.target.value.split(/[,，]/).map(s => s.trim()).filter(Boolean),
            })
          }
          placeholder="执炉印，三品固元丹"
        />
      </div>

      <div>
        <div className="mb-1 flex items-center justify-between">
          <span className={labelCls}>
            场景节拍 <span className="text-red-500">*</span>
          </span>
          <button
            type="button"
            onClick={addBeat}
            className="rounded bg-gray-100 px-2 py-0.5 text-xs dark:bg-gray-800"
          >
            + 添加
          </button>
        </div>
        <div className="space-y-2">
          {card.beats.map((beat, i) => (
            <div
              key={i}
              className="rounded border border-gray-200 p-2 dark:border-gray-700"
            >
              <div className="mb-1 flex items-center justify-between text-xs text-gray-500">
                <span>节拍 {i + 1}</span>
                <button
                  type="button"
                  onClick={() => removeBeat(i)}
                  className="text-red-600 hover:underline"
                  disabled={card.beats.length === 1}
                >
                  删除
                </button>
              </div>
              <div className="grid grid-cols-2 gap-1.5">
                <input
                  className={inputCls}
                  value={beat.scene}
                  onChange={e => updateBeat(i, { scene: e.target.value })}
                  placeholder="场景（丹房账房）"
                  aria-label={`节拍${i + 1}场景`}
                />
                <input
                  className={inputCls}
                  value={beat.who.join('，')}
                  onChange={e =>
                    updateBeat(i, {
                      who: e.target.value.split(/[,，]/).map(s => s.trim()).filter(Boolean),
                    })
                  }
                  placeholder="人物（用已有角色名）"
                  aria-label={`节拍${i + 1}人物`}
                />
              </div>
              <textarea
                className={`${inputCls} mt-1.5`}
                rows={2}
                value={beat.event}
                onChange={e => updateBeat(i, { event: e.target.value })}
                placeholder="发生了什么（一句话）"
                aria-label={`节拍${i + 1}事件`}
              />
              <input
                className={`${inputCls} mt-1.5`}
                value={beat.purpose}
                onChange={e => updateBeat(i, { purpose: e.target.value })}
                placeholder="这一段的作用（推进／冲突／留钩）"
                aria-label={`节拍${i + 1}目的`}
              />
            </div>
          ))}
        </div>
      </div>

      <div className="rounded border border-amber-300 bg-amber-50 p-2 dark:border-amber-700 dark:bg-amber-900/20">
        <p className="mb-1 text-xs font-medium text-amber-800 dark:text-amber-300">禁写项</p>
        <label className={`${labelCls} mt-1`} htmlFor="cc-happened">
          已发生、不得重演的剧情（一行一条）
        </label>
        <textarea
          id="cc-happened"
          className={inputCls}
          rows={3}
          value={card.forbidden.already_happened.join('\n')}
          onChange={e =>
            update({
              forbidden: {
                ...card.forbidden,
                already_happened: e.target.value.split('\n').map(s => s.trim()).filter(Boolean),
              },
            })
          }
          placeholder="三试：验火、验丹、验心（第16-25章已结束）"
        />
        <label className={`${labelCls} mt-2`} htmlFor="cc-words">
          禁写词（逗号分隔，命中即废稿）
        </label>
        <input
          id="cc-words"
          className={inputCls}
          value={card.forbidden.words.join('，')}
          onChange={e =>
            update({
              forbidden: {
                ...card.forbidden,
                words: e.target.value.split(/[,，]/).map(s => s.trim()).filter(Boolean),
              },
            })
          }
          placeholder="第一试，第二试，第三试"
        />
        <label className="mt-2 flex items-center gap-2 text-xs text-gray-700 dark:text-gray-300">
          <input
            type="checkbox"
            checked={!card.forbidden.new_characters}
            onChange={e =>
              update({
                forbidden: { ...card.forbidden, new_characters: !e.target.checked },
              })
            }
          />
          禁止新增未登记的角色名
        </label>
      </div>

      <div>
        <label className={labelCls} htmlFor="cc-ending">本章落点（最后一句话的意思）</label>
        <textarea
          id="cc-ending"
          className={inputCls}
          rows={2}
          value={card.ending_at}
          onChange={e => update({ ending_at: e.target.value })}
        />
      </div>

      <div>
        <label className={labelCls} htmlFor="cc-words-target">目标字数（0 = 不指定）</label>
        <input
          id="cc-words-target"
          type="number"
          min={0}
          step={100}
          className={inputCls}
          value={card.target_words ?? 0}
          onChange={e => update({ target_words: Number(e.target.value) || 0 })}
        />
        <p className="mt-1 text-xs text-gray-500">
          不填按 1200 字；填 2500 则提纲按 2500-4000 渲染，并参与字数下限检查。
        </p>
      </div>

      <div className="flex items-center gap-2">
        <button
          type="button"
          onClick={save}
          disabled={saving}
          className="rounded bg-blue-600 px-3 py-1.5 text-xs font-medium text-white disabled:opacity-50"
        >
          {saving ? '保存中…' : '保存章节卡'}
        </button>
        <button
          type="button"
          onClick={() => setShowPreview(v => !v)}
          className="rounded border border-gray-300 px-3 py-1.5 text-xs dark:border-gray-600"
        >
          {showPreview ? '隐藏提纲预览' : '查看提纲预览'}
        </button>
      </div>

      {message && (
        <p
          className={`text-xs ${message.kind === 'ok' ? 'text-green-700' : 'text-red-600'}`}
          role="status"
        >
          {message.text}
        </p>
      )}

      <div className="rounded border border-gray-300 p-2 dark:border-gray-600">
        <p className="mb-1.5 text-xs font-medium text-gray-800 dark:text-gray-200">按本章卡生成整章</p>
        <label className="flex items-center gap-2 text-xs text-gray-700 dark:text-gray-300">
          <input
            type="checkbox"
            checked={saveToFile}
            onChange={e => setSaveToFile(e.target.checked)}
            aria-label="写入章节文件"
          />
          生成后写入章节文件（覆盖已有正文）
        </label>
        <p className="mt-1 text-xs text-gray-500 dark:text-gray-400">
          不勾选只生成并校验，不落盘；禁写词或未登记人名命中会重试一次，仍命中则判废稿。约 1–4 分钟。
        </p>
        <button
          type="button"
          onClick={generate}
          disabled={generating || saving}
          className="mt-1.5 rounded bg-blue-600 px-3 py-1.5 text-xs text-white disabled:opacity-50"
        >
          {generating ? '生成中…（约 1–4 分钟）' : '按卡生成整章'}
        </button>

        {genResult && (
          <div className="mt-2 space-y-1 text-xs">
            <p className={genResult.kind === 'ok' ? 'text-green-700' : 'text-red-600'} role="status">
              {genResult.kind === 'ok' ? '生成完成：' : '生成失败：'}
              {genResult.message}
            </p>
            {genResult.kind === 'ok' && (
              <p className="text-gray-700 dark:text-gray-300">
                {genResult.title ? `标题 ${genResult.title} · ` : ''}
                {genResult.words ?? 0} 字
                {genResult.attempts ? ` · 尝试 ${genResult.attempts} 次` : ''}
                {genResult.saved ? ' · 已落盘' : ' · 未落盘'}
              </p>
            )}
            {genResult.kind === 'err' && genResult.attempts ? (
              <p className="text-gray-600 dark:text-gray-400">尝试 {genResult.attempts} 次</p>
            ) : null}
            {genResult.cardIssues.length > 0 && (
              <div className="rounded bg-red-50 p-1.5 text-red-700">
                <p className="font-medium">硬校验命中 {genResult.cardIssues.length} 条（判废稿）</p>
                {genResult.cardIssues.map((it, i) => (
                  <p key={i}>
                    {it.type === 'forbidden_word' ? '禁写词' : '未登记人名'}：{it.detail}
                    {it.context ? `（${it.context}）` : ''}
                  </p>
                ))}
              </div>
            )}
            {genResult.needsReview && (
              <p className="text-amber-700">
                需人工复核
                {genResult.endingReason && genResult.endingReason !== 'ok'
                  ? `：${genResult.endingReason}`
                  : ''}
              </p>
            )}
            {genResult.warnings && genResult.warnings.length > 0 && (
              <div className="text-gray-600 dark:text-gray-400">
                {genResult.warnings.slice(0, 8).map((w, i) => (
                  <p key={i}>{w}</p>
                ))}
              </div>
            )}
          </div>
        )}
      </div>

      {showPreview && (
        <pre className="max-h-72 overflow-auto whitespace-pre-wrap rounded bg-gray-50 p-2 text-xs text-gray-800 dark:bg-gray-800 dark:text-gray-200">
          {preview || '（保存后生成预览）'}
        </pre>
      )}
    </div>
  );
}
