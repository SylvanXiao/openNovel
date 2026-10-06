'use client';

import { motion, AnimatePresence } from 'framer-motion';
import { 
  ChevronDown, 
  FileText, 
  Folder, 
  User, 
  Globe,
  Plus,
  Settings,
  Home,
  BookOpen,
  Loader2,
  X,
  Check,
  AlertCircle,
  Download,
  GitCompareArrows,
} from 'lucide-react';
import { useState, useEffect, useRef } from 'react';
import { useAppStore, ChapterListItem } from '@/store';
import Link from 'next/link';
import { api } from '@/lib/api';
import { ModelSettings } from './ModelSettings';

// 项目资料状态
interface ProjectResources {
  hasCharacters: boolean;
  hasWorldview: boolean;
  hasOutline: boolean;
  characterCount: number;
  outlineChapters: number;
}

// 定义资源面板回调类型
interface SidebarProps {
  onOpenResourcePanel?: (type: 'characters' | 'worldview' | 'outline') => void;
  onOpenChapter?: (volume: number, chapter: number, title: string) => void;
  onRenameChapter?: (volume: number, chapter: number, currentTitle: string) => void;
}

export function Sidebar({ onOpenResourcePanel, onOpenChapter, onRenameChapter }: SidebarProps = {}) {
  const { 
    currentProject, 
    projects, 
    sidebarCollapsed, 
    toggleSidebar,
    loadProjects,
    loadProject,
    isLoading,
    chaptersList,
    totalChaptersWords,
    chaptersLoading,
    loadChaptersList,
    missingTitleChapters,
  } = useAppStore();
  const [expandedVolumes, setExpandedVolumes] = useState<number[]>([1]);
  const [showProjectList, setShowProjectList] = useState(false);
  const [showSettings, setShowSettings] = useState(false);
  const [resources, setResources] = useState<ProjectResources>({
    hasCharacters: false,
    hasWorldview: false,
    hasOutline: false,
    characterCount: 0,
    outlineChapters: 0,
  });
  const [loadingResources, setLoadingResources] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [showExportMenu, setShowExportMenu] = useState(false);
  const [fixingTitles, setFixingTitles] = useState(false);
  const [fixingStructure, setFixingStructure] = useState(false);

  // 导出功能
  const handleExport = async (format: 'markdown' | 'txt' | 'epub' | 'pdf' | 'all') => {
    if (!currentProject?.project_id) return;
    
    setExporting(true);
    setShowExportMenu(false);
    try {
      const result = await api.exportBook(currentProject.project_id, format);
      if (result.success && result.files) {
        // 显示导出成功消息
        const fileNames = Object.entries(result.files)
          .map(([fmt, path]) => `${fmt.toUpperCase()}: ${path}`)
          .join('\n');
        alert(`导出成功！\n\n${fileNames}`);
      } else {
        alert(`导出失败: ${result.error || '未知错误'}`);
      }
    } catch (err) {
      console.error('Export error:', err);
      alert(`导出失败: ${(err as Error).message}`);
    } finally {
      setExporting(false);
    }
  };

  // 修复章节标题
  const handleFixTitles = async () => {
    if (!currentProject?.project_id) return;
    
    setFixingTitles(true);
    try {
      const result = await api.fixChapterTitles(currentProject.project_id);
      if (result.success) {
        alert(result.message);
        // 刷新章节列表
        loadChaptersList(currentProject.project_id);
      } else {
        alert(`修复失败: ${result.message}`);
      }
    } catch (err) {
      console.error('Fix titles error:', err);
      alert(`修复失败: ${(err as Error).message}`);
    } finally {
      setFixingTitles(false);
    }
  };

  // 修复章节结构
  const handleFixStructure = async () => {
    if (!currentProject?.project_id) return;
    
    if (!confirm('确定要修复所有章节的结构吗？这将重新整理章节文件的格式。')) {
      return;
    }
    
    setFixingStructure(true);
    try {
      const result = await api.fixChapterStructure(currentProject.project_id);
      if (result.success) {
        alert(result.message);
        // 刷新章节列表
        loadChaptersList(currentProject.project_id);
      } else {
        alert(`修复失败: ${result.message}`);
      }
    } catch (err) {
      console.error('Fix structure error:', err);
      alert(`修复失败: ${(err as Error).message}`);
    } finally {
      setFixingStructure(false);
    }
  };

  // 加载项目列表
  useEffect(() => {
    if (projects.length === 0) {
      loadProjects();
    }
  }, [loadProjects, projects.length]);

  // 加载项目资源状态
  useEffect(() => {
    if (currentProject?.project_id) {
      fetchProjectResources(currentProject.project_id);
      loadChaptersList(currentProject.project_id);
    }
  }, [currentProject?.project_id]);
  
  // 章节列表加载后自动展开所有卷
  useEffect(() => {
    if (chaptersList.length > 0) {
      const volumes = [...new Set(chaptersList.map(c => c.volume))];
      setExpandedVolumes(volumes);
    }
  }, [chaptersList]);

  const fetchProjectResources = async (projectId: string) => {
    setLoadingResources(true);
    try {
      const apiUrl = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8003';
      const token = typeof window !== 'undefined' ? localStorage.getItem('token') : null;
      const response = await fetch(`${apiUrl}/projects/${projectId}/resources`, {
        headers: token ? { Authorization: `Bearer ${token}` } : {},
      });
      if (response.ok) {
        const data = await response.json();
        setResources(data);
      }
    } catch (err) {
      console.error('Failed to fetch resources:', err);
    } finally {
      setLoadingResources(false);
    }
  };
  
  // 按卷分组章节
  const getChaptersByVolume = () => {
    const volumeMap: Record<number, ChapterListItem[]> = {};
    chaptersList.forEach(chapter => {
      if (!volumeMap[chapter.volume]) {
        volumeMap[chapter.volume] = [];
      }
      volumeMap[chapter.volume].push(chapter);
    });
    return volumeMap;
  };

  const toggleVolume = (volumeNum: number) => {
    setExpandedVolumes(prev => 
      prev.includes(volumeNum) 
        ? prev.filter(id => id !== volumeNum)
        : [...prev, volumeNum]
    );
  };

  if (sidebarCollapsed) {
    return (
      <>
        <motion.div 
          className="w-16 h-full border-r flex flex-col items-center py-4 gap-4"
          style={{ borderColor: 'var(--border)', backgroundColor: 'var(--card)' }}
        >
          <Link href="/" className="p-2 rounded-lg hover:bg-[var(--muted)]">
            <Home size={20} />
          </Link>
          <Link href="/workspace" className="p-2 rounded-lg hover:bg-[var(--muted)]">
            <BookOpen size={20} />
          </Link>
          <button className="p-2 rounded-lg hover:bg-[var(--muted)]">
            <User size={20} />
          </button>
          <button className="p-2 rounded-lg hover:bg-[var(--muted)]">
            <Globe size={20} />
          </button>
          <div className="flex-1" />
          <button 
            onClick={() => setShowSettings(true)}
            className="p-2 rounded-lg hover:bg-[var(--muted)]"
          >
            <Settings size={20} />
          </button>
        </motion.div>
        
        {/* 模型设置弹窗 */}
        <ModelSettings isOpen={showSettings} onClose={() => setShowSettings(false)} />
      </>
    );
  }

  return (
    <>
      <motion.div 
        className="w-56 h-full border-r flex flex-col"
        style={{ borderColor: 'var(--border)', backgroundColor: 'var(--card)' }}
        initial={{ width: 224 }}
      >
        {/* 项目头部 */}
        <div 
          className="p-4 border-b cursor-pointer hover:bg-[var(--muted)] relative"
          style={{ borderColor: 'var(--border)' }}
          onClick={() => setShowProjectList(!showProjectList)}
        >
          <p className="text-[11px] font-medium uppercase tracking-wide mb-1" style={{ color: 'var(--muted-foreground)' }}>项目资源</p>
          <h2 className="font-bold text-lg truncate" style={{ color: 'var(--foreground)' }}>
            {currentProject?.name || '选择项目'}
          </h2>
          <p className="text-sm opacity-60" style={{ color: 'var(--muted-foreground)' }}>
            {currentProject ? `${currentProject.genre} · ${currentProject.style}` : '点击选择项目'}
          </p>
          
          {/* 项目列表下拉 */}
          <AnimatePresence>
            {showProjectList && (
              <motion.div
                initial={{ opacity: 0, y: -10 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -10 }}
                className="absolute left-0 right-0 top-full bg-[var(--card)] border rounded-lg shadow-lg z-50 max-h-64 overflow-y-auto"
                style={{ borderColor: 'var(--border)' }}
              >
                {isLoading ? (
                  <div className="p-4 flex items-center justify-center">
                    <Loader2 size={20} className="animate-spin" />
                  </div>
                ) : (
                  <>
                    {projects.map((project) => {
                      // 优先使用实际章节字数，如果没有则使用 current_words
                      const displayWords = project.actual_words ?? project.current_words;
                      return (
                        <button
                          key={project.project_id}
                          onClick={(e) => {
                            e.stopPropagation();
                            loadProject(project.project_id);
                            setShowProjectList(false);
                          }}
                          className="w-full p-3 text-left hover:bg-[var(--muted)]"
                        >
                          <div className="font-medium">{project.name}</div>
                          <div className="text-xs opacity-60">{project.genre} · {displayWords.toLocaleString()}字</div>
                        </button>
                      );
                    })}
                    {projects.length === 0 && (
                      <div className="p-4 text-sm opacity-60 text-center">暂无项目</div>
                    )}
                  </>
                )}
              </motion.div>
            )}
          </AnimatePresence>
        </div>

        {/* 导航树 */}
        <div className="flex-1 overflow-y-auto p-2">
          {/* 卷章目录 */}
          <div className="mb-4">
            <div className="flex items-center justify-between px-2 py-1">
              <div className="flex items-center gap-2 text-sm font-medium opacity-70">
                <Folder size={16} />
                <span>目录</span>
              </div>
              <div className="flex items-center gap-2">
                {chaptersList.length > 0 && (
                  <>
                    <span className="text-xs opacity-50">
                      {chaptersList.length}章 · {totalChaptersWords.toLocaleString()}字
                    </span>
                    <button
                      onClick={handleFixStructure}
                      disabled={fixingStructure}
                      className="p-1 rounded hover:bg-[var(--muted)] transition-colors disabled:opacity-50"
                      title="修复章节结构"
                    >
                      {fixingStructure ? (
                        <Loader2 size={14} className="animate-spin opacity-50" />
                      ) : (
                        <Settings size={14} className="opacity-50 hover:opacity-100" />
                      )}
                    </button>
                  </>
                )}
              </div>
            </div>
            
            {/* 无标题章节警告 */}
            {missingTitleChapters.length > 0 && (
              <div 
                className="mx-2 mb-2 p-2 rounded-lg text-xs"
                style={{ backgroundColor: 'rgba(245, 158, 11, 0.1)', border: '1px solid rgba(245, 158, 11, 0.3)' }}
              >
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-1 font-medium" style={{ color: '#f59e0b' }}>
                    <AlertCircle size={12} />
                    <span>{missingTitleChapters.length}个章节缺少标题</span>
                  </div>
                  <button
                    onClick={handleFixTitles}
                    disabled={fixingTitles}
                    className="px-2 py-0.5 rounded text-xs font-medium transition-colors disabled:opacity-50"
                    style={{ backgroundColor: '#f59e0b', color: 'white' }}
                  >
                    {fixingTitles ? (
                      <span className="flex items-center gap-1">
                        <Loader2 size={10} className="animate-spin" />
                        修复中...
                      </span>
                    ) : (
                      '修复'
                    )}
                  </button>
                </div>
                <div className="mt-1 opacity-70">
                  {missingTitleChapters.slice(0, 3).map((c, i) => (
                    <div key={i}>· 第{c.volume}卷第{c.chapter}章</div>
                  ))}
                  {missingTitleChapters.length > 3 && (
                    <div>...等{missingTitleChapters.length}个</div>
                  )}
                </div>
              </div>
            )}
            
            {chaptersLoading ? (
              <div className="flex items-center justify-center py-4">
                <Loader2 size={16} className="animate-spin" />
                <span className="ml-2 text-sm opacity-60">加载中...</span>
              </div>
            ) : chaptersList.length > 0 ? (
              // 按卷分组显示
              Object.entries(getChaptersByVolume())
                .sort(([a], [b]) => Number(a) - Number(b))
                .map(([volumeNum, chapters]) => (
                  <div key={volumeNum} className="mt-1">
                    <button
                      onClick={() => toggleVolume(Number(volumeNum))}
                      className="w-full flex items-center gap-2 px-3 py-2 rounded-lg hover:bg-[var(--muted)] text-left"
                    >
                      <motion.div
                        animate={{ rotate: expandedVolumes.includes(Number(volumeNum)) ? 90 : 0 }}
                      >
                        <ChevronDown size={16} />
                      </motion.div>
                      <BookOpen size={14} style={{ color: 'var(--primary)' }} />
                      <span className="font-medium">第{volumeNum}卷</span>
                      <span className="ml-auto text-xs opacity-50">
                        {chapters.length}章
                      </span>
                    </button>
                    
                    <AnimatePresence>
                      {expandedVolumes.includes(Number(volumeNum)) && (
                        <motion.div
                          initial={{ height: 0, opacity: 0 }}
                          animate={{ height: 'auto', opacity: 1 }}
                          exit={{ height: 0, opacity: 0 }}
                          className="overflow-hidden"
                        >
                          {chapters
                            .sort((a, b) => a.chapter - b.chapter)
                            .map((chapter) => (
                              <div
                                key={`${chapter.volume}-${chapter.chapter}`}
                                className="flex items-center gap-1 px-3 py-1.5 pl-8 text-sm rounded-lg hover:bg-[var(--muted)] group"
                              >
                                <button
                                  onClick={() => onOpenChapter?.(chapter.volume, chapter.chapter, chapter.title)}
                                  className="flex items-center gap-2 flex-1 min-w-0 text-left"
                                >
                                  <FileText size={14} className="opacity-50 group-hover:opacity-100 shrink-0" />
                                  <span className="truncate">
                                    {chapter.title}
                                  </span>
                                </button>
                                <span className="text-xs opacity-50">
                                  {chapter.word_count.toLocaleString()}字
                                </span>
                                <button
                                  onClick={(e) => {
                                    e.stopPropagation();
                                    onRenameChapter?.(chapter.volume, chapter.chapter, chapter.title);
                                  }}
                                  className="p-1 rounded opacity-0 group-hover:opacity-50 hover:opacity-100 hover:bg-[var(--muted)] transition-all"
                                  title="重命名标题"
                                >
                                  <svg xmlns="http://www.w3.org/2000/svg" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                                    <path d="M17 3a2.85 2.83 0 1 1 4 4L7.5 20.5 2 22l1.5-5.5Z"/>
                                    <path d="m15 5 4 4"/>
                                  </svg>
                                </button>
                              </div>
                            ))
                          }
                        </motion.div>
                      )}
                    </AnimatePresence>
                  </div>
                ))
            ) : currentProject ? (
              <div className="p-4 text-center text-sm opacity-60">
                暂无章节，说「写第一章」开始创作
              </div>
            ) : (
              <div className="p-4 text-center text-sm opacity-60">
                请先选择或创建项目
              </div>
            )}
          </div>

          {/* 快捷入口 */}
          <div className="mt-4 space-y-1">
            <button 
              onClick={() => onOpenResourcePanel?.('characters')}
              className="w-full flex items-center gap-2 px-3 py-2 rounded-lg hover:bg-[var(--muted)] transition-colors"
            >
              <User size={16} />
              <span>角色档案</span>
              {resources.hasCharacters ? (
                <span className="ml-auto text-xs text-green-500 flex items-center gap-1">
                  <Check size={12} /> {resources.characterCount}
                </span>
              ) : (
                <span className="ml-auto text-xs text-[var(--muted-foreground)] flex items-center gap-1">
                  <AlertCircle size={12} /> 待建
                </span>
              )}
            </button>
            <button 
              onClick={() => onOpenResourcePanel?.('worldview')}
              className="w-full flex items-center gap-2 px-3 py-2 rounded-lg hover:bg-[var(--muted)] transition-colors"
            >
              <Globe size={16} />
              <span>世界观设定</span>
              {resources.hasWorldview ? (
                <span className="ml-auto text-xs text-green-500 flex items-center gap-1">
                  <Check size={12} />
                </span>
              ) : (
                <span className="ml-auto text-xs text-[var(--muted-foreground)] flex items-center gap-1">
                  <AlertCircle size={12} /> 待建
                </span>
              )}
            </button>
            <button 
              onClick={() => onOpenResourcePanel?.('outline')}
              className="w-full flex items-center gap-2 px-3 py-2 rounded-lg hover:bg-[var(--muted)] transition-colors"
            >
              <BookOpen size={16} />
              <span>章节规划</span>
              {resources.hasOutline ? (
                <span className="ml-auto text-xs text-green-500 flex items-center gap-1">
                  <Check size={12} /> {resources.outlineChapters}章
                </span>
              ) : (
                <span className="ml-auto text-xs text-[var(--muted-foreground)] flex items-center gap-1">
                  <AlertCircle size={12} /> 待建
                </span>
              )}
            </button>
            <button
              onClick={() => {
                if (!currentProject?.project_id) return;
                window.location.href = `/versions?project=${encodeURIComponent(currentProject.project_id)}`;
              }}
              className="w-full flex items-center gap-2 px-3 py-2 rounded-lg hover:bg-[var(--muted)] transition-colors"
              title="项目级版本概览与章节版本对比"
            >
              <GitCompareArrows size={16} />
              <span>版本管理</span>
              <span className="ml-auto text-xs text-[var(--muted-foreground)]">
                {currentProject ? '对比' : '—'}
              </span>
            </button>
          </div>
        </div>

        {/* 底部操作 */}
        <div className="p-2 border-t" style={{ borderColor: 'var(--border)' }}>
          {/* 导出按钮 */}
          <div className="relative">
            <button 
              onClick={() => setShowExportMenu(!showExportMenu)}
              disabled={!currentProject || exporting}
              className="w-full flex items-center gap-2 px-3 py-2 rounded-lg hover:bg-[var(--muted)] disabled:opacity-50"
            >
              {exporting ? (
                <Loader2 size={16} className="animate-spin" />
              ) : (
                <Download size={16} />
              )}
              <span>{exporting ? '导出中...' : '导出作品'}</span>
            </button>
            
            {/* 导出格式菜单 */}
            <AnimatePresence>
              {showExportMenu && (
                <motion.div
                  initial={{ opacity: 0, y: 10 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0, y: 10 }}
                  className="absolute bottom-full left-0 right-0 mb-1 bg-[var(--card)] border rounded-lg shadow-lg z-50"
                  style={{ borderColor: 'var(--border)' }}
                >
                  <button
                    onClick={() => handleExport('txt')}
                    className="w-full px-3 py-2 text-left text-sm hover:bg-[var(--muted)] rounded-t-lg"
                  >
                    📄 TXT - 纯文本格式
                  </button>
                  <button
                    onClick={() => handleExport('markdown')}
                    className="w-full px-3 py-2 text-left text-sm hover:bg-[var(--muted)]"
                  >
                    📝 Markdown - 带格式
                  </button>
                  <button
                    onClick={() => handleExport('epub')}
                    className="w-full px-3 py-2 text-left text-sm hover:bg-[var(--muted)]"
                  >
                    📚 EPUB - 电子书格式
                  </button>
                  <button
                    onClick={() => handleExport('pdf')}
                    className="w-full px-3 py-2 text-left text-sm hover:bg-[var(--muted)]"
                  >
                    📖 PDF - 打印格式
                  </button>
                  <button
                    onClick={() => handleExport('all')}
                    className="w-full px-3 py-2 text-left text-sm hover:bg-[var(--muted)] rounded-b-lg border-t"
                    style={{ borderColor: 'var(--border)' }}
                  >
                    📦 全部格式
                  </button>
                </motion.div>
              )}
            </AnimatePresence>
          </div>
          
          <button 
            onClick={() => setShowSettings(true)}
            className="w-full flex items-center gap-2 px-3 py-2 rounded-lg hover:bg-[var(--muted)]"
          >
            <Settings size={16} />
            <span>设置</span>
          </button>
        </div>
      </motion.div>
      
      {/* 模型设置弹窗 */}
      <ModelSettings isOpen={showSettings} onClose={() => setShowSettings(false)} />
    </>
  );
}
