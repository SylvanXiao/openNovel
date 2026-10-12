'use client';

import { ThemeToggle } from '@/components/layout/ThemeToggle';
import Link from 'next/link';
import { useAppStore } from '@/store';
import { useEffect, useState } from 'react';
import {
  Feather, Globe2, BookOpen, UserRound, PenLine, ClipboardCheck, FlaskConical, ScrollText,
  Users, BrainCircuit, Route, BarChart3, BookMarked, Palette, ArrowRight, Sparkles,
  MessageSquareText, Puzzle, CalendarClock, History, Store, Bell, ShieldCheck, Github, TerminalSquare, CheckCircle2,
} from 'lucide-react';

const AGENTS = [
  { icon: Globe2, name: '世建', role: '世界观架构师', desc: '搭建世界规则与文明脉络' },
  { icon: BookOpen, name: '情策', role: '剧情策划师', desc: '设计主线冲突与节奏' },
  { icon: UserRound, name: '人设', role: '角色设计师', desc: '塑造人物弧光与关系' },
  { icon: PenLine, name: '笔墨', role: '主笔作家', desc: '落笔成章，逐章推进' },
];

const ADVISORS = [
  { icon: ClipboardCheck, name: '校审', role: '编辑校对', desc: '查漏纠错、润色定稿' },
  { icon: FlaskConical, name: '科渊', role: '科学顾问', desc: '科幻设定与逻辑校验' },
  { icon: ScrollText, name: '史料', role: '历史顾问', desc: '历史背景与细节考证' },
];

const FLOW = [
  { step: '01', title: '立项设定', desc: '一句话灵感，扩成世界观、角色与大纲', link: '/projects' },
  { step: '02', title: '大纲规划', desc: '卷章结构、伏笔节点、连载节奏自动编排', link: '/projects' },
  { step: '03', title: '章节生成', desc: '对话式创作，注入设定与前文，逐章产出', link: '/dialogs' },
  { step: '04', title: '校审发布', desc: '编辑审校、版本回溯、发布到小说市场', link: '/market' },
];

const FEATURES = [
  { icon: MessageSquareText, title: '对话式创作', desc: '意图自动识别，一句话完成设定/大纲/章节写作', href: '/dialogs' },
  { icon: Puzzle, title: '能力市场', desc: '本地挂载插件、技能与 MCP，按需自动调用', href: '/abilities' },
  { icon: CalendarClock, title: '定时任务', desc: '自动调度写作/发布，执行记录直达通知中心', href: '/schedules' },
  { icon: History, title: '版本管理', desc: '章节版本回溯与 diff 对比，可回滚可采纳', href: '/versions' },
  { icon: Store, title: '小说市场', desc: '发布作品、追更收藏、读者评论一站式', href: '/market' },
  { icon: Bell, title: '通知中心', desc: '任务、发布、协作事件统一推送', href: '/notifications' },
];

