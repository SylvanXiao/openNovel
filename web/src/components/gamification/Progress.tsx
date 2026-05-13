'use client';

import { motion } from 'framer-motion';
import { BookOpen, Target, Trophy, Flame } from 'lucide-react';
import { useAppStore } from '@/store';

// 进度条组件
export function ProgressBar() {
  const { currentProject } = useAppStore();
  
  if (!currentProject || !currentProject.volumes) return null;
  
  const progress = (currentProject.current_words / currentProject.target_words) * 100;
  const chaptersCompleted = currentProject.volumes.reduce(
    (sum, v) => sum + (v.chapters?.filter(c => c.status === 'completed').length || 0), 
    0
  );
  const totalChapters = currentProject.volumes.reduce(
    (sum, v) => sum + (v.chapters?.length || 0), 
    0
  );

  return (
    <div 
      className="p-4 border-t"
      style={{ borderColor: 'var(--border)', backgroundColor: 'var(--card)' }}
    >
      {/* 主进度条 */}
      <div className="mb-4">
        <div className="flex justify-between text-sm mb-2">
          <span style={{ color: 'var(--foreground)' }}>创作进度</span>
          <span style={{ color: 'var(--muted-foreground)' }}>
            {currentProject.current_words.toLocaleString()} / {currentProject.target_words.toLocaleString()} 字
          </span>
        </div>
        <div className="h-3 rounded-full overflow-hidden" style={{ backgroundColor: 'var(--muted)' }}>
          <motion.div
            className="h-full rounded-full"
            style={{ 
              background: 'linear-gradient(90deg, #3b82f6, #8b5cf6, #ec4899)',
            }}
            initial={{ width: 0 }}
            animate={{ width: `${progress}%` }}
            transition={{ duration: 1, ease: 'easeOut' }}
          />
        </div>
        <div className="flex justify-between text-xs mt-1" style={{ color: 'var(--muted-foreground)' }}>
          <span>{progress.toFixed(1)}%</span>
          <span>剩余 {(currentProject.target_words - currentProject.current_words).toLocaleString()} 字</span>
        </div>
      </div>

      {/* 统计卡片 */}
      <div className="grid grid-cols-4 gap-2">
        <StatCard 
          icon={<BookOpen size={16} />}
          label="卷数"
          value={currentProject.volumes.length}
        />
        <StatCard 
          icon={<FileText size={16} />}
          label="章节"
          value={`${chaptersCompleted}/${totalChapters}`}
        />
        <StatCard 
          icon={<Target size={16} />}
          label="日目标"
          value="2,000"
        />
        <StatCard 
          icon={<Flame size={16} />}
          label="连续"
          value="7天"
          highlight
        />
      </div>
    </div>
  );
}

// 统计卡片
function StatCard({ icon, label, value, highlight }: { 
  icon: React.ReactNode; 
  label: string; 
  value: string | number;
  highlight?: boolean;
}) {
  return (
    <div 
      className={`
        p-2 rounded-lg text-center
        ${highlight ? 'bg-gradient-to-br from-orange-500/10 to-red-500/10' : ''}
      `}
      style={{ backgroundColor: highlight ? undefined : 'var(--muted)' }}
    >
      <div className={`flex justify-center mb-1 ${highlight ? 'text-orange-500' : ''}`} style={{ color: highlight ? undefined : 'var(--muted-foreground)' }}>
        {icon}
      </div>
      <div className="text-sm font-bold" style={{ color: 'var(--foreground)' }}>{value}</div>
      <div className="text-xs opacity-60" style={{ color: 'var(--muted-foreground)' }}>{label}</div>
    </div>
  );
}

import { FileText } from 'lucide-react';

// 成就徽章
export function Achievement({ title, description, icon, unlocked }: {
  title: string;
  description: string;
  icon: string;
  unlocked?: boolean;
}) {
  return (
    <motion.div
      className={`
        p-3 rounded-lg border
        ${unlocked ? 'border-yellow-400 bg-yellow-50' : 'opacity-50'}
      `}
      style={{ borderColor: unlocked ? undefined : 'var(--border)' }}
      whileHover={unlocked ? { scale: 1.02 } : undefined}
    >
      <div className="flex items-center gap-3">
        <span className="text-2xl">{icon}</span>
        <div>
          <div className="font-medium" style={{ color: 'var(--foreground)' }}>{title}</div>
          <div className="text-xs" style={{ color: 'var(--muted-foreground)' }}>{description}</div>
        </div>
        {unlocked && <Trophy size={16} className="text-yellow-500 ml-auto" />}
      </div>
    </motion.div>
  );
}

// 字数统计器（动画）
export function WordCounter() {
  const { currentProject } = useAppStore();
  
  return (
    <div className="text-center py-6">
      <motion.div
        className="text-5xl font-bold"
        style={{ color: 'var(--foreground)' }}
        initial={{ scale: 0.5, opacity: 0 }}
        animate={{ scale: 1, opacity: 1 }}
        transition={{ type: 'spring' }}
      >
        {currentProject?.current_words?.toLocaleString() || 0}
      </motion.div>
      <div className="text-sm mt-2" style={{ color: 'var(--muted-foreground)' }}>
        已创作字数
      </div>
    </div>
  );
}
