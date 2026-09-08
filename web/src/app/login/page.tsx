'use client';

import { useState, Suspense } from 'react';
import { motion } from 'framer-motion';
import { useAppStore } from '@/store';
import { useRouter, useSearchParams } from 'next/navigation';
import { ArrowLeft, Loader2, Eye, EyeOff } from 'lucide-react';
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
        // 保存 token
        localStorage.setItem('token', data.token);
        localStorage.setItem('user', JSON.stringify(data.user));
        // 同步 token 到 API 客户端
        api.setToken(data.token);
        
        // 跳转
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

  return (
    <main className="min-h-screen flex flex-col" style={{ backgroundColor: 'var(--background)', color: 'var(--foreground)' }}>
      {/* 导航栏 */}
      <nav className="border-b" style={{ borderColor: 'var(--border)' }}>
        <div className="max-w-4xl mx-auto px-4 h-16 flex items-center justify-between">
          <Link href="/" className="flex items-center gap-2 hover:opacity-80">
            <ArrowLeft size={20} />
            <span>返回</span>
          </Link>
          <Link href="/" className="flex items-center gap-2 hover:opacity-80">
            <span className="text-xl font-bold">📚 OpenNovel</span>
          </Link>
          <ThemeToggle />
        </div>
      </nav>

      {/* 登录表单 */}
      <div className="flex-1 flex items-center justify-center px-4 py-12">
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          className="w-full max-w-md"
        >
          {/* 标签切换 */}
          <div className="flex mb-8 border rounded-lg overflow-hidden" style={{ borderColor: 'var(--border)' }}>
            <button
              onClick={() => { setMode('login'); setError(null); }}
              className={`flex-1 py-3 text-center font-medium transition-colors ${
                mode === 'login' 
                  ? 'bg-blue-500 text-white' 
                  : 'hover:bg-gray-100 dark:hover:bg-gray-800'
              }`}
            >
              登录
            </button>
            <button
              onClick={() => { setMode('register'); setError(null); }}
              className={`flex-1 py-3 text-center font-medium transition-colors ${
                mode === 'register' 
                  ? 'bg-blue-500 text-white' 
                  : 'hover:bg-gray-100 dark:hover:bg-gray-800'
              }`}
            >
              注册
            </button>
          </div>

          {/* 表单 */}
          <form onSubmit={handleSubmit} className="space-y-6" autoComplete="on">
            <div>
              <label className="block text-sm font-medium mb-2">用户名</label>
              <input
                type="text"
                value={formData.username}
                onChange={(e) => setFormData({ ...formData, username: e.target.value })}
                placeholder="请输入用户名"
                required
                autoComplete="username"
                className="w-full p-3 rounded-lg border focus:ring-2 focus:ring-blue-500 outline-none"
                style={{ 
                  borderColor: 'var(--border)', 
                  backgroundColor: 'var(--card)',
                  color: 'var(--foreground)'
                }}
              />
            </div>

            {mode === 'register' && (
              <div>
                <label className="block text-sm font-medium mb-2">邮箱（可选）</label>
                <input
                  type="email"
                  value={formData.email}
                  onChange={(e) => setFormData({ ...formData, email: e.target.value })}
                  placeholder="请输入邮箱"
                  autoComplete="email"
                  className="w-full p-3 rounded-lg border focus:ring-2 focus:ring-blue-500 outline-none"
                  style={{ 
                    borderColor: 'var(--border)', 
                    backgroundColor: 'var(--card)',
                    color: 'var(--foreground)'
                  }}
                />
              </div>
            )}

            <div>
              <label className="block text-sm font-medium mb-2">密码</label>
              <div className="relative">
                <input
                  type={showPassword ? 'text' : 'password'}
                  value={formData.password}
                  onChange={(e) => setFormData({ ...formData, password: e.target.value })}
                  placeholder="请输入密码"
                  required
                  autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
                  className="w-full p-3 pr-12 rounded-lg border focus:ring-2 focus:ring-blue-500 outline-none"
                  style={{ 
                    borderColor: 'var(--border)', 
                    backgroundColor: 'var(--card)',
                    color: 'var(--foreground)'
                  }}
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
              className="w-full py-3 rounded-lg bg-blue-500 text-white font-medium disabled:opacity-50 disabled:cursor-not-allowed hover:bg-blue-600 flex items-center justify-center gap-2"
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

          {/* 提示 */}
          <p className="mt-6 text-center text-sm" style={{ color: 'var(--muted-foreground)' }}>
            {mode === 'login' ? (
              <>
                还没有账号？
                <button 
                  onClick={() => setMode('register')} 
                  className="text-blue-500 hover:underline ml-1"
                >
                  立即注册
                </button>
              </>
            ) : (
              <>
                已有账号？
                <button 
                  onClick={() => setMode('login')} 
                  className="text-blue-500 hover:underline ml-1"
                >
                  立即登录
                </button>
              </>
            )}
          </p>
        </motion.div>
      </div>
    </main>
  );
}

function LoginLoading() {
  return (
    <main className="min-h-screen flex flex-col items-center justify-center" style={{ backgroundColor: 'var(--background)', color: 'var(--foreground)' }}>
      <Loader2 size={40} className="animate-spin text-blue-500" />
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
