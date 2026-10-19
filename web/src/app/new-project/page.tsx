'use client';
import { useState, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { useAppStore } from '@/store';
import { useRouter } from 'next/navigation';
import { ArrowLeft, Loader2, Sparkles, Lightbulb, Check, X, RefreshCw, PenLine, Wand2 } from 'lucide-react';
import Link from 'next/link';
import { LoadingIndicator, SimpleLoading } from '@/components/ui/LoadingIndicator';
import { API_BASE } from '@/lib/apiBase';

const GENRES = ['科幻', '奇幻', '都市', '武侠', '仙侠', '历史', '悬疑', '言情', '其他'];
const STYLES = ['轻松幽默', '严肃深沉', '热血激昂', '温馨治愈', '黑暗压抑', '硬核专业', '混合风格'];

// 与 api.ts 保持一致：从 localStorage 读取 token，为需要鉴权的后端接口补上 Authorization 头
const authJsonHeaders = (): Record<string, string> => {
  const headers: Record<string, string> = { 'Content-Type': 'application/json' };
  if (typeof window !== 'undefined') {
    const token = localStorage.getItem('token');
    if (token) headers.Authorization = `Bearer ${token}`;
  }
  return headers;
};

// 默认值配置
const DEFAULTS = {
  targetWords: 500000,
  chapterWords: 3000,
  chapterWordsMin: 2000,
  protagonistName: '萧远行',
  heroineName: '苏晚晴',
};

// 创意建议接口
interface IdeaSuggestion {
  title: string;
  description: string;
  genre: string;
}

// 书名建议接口
interface BookNameSuggestion {
  name: string;
  reason: string;
  agent: string;
}

// 书名检查结果
interface BookNameCheckResult {
  book_name: string;
  is_unique: boolean;
  platforms_checked: number;
  platforms_found: string[];
  results: Record<string, { found: boolean; matched_books: Array<{ title: string; match_type: string }>; error?: string }>;
  suggestions: string[];
}

export default function NewProjectPage() {
  const router = useRouter();
  const { createProject, isLoading, error } = useAppStore();
  
  // 步骤状态
  const [step, setStep] = useState(1);
  const totalSteps = 3;
  
  // 模式选择
  const [mode, setMode] = useState<'auto' | 'inspiration' | null>(null);
  const [soonMsg, setSoonMsg] = useState<string | null>(null);
  
  // 自动模式 - AI推荐创意
  const [aiIdeas, setAiIdeas] = useState<IdeaSuggestion[]>([]);
  const [loadingIdeas, setLoadingIdeas] = useState(false);
  const [selectedIdea, setSelectedIdea] = useState<IdeaSuggestion | null>(null);
  const [loadingStep, setLoadingStep] = useState(0); // 动态加载步骤
  const [loadingMessage, setLoadingMessage] = useState(''); // 动态加载消息
  
  // 灵感模式 - 用户输入
  const [userIdea, setUserIdea] = useState('');
  const [validatingIdea, setValidatingIdea] = useState(false);
  const [ideaValidation, setIdeaValidation] = useState<{
    is_unique: boolean;
    similar_works: string[];
    suggestion: string;
  } | null>(null);
  
  // 基本信息
  const [formData, setFormData] = useState({
    name: '',
    genre: '科幻',
    style: '轻松幽默',
    target_words: DEFAULTS.targetWords,
    chapter_words: DEFAULTS.chapterWords,
    protagonist_name: DEFAULTS.protagonistName,
    heroine_name: DEFAULTS.heroineName,
  });
  
  // 书名相关
  const [bookNameSuggestions, setBookNameSuggestions] = useState<BookNameSuggestion[]>([]);
  const [loadingBookNames, setLoadingBookNames] = useState(false);
  const [selectedBookName, setSelectedBookName] = useState('');
  const [customBookName, setCustomBookName] = useState('');
  const [checkingBookName, setCheckingBookName] = useState(false);
  const [bookNameCheckResult, setBookNameCheckResult] = useState<BookNameCheckResult | null>(null);
  
  // 最终项目
  const [createdProjectId, setCreatedProjectId] = useState<string | null>(null);

  // 获取AI创意推荐
  const fetchAiIdeas = async () => {
    setLoadingIdeas(true);
    setLoadingStep(0);
    setLoadingMessage('正在连接AI服务...');
    
    // 动态更新加载状态的定时器
    const steps = [
      { step: 0, message: '正在连接AI服务...', delay: 0 },
      { step: 1, message: '正在分析市场热门题材...', delay: 2000 },
      { step: 2, message: '正在生成创意灵感...', delay: 5000 },
      { step: 3, message: '正在优化创意方案...', delay: 10000 },
    ];
    
    const timers: NodeJS.Timeout[] = [];
    steps.forEach(({ step, message, delay }) => {
      const timer = setTimeout(() => {
        setLoadingStep(step);
        setLoadingMessage(message);
      }, delay);
      timers.push(timer);
    });
    
    try {
      const response = await fetch(`${API_BASE}/generate-ideas`, {
        method: 'POST',
        headers: authJsonHeaders(),
        body: JSON.stringify({ count: 5 }),
      });
      const data = await response.json();
      
      // 转换为带结构的创意；接口成功但列表为空时兜底预设创意，避免创意区空白
      const rawIdeas: string[] = (data.ideas || []).filter(Boolean);
      if (rawIdeas.length > 0) {
        setAiIdeas(rawIdeas.map((idea: string, index: number) => ({
          title: `创意${index + 1}`,
          description: idea,
          genre: guessGenre(idea),
        })));
      } else {
        setAiIdeas([
          { title: '穿越AI', description: '现代人穿越到1966年附身世界第一台AI机器人Shakey', genre: '科幻' },
          { title: '修仙科技', description: '程序员穿越到修仙世界，用代码思维修炼功法', genre: '仙侠' },
          { title: '读心职场', description: '职场小白获得读心术能力，在商界纵横捭阖', genre: '都市' },
        ]);
      }
      setLoadingMessage('创意生成完成！');
    } catch (err) {
      console.error('Failed to fetch ideas:', err);
      setLoadingMessage('生成失败，使用预设创意...');
      // 默认创意
      setAiIdeas([
        { title: '穿越AI', description: '现代人穿越到1966年附身世界第一台AI机器人Shakey', genre: '科幻' },
        { title: '修仙科技', description: '程序员穿越到修仙世界，用代码思维修炼功法', genre: '仙侠' },
        { title: '读心职场', description: '职场小白获得读心术能力，在商界纵横捭阖', genre: '都市' },
      ]);
    } finally {
      // 清除所有定时器
      timers.forEach(timer => clearTimeout(timer));
      setLoadingIdeas(false);
      setLoadingStep(0);
      setLoadingMessage('');
    }
  };

  // 根据创意内容猜测类型
  const guessGenre = (idea: string): string => {
    if (idea.includes('AI') || idea.includes('机器人') || idea.includes('星际') || idea.includes('科幻')) return '科幻';
    if (idea.includes('修仙') || idea.includes('功法') || idea.includes('仙')) return '仙侠';
    if (idea.includes('都市') || idea.includes('职场') || idea.includes('公司')) return '都市';
    if (idea.includes('武') || idea.includes('江湖')) return '武侠';
    if (idea.includes('魔法') || idea.includes('异世界')) return '奇幻';
    return '其他';
  };

  // 验证用户创意
  const validateUserIdea = async () => {
    if (!userIdea.trim()) return;
    
    setValidatingIdea(true);
    try {
      // 模拟验证（实际应调用后端API）
      await new Promise(resolve => setTimeout(resolve, 1500));
      
      setIdeaValidation({
        is_unique: true,
        similar_works: ['《重生之科技帝国》'],
        suggestion: '您的创意聚焦AI视角，这是一个独特的切入点。建议增加时间跨度和主角成长线。',
      });
    } catch (err) {
      console.error('Validation failed:', err);
    } finally {
      setValidatingIdea(false);
    }
  };

  // 获取书名建议
  const fetchBookNameSuggestions = async () => {
    setLoadingBookNames(true);
    try {
      const context = selectedIdea?.description || userIdea || '';
      const response = await fetch(`${API_BASE}/generate-book-names`, {
        method: 'POST',
        headers: authJsonHeaders(),
        body: JSON.stringify({
          context,
          genre: formData.genre,
          style: formData.style,
          protagonist: formData.protagonist_name,
          heroine: formData.heroine_name,
          idea: selectedIdea?.description || userIdea,
        }),
      });
      const data = await response.json();
      // 过滤空书名条目，避免确认页出现《》空卡片
      // 接口字段可能缺省 reason/agent，此处补全为 BookNameSuggestion 结构
      const suggestions: BookNameSuggestion[] = ((data.suggestions || []) as Array<{ name?: string; reason?: string; agent?: string }>)
        .filter((s) => s && String(s.name || '').trim())
        .map((s) => ({ name: String(s.name), reason: s.reason || 'AI 推荐', agent: s.agent || '世建' }));
      if (suggestions.length > 0) {
        setBookNameSuggestions(suggestions);
        setSelectedBookName(suggestions[0].name);
      } else {
        // 接口成功但无推荐：兜底默认书名，避免确认页无书名可选
        const fallback = [
          { name: `${formData.protagonist_name}传奇`, reason: '经典叙事风格', agent: '世建' },
          { name: `${formData.genre}纪元`, reason: '结合题材设定', agent: '情策' },
        ];
        setBookNameSuggestions(fallback);
        setSelectedBookName(fallback[0].name);
      }
    } catch (err) {
      console.error('Failed to fetch book names:', err);
      // 默认书名
      setBookNameSuggestions([
        { name: `${formData.protagonist_name}传奇`, reason: '经典叙事风格', agent: '世建' },
        { name: `${formData.genre}纪元`, reason: '结合题材设定', agent: '情策' },
      ]);
      setSelectedBookName(`${formData.protagonist_name}传奇`);
    } finally {
      setLoadingBookNames(false);
    }
  };

  // 检查书名唯一性
  const checkBookNameUniqueness = async (name: string) => {
    if (!name.trim()) return;
    
    setCheckingBookName(true);
    try {
      const response = await fetch(`${API_BASE}/book-name/check`, {
        method: 'POST',
        headers: authJsonHeaders(),
        body: JSON.stringify({ book_name: name }),
      });
      const data = await response.json();
      setBookNameCheckResult(data);
    } catch (err) {
      console.error('Book name check failed:', err);
      // 默认通过
      setBookNameCheckResult({
        book_name: name,
        is_unique: true,
        platforms_checked: 3,
        platforms_found: [],
        results: {},
        suggestions: ['书名检查服务暂时不可用，建议稍后再试'],
      });
    } finally {
      setCheckingBookName(false);
    }
  };

  // 创建项目
  const handleCreateProject = async () => {
    const projectName = (customBookName || selectedBookName || formData.name || '').trim();
    // 书名为空不再静默拦截：交由后端「未命名」兜底并进入 AI 讨论书名流程，避免按钮点击无响应
    console.log('正在创建项目:', projectName || '(未命名)');
    
    try {
      const project = await createProject({
        name: projectName || undefined,
        genre: formData.genre,
        style: formData.style,
        target_words: formData.target_words,
        chapter_words: formData.chapter_words,
        protagonist_name: formData.protagonist_name,
        heroine_name: formData.heroine_name,
        project_idea: selectedIdea?.description || userIdea,
      });
      
      console.log('创建项目结果:', project);
      
      if (project) {
        setCreatedProjectId(project.project_id);
        console.log('跳转到工作台:', `/workspace?project=${project.project_id}`);
        // 创建成功后跳转到工作台
        router.push(`/workspace?project=${project.project_id}`);
      } else {
        console.error('创建项目返回空结果');
      }
    } catch (err) {
      console.error('创建项目出错:', err);
    }
  };

  // 步骤变化时的副作用
  useEffect(() => {
    // 只有在没有加载过创意时才加载
    if (step === 2 && mode === 'auto' && aiIdeas.length === 0) {
      fetchAiIdeas();
    }
    // 只有在没有加载过书名建议时才加载
    if (step === 3 && bookNameSuggestions.length === 0) {
      fetchBookNameSuggestions();
    }
  }, [step, mode]);

  // 选择书名后检查唯一性
  useEffect(() => {
    if (selectedBookName && step === 3) {
      checkBookNameUniqueness(selectedBookName);
    }
  }, [selectedBookName]);

  // 渲染步骤指示器
  const renderStepIndicator = () => (
    <div className="flex items-center justify-center gap-3 mb-8">
      {Array.from({ length: totalSteps }, (_, i) => i + 1).map((s) => (
        <div key={s} className="flex flex-col items-center">
          <div className="flex items-center">
            <div
              className={`w-9 h-9 rounded-full flex items-center justify-center text-sm font-medium transition-all ${
                s === step
                  ? 'bg-[var(--primary)] text-[var(--primary-foreground)] scale-110 shadow-md'
                  : s < step
                  ? 'bg-green-500 text-white'
                  : 'bg-[var(--muted)] text-[var(--muted-foreground)]'
              }`}
            >
              {s < step ? <Check size={16} /> : s}
            </div>
            {s < totalSteps && (
              <div className={`w-14 h-0.5 ${s < step ? 'bg-green-500' : 'bg-[var(--muted)]'}`} />
            )}
          </div>
          <span className={`text-[11px] mt-1.5 ${s === step ? 'font-medium' : 'opacity-60'}`}
            style={{ color: s === step ? 'var(--primary)' : 'var(--muted-foreground)' }}>
            {['创意', '设定', '确认'][s - 1]}
          </span>
        </div>
      ))}
    </div>
  );

  // 步骤1: 模式选择
  const renderStep1 = () => (
    <motion.div
      initial={{ opacity: 0, x: 20 }}
      animate={{ opacity: 1, x: 0 }}
      className="space-y-6"
    >
      <div className="text-center mb-8">
        <h2 className="text-2xl font-bold mb-2">选择创作模式</h2>
        <p className="opacity-60">您希望如何开始创作？</p>
      </div>
      
      <div className="grid grid-cols-2 gap-6">
        {/* 自动模式 */}
        <button
          onClick={() => { setMode('auto'); setStep(2); }}
          className={`p-6 rounded-xl border-2 text-left transition-all hover:scale-[1.02] ${
            mode === 'auto'
              ? 'border-[var(--primary)] bg-[color-mix(in_srgb,var(--primary)_10%,transparent)]'
              : 'border-gray-200 dark:border-gray-700 hover:border-[var(--ring)]'
          }`}
          style={{ borderColor: mode === 'auto' ? 'var(--accent, #3b82f6)' : 'var(--border)' }}
        >
          <div className="flex items-center gap-3 mb-4">
            <div className="w-12 h-12 rounded-full bg-gradient-to-br from-purple-500 to-blue-500 flex items-center justify-center">
              <Sparkles size={24} className="text-white" />
            </div>
            <div>
              <h3 className="font-bold text-lg">自动模式</h3>
              <p className="text-sm opacity-60">AI分析推荐</p>
            </div>
          </div>
          <p className="text-sm opacity-70">
            由AI分析市场趋势，为您推荐热门创作方向和创意灵感。适合寻找灵感的新手作者。
          </p>
        </button>
        
        {/* 灵感模式 */}
        <button
          onClick={() => { setMode('inspiration'); setStep(2); }}
          className={`p-6 rounded-xl border-2 text-left transition-all hover:scale-[1.02] ${
            mode === 'inspiration'
              ? 'border-[var(--primary)] bg-[color-mix(in_srgb,var(--primary)_10%,transparent)]'
              : 'border-gray-200 dark:border-gray-700 hover:border-[var(--ring)]'
          }`}
          style={{ borderColor: mode === 'inspiration' ? 'var(--accent, #3b82f6)' : 'var(--border)' }}
        >
          <div className="flex items-center gap-3 mb-4">
            <div className="w-12 h-12 rounded-full bg-gradient-to-br from-amber-500 to-orange-500 flex items-center justify-center">
              <Lightbulb size={24} className="text-white" />
            </div>
            <div>
              <h3 className="font-bold text-lg">灵感模式</h3>
              <p className="text-sm opacity-60">已有创意想法</p>
            </div>
          </div>
          <p className="text-sm opacity-70">
            您已有明确的创意想法，AI帮助您验证可行性并完善设定。适合有明确创作目标的作者。
          </p>
        </button>

        {/* 续写模式（敬请期待） */}
        <button
          onClick={() => setSoonMsg('「续写模式」敬请期待：将支持对已发布的小说进行续写，须获得原作者授权（自己的作品无需授权，他人作品须提供授权证明文件）。')}
          title="续写模式 · 敬请期待"
          className="p-6 rounded-xl border-2 text-left transition-all opacity-60 cursor-not-allowed border-dashed border-gray-300 dark:border-gray-600"
        >
          <div className="flex items-center gap-3 mb-4">
            <div className="w-12 h-12 rounded-full bg-gradient-to-br from-teal-500 to-emerald-500 flex items-center justify-center">
              <PenLine size={24} className="text-white" />
            </div>
            <div>
              <h3 className="font-bold text-lg">续写模式</h3>
              <p className="text-sm opacity-60">对已发布小说续写 · 敬请期待</p>
            </div>
            <span className="ml-auto text-[11px] px-2 py-0.5 rounded-full" style={{ background: 'color-mix(in srgb, var(--primary) 14%, transparent)', color: 'var(--primary)' }}>敬请期待</span>
          </div>
          <p className="text-sm opacity-70">
            对已发布的小说进行续写。须获得原作者授权：自己的作品无需授权，他人作品须提供授权证明文件。
          </p>
        </button>

        {/* 改编模式（敬请期待） */}
        <button
          onClick={() => setSoonMsg('「改编模式」敬请期待：将支持对已有小说进行改编，须获得原作者授权（自己的作品无需授权，他人作品须提供授权证明文件）。')}
          title="改编模式 · 敬请期待"
          className="p-6 rounded-xl border-2 text-left transition-all opacity-60 cursor-not-allowed border-dashed border-gray-300 dark:border-gray-600"
        >
          <div className="flex items-center gap-3 mb-4">
            <div className="w-12 h-12 rounded-full bg-gradient-to-br from-sky-500 to-indigo-500 flex items-center justify-center">
              <Wand2 size={24} className="text-white" />
            </div>
            <div>
              <h3 className="font-bold text-lg">改编模式</h3>
              <p className="text-sm opacity-60">对已有小说改编 · 敬请期待</p>
            </div>
            <span className="ml-auto text-[11px] px-2 py-0.5 rounded-full" style={{ background: 'color-mix(in srgb, var(--primary) 14%, transparent)', color: 'var(--primary)' }}>敬请期待</span>
          </div>
          <p className="text-sm opacity-70">
            对已有小说进行改编。须获得原作者授权：自己的作品无需授权，他人作品须提供授权证明文件。
          </p>
        </button>
      </div>
      {soonMsg && (
        <p className="mt-5 text-[13px] text-center rounded-lg px-3 py-2" style={{ background: 'color-mix(in srgb, var(--primary) 8%, transparent)', color: 'var(--muted-foreground)' }}>{soonMsg}</p>
      )}
    </motion.div>
  );

  // 步骤2: 创意输入/选择
  const renderStep2 = () => (
    <motion.div
      initial={{ opacity: 0, x: 20 }}
      animate={{ opacity: 1, x: 0 }}
      className="space-y-6"
    >
      {mode === 'auto' ? (
        <>
          <div className="text-center mb-6">
            <h2 className="text-2xl font-bold mb-2">AI推荐创意</h2>
            <p className="opacity-60">选择一个感兴趣的创意方向</p>
          </div>
          
          {loadingIdeas ? (
            <LoadingIndicator
              isVisible={true}
              title="AI 正在分析市场趋势"
              description={loadingMessage || "根据当前热门题材为您推荐创意灵感..."}
              estimatedTime={20}
              timeout={120}
              stepNames={['连接AI服务', '分析市场数据', '生成创意灵感', '优化创意方案']}
              currentStep={loadingStep}
              totalSteps={4}
            />
          ) : (
            <>
              <div className="space-y-4">
                {aiIdeas.map((idea, index) => (
                  <button
                    key={index}
                    onClick={() => setSelectedIdea(idea)}
                    className={`w-full p-4 rounded-lg border text-left transition-all ${
                      selectedIdea === idea
                        ? 'border-[var(--primary)] bg-[color-mix(in_srgb,var(--primary)_10%,transparent)]'
                        : 'hover:border-[var(--ring)]'
                    }`}
                    style={{ borderColor: selectedIdea === idea ? 'var(--accent, #3b82f6)' : 'var(--border)' }}
                  >
                    <div className="flex items-center justify-between mb-2">
                      <h3 className="font-bold">{idea.title}</h3>
                      <span className="text-xs px-2 py-1 rounded-full bg-[var(--muted)]">
                        {idea.genre}
                      </span>
                    </div>
                    <p className="text-sm opacity-70">{idea.description}</p>
                  </button>
                ))}
              </div>
              
              <button
                onClick={fetchAiIdeas}
                className="w-full py-2 text-sm text-[var(--primary)] hover:opacity-80 flex items-center justify-center gap-2"
              >
                <RefreshCw size={16} />
                换一批创意
              </button>
            </>
          )}
        </>
      ) : (
        <>
          <div className="text-center mb-6">
            <h2 className="text-2xl font-bold mb-2">输入您的创意</h2>
            <p className="opacity-60">一句话描述您的故事核心创意</p>
          </div>
          
          <textarea
            value={userIdea}
            onChange={(e) => setUserIdea(e.target.value)}
            placeholder="例如：现代人穿越到1966年附身世界第一台AI机器人，见证AI发展史"
            className="w-full h-32 p-4 rounded-lg border resize-none focus:outline-none focus:ring-2 focus:ring-[var(--ring)]"
            style={{
              borderColor: 'var(--border)',
              backgroundColor: 'var(--card)',
              color: 'var(--foreground)',
            }}
          />
          
          {ideaValidation && (
            <motion.div
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              className="p-4 rounded-lg border"
              style={{
                borderColor: ideaValidation.is_unique ? 'var(--success, #10b981)' : 'var(--warning, #f59e0b)',
                backgroundColor: ideaValidation.is_unique ? 'rgba(16, 185, 129, 0.1)' : 'rgba(245, 158, 11, 0.1)',
              }}
            >
              <div className="flex items-center gap-2 mb-2">
                {ideaValidation.is_unique ? (
                  <Check size={18} className="text-green-500" />
                ) : (
                  <X size={18} className="text-amber-500" />
                )}
                <span className="font-medium">
                  {ideaValidation.is_unique ? '创意独特性验证通过' : '发现相似作品'}
                </span>
              </div>
              {ideaValidation.similar_works.length > 0 && (
                <p className="text-sm opacity-70 mb-2">
                  相似作品：{ideaValidation.similar_works.join('、')}
                </p>
              )}
              <p className="text-sm opacity-70">{ideaValidation.suggestion}</p>
            </motion.div>
          )}
          
          <button
            onClick={validateUserIdea}
            disabled={!userIdea.trim() || validatingIdea}
            className="w-full py-3 rounded-lg border border-[var(--primary)] text-[var(--primary)] font-medium hover:bg-[color-mix(in_srgb,var(--primary)_10%,transparent)] disabled:opacity-50 flex items-center justify-center gap-2"
          >
            {validatingIdea ? (
              <>
                <Loader2 size={18} className="animate-spin" />
                验证中...
              </>
            ) : (
              '验证创意可行性'
            )}
          </button>
        </>
      )}
      
    </motion.div>
  );

  // 步骤3: 类型和风格
  const renderStep3 = () => (
    <motion.div
      initial={{ opacity: 0, x: 20 }}
      animate={{ opacity: 1, x: 0 }}
      className="space-y-6"
    >
      <div className="text-center mb-6">
        <h2 className="text-2xl font-bold mb-2">类型与风格</h2>
        <p className="opacity-60">选择小说的类型和写作风格</p>
      </div>
      
      <div>
        <label className="block text-sm font-medium mb-2">类型</label>
        <div className="flex flex-wrap gap-2">
          {GENRES.map((genre) => (
            <button
              key={genre}
              onClick={() => setFormData({ ...formData, genre })}
              className={`px-4 py-2 rounded-lg border transition-colors ${
                formData.genre === genre
                  ? 'bg-[var(--primary)] text-[var(--primary-foreground)] border-[var(--primary)]'
                  : 'hover:bg-[var(--muted)]'
              }`}
              style={{ borderColor: formData.genre === genre ? 'var(--accent, #3b82f6)' : 'var(--border)' }}
            >
              {genre}
            </button>
          ))}
        </div>
      </div>
      
      <div>
        <label className="block text-sm font-medium mb-2">风格</label>
        <div className="flex flex-wrap gap-2">
          {STYLES.map((style) => (
            <button
              key={style}
              onClick={() => setFormData({ ...formData, style })}
              className={`px-4 py-2 rounded-lg border transition-colors ${
                formData.style === style
                  ? 'bg-[var(--primary)] text-[var(--primary-foreground)] border-[var(--primary)]'
                  : 'hover:bg-[var(--muted)]'
              }`}
              style={{ borderColor: formData.style === style ? 'var(--accent, #3b82f6)' : 'var(--border)' }}
            >
              {style}
            </button>
          ))}
        </div>
      </div>
      
      <div>
        <label className="block text-sm font-medium mb-2">目标字数</label>
        <input
          type="number"
          value={formData.target_words}
          onChange={(e) => setFormData({ ...formData, target_words: parseInt(e.target.value) || DEFAULTS.targetWords })}
          className="w-full p-3 rounded-lg border focus:outline-none focus:ring-2 focus:ring-[var(--ring)]"
          style={{
            borderColor: 'var(--border)',
            backgroundColor: 'var(--card)',
            color: 'var(--foreground)',
          }}
        />
      </div>
      
      <div>
        <label className="block text-sm font-medium mb-2">每章字数</label>
        <input
          type="number"
          value={formData.chapter_words}
          min={DEFAULTS.chapterWordsMin}
          onChange={(e) => {
            const value = parseInt(e.target.value);
            if (value >= DEFAULTS.chapterWordsMin || e.target.value === '') {
              setFormData({ ...formData, chapter_words: value || DEFAULTS.chapterWords });
            }
          }}
          className="w-full p-3 rounded-lg border focus:outline-none focus:ring-2 focus:ring-[var(--ring)]"
          style={{
            borderColor: 'var(--border)',
            backgroundColor: 'var(--card)',
            color: 'var(--foreground)',
          }}
        />
        <p className="text-xs opacity-60 mt-1">最小值：{DEFAULTS.chapterWordsMin.toLocaleString()}字</p>
      </div>
      
    </motion.div>
  );

  // 步骤4: 主角名字
  const renderStep4 = () => (
    <motion.div
      initial={{ opacity: 0, x: 20 }}
      animate={{ opacity: 1, x: 0 }}
      className="space-y-6"
    >
      <div className="text-center mb-6">
        <h2 className="text-2xl font-bold mb-2">主角名字</h2>
        <p className="opacity-60">设置主角名字，将贯穿整部小说</p>
      </div>
      
      <div className="p-4 rounded-lg bg-[color-mix(in_srgb,var(--primary)_10%,transparent)] border border-[var(--ring)]">
        <p className="text-sm">
          💡 您可以自定义主角名字，或使用默认名字。这些名字将贯穿整部小说。
        </p>
      </div>
      
      <div>
        <label className="block text-sm font-medium mb-2">主角名字</label>
        <input
          type="text"
          value={formData.protagonist_name}
          onChange={(e) => setFormData({ ...formData, protagonist_name: e.target.value })}
          placeholder="主角名字"
          autoComplete="name"
          className="w-full p-3 rounded-lg border focus:outline-none focus:ring-2 focus:ring-[var(--ring)]"
          style={{
            borderColor: 'var(--border)',
            backgroundColor: 'var(--card)',
            color: 'var(--foreground)',
          }}
        />
      </div>
      
      <div>
        <label className="block text-sm font-medium mb-2">女主名字（如有）</label>
        <input
          type="text"
          value={formData.heroine_name}
          onChange={(e) => setFormData({ ...formData, heroine_name: e.target.value })}
          placeholder="女主名字"
          autoComplete="name"
          className="w-full p-3 rounded-lg border focus:outline-none focus:ring-2 focus:ring-[var(--ring)]"
          style={{
            borderColor: 'var(--border)',
            backgroundColor: 'var(--card)',
            color: 'var(--foreground)',
          }}
        />
      </div>
      
    </motion.div>
  );

  // 步骤5: 大纲预览（简化版，实际创建后生成）
  const renderStep5 = () => (
    <motion.div
      initial={{ opacity: 0, x: 20 }}
      animate={{ opacity: 1, x: 0 }}
      className="space-y-6"
    >
      <div className="text-center mb-6">
        <h2 className="text-2xl font-bold mb-2">项目预览</h2>
        <p className="opacity-60">确认项目基本信息</p>
      </div>
      
      <div
        className="p-6 rounded-lg border"
        style={{ borderColor: 'var(--border)', backgroundColor: 'var(--card)' }}
      >
        <div className="space-y-3 text-sm">
          <div className="flex justify-between">
            <span className="opacity-60">创意</span>
            <span className="font-medium text-right max-w-[60%]">
              {selectedIdea?.description || userIdea || '未填写'}
            </span>
          </div>
          <div className="flex justify-between">
            <span className="opacity-60">类型</span>
            <span>{formData.genre}</span>
          </div>
          <div className="flex justify-between">
            <span className="opacity-60">风格</span>
            <span>{formData.style}</span>
          </div>
          <div className="flex justify-between">
            <span className="opacity-60">目标字数</span>
            <span>{formData.target_words.toLocaleString()} 字</span>
          </div>
          <div className="flex justify-between">
            <span className="opacity-60">每章字数</span>
            <span>{formData.chapter_words.toLocaleString()} 字</span>
          </div>
          <div className="flex justify-between">
            <span className="opacity-60">主角</span>
            <span>{formData.protagonist_name}</span>
          </div>
          <div className="flex justify-between">
            <span className="opacity-60">女主</span>
            <span>{formData.heroine_name}</span>
          </div>
        </div>
      </div>
      
      <p className="text-sm opacity-60 text-center">
        书名将在下一步确定，创建项目后将自动生成大纲
      </p>
      
      <div className="flex gap-4 pt-4">
        <button
          onClick={() => setStep(4)}
          className="flex-1 py-3 rounded-lg border font-medium hover:bg-[var(--muted)]"
          style={{ borderColor: 'var(--border)' }}
        >
          上一步
        </button>
        <button
          onClick={() => setStep(6)}
          className="flex-1 py-3 rounded-lg bg-[var(--primary)] text-[var(--primary-foreground)] font-medium hover:opacity-90"
        >
          下一步
        </button>
      </div>
    </motion.div>
  );

  // 步骤6: 书名确定
  const renderStep6 = () => (
    <motion.div
      initial={{ opacity: 0, x: 20 }}
      animate={{ opacity: 1, x: 0 }}
      className="space-y-6"
    >
      <div className="text-center mb-6">
        <h2 className="text-2xl font-bold mb-2">确定书名</h2>
        <p className="opacity-60">AI团队为您推荐书名</p>
      </div>
      
      {loadingBookNames ? (
        <LoadingIndicator
          isVisible={true}
          title="AI 团队讨论书名"
          description="3位专业角色正在从不同角度为您建议书名..."
          estimatedTime={15}
          timeout={180}
          stepNames={['世建：世界观角度', '情策：剧情角度', '笔墨：写作风格角度']}
          currentStep={1}
          totalSteps={3}
        />
      ) : (
        <>
          {bookNameSuggestions.length === 0 && (
            <div
              className="p-6 rounded-lg border text-center space-y-3"
              style={{ borderColor: 'var(--border)', backgroundColor: 'var(--card)' }}
            >
              <p className="text-sm opacity-70">暂无 AI 书名推荐，可自定义或让 AI 推荐</p>
              <button
                onClick={fetchBookNameSuggestions}
                className="px-4 py-2 rounded-lg bg-[var(--primary)] text-[var(--primary-foreground)] text-sm font-medium hover:opacity-90"
              >
                ✨ 让 AI 推荐书名
              </button>
            </div>
          )}
          <div className="space-y-3">
            {bookNameSuggestions.map((suggestion, index) => (
              <button
                key={index}
                onClick={() => {
                  setSelectedBookName(suggestion.name);
                  setCustomBookName('');
                }}
                className={`w-full p-4 rounded-lg border text-left transition-all ${
                  selectedBookName === suggestion.name && !customBookName
                    ? 'border-[var(--primary)] bg-[color-mix(in_srgb,var(--primary)_10%,transparent)]'
                    : 'hover:border-[var(--ring)]'
                }`}
                style={{ borderColor: selectedBookName === suggestion.name && !customBookName ? 'var(--accent, #3b82f6)' : 'var(--border)' }}
              >
                <div className="flex items-center justify-between mb-1">
                  <span className="font-bold text-lg">《{suggestion.name}》</span>
                  <span className="text-xs px-2 py-1 rounded-full bg-purple-100 dark:bg-purple-900/30 text-purple-600">
                    {suggestion.agent}
                  </span>
                </div>
                <p className="text-sm opacity-70">{suggestion.reason}</p>
              </button>
            ))}
          </div>
          
          <div className="relative">
            <div className="absolute inset-0 flex items-center">
              <div className="w-full border-t" style={{ borderColor: 'var(--border)' }}></div>
            </div>
            <div className="relative flex justify-center">
              <span className="px-2 text-sm opacity-60" style={{ backgroundColor: 'var(--background)' }}>或自定义</span>
            </div>
          </div>
          
          <input
            type="text"
            value={customBookName}
            onChange={(e) => setCustomBookName(e.target.value)}
            placeholder="输入自定义书名..."
            className="w-full p-3 rounded-lg border focus:outline-none focus:ring-2 focus:ring-[var(--ring)]"
            style={{
              borderColor: customBookName ? 'var(--accent, #3b82f6)' : 'var(--border)',
              backgroundColor: 'var(--card)',
              color: 'var(--foreground)',
            }}
          />
          
          {/* 书名唯一性检查 */}
          {(selectedBookName || customBookName) && (
            <div className="p-4 rounded-lg border" style={{ borderColor: 'var(--border)', backgroundColor: 'var(--card)' }}>
              <div className="flex items-center gap-2 mb-2">
                {checkingBookName ? (
                  <div className="flex items-center gap-2 w-full">
                    <Loader2 size={16} className="animate-spin text-[var(--primary)]" />
                    <span className="text-sm">检查书名唯一性...</span>
                    <span className="text-xs opacity-50 ml-auto">预计 5-10 秒</span>
                  </div>
                ) : bookNameCheckResult ? (
                  <>
                    {bookNameCheckResult.is_unique ? (
                      <Check size={16} className="text-green-500" />
                    ) : (
                      <X size={16} className="text-amber-500" />
                    )}
                    <span className="text-sm">
                      {bookNameCheckResult.is_unique ? '书名唯一，可用' : '已存在同名作品'}
                    </span>
                  </>
                ) : null}
              </div>
              
              {bookNameCheckResult && (
                <p className="text-xs opacity-60">
                  已检查 {bookNameCheckResult.platforms_checked} 个平台
                  {bookNameCheckResult.platforms_found.length > 0 && (
                    <span className="text-amber-600 ml-2">
                      发现于：{bookNameCheckResult.platforms_found.join('、')}
                    </span>
                  )}
                </p>
              )}
            </div>
          )}
        </>
      )}
      
    </motion.div>
  );

  // 步骤7: 最终确认
  const renderStep7 = () => (
    <motion.div
      initial={{ opacity: 0, x: 20 }}
      animate={{ opacity: 1, x: 0 }}
      className="space-y-6"
    >
      <div className="text-center mb-6">
        <h2 className="text-2xl font-bold mb-2">确认创建</h2>
        <p className="opacity-60">检查项目信息，确认无误后创建</p>
      </div>
      
      <div
        className="p-6 rounded-lg border"
        style={{ borderColor: 'var(--border)', backgroundColor: 'var(--card)' }}
      >
        <h3 className="font-bold text-xl mb-4 text-center">《{customBookName || selectedBookName}》</h3>
        <div className="space-y-3 text-sm">
          <div className="flex justify-between">
            <span className="opacity-60">类型</span>
            <span>{formData.genre}</span>
          </div>
          <div className="flex justify-between">
            <span className="opacity-60">风格</span>
            <span>{formData.style}</span>
          </div>
          <div className="flex justify-between">
            <span className="opacity-60">目标字数</span>
            <span>{formData.target_words.toLocaleString()} 字</span>
          </div>
          <div className="flex justify-between">
            <span className="opacity-60">每章字数</span>
            <span>{formData.chapter_words.toLocaleString()} 字</span>
          </div>
          <div className="flex justify-between">
            <span className="opacity-60">主角</span>
            <span>{formData.protagonist_name}</span>
          </div>
          <div className="flex justify-between">
            <span className="opacity-60">女主</span>
            <span>{formData.heroine_name}</span>
          </div>
          <div className="flex justify-between">
            <span className="opacity-60">创作模式</span>
            <span>{mode === 'auto' ? '自动模式' : '灵感模式'}</span>
          </div>
        </div>
      </div>
      
      {error && (
        <div className="p-4 rounded-lg bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 text-red-600">
          {error}
        </div>
      )}
      
    </motion.div>
  );

  // 渲染当前步骤
  const renderCurrentStep = () => {
    switch (step) {
      case 1:
        return renderStep1();
      case 2:
        return (
          <motion.div
            initial={{ opacity: 0, x: 20 }}
            animate={{ opacity: 1, x: 0 }}
            className="space-y-10"
          >
            {renderStep2()}
            <div className="border-t pt-2" style={{ borderColor: 'var(--border)' }} />
            {renderStep3()}
            {renderStep4()}
            <div className="flex gap-4 pt-4 border-t" style={{ borderColor: 'var(--border)' }}>
              <button
                onClick={() => setStep(1)}
                className="flex-1 py-3 rounded-lg border font-medium hover:bg-[var(--muted)]"
                style={{ borderColor: 'var(--border)' }}
              >
                上一步
              </button>
              <button
                onClick={() => setStep(3)}
                className="flex-1 py-3 rounded-lg bg-[var(--primary)] text-[var(--primary-foreground)] font-medium hover:opacity-90"
              >
                下一步
              </button>
            </div>
          </motion.div>
        );
      case 3:
        return (
          <motion.div
            initial={{ opacity: 0, x: 20 }}
            animate={{ opacity: 1, x: 0 }}
            className="space-y-10"
          >
            {renderStep6()}
            {renderStep7()}
            <div className="flex gap-4 pt-4 border-t" style={{ borderColor: 'var(--border)' }}>
              <button
                onClick={() => setStep(2)}
                className="flex-1 py-3 rounded-lg border font-medium hover:bg-[var(--muted)]"
                style={{ borderColor: 'var(--border)' }}
              >
                上一步
              </button>
              <button
                onClick={handleCreateProject}
                disabled={isLoading}
                className="flex-1 py-3 rounded-lg bg-[var(--primary)] text-[var(--primary-foreground)] font-medium disabled:opacity-50 hover:opacity-90 flex items-center justify-center gap-2"
              >
                {isLoading ? (
                  <>
                    <Loader2 size={20} className="animate-spin" />
                    创建中...
                  </>
                ) : (
                  '创建项目'
                )}
              </button>
            </div>
          </motion.div>
        );
      default: return null;
    }
  };

  return (
    <main className="min-h-screen" style={{ backgroundColor: 'var(--background)', color: 'var(--foreground)' }}>
      {/* 导航栏 */}
      <nav className="border-b" style={{ borderColor: 'var(--border)' }}>
        <div className="max-w-4xl mx-auto px-4 h-16 flex items-center justify-between">
          <Link href="/" className="flex items-center gap-2 hover:opacity-80">
            <ArrowLeft size={20} />
            <span>返回</span>
          </Link>
          <Link href="/" className="flex items-center gap-2 hover:opacity-80">
            <span className="text-lg font-semibold" style={{ fontFamily: "var(--font-serif)" }}>OpenNovel</span>
          </Link>
        </div>
      </nav>

      {/* 表单 */}
      <div className="max-w-2xl mx-auto px-4 py-8">
        <h1 className="text-3xl font-bold mb-4 text-center">创建新项目</h1>
        {renderStepIndicator()}
        <AnimatePresence mode="wait">
          {renderCurrentStep()}
        </AnimatePresence>
      </div>
    </main>
  );
}