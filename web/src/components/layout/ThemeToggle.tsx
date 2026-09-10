'use client';

import { useEffect, useState } from 'react';
import { useAppStore, ThemeMode } from '@/store';
import { ThemeName } from '@/lib/themes';
import { motion } from 'framer-motion';
import { Sun, Moon, BookOpen, Monitor } from 'lucide-react';

const themeIcons: Record<ThemeMode, React.ReactNode> = {
  minimal: <Sun size={18} />,
  cyberpunk: <Moon size={18} />,
  book: <BookOpen size={18} />,
  dark: <Monitor size={18} />,
};

const themeLabels: Record<ThemeMode, string> = {
  minimal: '极简',
  cyberpunk: '赛博朋克',
  book: '书本',
  dark: '暗黑',
};

export function ThemeToggle() {
  const { theme, setTheme } = useAppStore();
  const [mounted, setMounted] = useState(false);
  const themeOptions: ThemeMode[] = ['minimal', 'dark', 'book', 'cyberpunk'];

  // 水合后门控：主题是纯客户端状态，挂载前渲染稳定占位避免 hydration mismatch；
  // 同时确保 store 主题与 localStorage 同步（部分页面未调用 rehydrate）。
  useEffect(() => {
    try {
      const saved = localStorage.getItem('opennovel_theme') as ThemeMode | null;
      if (saved && saved !== theme) {
        setTheme(saved);
      }
    } catch {
      // ignore
    }
    setMounted(true);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const applyTheme = (themeName: ThemeName) => {
    setTheme(themeName as ThemeMode);
  };

  return (
    <div
      className="flex items-center gap-1 p-1 rounded-lg"
      style={{ backgroundColor: 'var(--muted)' }}
      role="radiogroup"
      aria-label="主题切换"
    >
      {themeOptions.map((t) => (
        <motion.button
          key={t}
          onClick={() => applyTheme(t)}
          aria-label={`切换到${themeLabels[t]}主题`}
          aria-checked={mounted && theme === t}
          role="radio"
          className={`p-2 rounded-md transition-colors ${
            theme === t ? '' : 'hover:bg-black/5 dark:hover:bg-white/5'
          }`}
          style={{
            backgroundColor: mounted && theme === t ? 'var(--background)' : 'transparent',
            color: mounted && theme === t ? 'var(--foreground)' : 'var(--muted-foreground)',
          }}
          whileTap={{ scale: 0.95 }}
        >
          {themeIcons[t]}
        </motion.button>
      ))}
    </div>
  );
}
