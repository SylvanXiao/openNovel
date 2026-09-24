'use client';

import { BookOpen, Users, Globe, ListTree, Settings } from 'lucide-react';

export type WorkbenchPanel = 'chapters' | 'characters' | 'worldview' | 'outline' | 'settings';

const ITEMS: { key: WorkbenchPanel; icon: typeof BookOpen; label: string }[] = [
  { key: 'chapters', icon: BookOpen, label: '目录' },
  { key: 'characters', icon: Users, label: '角色档案' },
  { key: 'worldview', icon: Globe, label: '世界观' },
  { key: 'outline', icon: ListTree, label: '大纲' },
  { key: 'settings', icon: Settings, label: '设置' },
];

interface ActivityBarProps {
  panel: WorkbenchPanel;
  onPanelChange: (panel: WorkbenchPanel) => void;
}

/**
 * 左侧活动栏（AI 工作台结构）：56px 图标导航
 * 点击切换 Sidebar 面板内容（目录 / 角色 / 世界观 / 大纲 / 设置）
 */
export function ActivityBar({ panel, onPanelChange }: ActivityBarProps) {
  return (
    <nav
      className="flex flex-col items-center py-2 shrink-0"
      style={{ width: 56, backgroundColor: 'var(--card)', borderRight: '1px solid var(--border)' }}
      aria-label="工作台导航"
    >
      {ITEMS.map((item) => {
        const active = panel === item.key;
        const Icon = item.icon;
        return (
          <button
            key={item.key}
            onClick={() => onPanelChange(item.key)}
            title={item.label}
            aria-label={item.label}
            aria-current={active ? 'page' : undefined}
            className="relative w-full flex justify-center py-3 transition-colors hover:bg-[var(--muted)]"
            style={{ color: active ? 'var(--primary)' : 'var(--muted-foreground)' }}
          >
            {/* VS Code 风格激活指示条 */}
            {active && (
              <span
                className="absolute left-0 top-2 bottom-2 rounded-r"
                style={{ width: 3, backgroundColor: 'var(--primary)' }}
              />
            )}
            <Icon size={20} />
          </button>
        );
      })}
    </nav>
  );
}
