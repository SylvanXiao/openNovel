'use client';

import { ThemeToggle } from '@/components/layout/ThemeToggle';
import Link from 'next/link';
import { useAppStore } from '@/store';
import { useEffect, useState } from 'react';

export default function HomePage() {
  const [mounted, setMounted] = useState(false);
  const { user, isAuthenticated, rehydrate, logout } = useAppStore();
  
  useEffect(() => {
    setMounted(true);
    rehydrate();
  }, [rehydrate]);

  return (
    <main className="min-h-screen" style={{ backgroundColor: 'var(--background)', color: 'var(--foreground)' }}>
      {/* 导航栏 */}
      <nav className="border-b" style={{ borderColor: 'var(--border)' }}>
        <div className="max-w-7xl mx-auto px-4 h-16 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <span className="text-3xl">📚</span>
            <span className="text-xl font-bold">OpenNovel</span>
            <span className="text-sm opacity-60 ml-2">AI小说家</span>
          </div>
          <div className="flex items-center gap-4">
            <ThemeToggle />
            
            {/* 登录/用户状态 */}
            {mounted && isAuthenticated && user ? (
              <div className="flex items-center gap-3">
                <span className="text-sm opacity-70">你好，{user.username}</span>
                <button 
                  onClick={() => {
                    logout();
                    window.location.reload();
                  }}
                  className="px-3 py-1.5 rounded-lg text-sm border hover:bg-gray-100 dark:hover:bg-gray-800"
                  style={{ borderColor: 'var(--border)' }}
                >
                  退出
                </button>
              </div>
            ) : (
              <Link 
                href="/login" 
                className="px-4 py-2 rounded-lg font-medium hover:bg-gray-100 dark:hover:bg-gray-800"
              >
                登录
              </Link>
            )}
            
            <Link 
              href="/projects" 
              className="px-4 py-2 rounded-lg text-white font-medium"
              style={{ backgroundColor: 'var(--primary)' }}
            >
              进入工作台
            </Link>
          </div>
        </div>
      </nav>

      {/* Hero区域 */}
      <section className="py-20 px-4">
        <div className="max-w-4xl mx-auto text-center">
          <h1 className="text-5xl font-bold mb-6">
            让AI团队帮你写小说
          </h1>
          <p className="text-xl opacity-70 mb-8">
            7个专业AI角色协作，从世界观到章节，一站式创作体验
          </p>
          <div className="flex justify-center gap-4">
            <Link 
              href="/projects" 
              className="px-6 py-3 rounded-lg text-white font-medium text-lg"
              style={{ backgroundColor: 'var(--primary)' }}
            >
              立即开始
            </Link>
          </div>
        </div>
      </section>

      {/* Agent展示 */}
      <section className="py-16 px-4" style={{ backgroundColor: 'var(--card)' }}>
        <div className="max-w-6xl mx-auto">
          <h2 className="text-3xl font-bold text-center mb-12">专业创作团队</h2>
          <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-7 gap-4">
            {[
              { icon: '🌍', name: '世建', role: '世界观架构师' },
              { icon: '📖', name: '情策', role: '剧情策划师' },
              { icon: '👤', name: '人设', role: '角色设计师' },
              { icon: '✍️', name: '笔墨', role: '主笔作家' },
              { icon: '📝', name: '校审', role: '编辑校对' },
              { icon: '🔬', name: '科渊', role: '科学顾问' },
              { icon: '📜', name: '史料', role: '历史顾问' },
            ].map((agent, i) => (
              <div 
                key={i} 
                className="p-4 rounded-lg text-center"
                style={{ backgroundColor: 'var(--background)' }}
              >
                <div className="text-4xl mb-2">{agent.icon}</div>
                <div className="font-medium">{agent.name}</div>
                <div className="text-sm opacity-60">{agent.role}</div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* 功能特性 */}
      <section className="py-16 px-4">
        <div className="max-w-6xl mx-auto">
          <h2 className="text-3xl font-bold text-center mb-12">核心功能</h2>
          <div className="grid md:grid-cols-3 gap-8">
            {[
              { 
                icon: '🤝', 
                title: 'AI协作', 
                desc: '7个专业Agent协同工作，各司其职' 
              },
              { 
                icon: '🧠', 
                title: '智能记忆', 
                desc: '自动检索角色、世界观、伏笔信息' 
              },
              { 
                icon: '🔄', 
                title: '模型路由', 
                desc: '智能选择最优模型，自动故障转移' 
              },
              { 
                icon: '📊', 
                title: '进度追踪', 
                desc: '字数统计、里程碑成就系统' 
              },
              { 
                icon: '📖', 
                title: '多格式输出', 
                desc: 'Markdown、TXT、EPUB、PDF' 
              },
              { 
                icon: '🎨', 
                title: '多主题', 
                desc: '极简、赛博朋克、书本三种风格' 
              },
            ].map((feature, i) => (
              <div 
                key={i} 
                className="p-6 rounded-lg border"
                style={{ borderColor: 'var(--border)', backgroundColor: 'var(--card)' }}
              >
                <div className="text-4xl mb-4">{feature.icon}</div>
                <h3 className="text-xl font-semibold mb-2">{feature.title}</h3>
                <p className="opacity-70">{feature.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* 底部 */}
      <footer className="border-t py-8 px-4" style={{ borderColor: 'var(--border)' }}>
        <div className="max-w-6xl mx-auto flex items-center justify-between">
          <div className="flex items-center gap-2">
            <span className="text-2xl">📚</span>
            <span className="font-medium">OpenNovel</span>
          </div>
          <div className="text-sm opacity-60">
            © 2026 OpenNovel · Powered by iFlow
          </div>
        </div>
      </footer>
    </main>
  );
}