'use client';

import { useAppStore, ThemeMode } from '@/store';
import { themes, ThemeName } from '@/lib/themes';
import { motion } from 'framer-motion';
import { Sun, Moon, BookOpen } from 'lucide-react';

const themeIcons: Record<ThemeMode, React.ReactNode> = {
  minimal: <Sun size={18} />,
  cyberpunk: <Moon size={18} />,
  book: <BookOpen size={18} />,
};

export function ThemeToggle() {
  const { theme, setTheme } = useAppStore();
  const themeOptions: ThemeMode[] = ['minimal', 'cyberpunk', 'book'];

  const applyTheme = (themeName: ThemeName) => {
    const themeConfig = themes[themeName];
    const root = document.documentElement;
    
    // 应用CSS变量
    Object.entries(themeConfig.colors).forEach(([key, value]) => {
      root.style.setProperty(`--${key.replace(/([A-Z])/g, '-$1').toLowerCase()}`, value);
    });
    
    setTheme(themeName);
  };

  return (
    <div className="flex items-center gap-1 p-1 rounded-lg" style={{ backgroundColor: 'var(--muted)' }}>
      {themeOptions.map((t) => (
        <motion.button
          key={t}
          onClick={() => applyTheme(t)}
          className={`
            p-2 rounded-md transition-colors
            ${theme === t ? '' : 'hover:bg-black/5 dark:hover:bg-white/5'}
          `}
          style={{
            backgroundColor: theme === t ? 'var(--background)' : 'transparent',
            color: theme === t ? 'var(--foreground)' : 'var(--muted-foreground)',
          }}
          whileTap={{ scale: 0.95 }}
        >
          {themeIcons[t]}
        </motion.button>
      ))}
    </div>
  );
}