const FACTS = [
  { icon: Users, value: '7', label: '位创作伙伴协同' },
  { icon: Route, value: '多通道', label: '模型自动路由 · 故障转移' },
  { icon: ShieldCheck, value: '本地', label: '可部署 · 数据自主' },
  { icon: Github, value: 'MIT', label: '开源协议' },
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
      {/* ========== 顶部导航 ========== */}
      <nav className="border-b sticky top-0 z-40" style={{ borderColor: 'var(--border)', backgroundColor: 'color-mix(in_srgb, var(--background) 82%, transparent)', backdropFilter: 'blur(12px)' }}>
        <div className="max-w-7xl mx-auto px-5 h-16 flex items-center justify-between">
          <Link href="/" className="flex items-center gap-2.5">
            <span className="w-8 h-8 rounded-lg flex items-center justify-center text-[var(--primary-foreground)] shadow-sm" style={{ backgroundColor: 'var(--primary)' }}>
              <Feather size={16} />
            </span>
            <span className="text-xl font-semibold" style={{ fontFamily: 'var(--font-serif)' }}>OpenNovel</span>
            <span className="text-sm hidden sm:inline" style={{ color: 'var(--muted-foreground)' }}>AI 小说创作平台</span>
          </Link>
          <div className="hidden md:flex items-center gap-6 text-sm">
            <a href="#flow" className="hover:opacity-75" style={{ color: 'var(--muted-foreground)' }}>创作流程</a>
            <a href="#agents" className="hover:opacity-75" style={{ color: 'var(--muted-foreground)' }}>创作伙伴</a>
            <a href="#features" className="hover:opacity-75" style={{ color: 'var(--muted-foreground)' }}>核心能力</a>
            <Link href="/market" className="hover:opacity-75" style={{ color: 'var(--muted-foreground)' }}>小说市场</Link>
          </div>
          <div className="flex items-center gap-3">
            <ThemeToggle />
            {mounted && isAuthenticated && user ? (
              <div className="flex items-center gap-3">
                <span className="text-sm" style={{ color: 'var(--muted-foreground)' }}>你好，{user.username}</span>
                <button
                  onClick={() => { logout(); window.location.reload(); }}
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

      {/* ========== Hero ========== */}
      <section className="relative overflow-hidden">
        {/* 背景光晕 */}
        <div aria-hidden className="absolute inset-0 pointer-events-none"
          style={{ background: 'radial-gradient(60% 50% at 50% 0%, color-mix(in srgb, var(--primary) 12%, transparent), transparent 70%)' }} />
        <div className="relative max-w-7xl mx-auto px-5 pt-24 pb-20 grid lg:grid-cols-2 gap-14 items-center">
          <div>
            <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs mb-6 border" style={{ borderColor: 'var(--border)', backgroundColor: 'var(--card)', color: 'var(--muted-foreground)' }}>
              <span className="w-1.5 h-1.5 rounded-full" style={{ backgroundColor: 'var(--accent)' }}></span>
              7 位 AI 创作专家 · 本地可部署 · 已开源
            </div>
            <h1 className="text-4xl md:text-6xl font-semibold mb-6 leading-tight tracking-wide" style={{ fontFamily: 'var(--font-serif)' }}>
              从灵感<br />到成书的<span style={{ color: 'var(--primary)' }}>全流程</span>创作
            </h1>
            <p className="text-lg md:text-xl mb-8" style={{ color: 'var(--muted-foreground)' }}>
              一句话立项，AI 伙伴协作完成设定、大纲、章节与校审。
              对话式创作，能力自动调用，发布到平台小说市场。
            </p>
            <div className="flex flex-wrap gap-4">
              <Link
                href="/projects"
                className="px-7 py-3 rounded-lg text-white font-medium text-base shadow-md hover:opacity-90 inline-flex items-center gap-2"
                style={{ backgroundColor: 'var(--primary)' }}
              >
                立即开始创作
                <ArrowRight size={18} />
              </Link>
              <Link href="#flow" className="px-7 py-3 rounded-lg border font-medium hover:bg-[var(--muted)]" style={{ borderColor: 'var(--border)' }}>
                了解创作流程
              </Link>
            </div>
            {/* 真实能力条 */}
            <div className="mt-10 grid grid-cols-2 sm:grid-cols-4 gap-3">
              {FACTS.map((f, i) => (
                <div key={i} className="paper-card px-4 py-3 flex items-center gap-3">
                  <span className="w-9 h-9 rounded-lg flex items-center justify-center shrink-0" style={{ backgroundColor: 'color-mix(in srgb, var(--primary) 12%, transparent)', color: 'var(--primary)' }}>
                    <f.icon size={18} />
                  </span>
                  <div>
                    <div className="font-semibold leading-tight">{f.value}</div>
                    <div className="text-xs" style={{ color: 'var(--muted-foreground)' }}>{f.label}</div>
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* 产品预览：模拟工作台 */}
          <div className="paper-card p-3 shadow-lg">
            <div className="rounded-lg overflow-hidden border" style={{ borderColor: 'var(--border)' }}>
              {/* 窗口标题栏 */}
              <div className="flex items-center gap-2 px-4 py-2.5 border-b" style={{ borderColor: 'var(--border)', backgroundColor: 'var(--muted)' }}>
                <span className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: 'var(--accent)' }}></span>
                <span className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: 'color-mix(in srgb, var(--accent) 55%, var(--muted-foreground))' }}></span>
                <span className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: 'color-mix(in srgb, var(--accent) 30%, var(--muted-foreground))' }}></span>
                <span className="ml-2 text-xs" style={{ color: 'var(--muted-foreground)' }}>工作台 · 第 001 章《启程》</span>
              </div>
              <div className="grid grid-cols-[140px_1fr] min-h-[300px]">
                {/* 左：章节目录 */}
                <div className="border-r p-3 space-y-1.5 text-sm" style={{ borderColor: 'var(--border)', backgroundColor: 'var(--card)' }}>
                  <div className="text-xs font-medium mb-2 px-1" style={{ color: 'var(--muted-foreground)' }}>章节目录</div>
                  {['第 001 章 · 启程', '第 002 章 · 初试锋芒', '第 003 章 · 路印初凝'].map((c, i) => (
                    <div key={i} className={`px-2.5 py-1.5 rounded-md ${i === 0 ? 'font-medium' : ''}`}
                      style={i === 0
                        ? { backgroundColor: 'color-mix(in srgb, var(--primary) 12%, transparent)', color: 'var(--primary)' }
                        : { color: 'var(--muted-foreground)' }}>
                      {c}
                    </div>
                  ))}
                  <div className="pt-2 mt-2 border-t text-xs px-1" style={{ borderColor: 'var(--border)', color: 'var(--muted-foreground)' }}>
                    <div className="flex justify-between py-0.5"><span>本章字数</span><span>2,400</span></div>
                    <div className="flex justify-between py-0.5"><span>版本</span><span>v3 · 可回滚</span></div>
                  </div>
                </div>
                {/* 右：正文 + 输入 */}
                <div className="p-4 flex flex-col" style={{ backgroundColor: 'var(--paper)' }}>
                  <div className="text-sm leading-relaxed flex-1" style={{ fontFamily: 'var(--font-serif)', color: 'var(--paper-foreground)' }}>
                    <p className="mb-2">萧远行在船头立了片刻，任由江风灌进衣襟。</p>
                    <p className="mb-2" style={{ color: 'var(--muted-foreground)' }}>—— 他的人生，即将翻开崭新的一页。</p>
                    <p className="text-xs mt-3 px-2 py-1 inline-block rounded" style={{ backgroundColor: 'color-mix(in srgb, var(--accent) 10%, transparent)', color: 'var(--accent)' }}>
                      ✦ 校审建议：删除重复的上船描写
                    </p>
                  </div>
                  <div className="mt-3 flex items-center gap-2 rounded-lg border px-3 py-2" style={{ borderColor: 'var(--border)', backgroundColor: 'var(--card)' }}>
                    <MessageSquareText size={15} style={{ color: 'var(--muted-foreground)' }} />
                    <span className="text-xs flex-1" style={{ color: 'var(--muted-foreground)' }}>继续写下一段剧情，保持节奏…</span>
                    <span className="w-6 h-6 rounded-full flex items-center justify-center text-[var(--primary-foreground)]" style={{ backgroundColor: 'var(--primary)' }}>
                      <ArrowRight size={13} />
                    </span>
                  </div>
                </div>
              </div>
            </div>
            <div className="px-4 py-2.5 text-xs flex items-center gap-2" style={{ color: 'var(--muted-foreground)' }}>
              <Sparkles size={13} style={{ color: 'var(--primary)' }} />
              对话式创作 · 设定注入 · 能力自动调用 · 版本可回溯
            </div>
          </div>
        </div>
      </section>

      {/* ========== 创作流程 ========== */}
      <section id="flow" className="py-20 px-5">
        <div className="max-w-6xl mx-auto">
          <h2 className="text-3xl font-semibold text-center mb-3" style={{ fontFamily: 'var(--font-serif)' }}>从灵感到成书的创作流程</h2>
          <p className="text-center text-sm mb-12" style={{ color: 'var(--muted-foreground)' }}>四个环节，一条主线，伙伴全程协同</p>
          <div className="grid md:grid-cols-4 gap-4">
            {FLOW.map((f, i) => (
              <div key={i} className="paper-card paper-card-hover p-6 relative">
                <div className="text-sm font-serif mb-3" style={{ color: 'var(--primary)' }}>{f.step}</div>
                <h3 className="text-lg font-semibold mb-2">{f.title}</h3>
                <p className="text-sm mb-4" style={{ color: 'var(--muted-foreground)' }}>{f.desc}</p>
                <Link href={f.link} className="text-xs inline-flex items-center gap-1 hover:opacity-75">
                  去看看 <ArrowRight size={13} />
                </Link>
                {i < 3 && (
                  <span aria-hidden className="hidden md:block absolute top-1/2 -right-3 text-xl" style={{ color: 'var(--border)' }}>→</span>
                )}
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ========== 创作伙伴 ========== */}
      <section id="agents" className="py-20 px-5" style={{ backgroundColor: 'var(--card)' }}>
        <div className="max-w-6xl mx-auto">
          <h2 className="text-3xl font-semibold text-center mb-3" style={{ fontFamily: 'var(--font-serif)' }}>专业创作小队</h2>
          <p className="text-center text-sm mb-12" style={{ color: 'var(--muted-foreground)' }}>每位伙伴负责一个创作维度，协同产出完整作品</p>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-10">
            {AGENTS.map((agent, i) => (
              <div key={i} className="paper-card paper-card-hover p-6 text-center">
                <div className="w-12 h-12 mx-auto rounded-xl flex items-center justify-center mb-3" style={{ backgroundColor: 'color-mix(in srgb, var(--primary) 12%, transparent)', color: 'var(--primary)' }}>
                  <agent.icon size={22} />
                </div>
                <div className="font-medium">{agent.name}</div>
                <div className="text-xs mt-0.5" style={{ color: 'var(--muted-foreground)' }}>{agent.role}</div>
                <div className="text-xs mt-2" style={{ color: 'var(--muted-foreground)' }}>{agent.desc}</div>
              </div>
            ))}
          </div>
          <div className="text-center text-xs mb-4" style={{ color: 'var(--muted-foreground)' }}>—— 支撑顾问 ——</div>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 max-w-3xl mx-auto">
            {ADVISORS.map((agent, i) => (
              <div key={i} className="paper-card paper-card-hover p-5 text-center">
                <div className="w-11 h-11 mx-auto rounded-xl flex items-center justify-center mb-3" style={{ backgroundColor: 'color-mix(in srgb, var(--accent) 14%, transparent)', color: 'var(--accent)' }}>
                  <agent.icon size={20} />
                </div>
                <div className="font-medium text-sm">{agent.name}</div>
                <div className="text-xs mt-0.5" style={{ color: 'var(--muted-foreground)' }}>{agent.role}</div>
                <div className="text-xs mt-2" style={{ color: 'var(--muted-foreground)' }}>{agent.desc}</div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ========== 核心能力 ========== */}
      <section id="features" className="py-20 px-5">
        <div className="max-w-6xl mx-auto">
          <h2 className="text-3xl font-semibold text-center mb-3" style={{ fontFamily: 'var(--font-serif)' }}>核心能力</h2>
          <p className="text-center text-sm mb-12" style={{ color: 'var(--muted-foreground)' }}>从创作到发布，覆盖完整工作闭环</p>
          <div className="grid md:grid-cols-3 gap-5">
            {FEATURES.map((feature, i) => (
              <Link
                key={i}
                href={feature.href}
                className="paper-card paper-card-hover p-6 group block"
              >
                <div className="w-11 h-11 rounded-xl flex items-center justify-center mb-4" style={{ backgroundColor: 'color-mix(in srgb, var(--accent) 14%, transparent)', color: 'var(--accent)' }}>
                  <feature.icon size={22} />
                </div>
                <h3 className="text-lg font-semibold mb-2 inline-flex items-center gap-1.5">
                  {feature.title}
                  <ArrowRight size={14} className="opacity-0 group-hover:opacity-100 transition-opacity" style={{ color: 'var(--primary)' }} />
                </h3>
                <p className="text-sm" style={{ color: 'var(--muted-foreground)' }}>{feature.desc}</p>
              </Link>
            ))}
          </div>
        </div>
      </section>

      {/* ========== 开源 CTA ========== */}
      <section className="py-20 px-5">
        <div className="max-w-4xl mx-auto paper-card p-10 text-center relative overflow-hidden">
          <div aria-hidden className="absolute inset-0 pointer-events-none"
            style={{ background: 'radial-gradient(50% 80% at 50% 0%, color-mix(in srgb, var(--primary) 10%, transparent), transparent 70%)' }} />
          <div className="relative">
            <div className="w-14 h-14 mx-auto rounded-2xl flex items-center justify-center mb-5" style={{ backgroundColor: 'color-mix(in srgb, var(--primary) 12%, transparent)', color: 'var(--primary)' }}>
              <Github size={26} />
            </div>
            <h2 className="text-3xl font-semibold mb-3" style={{ fontFamily: 'var(--font-serif)' }}>开源 · 可本地部署</h2>
            <p className="text-base mb-6 max-w-xl mx-auto" style={{ color: 'var(--muted-foreground)' }}>
              MIT 协议开源，支持本地一键启动、自有模型通道接入。
              数据自主可控，能力可扩展。
            </p>
            <div className="flex flex-wrap justify-center gap-3 text-xs">
              <span className="px-3 py-1.5 rounded-full border inline-flex items-center gap-1.5" style={{ borderColor: 'var(--border)', color: 'var(--muted-foreground)' }}>
                <TerminalSquare size={13} /> 本地一键启动
              </span>
              <span className="px-3 py-1.5 rounded-full border inline-flex items-center gap-1.5" style={{ borderColor: 'var(--border)', color: 'var(--muted-foreground)' }}>
                <ShieldCheck size={13} /> 数据自主
              </span>
              <span className="px-3 py-1.5 rounded-full border inline-flex items-center gap-1.5" style={{ borderColor: 'var(--border)', color: 'var(--muted-foreground)' }}>
                <CheckCircle2 size={13} /> MIT License
              </span>
            </div>
            <div className="mt-7 flex flex-wrap justify-center gap-4">
              <Link
                href="/projects"
                className="px-7 py-3 rounded-lg text-white font-medium shadow-md hover:opacity-90 inline-flex items-center gap-2"
                style={{ backgroundColor: 'var(--primary)' }}
              >
                开始创作 <ArrowRight size={18} />
              </Link>
              <Link href="/login" className="px-7 py-3 rounded-lg border font-medium hover:bg-[var(--muted)]" style={{ borderColor: 'var(--border)' }}>
                登录账号
              </Link>
            </div>
          </div>
        </div>
      </section>

      {/* ========== 底部 ========== */}
      <footer className="border-t py-8 px-5" style={{ borderColor: 'var(--border)' }}>
        <div className="max-w-6xl mx-auto flex flex-col md:flex-row items-center justify-between gap-4">
          <div className="flex items-center gap-2">
            <span className="w-6 h-6 rounded-md flex items-center justify-center text-[var(--primary-foreground)]" style={{ backgroundColor: 'var(--primary)' }}>
              <Feather size={12} />
            </span>
            <span className="font-medium" style={{ fontFamily: 'var(--font-serif)' }}>OpenNovel</span>
          </div>
          <div className="flex items-center gap-5 text-sm" style={{ color: 'var(--muted-foreground)' }}>
            <Link href="/terms" className="hover:opacity-75">用户协议</Link>
            <Link href="/privacy" className="hover:opacity-75">隐私政策</Link>
            <Link href="/guidelines" className="hover:opacity-75">内容规范</Link>
          </div>
          <div className="text-sm" style={{ color: 'var(--muted-foreground)' }}>
            © 2026 OpenNovel · AI 小说创作平台
          </div>
        </div>
      </footer>
    </main>
  );
}
