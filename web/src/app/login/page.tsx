'use client';

import { useState, useEffect, Suspense } from 'react';
import { motion } from 'framer-motion';
import { useRouter, useSearchParams } from 'next/navigation';
import { Loader2, Eye, EyeOff, Feather, Users, Brain, BookOpen, ArrowLeft, Mail } from 'lucide-react';
import Link from 'next/link';
import { api } from '@/lib/api';
import { API_BASE } from '@/lib/apiBase';

function LoginForm() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const redirect = searchParams.get('redirect') || '/workspace';
  const expired = searchParams.get('reason') === 'expired';

  const [mode, setMode] = useState<'login' | 'register'>('login');
  const [showPassword, setShowPassword] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [regMode, setRegMode] = useState<'invite' | 'open' | 'closed'>('invite');
  // 空库引导：全新部署时第一个注册用户直接成为管理员，无需邀请码
  const [bootstrap, setBootstrap] = useState(false);

  const [formData, setFormData] = useState({
    username: '',
    email: '',
    password: '',
    invite_code: '',
  });

  useEffect(() => {
    let alive = true;
    fetch(`${API_BASE}/auth/registration-mode`)
      .then((r) => r.json())
      .then((d) => {
        if (!alive) return;
        setBootstrap(d?.bootstrap === true);
        if (d?.mode === 'open' || d?.mode === 'closed') setRegMode(d.mode);
        else setRegMode('invite');
      })
      .catch(() => { /* 读取失败按最严格的邀请制处理 */ });
    return () => { alive = false; };
  }, []);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setIsLoading(true);

    try {
      const endpoint = mode === 'login' ? '/auth/login' : '/auth/register';
      const body = mode === 'login'
        ? { username: formData.username, password: formData.password }
        : {
            username: formData.username,
            email: formData.email || undefined,
            password: formData.password,
            invite_code: formData.invite_code.trim() || undefined,
          };

      const response = await fetch(`${API_BASE}${endpoint}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || '请求失败');
      }

      if (data.success && data.token) {
        localStorage.setItem('token', data.token);
        localStorage.setItem('user', JSON.stringify(data.user));
        api.setToken(data.token);
        router.push(redirect);
      } else {
        throw new Error(data.error || '登录失败');
      }
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setIsLoading(false);
    }
  };

  const fieldCls =
    "w-full p-3 rounded-lg border border-[var(--border)] bg-[var(--card)] text-[var(--foreground)] placeholder:text-[var(--muted-foreground)] focus:outline-none focus:ring-2 focus:ring-[var(--ring)]";

  const brandFeatures = [
    { icon: Users, text: '7 位 AI 创作专家协作，从世界观到章节' },
    { icon: Brain, text: '智能记忆：角色、伏笔、设定自动检索' },
    { icon: BookOpen, text: '多格式输出：Markdown / EPUB / PDF' },
  ];

  return (
    <main className="min-h-screen flex" style={{ backgroundColor: 'var(--background)', color: 'var(--foreground)' }}>
      {/* 左栏：品牌区（仅 md 及以上显示） */}
      <aside className="hidden md:flex md:w-[44%] lg:w-[46%] relative flex-col justify-between overflow-hidden p-10 text-white"
        style={{ background: 'linear-gradient(150deg, #0d2f2e 0%, #176c6b 55%, #1d7f7d 100%)' }}>
        {/* 装饰圆 */}
        <div className="absolute -right-24 -top-24 w-80 h-80 rounded-full opacity-20" style={{ background: '#4cc9f0', filter: 'blur(60px)' }} />
        <div className="absolute -left-16 bottom-10 w-64 h-64 rounded-full opacity-15" style={{ background: '#f472b6', filter: 'blur(70px)' }} />

        <div className="relative">
          <Link href="/" className="flex items-center gap-2.5 w-fit">
            <span className="w-9 h-9 rounded-xl flex items-center justify-center shadow-lg bg-white/15 backdrop-blur">
              <Feather size={18} />
            </span>
            <span className="text-xl font-semibold tracking-wide" style={{ fontFamily: 'var(--font-serif)' }}>OpenNovel</span>
          </Link>
        </div>

        <div className="relative">
          <h1 className="text-3xl xl:text-4xl font-semibold leading-snug" style={{ fontFamily: 'var(--font-serif)' }}>
            AI 驱动的小说创作
            <br />
            工作室
          </h1>
          <p className="mt-3 text-white/80 text-sm xl:text-base max-w-md leading-relaxed">
            从一句话灵感，到完整成书：世界观、角色、大纲、章节，全程由 AI 创作团队协同完成。
          </p>

          <ul className="mt-8 space-y-3.5">
            {brandFeatures.map((f) => (
              <li key={f.text} className="flex items-center gap-3 text-sm text-white/90">
                <span className="w-8 h-8 rounded-lg flex items-center justify-center shrink-0 bg-white/10">
                  <f.icon size={15} />
                </span>
                {f.text}
              </li>
            ))}
          </ul>
        </div>

        <div className="relative flex items-center justify-between text-xs text-white/60">
          <span>© 2026 OpenNovel · 让 AI 团队帮你写小说</span>
          <a
            href="mailto:sylvanxiao@outlook.com"
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-white/10 text-white/90 hover:bg-white/20 transition-colors"
          >
            <Mail size={13} />
            联系我
          </a>
        </div>
      </aside>

      {/* 右栏：登录/注册卡片 */}
      <div className="flex-1 flex items-center justify-center px-4 py-10">
        <motion.div
          initial={{ opacity: 0, y: 14 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.35 }}
          className="w-full max-w-md"
        >
          {/* 移动端品牌头 */}
          <div className="md:hidden text-center mb-8">
            <Link href="/" className="inline-flex items-center gap-2">
              <span className="w-9 h-9 rounded-xl flex items-center justify-center text-[var(--primary-foreground)] shadow-sm" style={{ backgroundColor: 'var(--primary)' }}>
                <Feather size={16} />
              </span>
              <span className="text-xl font-semibold" style={{ fontFamily: 'var(--font-serif)' }}>OpenNovel</span>
            </Link>
          </div>

          <div className="paper-card shadow-md p-7 sm:p-8">
            <Link href="/" className="inline-flex items-center gap-1.5 text-xs mb-6 hover:underline" style={{ color: 'var(--muted-foreground)' }}>
              <ArrowLeft size={14} />
              返回首页
            </Link>

            {/* 品牌区 */}
            <div className="text-center mb-7">
              <div className="w-13 h-13 mx-auto mb-3.5 flex items-center justify-center rounded-2xl shadow-sm" style={{ backgroundColor: 'var(--primary)' }}>
                <Feather size={22} className="text-[var(--primary-foreground)]" />
              </div>
              <h2 className="text-[22px] font-semibold tracking-wide" style={{ fontFamily: 'var(--font-serif)' }}>
                {mode === 'login' ? '欢迎回来' : '开始创作之旅'}
              </h2>
              <p className="text-sm mt-1" style={{ color: 'var(--muted-foreground)' }}>
                {mode === 'login' ? '登录你的账号，继续创作' : '创建账号，开启你的小说旅程'}
              </p>
            </div>

            {/* 登录 / 注册切换 */}
            <div className="flex mb-6 border rounded-lg overflow-hidden" style={{ borderColor: 'var(--border)' }}>
              <button
                onClick={() => { setMode('login'); setError(null); }}
                className={`flex-1 py-2.5 text-center font-medium transition-colors ${
                  mode === 'login'
                    ? 'bg-[var(--primary)] text-[var(--primary-foreground)]'
                    : 'hover:bg-[var(--muted)] text-[var(--muted-foreground)]'
                }`}
              >
                登录
              </button>
              {regMode === 'closed' ? (
                <div className="flex-1 py-2.5 text-center text-sm" style={{ color: 'var(--muted-foreground)' }}>
                  注册已关闭
                </div>
              ) : (
                <button
                  onClick={() => { setMode('register'); setError(null); }}
                  className={`flex-1 py-2.5 text-center font-medium transition-colors ${
                    mode === 'register'
                      ? 'bg-[var(--primary)] text-[var(--primary-foreground)]'
                      : 'hover:bg-[var(--muted)] text-[var(--muted-foreground)]'
                  }`}
                >
                  注册
                </button>
              )}
            </div>

            <form onSubmit={handleSubmit} className="space-y-5" autoComplete="on">
              <div>
                <label className="block text-sm font-medium mb-1.5" style={{ color: 'var(--secondary-foreground)' }}>用户名</label>
                <input
                  type="text"
                  value={formData.username}
                  onChange={(e) => setFormData({ ...formData, username: e.target.value })}
                  placeholder="请输入用户名"
                  required
                  autoComplete="username"
                  className={fieldCls}
                />
              </div>

              {mode === 'register' && bootstrap && (
                <p className="text-xs px-3 py-2 rounded-md" style={{ color: 'var(--muted-foreground)', backgroundColor: 'var(--muted)' }}>
                  这是本实例的第一个账号，注册后将自动成为管理员，无需邀请码。
                </p>
              )}

              {mode === 'register' && regMode === 'invite' && !bootstrap && (
                <div>
                  <label className="block text-sm font-medium mb-1.5" style={{ color: 'var(--secondary-foreground)' }}>邀请码</label>
                  <input
                    type="text"
                    value={formData.invite_code}
                    onChange={(e) => setFormData({ ...formData, invite_code: e.target.value })}
                    placeholder="请输入管理员提供的邀请码"
                    required
                    autoComplete="off"
                    className={fieldCls}
                  />
                  <p className="mt-1.5 text-xs" style={{ color: 'var(--muted-foreground)' }}>
                    当前为邀请制，一码一用。没有邀请码请联系管理员。
                  </p>
                </div>
              )}

              {mode === 'register' && (
                <div>
                  <label className="block text-sm font-medium mb-1.5" style={{ color: 'var(--secondary-foreground)' }}>邮箱（可选）</label>
                  <input
                    type="email"
                    value={formData.email}
                    onChange={(e) => setFormData({ ...formData, email: e.target.value })}
                    placeholder="请输入邮箱"
                    autoComplete="email"
                    className={fieldCls}
                  />
                </div>
              )}

              <div>
                <label className="block text-sm font-medium mb-1.5" style={{ color: 'var(--secondary-foreground)' }}>密码</label>
                <div className="relative">
                  <input
                    type={showPassword ? 'text' : 'password'}
                    value={formData.password}
                    onChange={(e) => setFormData({ ...formData, password: e.target.value })}
                    placeholder="请输入密码"
                    required
                    autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
                    className={`${fieldCls} pr-12`}
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword(!showPassword)}
                    className="absolute right-3 top-1/2 -translate-y-1/2 p-1"
                    style={{ color: 'var(--muted-foreground)' }}
                    aria-label={showPassword ? '隐藏密码' : '显示密码'}
                  >
                    {showPassword ? <EyeOff size={20} /> : <Eye size={20} />}
                  </button>
                </div>
              </div>

              {expired && !error && (
                <div className="p-3 rounded-lg bg-amber-50 dark:bg-amber-900/20 border border-amber-200 dark:border-amber-800 text-amber-800 dark:text-amber-200 text-sm">
                  登录已过期（有效期 7 天），重新登录后会回到你刚才的页面。
                </div>
              )}

              {error && (
                <div className="p-3 rounded-lg bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 text-red-600 text-sm">
                  {error}
                </div>
              )}

              <button
                type="submit"
                disabled={isLoading || !formData.username || !formData.password || (mode === 'register' && regMode === 'invite' && !formData.invite_code.trim())}
                className="w-full py-3 rounded-lg bg-[var(--primary)] text-[var(--primary-foreground)] font-medium disabled:opacity-50 disabled:cursor-not-allowed hover:opacity-90 flex items-center justify-center gap-2 transition-opacity shadow-sm"
              >
                {isLoading ? (
                  <>
                    <Loader2 size={20} className="animate-spin" />
                    {mode === 'login' ? '登录中...' : '注册中...'}
                  </>
                ) : (
                  mode === 'login' ? '登录' : '注册'
                )}
              </button>
            </form>

            <p className="mt-6 text-center text-sm" style={{ color: 'var(--muted-foreground)' }}>
              {mode === 'login' && regMode !== 'closed' ? (
                <>
                  还没有账号？
                  <button
                    onClick={() => setMode('register')}
                    className="text-[var(--primary)] hover:underline ml-1"
                  >
                    {regMode === 'invite' ? '使用邀请码注册' : '立即注册'}
                  </button>
                </>
              ) : mode === 'register' ? (
                <>
                  已有账号？
                  <button
                    onClick={() => setMode('login')}
                    className="text-[var(--primary)] hover:underline ml-1"
                  >
                    立即登录
                  </button>
                </>
              ) : (
                <span>当前仅限已有账号登录，注册暂未开放。</span>
              )}
            </p>

            {/* 移动端联系我 */}
            <div className="md:hidden mt-5 pt-4 border-t text-center" style={{ borderColor: 'var(--border)' }}>
              <a
                href="mailto:sylvanxiao@outlook.com"
                className="inline-flex items-center gap-1.5 text-xs hover:underline"
                style={{ color: 'var(--muted-foreground)' }}
              >
                <Mail size={13} />
                联系我
              </a>
            </div>
          </div>
        </motion.div>
      </div>
    </main>
  );
}

function LoginLoading() {
  return (
    <main className="min-h-screen flex items-center justify-center" style={{ backgroundColor: 'var(--background)', color: 'var(--foreground)' }}>
      <Loader2 size={40} className="animate-spin text-[var(--primary)]" />
      <p className="mt-4 text-sm" style={{ color: 'var(--muted-foreground)' }}>加载中...</p>
    </main>
  );
}

export default function LoginPage() {
  return (
    <Suspense fallback={<LoginLoading />}>
      <LoginForm />
    </Suspense>
  );
}
