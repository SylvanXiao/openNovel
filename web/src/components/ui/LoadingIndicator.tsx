'use client';

import { motion, AnimatePresence } from 'framer-motion';
import { Loader2, Sparkles, Clock, AlertCircle } from 'lucide-react';
import { useState, useEffect } from 'react';

interface LoadingIndicatorProps {
  /** 是否显示 */
  isVisible: boolean;
  /** 加载标题 */
  title?: string;
  /** 加载描述 */
  description?: string;
  /** 预计等待时间（秒） */
  estimatedTime?: number;
  /** 当前步骤 */
  currentStep?: number;
  /** 总步骤数 */
  totalSteps?: number;
  /** 步骤名称列表 */
  stepNames?: string[];
  /** 是否显示进度条 */
  showProgress?: boolean;
  /** 进度百分比 (0-100) */
  progress?: number;
  /** 是否流式输出模式 */
  isStreaming?: boolean;
  /** 流式输出内容预览 */
  streamingPreview?: string;
  /** 超时时间（秒） */
  timeout?: number;
  /** 超时回调 */
  onTimeout?: () => void;
  /** 重试回调 */
  onRetry?: () => void;
}

export function LoadingIndicator({
  isVisible,
  title = 'AI 正在处理',
  description = '请稍候...',
  estimatedTime,
  currentStep,
  totalSteps,
  stepNames,
  showProgress = true,
  progress,
  isStreaming = false,
  streamingPreview,
  timeout = 120,
  onTimeout,
  onRetry,
}: LoadingIndicatorProps) {
  const [elapsedTime, setElapsedTime] = useState(0);
  const [isTimeout, setIsTimeout] = useState(false);
  const [remainingTime, setRemainingTime] = useState(estimatedTime || 0);

  // 计时器
  useEffect(() => {
    if (!isVisible) {
      setElapsedTime(0);
      setIsTimeout(false);
      setRemainingTime(estimatedTime || 0);
      return;
    }

    const timer = setInterval(() => {
      setElapsedTime((prev) => {
        const newTime = prev + 1;
        
        // 检查超时
        if (newTime >= timeout && !isStreaming) {
          setIsTimeout(true);
          onTimeout?.();
        }
        
        // 更新剩余时间
        if (estimatedTime) {
          setRemainingTime(Math.max(0, estimatedTime - newTime));
        }
        
        return newTime;
      });
    }, 1000);

    return () => clearInterval(timer);
  }, [isVisible, timeout, isStreaming, estimatedTime, onTimeout]);

  // 格式化时间
  const formatTime = (seconds: number): string => {
    if (seconds < 60) {
      return `${seconds}秒`;
    }
    const mins = Math.floor(seconds / 60);
    const secs = seconds % 60;
    return `${mins}分${secs}秒`;
  };

  // 获取当前步骤名称
  const getCurrentStepName = (): string => {
    if (stepNames && currentStep !== undefined && currentStep < stepNames.length) {
      return stepNames[currentStep];
    }
    if (currentStep !== undefined && totalSteps !== undefined) {
      return `步骤 ${currentStep + 1}/${totalSteps}`;
    }
    return '';
  };

  // 计算进度
  const calculatedProgress = progress ?? 
    (totalSteps && currentStep !== undefined 
      ? Math.round((currentStep / totalSteps) * 100) 
      : undefined);

  if (!isVisible) return null;

  return (
    <AnimatePresence>
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        exit={{ opacity: 0, y: -20 }}
        className="rounded-xl border p-6 shadow-lg"
        style={{
          backgroundColor: 'var(--card)',
          borderColor: isTimeout ? 'var(--warning, #f59e0b)' : 'var(--border)',
        }}
      >
        {/* 超时状态 */}
        {isTimeout ? (
          <div className="text-center space-y-4">
            <div className="flex justify-center">
              <div className="w-12 h-12 rounded-full bg-amber-100 dark:bg-amber-900/30 flex items-center justify-center">
                <AlertCircle className="w-6 h-6 text-amber-500" />
              </div>
            </div>
            <div>
              <h3 className="text-lg font-bold mb-1">响应超时</h3>
              <p className="text-sm opacity-60">
                已等待 {formatTime(elapsedTime)}，AI 可能正在处理复杂任务
              </p>
            </div>
            <div className="flex gap-3 justify-center">
              <button
                onClick={() => {
                  setIsTimeout(false);
                  setElapsedTime(0);
                  onRetry?.();
                }}
                className="px-4 py-2 rounded-lg bg-[var(--primary)] text-[var(--primary-foreground)] font-medium hover:opacity-90 transition-colors"
              >
                重试
              </button>
              <button
                onClick={() => onTimeout?.()}
                className="px-4 py-2 rounded-lg border font-medium hover:bg-[var(--muted)] transition-colors"
                style={{ borderColor: 'var(--border)' }}
              >
                取消
              </button>
            </div>
          </div>
        ) : (
          <>
            {/* 头部 */}
            <div className="flex items-center gap-3 mb-4">
              <div className="relative">
                <motion.div
                  animate={{ rotate: 360 }}
                  transition={{ duration: 2, repeat: Infinity, ease: 'linear' }}
                >
                  <Loader2 className="w-6 h-6 text-[var(--primary)]" />
                </motion.div>
                <motion.div
                  className="absolute inset-0 flex items-center justify-center"
                  animate={{ scale: [1, 1.2, 1] }}
                  transition={{ duration: 1.5, repeat: Infinity }}
                >
                  <Sparkles className="w-3 h-3 text-[var(--primary)]" />
                </motion.div>
              </div>
              <div className="flex-1">
                <h3 className="font-bold">{title}</h3>
                <p className="text-sm opacity-60">{description}</p>
              </div>
            </div>

            {/* 时间信息 */}
            <div className="flex items-center gap-4 mb-4 text-sm">
              <div className="flex items-center gap-1.5 opacity-70">
                <Clock className="w-4 h-4" />
                <span>已等待: {formatTime(elapsedTime)}</span>
              </div>
              {estimatedTime && remainingTime > 0 && (
                <div className="flex items-center gap-1.5 opacity-70">
                  <span>预计还需: {formatTime(remainingTime)}</span>
                </div>
              )}
            </div>

            {/* 步骤进度 */}
            {showProgress && totalSteps !== undefined && (
              <div className="mb-4">
                <div className="flex justify-between text-sm mb-2">
                  <span className="opacity-70">{getCurrentStepName()}</span>
                  <span className="opacity-70">
                    {currentStep !== undefined ? currentStep + 1 : 0}/{totalSteps}
                  </span>
                </div>
                <div className="h-2 rounded-full bg-[var(--muted)] overflow-hidden">
                  <motion.div
                    className="h-full bg-gradient-to-r from-[var(--primary)] to-[var(--accent)] rounded-full"
                    initial={{ width: 0 }}
                    animate={{ width: `${calculatedProgress || 0}%` }}
                    transition={{ duration: 0.3 }}
                  />
                </div>
              </div>
            )}

            {/* 百分比进度 */}
            {calculatedProgress !== undefined && totalSteps === undefined && (
              <div className="mb-4">
                <div className="flex justify-between text-sm mb-2">
                  <span className="opacity-70">进度</span>
                  <span className="opacity-70">{calculatedProgress}%</span>
                </div>
                <div className="h-2 rounded-full bg-[var(--muted)] overflow-hidden">
                  <motion.div
                    className="h-full bg-gradient-to-r from-[var(--primary)] to-[var(--accent)] rounded-full"
                    initial={{ width: 0 }}
                    animate={{ width: `${calculatedProgress}%` }}
                    transition={{ duration: 0.3 }}
                  />
                </div>
              </div>
            )}

            {/* 流式输出预览 */}
            {isStreaming && streamingPreview && (
              <div className="mt-4">
                <div className="text-xs opacity-50 mb-1">实时输出预览：</div>
                <div 
                  className="p-3 rounded-lg text-sm max-h-32 overflow-y-auto"
                  style={{ backgroundColor: 'var(--background)' }}
                >
                  <motion.div
                    initial={{ opacity: 0 }}
                    animate={{ opacity: 1 }}
                    className="whitespace-pre-wrap"
                  >
                    {streamingPreview}
                    <motion.span
                      animate={{ opacity: [1, 0] }}
                      transition={{ duration: 0.5, repeat: Infinity }}
                      className="inline-block w-2 h-4 bg-current ml-0.5"
                    />
                  </motion.div>
                </div>
              </div>
            )}

            {/* 步骤列表 */}
            {stepNames && stepNames.length > 0 && (
              <div className="mt-4 space-y-2">
                {stepNames.map((step, index) => (
                  <div
                    key={index}
                    className={`flex items-center gap-2 text-sm ${
                      currentStep !== undefined && index < currentStep
                        ? 'opacity-50'
                        : currentStep === index
                        ? 'text-[var(--primary)] font-medium'
                        : 'opacity-30'
                    }`}
                  >
                    <div
                      className={`w-5 h-5 rounded-full flex items-center justify-center text-xs ${
                        currentStep !== undefined && index < currentStep
                          ? 'bg-green-500 text-white'
                          : currentStep === index
                          ? 'bg-[var(--primary)] text-[var(--primary-foreground)]'
                          : 'bg-[var(--muted)]'
                      }`}
                    >
                      {currentStep !== undefined && index < currentStep ? '✓' : index + 1}
                    </div>
                    <span>{step}</span>
                  </div>
                ))}
              </div>
            )}

            {/* 等待动画 */}
            <div className="flex justify-center gap-1 mt-4">
              {[0, 1, 2, 3, 4].map((i) => (
                <motion.div
                  key={i}
                  className="w-2 h-2 rounded-full bg-blue-500"
                  animate={{
                    scale: [1, 1.5, 1],
                    opacity: [0.5, 1, 0.5],
                  }}
                  transition={{
                    duration: 1,
                    repeat: Infinity,
                    delay: i * 0.1,
                  }}
                />
              ))}
            </div>
          </>
        )}
      </motion.div>
    </AnimatePresence>
  );
}

// 简化版本：仅显示加载状态
export function SimpleLoading({ 
  message = '加载中...', 
  isVisible = true 
}: { 
  message?: string; 
  isVisible?: boolean;
}) {
  if (!isVisible) return null;

  return (
    <div className="flex items-center justify-center gap-2 py-4">
      <motion.div
        animate={{ rotate: 360 }}
        transition={{ duration: 1, repeat: Infinity, ease: 'linear' }}
      >
        <Loader2 className="w-5 h-5 text-[var(--primary)]" />
      </motion.div>
      <span className="opacity-70">{message}</span>
    </div>
  );
}

// 内联加载指示器：用于按钮等场景
export function InlineLoading({ size = 16 }: { size?: number }) {
  return (
    <motion.div
      animate={{ rotate: 360 }}
      transition={{ duration: 1, repeat: Infinity, ease: 'linear' }}
    >
      <Loader2 style={{ width: size, height: size }} />
    </motion.div>
  );
}
