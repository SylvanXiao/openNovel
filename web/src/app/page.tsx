'use client';

import { ThemeToggle } from '@/components/layout/ThemeToggle';
import Link from 'next/link';
import { useAppStore } from '@/store';
import { useEffect, useState } from 'react';
import { Feather, Globe2, BookOpen, UserRound, PenLine, ClipboardCheck, FlaskConical, ScrollText, Users, BrainCircuit, Route, BarChart3, BookMarked, Palette, ArrowRight } from 'lucide-react';

const AGENTS = [
  { icon: Globe2, name: '世建', role: '世界观架构师', color: '#4c5f9e' },
  { icon: BookOpen, name: '情策', role: '剧情策划师', color: '#a87a3e' },
  { icon: UserRound, name: '人设', role: '角色设计师', color: '#7a4a21' },
  { icon: PenLine, name: '笔墨', role: '主笔作家', color: '#5b6d8f' },
];

const ADVISORS = [
  { icon: ClipboardCheck, name: '校审', role: '编辑校对', color: '#6b7f52' },
  { icon: FlaskConical, name: '科渊', role: '科学顾问', color: '#8a5a9e' },
  { icon: ScrollText, name: '史料', role: '历史顾问', color: '#9e5a5a' },
];

const FEATURES = [
  { icon: Users, title: 'AI协作', desc: '7个专业Agent协同工作，各司其职' },
  { icon: BrainCircuit, title: '智能记忆', desc: '自动检索角色、世界观、伏笔信息' },
  { icon: Route, title: '模型路由', desc: '智能选择最优模型，自动故障转移' },
  { icon: BarChart3, title: '进度追踪', desc: '字数统计、里程碑成就系统' },
  { icon: BookMarked, title: '多格式输出', desc: 'Markdown、TXT、EPUB、PDF' },
  { icon: Palette, title: '多主题', desc: '极简、书本、暗色、赛博朋克四种风格' },
];

