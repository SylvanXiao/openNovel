'use client';

import { useState, Suspense } from 'react';
import { motion } from 'framer-motion';
import { useAppStore } from '@/store';
import { useRouter, useSearchParams } from 'next/navigation';
import { ArrowLeft, Loader2, Eye, EyeOff, Feather } from 'lucide-react';
import Link from 'next/link';
import { ThemeToggle } from '@/components/layout/ThemeToggle';
import { api } from '@/lib/api';

function LoginForm() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const redirect = searchParams.get('redirect') || '/workspace';
  
  const [mode, setMode] = useState<'login' | 'register'>('login');
  const [showPassword, setShowPassword] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  
  const [formData, setFormData] = useState({
    username: '',
    email: '',
    password: '',
  });

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setIsLoading(true);

    try {
      const endpoint = mode === 'login' ? '/auth/login' : '/auth/register';
      const body = mode === 'login' 
        ? { username: formData.username, password: formData.password }
        : { username: formData.username, email: formData.email || undefined, password: formData.password };
      
      const response = await fetch(`${process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8003'}${endpoint}`, {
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

  const fieldCls = "w-full p-3 rounded-lg border border-[var(--border)] bg-[var(--card)] text-[var(--foreground)] placeholder:text-[var(--muted-foreground)] focus:outline-none focus:ring-2 focus:ring-[var(--ring)]";

  return (
    <main className="min-h-screen flex flex-col" style={{ backgroundColor: 'var(--background)', color: 'var(--foreground)' }}>
      <nav className="border-b" style={{ borderColor: 'var(--border)' }}>
        <div className="max-w-4xl mx-auto px-5 h-16 flex items-center justify-between">
          <Link href="/" className="flex items-center gap-2 hover:opacity-80 text-sm" style={{ color: 'var(--muted-foreground)' }}>
            <ArrowLeft size={18} />
            <span>返回</span>
          </Link>
          <Link href="/" className="flex items-center gap-2">
            <span className="w-7 h-7 rounded-lg flex items-center justify-center text-[var(--primary-foreground)] shadow-sm" style={{ backgroundColor: 'var(--primary)' }}>
              <Feather size={14} />
            </span>
            <span className="text-lg font-semibold" style={{ fontFamily: 'var(--font-serif)' }}>OpenNovel</span>
          </Link>
          <ThemeToggle />
        </div>
      </nav>

      <div className="flex-1 flex items-center justify-center px-4 py-12">
        <motion.div
          initial={{ opacity: 0, y: 16 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.35 }}
          className="w-full max-w-md"
        >
          <div className="paper-card shadow-md p-8">
            {/* 品牌区 */}
            <div className="text-center mb-8">
              <div className="w-14 h-14 mx-auto rounded-2xl flex items-center justify-center mb-4 shadow-sm" style={{ backgroundColor: 'var(--primary)' }}>
                <Feather size={24} className="text-[var(--primary-foreground)]" />
              </div>
              <h1 className="text-2xl font-semibold tracking-wide" style={{ fontFamily: 'var(--font-serif)' }}>
                {mode === 'login' ? '欢迎回来' : '开始创作之旅'}
              </h1>
              <p className="text-sm mt-1.5" style={{ color: 'var(--muted-foreground)' }}>
                AI 驱动的小说创作工作室
              </p>
            </div>

            {/* 标签切换 */}
            <div className="flex mb-7 border rounded-lg overflow-hidden" style={{ borderColor: 'var(--border)' }}>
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
                  >
                    {showPassword ? <EyeOff size={20} /> : <Eye size={20} />}
                  </button>
                </div>
              </div>

              {error && (
                <div className="p-3 rounded-lg bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 text-red-600 text-sm">
                  {error}
                </div>
              )}

              <button
                type="submit"
                disabled={isLoading || !formData.username || !formData.password}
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
              {mode === 'login' ? (
                <>
                  还没有账号？
                  <button 
                    onClick={() => setMode('register')} 
                    className="text-[var(--primary)] hover:underline ml-1"
                  >
                    立即注册
                  </button>
                </>
              ) : (
                <>
                  已有账号？
                  <button 
                    onClick={() => setMode('login')} 
                    className="text-[var(--primary)] hover:underline ml-1"
                  >
                    立即登录
                  </button>
                </>
              )}
            </p>
          </div>
        </motion.div>
      </div>
    </main>
  );
}

function LoginLoading() {
  return (
    <main className="min-h-screen flex flex-col items-center justify-center" style={{ backgroundColor: 'var(--background)', color: 'var(--foreground)' }}>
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