export default function HomePage() {
  const [mounted, setMounted] = useState(false);
  const { user, isAuthenticated, rehydrate, logout } = useAppStore();
  
  useEffect(() => {
    setMounted(true);
    rehydrate();
  }, [rehydrate]);

  return (
    <main className="min-h-screen" style={{ backgroundColor: 'var(--background)', color: 'var(--foreground)' }}>
      <nav className="border-b sticky top-0 z-40" style={{ borderColor: 'var(--border)', backgroundColor: 'color-mix(in_srgb, var(--background) 82%, transparent)', backdropFilter: 'blur(12px)' }}>
        <div className="max-w-7xl mx-auto px-5 h-16 flex items-center justify-between">
          <Link href="/" className="flex items-center gap-2.5">
            <span className="w-8 h-8 rounded-lg flex items-center justify-center text-[var(--primary-foreground)] shadow-sm" style={{ backgroundColor: 'var(--primary)' }}>
              <Feather size={16} />
            </span>
            <span className="text-xl font-semibold" style={{ fontFamily: 'var(--font-serif)' }}>OpenNovel</span>
            <span className="text-sm hidden sm:inline" style={{ color: 'var(--muted-foreground)' }}>AI小说家</span>
          </Link>
          <div className="flex items-center gap-3">
            <ThemeToggle />
            {mounted && isAuthenticated && user ? (
              <div className="flex items-center gap-3">
                <span className="text-sm" style={{ color: 'var(--muted-foreground)' }}>你好，{user.username}</span>
                <button 
                  onClick={() => {
                    logout();
                    window.location.reload();
                  }}
                  className="px-3 py-1.5 rounded-lg text-sm border hover:bg-[var(--muted)]"
                  style={{ borderColor: 'var(--border)' }}
                >
                  退出
                </button>
              </div>
            ) : (
              <Link href="/login" className="px-4 py-2 rounded-lg text-sm font-medium hover:bg-[var(--muted)]">
                登录
              </Link>
            )}
            <Link 
              href="/projects" 
              className="px-4 py-2 rounded-lg text-sm font-medium text-[var(--primary-foreground)] shadow-sm hover:opacity-90"
              style={{ backgroundColor: 'var(--primary)' }}
            >
              进入工作台
            </Link>
          </div>
        </div>
      </nav>

      {/* Hero */}
      <section className="py-24 px-5">
        <div className="max-w-4xl mx-auto text-center">
          <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs mb-6 border" style={{ borderColor: 'var(--border)', backgroundColor: 'var(--card)', color: 'var(--muted-foreground)' }}>
            <span className="w-1.5 h-1.5 rounded-full" style={{ backgroundColor: 'var(--accent)' }}></span>
            7 位 AI 创作专家 · 已就位
          </div>
          <h1 className="text-5xl md:text-6xl font-semibold mb-6 leading-tight tracking-wide" style={{ fontFamily: 'var(--font-serif)' }}>
            让 AI 团队<br />帮你写小说
          </h1>
          <p className="text-lg md:text-xl mb-10" style={{ color: 'var(--muted-foreground)' }}>
            7 个专业 AI 角色协作，从世界观到章节，一站式创作体验
          </p>
          <div className="flex justify-center gap-4">
            <Link 
              href="/projects" 
              className="px-7 py-3 rounded-lg text-white font-medium text-base shadow-md hover:opacity-90 inline-flex items-center gap-2"
              style={{ backgroundColor: 'var(--primary)' }}
            >
              立即开始
              <ArrowRight size={18} />
            </Link>
            <Link href="/login" className="px-7 py-3 rounded-lg border font-medium hover:bg-[var(--muted)]" style={{ borderColor: 'var(--border)' }}>
              登录账号
            </Link>
          </div>
        </div>
      </section>

      {/* Agent 展示 */}
      <section className="py-16 px-5" style={{ backgroundColor: 'var(--card)' }}>
        <div className="max-w-6xl mx-auto">
          <h2 className="text-3xl font-semibold text-center mb-3" style={{ fontFamily: 'var(--font-serif)' }}>专业创作团队</h2>
          <p className="text-center text-sm mb-8" style={{ color: 'var(--muted-foreground)' }}>每位专家负责一个创作维度，协同产出完整作品</p>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            {AGENTS.map((agent, i) => (
              <div 
                key={i} 
                className="paper-card p-5 text-center group transition-transform hover:-translate-y-1"
              >
                <div className="w-12 h-12 mx-auto rounded-xl flex items-center justify-center mb-3" style={{ backgroundColor: 'color-mix(in_srgb, var(--primary) 12%, transparent)', color: 'var(--primary)' }}>
                  <agent.icon size={22} />
                </div>
                <div className="font-medium">{agent.name}</div>
                <div className="text-xs mt-1" style={{ color: 'var(--muted-foreground)' }}>{agent.role}</div>
              </div>
            ))}
          </div>
          <div className="text-center text-xs mt-8 mb-4" style={{ color: 'var(--muted-foreground)' }}>—— 支撑顾问 ——</div>
          <div className="grid grid-cols-3 gap-4">
            {ADVISORS.map((agent, i) => (
              <div 
                key={i} 
                className="paper-card p-5 text-center group transition-transform hover:-translate-y-1"
              >
                <div className="w-11 h-11 mx-auto rounded-xl flex items-center justify-center mb-3" style={{ backgroundColor: 'color-mix(in_srgb, var(--accent) 14%, transparent)', color: 'var(--accent)' }}>
                  <agent.icon size={20} />
                </div>
                <div className="font-medium text-sm">{agent.name}</div>
                <div className="text-xs mt-1" style={{ color: 'var(--muted-foreground)' }}>{agent.role}</div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* 核心功能 */}
      <section className="py-16 px-5">
        <div className="max-w-6xl mx-auto">
          <h2 className="text-3xl font-semibold text-center mb-3" style={{ fontFamily: 'var(--font-serif)' }}>核心功能</h2>
          <p className="text-center text-sm mb-12" style={{ color: 'var(--muted-foreground)' }}>从灵感到成书的全流程创作引擎</p>
          <div className="grid md:grid-cols-3 gap-5">
            {FEATURES.map((feature, i) => (
              <div 
                key={i} 
                className="paper-card p-6 group transition-transform hover:-translate-y-1"
              >
                <div className="w-11 h-11 rounded-xl flex items-center justify-center mb-4" style={{ backgroundColor: 'color-mix(in_srgb, var(--accent) 14%, transparent)', color: 'var(--accent)' }}>
                  <feature.icon size={22} />
                </div>
                <h3 className="text-lg font-semibold mb-2">{feature.title}</h3>
                <p className="text-sm" style={{ color: 'var(--muted-foreground)' }}>{feature.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* 底部 */}
      <footer className="border-t py-8 px-5" style={{ borderColor: 'var(--border)' }}>
        <div className="max-w-6xl mx-auto flex items-center justify-between">
          <div className="flex items-center gap-2">
            <span className="w-6 h-6 rounded-md flex items-center justify-center text-[var(--primary-foreground)]" style={{ backgroundColor: 'var(--primary)' }}>
              <Feather size={12} />
            </span>
            <span className="font-medium" style={{ fontFamily: 'var(--font-serif)' }}>OpenNovel</span>
          </div>
          <div className="text-sm" style={{ color: 'var(--muted-foreground)' }}>
            © 2026 OpenNovel · Powered by iFlow
          </div>
        </div>
      </footer>
    </main>
  );
}
