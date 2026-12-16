/**
 * OpenNovel API 客户端
 * 封装所有后端 API 调用
 */

import { API_BASE } from '@/lib/apiBase';
import {
  HealthEnvelope,
  ProjectEnvelope,
  ProjectListEnvelope,
  validateResponse,
} from './schemas';

// ============== 认证辅助函数 ==============

export function getAuthToken(): string | null {
  if (typeof window === 'undefined') return null;
  return localStorage.getItem('token');
}

function setAuthToken(token: string): void {
  if (typeof window === 'undefined') return;
  localStorage.setItem('token', token);
}

function clearAuthToken(): void {
  if (typeof window === 'undefined') return;
  localStorage.removeItem('token');
  localStorage.removeItem('user');
}

function getCurrentUser(): Record<string, unknown> | null {
  if (typeof window === 'undefined') return null;
  const userStr = localStorage.getItem('user');
  return userStr ? JSON.parse(userStr) : null;
}

// ============== 类型定义 ==============

export interface Project {
  project_id: string;
  name: string;
  book_name?: string | null;  // 书名（作者视角，可能独立于项目名；后端可返回 null）
  genre: string;
  style: string;
  target_words: number;
  current_words: number;
  actual_words?: number;  // 实际章节字数（从章节文件计算）
  chapter_words: number;
  volume_count: number;
  status: string;
  created_at: string;
  volumes: Volume[];
  cover?: string | null;  // 封面引用（/projects/{id}/cover 或外部 URL；后端可返回 null）
  owner_id?: string | null;  // 项目归属用户 ID（后端可返回 null）
}

export interface Volume {
  id: string;
  number: number;
  name: string;
  chapters: Chapter[];
}

export interface Chapter {
  id: string;
  number: number;
  title: string;
  word_count: number;
  status: 'draft' | 'reviewing' | 'completed';
}

export interface Agent {
  id: string;
  name: string;
  role: string;
  description: string;
  color: string;
  icon: string;
  status: 'idle' | 'working' | 'completed' | 'error';
}

export interface Message {
  id: string;
  fromAgent: string;
  toAgent?: string;
  content: string;
  timestamp: Date;
  type: 'chat' | 'task' | 'notification';
}

export interface Foreshadow {
  id: string;
  description: string;
  planted_chapter: number;
  planted_context: string;
  importance: string;
  expected_chapter?: number;
  status: 'planted' | 'resolved' | 'abandoned';
  resolved_chapter?: number;
  resolved_context?: string;
}

export interface CharacterState {
  name: string;
  location: string;
  abilities: string[];
  development_stage: string;
  milestones: { chapter: number; event: string }[];
  relationships: Record<string, string>;
}

export interface WorkflowProgress {
  phase: string;
  leader: string;
  completed_phases: string[];
  is_confirmed: boolean;
  phase_history: PhaseHistory[];
}

export interface PhaseHistory {
  phase: string;
  started_at: string;
  completed_at?: string;
  confirmed: boolean;
  output_summary: string;
}

export interface BookNameCheckResult {
  is_unique: boolean;
  platforms_checked: string[];
  conflicts: { platform: string; url: string }[];
}

export interface ChapterWriteResult {
  success: boolean;
  content?: string;
  word_count: number;
  error?: string;
}

// ============== API 客户端 ==============

class ApiClient {
  private baseUrl: string;
  private token: string | null = null;

  constructor(baseUrl: string = API_BASE) {
    this.baseUrl = baseUrl;
    // 从 localStorage 读取 token
    if (typeof window !== 'undefined') {
      this.token = localStorage.getItem('token');
    }
  }

  /** 相对资源（如 /projects/x/cover）拼到后端基址；http(s) 开头原样返回 */
  resolveAsset(pathOrUrl?: string | null): string {
    if (!pathOrUrl) return '';
    if (/^https?:\/\//i.test(pathOrUrl)) return pathOrUrl;
    return `${this.baseUrl}${pathOrUrl.startsWith('/') ? pathOrUrl : '/' + pathOrUrl}`;
  }

  // 设置 token
  setToken(token: string | null) {
    this.token = token;
    if (typeof window !== 'undefined') {
      if (token) {
        localStorage.setItem('token', token);
      } else {
        localStorage.removeItem('token');
      }
    }
  }

  // 获取当前用户
  getCurrentUser() {
    if (typeof window !== 'undefined') {
      const userStr = localStorage.getItem('user');
      return userStr ? JSON.parse(userStr) : null;
    }
    return null;
  }

  // 登出
  logout() {
    this.token = null;
    if (typeof window !== 'undefined') {
      localStorage.removeItem('token');
      localStorage.removeItem('user');
    }
  }

  async request<T>(
    endpoint: string,
    options: RequestInit = {}
  ): Promise<T> {
    const url = `${this.baseUrl}${endpoint}`;
    
    const defaultHeaders: HeadersInit = {
      'Content-Type': 'application/json',
    };

    // 添加认证头
    if (this.token) {
      defaultHeaders['Authorization'] = `Bearer ${this.token}`;
    }

    const config: RequestInit = {
      ...options,
      headers: {
        ...defaultHeaders,
        ...options.headers,
      },
    };

    // v1.42.9：支持超时（默认不限制；长任务如意图执行/章节生成可显式传 timeout）
    let controller: AbortController | null = null;
    const t = (options as any)?.timeout;
    if (t && t > 0) {
      controller = new AbortController();
      const timer = setTimeout(() => controller!.abort(), t);
      config.signal = controller.signal;
      const onEnd = () => clearTimeout(timer);
      try {
        const response = await fetch(url, config);
        onEnd();
        if (!response.ok) {
          const error = await response.json().catch(() => ({ detail: 'Unknown error' }));
          if (response.status === 401 && !endpoint.startsWith('/auth/')) this._handleUnauthorized();
          throw this._apiError(error, response.status);
        }
        return response.json();
      } catch (e: any) {
        onEnd();
        if (e?.name === 'AbortError') throw new Error('请求超时（模型响应过慢，请重试或检查模型配置）');
        throw e;
      }
    }

    const response = await fetch(url, config);
    
    if (!response.ok) {
      const error = await response.json().catch(() => ({ detail: 'Unknown error' }));
      if (response.status === 401 && !endpoint.startsWith('/auth/')) this._handleUnauthorized();
      throw this._apiError(error, response.status);
    }

    return response.json();
  }

  /**
   * 后端 422 的 detail 是对象（{message, attempts, card_issues}），直接塞进 Error
   * 会变成 "[object Object]"，界面上看不到具体原因。这里转成可读 message，
   * 同时把原始 detail 挂在 err.detail 上，供调用方取 card_issues / ending_check。
   */
  private _apiError(error: any, status: number): Error {
    const detail = error?.detail;
    const text = typeof detail === 'string'
      ? detail
      : detail && typeof detail === 'object'
        ? (detail.message || JSON.stringify(detail))
        : `HTTP ${status}`;
    const err: any = new Error(text);
    err.detail = detail;
    err.status = status;
    return err;
  }

  /** 快捷 POST 方法 */
  async post<T>(endpoint: string, data?: unknown): Promise<T> {
    return this.request<T>(endpoint, {
      method: 'POST',
      body: JSON.stringify(data || {}),
    });
  }

  private _handleUnauthorized() {
    this.logout();
    if (typeof window !== 'undefined' && window.location.pathname !== '/login') {
      // 以前直接跳 /login：作者正在写章节时被静默踢出，回来还得自己找回原来的页面。
      // 现在带上来源路径和原因，登录后回到原处，登录页也能说明是会话过期而不是手滑。
      const from = window.location.pathname + window.location.search;
      window.location.href = `/login?reason=expired&redirect=${encodeURIComponent(from)}`;
    }
  }

  // ============== 基础 API ==============

  async healthCheck(): Promise<{ status: string; agents_loaded: number }> {
    return validateResponse(HealthEnvelope, await this.request('/health'));
  }

  // ============== 项目管理 ==============

  async createProject(data: {
    name?: string;
    genre: string;
    style: string;
    mode?: string;
    target_words?: number;
    chapter_words?: number;
    protagonist_name?: string;
    heroine_name?: string;
    project_idea?: string;
  }): Promise<{ success: boolean; project: Project; needs_book_name?: boolean }> {
    return validateResponse(ProjectEnvelope, await this.request('/projects', {
      method: 'POST',
      body: JSON.stringify(data),
    }));
  }

  // AI团队讨论书名
  async discussBookName(projectId: string, context: string, userIdea?: string): Promise<{
    success: boolean;
    suggestions: Array<{ name: string; reason: string; agent: string; perspective: string }>;
    final_recommendations: Array<{ name: string; reason: string; rank: number }>;
    discussion_log: string[];
  }> {
    return this.request(`/projects/${projectId}/discuss-book-name`, {
      method: 'POST',
      body: JSON.stringify({
        project_id: projectId,
        context,
        user_idea: userIdea,
      }),
    });
  }

  async listProjects(scope: 'active' | 'recycle' = 'active'): Promise<{ projects: Project[] }> {
    return validateResponse(
      ProjectListEnvelope,
      await this.request(`/projects${scope === 'recycle' ? '?scope=recycle' : ''}`)
    );
  }

  async getProject(projectId: string): Promise<{ project: Project }> {
    return validateResponse(ProjectEnvelope, await this.request(`/projects/${projectId}`));
  }

  async deleteProject(projectId: string): Promise<{ success: boolean; message: string }> {
    // 软删：移入回收站（保留 90 天）
    return this.request(`/projects/${projectId}`, {
      method: 'DELETE',
    });
  }

  async restoreProject(projectId: string): Promise<{ success: boolean; message: string }> {
    return this.request(`/projects/${projectId}/restore`, {
      method: 'POST',
    });
  }

  async permanentDeleteProject(projectId: string): Promise<{ success: boolean; message: string }> {
    return this.request(`/projects/${projectId}/permanent`, {
      method: 'DELETE',
    });
  }

  async updateProject(
    projectId: string,
    data: { name?: string; genre?: string; style?: string; target_words?: number; chapter_words?: number },
  ): Promise<{ success: boolean; project: Project }> {
    return this.request(`/projects/${projectId}`, {
      method: 'PATCH',
      body: JSON.stringify(data),
    });
  }

  async importProject(data: { project: Record<string, unknown>; idea?: string }): Promise<{
    success: boolean;
    project: Project;
    message?: string;
  }> {
    return this.request('/projects/import', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  // 零门槛体验：一键载入内置示例项目《长夜将明》，无需模型 Key
  async loadDemoProject(): Promise<{
    success: boolean;
    project: Project;
    reused?: boolean;
    files?: number;
    message?: string;
  }> {
    return this.request('/projects/demo/load', { method: 'POST' });
  }

  // v1.63：ZIP 整包导入（章节 / 设定库 / 角色 / 成书等目录结构 + project.json）
  async importProjectZip(file: File, name?: string, idea?: string): Promise<{
    success: boolean;
    project: Project;
    message?: string;
  }> {
    const fd = new FormData();
    fd.append('file', file);
    if (name) fd.append('name', name);
    if (idea) fd.append('idea', idea);
    // multipart 需浏览器自动生成 boundary，不能走默认 JSON header——独立 fetch
    const url = this.baseUrl + '/projects/import/zip';
    const headers: Record<string, string> = {};
    if (this.token) headers['Authorization'] = `Bearer ${this.token}`;
    const response = await fetch(url, { method: 'POST', body: fd, headers });
    if (!response.ok) {
      const error = await response.json().catch(() => ({ detail: 'HTTP ' + response.status }));
      throw new Error(error.detail || 'HTTP ' + response.status);
    }
    return response.json();
  }

  // v1.55：小说封面 —— 自动生成 / 修改（上传或 URL）
  async generateCover(projectId: string): Promise<{ ok: boolean; cover: string; source: string }> {
    return this.request(`/projects/${projectId}/cover/generate`, { method: 'POST' });
  }

  async setCoverUrl(projectId: string, url: string): Promise<{ ok: boolean; cover: string; source: string }> {
    return this.request(`/projects/${projectId}/cover`, {
      method: 'POST',
      body: JSON.stringify({ url }),
    });
  }

  async uploadCover(projectId: string, file: File): Promise<{ ok: boolean; cover: string; source: string }> {
    const fd = new FormData();
    fd.append('file', file);
    const url = this.baseUrl + `/projects/${projectId}/cover`;
    const headers: Record<string, string> = {};
    if (this.token) headers['Authorization'] = `Bearer ${this.token}`;
    const response = await fetch(url, { method: 'POST', body: fd, headers });
    if (!response.ok) {
      const error = await response.json().catch(() => ({ detail: 'HTTP ' + response.status }));
      throw new Error(error.detail || 'HTTP ' + response.status);
    }
    return response.json();
  }

  async getProjectProgress(projectId: string): Promise<{
    project_progress: { words: number; chapters: number; percentage: number };
    workflow_progress: WorkflowProgress;
  }> {
    return this.request(`/projects/${projectId}/progress`);
  }

  // ============== 书名管理 ==============

  async checkBookName(bookName: string): Promise<BookNameCheckResult> {
    return this.request('/book-name/check', {
      method: 'POST',
      body: JSON.stringify({ book_name: bookName }),
    });
  }

  async confirmBookName(
    projectId: string,
    bookName: string,
    platformNames?: Record<string, string>
  ): Promise<{ success: boolean; book_name: string }> {
    return this.request(`/projects/${projectId}/book-name`, {
      method: 'POST',
      body: JSON.stringify({
        project_id: projectId,
        book_name: bookName,
        platform_names: platformNames,
      }),
    });
  }

  async confirmNames(
    projectId: string,
    protagonistName: string,
    heroineName: string
  ): Promise<{ success: boolean; protagonist: string; heroine: string }> {
    return this.request(`/projects/${projectId}/names`, {
      method: 'POST',
      body: JSON.stringify({
        project_id: projectId,
        protagonist_name: protagonistName,
        heroine_name: heroineName,
      }),
    });
  }

  // ============== 世界观构建 ==============

  async buildWorld(
    projectId: string,
    data: { era?: string; setting?: string; special_notes?: string }
  ): Promise<{ success: boolean; content?: string; error?: string }> {
    return this.request(`/projects/${projectId}/world-building`, {
      method: 'POST',
      body: JSON.stringify({ project_id: projectId, ...data }),
    });
  }

  // ============== 设定档案（各阶段生成内容查看） ==============

  async getMaterials(projectId: string): Promise<{
    success: boolean;
    worldview?: string | null;
    outline?: string | null;
    characters?: Array<{ name: string; content: string }>;
  }> {
    return this.request(`/projects/${projectId}/setting-archive`, { method: 'GET' });
  }

  async updateSettingArchive(
    projectId: string,
    data: { kind: 'worldview' | 'outline' | 'character'; content: string }
  ): Promise<{ success: boolean; kind?: string; file?: string; word_count?: number }> {
    return this.request(`/projects/${projectId}/setting-archive`, {
      method: 'PUT',
      body: JSON.stringify(data),
    });
  }

  // ============== 角色设计 ==============

  async designCharacter(
    projectId: string,
    data: {
      character_type: string;
      name?: string;
      basic_info?: Record<string, unknown>;
    }
  ): Promise<{ success: boolean; content?: string; error?: string }> {
    return this.request(`/projects/${projectId}/character`, {
      method: 'POST',
      body: JSON.stringify({ project_id: projectId, ...data }),
    });
  }

  // ============== 大纲规划 ==============

  async createOutline(
    projectId: string,
    data: { volume_count?: number; volume_theme?: string }
  ): Promise<{ success: boolean; content?: string; error?: string }> {
    return this.request(`/projects/${projectId}/outline`, {
      method: 'POST',
      body: JSON.stringify({ project_id: projectId, ...data }),
    });
  }

  // ============== 章节撰写 ==============

  async writeChapter(
    projectId: string,
    data: {
      volume: number;
      chapter: number;
      outline?: string;
      character_info?: string;
      world_info?: string;
    }
  ): Promise<ChapterWriteResult> {
    return this.request(`/projects/${projectId}/chapters`, {
      method: 'POST',
      body: JSON.stringify({ project_id: projectId, ...data }),
    });
  }

  // 批量写作所有剩余章节
  async batchWriteChapters(
    projectId: string,
    data?: { start_volume?: number; start_chapter?: number }
  ): Promise<{
    success: boolean;
    written_count: number;
    total_words: number;
    total_planned: number;
    errors?: string[];
    message: string;
  }> {
    return this.request(`/projects/${projectId}/chapters/batch`, {
      method: 'POST',
      body: JSON.stringify(data || {}),
    });
  }

  // ============== 审核 ==============

  async reviewContent(
    projectId: string,
    data: {
      volume: number;
      chapter: number;
      review_type: 'character' | 'plot' | 'worldview' | 'text';
    }
  ): Promise<{ success: boolean; review?: string; error?: string }> {
    return this.request(`/projects/${projectId}/review`, {
      method: 'POST',
      body: JSON.stringify({ project_id: projectId, ...data }),
    });
  }

  // ============== 工作流 ==============

  async getCurrentPhase(): Promise<WorkflowProgress> {
    return this.request('/workflow/phase');
  }

  async confirmPhase(
    projectId: string,
    phase: string,
    confirmed: boolean,
    feedback?: string
  ): Promise<{
    success: boolean;
    confirmed: boolean;
    current_phase: string;
    feedback?: string;
  }> {
    return this.request('/workflow/phase/confirm', {
      method: 'POST',
      body: JSON.stringify({
        project_id: projectId,
        phase,
        confirmed,
        feedback,
      }),
    });
  }

  // ============== 伏笔管理 ==============

  async listForeshadows(projectId: string): Promise<{
    foreshadows: Foreshadow[];
    statistics: { planted: number; resolved: number; pending: number };
  }> {
    return this.request(`/projects/${projectId}/foreshadows`);
  }

  async createForeshadow(
    projectId: string,
    data: {
      description: string;
      planted_chapter: number;
      planted_context?: string;
      importance?: string;
      expected_chapter?: number;
    }
  ): Promise<{ success: boolean; foreshadow: Foreshadow }> {
    return this.request(`/projects/${projectId}/foreshadows`, {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async resolveForeshadow(
    projectId: string,
    foreshadowId: string,
    resolvedChapter: number,
    resolvedContext?: string
  ): Promise<{ success: boolean; foreshadow: Foreshadow }> {
    return this.request(`/projects/${projectId}/foreshadows/resolve`, {
      method: 'POST',
      body: JSON.stringify({
        foreshadow_id: foreshadowId,
        resolved_chapter: resolvedChapter,
        resolved_context: resolvedContext,
      }),
    });
  }

  // ============== 角色状态 ==============

  async listCharacters(projectId: string): Promise<{ characters: CharacterState[] }> {
    return this.request(`/projects/${projectId}/characters`);
  }

  async initCharacter(
    projectId: string,
    name: string
  ): Promise<{ success: boolean; character: CharacterState }> {
    return this.request(`/projects/${projectId}/characters`, {
      method: 'POST',
      body: JSON.stringify({ name }),
    });
  }

  // ============== 追踪日志 ==============

  async listLogs(projectId: string): Promise<{
    logs: Array<{
      id: string;
      phase: string;
      action: string;
      chapter: string;
      word_count: number;
      created_at: string;
    }>;
    statistics: Record<string, unknown>;
  }> {
    return this.request(`/projects/${projectId}/logs`);
  }

  // ============== 导出 ==============

  async exportBook(
    projectId: string,
    format: 'markdown' | 'txt' | 'epub' | 'pdf' | 'all' = 'all'
  ): Promise<{ success: boolean; files: Record<string, string>; error?: string }> {
    return this.request(`/projects/${projectId}/export`, {
      method: 'POST',
      body: JSON.stringify({ format }),
    });
  }

  async getExportFormats(projectId: string): Promise<{
    formats: Array<{
      id: string;
      name: string;
      extension: string;
      description: string;
    }>;
  }> {
    return this.request(`/projects/${projectId}/export/formats`);
  }

  // ============== 追踪状态 ==============

  async getTrackingStatus(projectId: string): Promise<{
    project_id: string;
    foreshadows: { planted: number; resolved: number; pending: number };
    characters: number;
    logs: number;
  }> {
    return this.request(`/projects/${projectId}/tracking/status`);
  }

  // ============== 意图识别 ==============

  async recognizeIntent(data: {
    user_input: string;
    project_id?: string;
    current_phase?: string;
    has_chapters?: boolean;
  }): Promise<{
    success: boolean;
    intent: string;
    action: string;
    params: Record<string, unknown>;
    reply: string;
    need_frontend_action?: boolean;
    confidence: number;
    error?: string;
  }> {
    return this.request('/intent/recognize', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async executeIntent(data: {
    project_id?: string;
    intent: Record<string, unknown>;
    confirmed?: boolean;  // v1.62：确认卡片同意后二次执行（跳过确认层）
  }): Promise<{
    success: boolean;
    action: string;
    skill_used?: string | null;
    result_text: string;
    chapter_ref?: string;
    task_id?: string;
    book_id?: string;
    detail?: string;
    error?: string;
    policy?: 'auto' | 'confirm' | 'block';
    level?: 'auto' | 'balanced' | 'confirm';
    capability?: string;
    preview?: string;
    requires_confirmation?: boolean;
  }> {
    return this.request('/intent/execute', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  // v1.62：对话自动调用三档（A 完全自动 / B 敏感才确认（默认）/ C 全部确认）
  async getAgentPolicy(): Promise<{ success: boolean; policy: 'auto' | 'balanced' | 'confirm'; label?: string }> {
    return this.request('/agent/policy', { method: 'GET' });
  }

  async saveAgentPolicy(policy: 'auto' | 'balanced' | 'confirm'): Promise<{ success: boolean; policy: string }> {
    return this.request('/agent/policy', { method: 'PUT', body: JSON.stringify({ policy }) });
  }

  // ============== 章节标题修复 ==============

  async fixChapterTitles(
    projectId: string,
    options?: { maxChapters?: number; force?: boolean }
  ): Promise<{
    success: boolean;
    fixed: number;
    errors: string[];
    message: string;
  }> {
    return this.request(`/projects/${projectId}/chapters/fix-titles`, {
      method: 'POST',
      body: JSON.stringify({
        max_chapters: options?.maxChapters || 0,
        force: options?.force || false,
      }),
    });
  }

  // ============== 章节标题重命名 ==============

  async renameChapterTitle(
    projectId: string,
    volume: number,
    chapter: number,
    newTitle: string
  ): Promise<{
    success: boolean;
    volume: number;
    chapter: number;
    old_title: string;
    new_title: string;
    message: string;
  }> {
    return this.request(`/projects/${projectId}/chapters/${volume}/${chapter}/title`, {
      method: 'PUT',
      body: JSON.stringify({ new_title: newTitle }),
    });
  }

  // ============== 检查主角名字 ==============

  async checkProtagonistName(projectId: string): Promise<{
    success: boolean;
    correct_protagonist: string;
    issues: Array<{
      volume: number;
      chapter: number;
      wrong_name: string;
      correct_name: string;
      line: number;
      context: string;
    }>;
    issue_count: number;
    message: string;
  }> {
    return this.request(`/projects/${projectId}/check-protagonist`);
  }

  // ============== 章节结构修复 ==============

  async fixChapterStructure(
    projectId: string
  ): Promise<{
    success: boolean;
    fixed: number;
    errors: string[];
    message: string;
  }> {
    return this.request(`/projects/${projectId}/chapters/fix-structure`, {
      method: 'POST',
    });
  }

  // ============== 章节列表 ==============

  async listChapters(projectId: string): Promise<{
    success: boolean;
    chapters: Array<{
      volume: number;
      chapter: number;
      title: string;
      word_count: number;
      file_path: string;
      created_at: number;
      modified_at: number;
      has_title?: boolean;
    }>;
    total_words: number;
    missing_title_chapters: Array<{
      volume: number;
      chapter: number;
      file_path: string;
      suggestion: string;
    }>;
  }> {
    return this.request(`/projects/${projectId}/chapters`);
  }

  // ============== 审核历史 ==============

  async getReviewHistory(projectId: string): Promise<{
    reviews: Array<{
      volume: number;
      chapter: number;
      score: number;
      issues: string[];
      content: string;
    }>;
  }> {
    return this.request(`/projects/${projectId}/review/history`);
  }

  // ============== 资源状态 ==============

  async getProjectResources(projectId: string): Promise<{
    hasCharacters: boolean;
    hasWorldview: boolean;
    hasOutline: boolean;
    hasChapters: boolean;
    hasReviews: boolean;
    characterCount: number;
    outlineChapters: number;
    chapterCount: number;
    reviewCount: number;
    reviewedChapters: Array<{ volume: number; chapter: number }>;
  }> {
    return this.request(`/projects/${projectId}/resources`);
  }

  // ============== 章节对话 ==============

  async chapterChat(
    projectId: string,
    data: { chapter_id: string; message: string; model?: string; abilities?: string[]; context?: string; scope?: 'project' | 'all' }
  ): Promise<{ response?: string; annotations?: Array<{ id: string; type: string; start: number; end: number; content: string }>; error?: string }> {
    return this.request(`/projects/${projectId}/chapter-chat`, {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  /**
   * SSE 流式响应解析器
   *
   * 读取后端 text/event-stream，按空行分隔事件，逐行解析 data: JSON。
   * 以异步生成器方式产出事件对象，调用方可用 for-await 消费。
   */
  private async *streamSSE(
    endpoint: string,
    body: unknown,
    signal?: AbortSignal
  ): AsyncGenerator<Record<string, unknown>> {
    const url = `${this.baseUrl}${endpoint}`;
    const headers: Record<string, string> = {
      'Content-Type': 'application/json',
    };
    if (this.token) {
      headers['Authorization'] = `Bearer ${this.token}`;
    }

    const response = await fetch(url, {
      method: 'POST',
      headers,
      body: JSON.stringify(body),
      signal,
    });

    if (!response.ok || !response.body) {
      const error = await response.json().catch(() => ({ detail: `HTTP ${response.status}` }));
      throw new Error(error.detail || `HTTP ${response.status}`);
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = '';

    try {
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true }).replace(/\r\n/g, '\n');

        let separator: number;
        while ((separator = buffer.indexOf('\n\n')) !== -1) {
          const rawEvent = buffer.slice(0, separator);
          buffer = buffer.slice(separator + 2);

          for (const line of rawEvent.split('\n')) {
            if (!line.startsWith('data:')) continue;
            const payload = line.slice(5).trim();
            if (!payload) continue;
            try {
              yield JSON.parse(payload);
            } catch {
              // 忽略心跳/无法解析的行
            }
          }
        }
      }
    } finally {
      reader.releaseLock();
    }
  }

  /**
   * 章节对话（SSE 流式）
   *
   * @param onDelta 每收到增量文本时回调：(本次增量, 累计全文)
   * @param onModel 后端返回实际使用模型时回调
   *
   * 流式失败时由调用方降级到 chapterChat 非流式接口。
   */
  async chapterChatStream(
    projectId: string,
    data: { chapter_id: string; message: string; model?: string; abilities?: string[]; context?: string; scope?: 'project' | 'all' },
    handlers: {
      onDelta?: (delta: string, full: string) => void;
      onModel?: (model: string) => void;
      onStart?: (data: { chapter_id: string; injected?: string }) => void;
      signal?: AbortSignal;
    } = {}
  ): Promise<{
    response: string;
    annotations: Array<{ id: string; type: string; start: number; end: number; content: string }>;
    chapter_id: string;
    injected?: string;
  }> {
    let full = '';
    let annotations: Array<{ id: string; type: string; start: number; end: number; content: string }> = [];
    let chapterId = data.chapter_id;
    let injected: string | undefined;

    for await (const event of this.streamSSE(
      `/projects/${projectId}/chapter-chat/stream`,
      data,
      handlers.signal
    )) {
      const type = event.type as string;
      if (type === 'start') {
        chapterId = (event.chapter_id as string) || chapterId;
        injected = (event.injected as string) || undefined;
        handlers.onStart?.({ chapter_id: chapterId, injected });
      } else if (type === 'delta') {
        const chunk = (event.content as string) || '';
        full += chunk;
        handlers.onDelta?.(chunk, full);
      } else if (type === 'model') {
        handlers.onModel?.((event.model as string) || '');
      } else if (type === 'done') {
        full = (event.response as string) || full;
        annotations =
          (event.annotations as typeof annotations) || [];
        chapterId = (event.chapter_id as string) || chapterId;
      } else if (type === 'error') {
        throw new Error((event.error as string) || '流式响应错误');
      }
    }

    return { response: full, annotations, chapter_id: chapterId, injected };
  }

  async chapterApply(
    projectId: string,
    data: { chapter_id: string; suggestion: string; original_text: string }
  ): Promise<{ success: boolean }> {
    return this.request(`/projects/${projectId}/chapter-apply`, {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async rewriteChapter(
    projectId: string,
    volume: number,
    chapter: number,
    content: string,
    reason?: string
  ): Promise<{ success: boolean; message: string; chapter_id: string; word_count: number }> {
    return this.request(`/projects/${projectId}/chapters/${volume}/${chapter}/rewrite`, {
      method: 'POST',
      body: JSON.stringify({ content, reason }),
    });
  }

  /** v1.42.5：定时任务执行结果推送到对话流（对话页「定时任务产出」区块） */
  async dialogFeed(
    projectId?: string
  ): Promise<Array<{
    id: string;
    schedule_id: string;
    project_id: string | null;
    title: string;
    action: string;
    phase: string;
    chapter_ref: string | null;
    preview: string;
    note: string;
    at: string;
  }>> {
    const q = projectId ? `?project_id=${encodeURIComponent(projectId)}` : '';
    return this.request(`/dialog-feed${q}`);
  }

  // ============== 媒体生成（Agnes 图像 / 视频） ==============

  /** Agnes 图像生成（同步）。多图合成(≥2 输入图)后端会自动切 2.1-flash。 */
  async generateImage(
    projectId: string,
    data: {
      prompt: string;
      size?: string;
      ratio?: string;
      image?: string[];
      return_base64?: boolean;
      response_format?: string;
      model?: string;
    }
  ): Promise<{
    success: boolean;
    url: string | null;
    b64_json: string | null;
    revised_prompt?: string | null;
    model: string;
  }> {
    return this.request(`/projects/${projectId}/generate-image`, {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  /** 创建 Agnes 视频任务（异步）。返回 video_id + 轮询路径 poll_path。 */
  async createVideo(
    projectId: string,
    data: {
      prompt: string;
      mode?: 'text' | 'keyframe' | 'reference';
      seconds?: string;
      aspect_ratio?: string;
      seed?: number;
      first_frame?: string;
      last_frame?: string;
      images?: string[];
      audios?: string[];
    }
  ): Promise<{
    success: boolean;
    video_id: string | null;
    task: unknown;
    model: string;
    poll_path?: string;
  }> {
    return this.request(`/projects/${projectId}/generate-video`, {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  /** 查询 Agnes 视频任务状态；status=completed 时返回 video_url。 */
  async getVideoStatus(
    projectId: string,
    videoId: string
  ): Promise<{
    success: boolean;
    video_id: string;
    status?: string | null;
    video_url?: string | null;
    error?: unknown;
    raw?: unknown;
  }> {
    return this.request(`/projects/${projectId}/video-status/${videoId}`);
  }

  // ============== 章节审核 ==============

  async chapterReview(
    projectId: string,
    data: { volume: number; chapter: number; review_type?: string; force?: boolean }
  ): Promise<{ success: boolean; score?: number; issues?: Array<{ id?: string; type: string; category: string; location: string; original: string; suggested: string; reason: string; applyable?: boolean }>; summary?: string; cached?: boolean; review_time?: string; error?: string }> {
    return this.request(`/projects/${projectId}/chapter-review`, {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async chapterFix(
    projectId: string,
    data: { volume: number; chapter: number; fixes: Array<{ id: string; action: 'apply' | 'ignore'; original?: string; suggested?: string }> }
  ): Promise<{ success: boolean }> {
    return this.request(`/projects/${projectId}/chapter-fix`, {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  // ============== 章节修改 ==============

  async modifyChapter(
    projectId: string,
    data: { volume: number; chapter: number; modify_instruction: string }
  ): Promise<{ success: boolean; content?: string; word_count?: number; error?: string }> {
    return this.request(`/projects/${projectId}/chapters/${data.volume}/${data.chapter}/modify`, {
      method: 'PUT',
      body: JSON.stringify({ project_id: projectId, volume: data.volume, chapter: data.chapter, modify_instruction: data.modify_instruction }),
    });
  }

  // ============== 写作辅助（续写 / 润色） ==============

  async chapterAssist(
    projectId: string,
    data: { volume: number; chapter: number; mode: 'continue' | 'polish'; target_text?: string; anchor?: string; instruction?: string }
  ): Promise<{ success: boolean; mode?: string; text?: string; word_count?: number; saved?: boolean; saved_to?: string; error?: string }> {
    return this.request(`/projects/${projectId}/chapters/${data.volume}/${data.chapter}/assist`, {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async chapterAssistRecords(projectId: string, volume: number, chapter: number): Promise<{ success: boolean; records?: any[] }> {
    return this.request(`/projects/${projectId}/chapters/${volume}/${chapter}/assist-records`);
  }

  // ============== 灵感与金句 ==============

  async generateIdeas(count: number = 5, genre?: string): Promise<{ success: boolean; ideas?: string[]; market_trends?: string[]; source?: string; error?: string }> {
    return this.request('/generate-ideas', {
      method: 'POST',
      body: JSON.stringify({ count, genre: genre || '' }),
    });
  }

  async listQuotes(projectId: string): Promise<{ success: boolean; quotes?: any[]; error?: string }> {
    return this.request(`/projects/${projectId}/quotes`);
  }

  async addQuote(projectId: string, text: string, source?: string, note?: string): Promise<{ success: boolean; quote?: any; count?: number; error?: string }> {
    return this.request(`/projects/${projectId}/quotes`, {
      method: 'POST',
      body: JSON.stringify({ text, source: source || '', note: note || '' }),
    });
  }

  async deleteQuote(projectId: string, quoteId: string): Promise<{ success: boolean; count?: number; error?: string }> {
    return this.request(`/projects/${projectId}/quotes/${quoteId}`, { method: 'DELETE' });
  }

  // ============== 聊天持久化 ==============

  async getChats(projectId: string, channel: 'chapter' | 'team' = 'chapter'): Promise<{ success: boolean; messages?: any[]; error?: string }> {
    return this.request(`/projects/${projectId}/chats?channel=${channel}`);
  }

  async saveChats(projectId: string, channel: 'chapter' | 'team', messages: any[]): Promise<{ success: boolean; count?: number; error?: string }> {
    return this.request(`/projects/${projectId}/chats`, {
      method: 'POST',
      body: JSON.stringify({ channel, messages }),
    });
  }

  // ============== 创作数据看板 ==============

  async getDashboard(projectId: string): Promise<{ success: boolean; total_words?: number; total_chapters?: number; total_quotes?: number; chapters?: any[]; calendar?: any[]; error?: string }> {
    return this.request(`/projects/${projectId}/dashboard`);
  }

  // ============== 模型配置 ==============

  async getModelConfig(): Promise<{ success: boolean; credentials?: any[]; role_mapping?: Record<string, string>; available_models?: string[]; error?: string }> {
    return this.request('/config/models');
  }

  async updateModelConfig(credentials: any[], roleMapping: Record<string, string>): Promise<{ success: boolean; message?: string; error?: string }> {
    return this.request('/config/models', {
      method: 'POST',
      body: JSON.stringify({ credentials, role_mapping: roleMapping }),
    });
  }

  async testModelConfig(payload: { provider: string; model_name: string; base_url: string; api_key: string }): Promise<{ success: boolean; message?: string; status?: number }> {
    return this.request('/config/models/test', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  }

  async fetchAvailableModels(payload: { provider: string; base_url: string; api_key: string }): Promise<{ success: boolean; models?: string[]; total?: number; message?: string }> {
    return this.request('/config/models/available', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  }

  async setAgentModel(agentName: string, modelName: string): Promise<{ success: boolean; agent?: string; model?: string; error?: string }> {
    return this.request(`/config/agents/${encodeURIComponent(agentName)}/model?model_name=${encodeURIComponent(modelName)}`, { method: 'POST' });
  }

  // ============== 版本管理 ==============

  async listVersions(
    projectId: string,
    volume: number,
    chapter: number
  ): Promise<{ versions: Array<Record<string, unknown>>; current_version?: string }> {
    return this.request(`/projects/${projectId}/chapters/${volume}/${chapter}/versions`);
  }

  async getVersionContent(
    projectId: string,
    volume: number,
    chapter: number,
    versionId: string
  ): Promise<{ content?: string }> {
    return this.request(`/projects/${projectId}/chapters/${volume}/${chapter}/versions/${versionId}`);
  }

  async createVersion(
    projectId: string,
    volume: number,
    chapter: number,
    data: { action: string; description: string; creator_type: 'user' | 'ai' | 'system' }
  ): Promise<{ version?: string }> {
    return this.request(`/projects/${projectId}/chapters/${volume}/${chapter}/versions`, {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async restoreVersion(
    projectId: string,
    volume: number,
    chapter: number,
    versionId: string
  ): Promise<{ success: boolean }> {
    return this.request(`/projects/${projectId}/chapters/${volume}/${chapter}/versions/restore`, {
      method: 'POST',
      body: JSON.stringify({ version_id: versionId }),
    });
  }

  async rollbackVersion(
    projectId: string,
    volume: number,
    chapter: number,
    targetVersion: string,
    createBackup: boolean = true
  ): Promise<{ success: boolean; new_version?: string; message?: string }> {
    return this.request(`/projects/${projectId}/chapters/${volume}/${chapter}/versions/rollback`, {
      method: 'POST',
      body: JSON.stringify({ target_version: targetVersion, create_backup: createBackup }),
    });
  }

  async compareVersions(
    projectId: string,
    volume: number,
    chapter: number,
    fromVersion: string,
    toVersion: string
  ): Promise<{ stats?: Record<string, unknown>; diff?: Array<Record<string, unknown>> }> {
    return this.request(`/projects/${projectId}/chapters/${volume}/${chapter}/versions/compare?from=${fromVersion}&to=${toVersion}`);
  }

  async listProjectVersions(
    projectId: string
  ): Promise<{
    success: boolean;
    project_id: string;
    total_chapters: number;
    total_versions: number;
    total_words: number;
    chapters: Array<{
      volume: number;
      chapter: number;
      title: string;
      current_word_count: number;
      total_versions: number;
      versions: Array<{
        version_id: string;
        created_at: string;
        word_count: number;
        is_backup?: boolean;
      }>;
    }>;
  }> {
    return this.request(`/projects/${projectId}/versions`);
  }

  // ============== 章节日志 ==============

  async listChapterLogs(
    projectId: string,
    volume: number,
    chapter: number
  ): Promise<{ logs: Array<Record<string, unknown>> }> {
    return this.request(`/projects/${projectId}/chapters/${volume}/${chapter}/logs`);
  }

  async listProjectLogs(projectId: string): Promise<{ logs: Array<Record<string, unknown>> }> {
    return this.request(`/projects/${projectId}/logs`);
  }

  // ============== 章节元数据 ==============

  async getChapterMetadata(
    projectId: string,
    volume: number,
    chapter: number
  ): Promise<Record<string, unknown>> {
    return this.request(`/projects/${projectId}/chapters/${volume}/${chapter}/metadata`);
  }

  // 手动保存章节内容（编辑器保存）
  async saveChapterContent(
    projectId: string,
    data: { volume: number; chapter: number; content: string }
  ): Promise<{ success: boolean; word_count?: number; unchanged?: boolean; message?: string; error?: string }> {
    return this.request(`/projects/${projectId}/chapters/${data.volume}/${data.chapter}/content`, {
      method: 'PUT',
      body: JSON.stringify({ content: data.content }),
    });
  }

  // ============== 用户偏好 ==============

  async getUserPreferences(): Promise<Record<string, unknown>> {
    return this.request('/users/me/preferences');
  }

  async updateUserPreferences(data: Record<string, unknown>): Promise<{ success: boolean }> {
    return this.request('/users/me/preferences', {
      method: 'PUT',
      body: JSON.stringify(data),
    });
  }

  // ============== 对话历史 ==============

  async listConversationHistory(
    projectId: string,
    page: number = 1,
    pageSize: number = 50
  ): Promise<{ messages: Array<Record<string, unknown>>; total: number }> {
    return this.request(`/projects/${projectId}/conversation-history?page=${page}&page_size=${pageSize}`);
  }

  async saveConversationMessage(
    projectId: string,
    data: { role: string; content: string; chapter_id?: string }
  ): Promise<{ success: boolean }> {
    return this.request(`/projects/${projectId}/conversation-history`, {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  // ============== 团队记忆 ==============

  async getTeamMemory(projectId: string): Promise<{ memories: Array<Record<string, unknown>> }> {
    return this.request(`/projects/${projectId}/team-memory`);
  }

  async addTeamMemory(projectId: string, data: { content: string; tags?: string[] }): Promise<{ success: boolean; id?: string }> {
    return this.request(`/projects/${projectId}/team-memory`, {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  // ============== 真相快照 ==============

  async createSnapshot(projectId: string, chapter: number, volume: number = 1): Promise<{
    success: boolean;
    file: string;
  }> {
    return this.request(`/projects/${projectId}/truth/snapshots`, {
      method: 'POST',
      body: JSON.stringify({ chapter, volume }),
    });
  }

  async listSnapshots(projectId: string): Promise<{
    snapshots: Array<{
      volume: number;
      chapter: number;
      file: string;
      created_at: string;
    }>;
  }> {
    return this.request(`/projects/${projectId}/truth/snapshots`);
  }

  async getSnapshot(projectId: string, volume: number, chapter: number): Promise<{
    snapshot: Record<string, unknown>;
  }> {
    return this.request(`/projects/${projectId}/truth/snapshots/${volume}/${chapter}`);
  }

  async restoreSnapshot(projectId: string, chapter: number, volume: number = 1): Promise<{
    success: boolean;
  }> {
    return this.request(`/projects/${projectId}/truth/snapshots/restore`, {
      method: 'POST',
      body: JSON.stringify({ chapter, volume }),
    });
  }

  // ============== 任务中心（PRD 21.3 / v1.9-v1.11） ==============

  async createTask(data: {
    project_id: string;
    title: string;
    phase: string;
    brief?: string;
    assign_type?: '伙伴' | '小队';
    assign_to?: string;
    model?: string;
    tier?: string;
    due_at?: string;
    schedule_id?: string;
  }): Promise<any> {
    return this.request('/tasks', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async listTasks(projectId: string): Promise<any[]> {
    return this.request(`/projects/${projectId}/tasks`);
  }

  async updateTask(taskId: string, data: Record<string, unknown>): Promise<any> {
    return this.request(`/tasks/${taskId}`, {
      method: 'PATCH',
      body: JSON.stringify(data),
    });
  }

  async reassignTask(taskId: string, assignType: '伙伴' | '小队', assignTo?: string): Promise<any> {
    return this.request(`/tasks/${taskId}/assign?assign_type=${encodeURIComponent(assignType)}&assign_to=${encodeURIComponent(assignTo || '')}`);
  }

  // 手工任务立即执行：之前新建的任务只有「排队」，没有任何执行入口
  async runTask(taskId: string): Promise<any> {
    return this.request(`/tasks/${taskId}/run`, { method: 'POST' });
  }

  async deleteTask(taskId: string): Promise<{ ok: boolean }> {
    return this.request(`/tasks/${taskId}`, { method: 'DELETE' });
  }

  async listPartners(): Promise<Record<string, any>> {
    return this.request('/partners');
  }

  async createPartner(name: string, role: string, model?: string, tier?: string): Promise<any> {
    const params = new URLSearchParams({ name, role });
    if (model) params.set('model', model);
    if (tier) params.set('tier', tier);
    return this.request(`/partners?${params.toString()}`, { method: 'POST' });
  }

  async deletePartner(name: string): Promise<{ ok: boolean }> {
    return this.request(`/partners/${encodeURIComponent(name)}`, { method: 'DELETE' });
  }

  async updatePartner(name: string, model?: string, tier?: string): Promise<any> {
    const params = new URLSearchParams();
    if (model) params.set('model', model);
    if (tier) params.set('tier', tier);
    return this.request(`/partners/${encodeURIComponent(name)}?${params.toString()}`, { method: 'PATCH' });
  }

  async listSquads(): Promise<Record<string, any>> {
    return this.request('/squads');
  }

  async createSquad(name: string, captain: string, members: string[]): Promise<any> {
    return this.request(`/squads?name=${encodeURIComponent(name)}&captain=${encodeURIComponent(captain)}&members=${encodeURIComponent(members.join(','))}`, {
      method: 'POST',
    });
  }

  async patchSquad(name: string, patch: { captain?: string; members?: string[]; org?: string[] }): Promise<any> {
    const params = new URLSearchParams();
    if (patch.captain) params.set('captain', patch.captain);
    if (patch.members) params.set('members', patch.members.join(','));
    if (patch.org) params.set('org', patch.org.join(','));
    return this.request(`/squads/${encodeURIComponent(name)}?${params.toString()}`, { method: 'PATCH' });
  }

  async deleteSquad(name: string): Promise<{ ok: boolean }> {
    return this.request(`/squads/${encodeURIComponent(name)}`, { method: 'DELETE' });
  }

  // ============== 平台能力注册（PRD 21.4 / v1.10） ==============

  async marketAbilities(type?: string, q?: string): Promise<any[]> {
    const params = new URLSearchParams();
    if (type) params.set('type', type);
    if (q) params.set('q', q);
    return this.request(`/abilities/market?${params.toString()}`);
  }

  async listInstalledAbilities(): Promise<{ skill: any[]; plugin: any[]; mcp: any[] }> {
    return this.request('/abilities');
  }

  async addAbility(data: { name: string; type: 'skill' | 'plugin' | 'mcp'; description?: string; source?: string; runtime?: string }): Promise<any> {
    return this.request('/abilities', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async installAbility(abilityId: string): Promise<any> {
    return this.request(`/abilities/${abilityId}/install`, { method: 'POST' });
  }

  async enableAbility(abilityId: string, enabled: boolean): Promise<any> {
    return this.request(`/abilities/${abilityId}/enable?enabled=${enabled}`, { method: 'POST' });
  }

  async configureAbility(abilityId: string, data: Record<string, unknown>): Promise<any> {
    return this.request(`/abilities/${abilityId}`, {
      method: 'PATCH',
      body: JSON.stringify(data),
    });
  }

  async uninstallAbility(abilityId: string): Promise<{ ok: boolean }> {
    return this.request(`/abilities/${abilityId}`, { method: 'DELETE' });
  }

  // ============== 发布与市场（PRD 21.5 / v1.10） ==============

  async publishBook(data: { project_id: string; title: string; author: string; genre?: string; tags?: string[]; intro?: string; cover?: string }): Promise<any> {
    return this.request('/publish/books', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async takeDownBook(bookId: string): Promise<any> {
    return this.request(`/publish/books/${bookId}/down`, { method: 'POST' });
  }

  async relistBook(bookId: string): Promise<any> {
    return this.request(`/publish/books/${bookId}/relist`, { method: 'POST' });
  }

  async updateBook(bookId: string, data: { title?: string; intro?: string; tags?: string[]; genre?: string }): Promise<any> {
    return this.request(`/publish/books/${bookId}`, {
      method: 'PUT',
      body: JSON.stringify(data),
    });
  }

  async withdrawChapter(bookId: string, vol: number, ch: number): Promise<any> {
    return this.request(`/publish/chapters/${bookId}/${vol}/${ch}/withdraw`, { method: 'POST' });
  }

  async reissueChapter(bookId: string, vol: number, ch: number): Promise<any> {
    return this.request(`/publish/chapters/${bookId}/${vol}/${ch}/reissue`, { method: 'POST' });
  }

  // 已发布章节改稿后重新提交：manual 模式下旧快照继续对外可见
  async resubmitChapter(bookId: string, vol: number, ch: number, data: { title?: string; content?: string } = {}): Promise<any> {
    return this.request(`/publish/chapters/${bookId}/${vol}/${ch}/resubmit`, {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  // 字数由服务端按章节正文计算，前端不再传 word_count
  async publishChapter(bookId: string, vol: number, ch: number, data: { title?: string; content?: string }): Promise<any> {
    return this.request(`/publish/chapters/${bookId}/${vol}/${ch}/publish`, {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  // 发布前预检：内容审核命中直接 blocking；未审校等只进 warnings
  async publishPrecheck(data: {
    project_id: string;
    vol: number;
    ch: number;
    platform?: string;
    title?: string;
    content?: string;
    book_id?: string;
    mode?: 'create' | 'update';
  }): Promise<{
    pass: boolean;
    blocking: Array<{ code: string; message: string }>;
    warnings: Array<{ code: string; message: string }>;
    checks: Array<{
      code: string;
      name: string;
      status: 'pass' | 'warn' | 'fail';
      detail: string;
    }>;
  }> {
    return this.request('/publish/precheck', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async myBooks(): Promise<{ items: any[]; total: number }> {
    // 作者端用这个，不要用 discoverBooks：后者只返回已上架的书，
    // 下架后作者会看不到自己的书，再点「上架」就新建出一本空书。
    return this.request('/publish/my-books');
  }

  // ── 管理员：市场审核与举报 ──
  async moderationQueue(status = 'pending', limit = 50): Promise<{ items: any[]; total: number }> {
    return this.request(`/admin/moderation/queue?status=${encodeURIComponent(status)}&limit=${limit}`);
  }

  async approveModeration(queueId: string): Promise<any> {
    return this.request(`/admin/moderation/${queueId}/approve`, { method: 'POST' });
  }

  async rejectModeration(queueId: string, reason: string): Promise<any> {
    return this.request(`/admin/moderation/${queueId}/reject`, {
      method: 'POST',
      body: JSON.stringify({ reason }),
    });
  }

  async adminReports(status = 'pending', limit = 50): Promise<{ items: any[]; total: number }> {
    return this.request(`/admin/reports?status=${encodeURIComponent(status)}&limit=${limit}`);
  }

  async resolveReport(reportId: string, note?: string): Promise<any> {
    return this.request(`/admin/reports/${reportId}/resolve`, {
      method: 'POST',
      body: JSON.stringify({ note: note || null }),
    });
  }

  async dismissReport(reportId: string, note?: string): Promise<any> {
    return this.request(`/admin/reports/${reportId}/dismiss`, {
      method: 'POST',
      body: JSON.stringify({ note: note || null }),
    });
  }

  async banBook(bookId: string, reason: string): Promise<any> {
    return this.request(`/admin/books/${bookId}/ban`, {
      method: 'POST',
      body: JSON.stringify({ reason }),
    });
  }

  async restoreBook(bookId: string): Promise<any> {
    return this.request(`/admin/books/${bookId}/restore`, { method: 'POST' });
  }

  async discoverBooks(view?: 'follow' | 'star', q?: string, page = 1, pageSize = 20): Promise<{ items: any[]; total: number; page: number; page_size: number }> {
    const params = new URLSearchParams();
    if (view) params.set('view', view);
    if (q) params.set('q', q);
    params.set('page', String(page));
    params.set('page_size', String(pageSize));
    return this.request(`/market/books?${params.toString()}`);
  }

  // ── 通知中心（v1.28 后端事件源） ──
  async listNotifications(type?: string): Promise<any[]> {
    const params = new URLSearchParams();
    if (type) params.set('type', type);
    return this.request(`/notifications?${params.toString()}`);
  }

  async readAllNotifications(): Promise<{ ok: boolean; updated: number }> {
    return this.request('/notifications/read_all', { method: 'POST' });
  }

  async readNotification(nid: string): Promise<{ ok: boolean }> {
    return this.request(`/notifications/${nid}/read`, { method: 'POST' });
  }

  async deleteNotification(nid: string): Promise<{ ok: boolean }> {
    return this.request(`/notifications/${nid}`, { method: 'DELETE' });
  }

  // ── 通知设置（渠道 + 免打扰时段，真实分发依据） ──
  async getNotificationSettings(): Promise<any> {
    return this.request('/settings/notifications');
  }

  async saveNotificationSettings(payload: Record<string, any>): Promise<any> {
    return this.request('/settings/notifications', { method: 'PUT', body: JSON.stringify(payload) });
  }

  // ── SMTP 邮件推送配置（真实发送通道） ──
  async getMailSettings(): Promise<any> {
    return this.request('/settings/mail');
  }

  async saveMailSettings(payload: Record<string, any>): Promise<any> {
    return this.request('/settings/mail', { method: 'PUT', body: JSON.stringify(payload) });
  }

  async testMailSettings(): Promise<any> {
    return this.request('/settings/mail/test', { method: 'POST' });
  }

  // ── 邀请码管理（仅管理员） ──
  async createInvitation(payload: { expires_in_days?: number; note?: string }): Promise<any> {
    return this.request('/admin/invitations', { method: 'POST', body: JSON.stringify(payload) });
  }

  async listInvitations(limit = 50): Promise<any> {
    return this.request(`/admin/invitations?limit=${limit}`);
  }

  async revokeInvitation(code: string): Promise<any> {
    return this.request(`/admin/invitations/${encodeURIComponent(code)}/revoke`, { method: 'POST' });
  }

  async bookDetail(bookId: string): Promise<any> {
    return this.request(`/market/books/${bookId}`);
  }

  async readChapter(bookId: string, vol: number, ch: number): Promise<any> {
    return this.request(`/market/books/${bookId}/chapters/${vol}/${ch}`);
  }

  async followBook(bookId: string, on: boolean): Promise<{ follow: boolean }> {
    return this.request(`/market/books/${bookId}/follow?on=${on}`, { method: 'POST' });
  }

  async starBook(bookId: string, on: boolean): Promise<{ star: boolean }> {
    return this.request(`/market/books/${bookId}/star?on=${on}`, { method: 'POST' });
  }

  async addReview(bookId: string, content: string, rating: number): Promise<any> {
    return this.request(`/market/books/${bookId}/reviews`, {
      method: 'POST',
      body: JSON.stringify({ content, rating }),
    });
  }

  async updateReview(bookId: string, reviewId: string, content: string, rating: number): Promise<any> {
    return this.request(`/market/books/${bookId}/reviews/${reviewId}`, {
      method: 'PUT',
      body: JSON.stringify({ content, rating }),
    });
  }

  async deleteReview(bookId: string, reviewId: string): Promise<{ deleted: string }> {
    return this.request(`/market/books/${bookId}/reviews/${reviewId}`, { method: 'DELETE' });
  }

  // ============== 对话控制（PRD 21.2 / v1.10-v1.11） ==============

  async openDialog(data: { project_id?: string; chapter_ref?: string; title?: string; partner?: string }): Promise<any> {
    return this.request('/dialogs', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async stopDialog(dialogId: string, projectId: string): Promise<{ ok: boolean; message: string }> {
    return this.request(`/dialogs/${dialogId}/stop?project_id=${encodeURIComponent(projectId)}`, { method: 'POST' });
  }

  async regenDialog(dialogId: string, projectId: string, data: { context_ids?: string[]; model?: string }): Promise<any> {
    return this.request(`/dialogs/${dialogId}/regen?project_id=${encodeURIComponent(projectId)}`, {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async dialogStatus(dialogId: string): Promise<any> {
    return this.request(`/dialogs/${dialogId}/status`);
  }

  // ============== 对话消息持久化（P0：自动保存 / 可回看） ==============

  async saveDialogMessage(dialogId: string, data: { role: 'user' | 'assistant'; content: string; ts?: string }): Promise<any> {
    return this.request(`/dialogs/${dialogId}/messages`, {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async getDialogMessages(dialogId: string): Promise<any> {
    return this.request(`/dialogs/${dialogId}/messages`);
  }

  // ============== 定时任务（PRD 21.4 / v1.11） ==============

  async listSchedules(projectId?: string): Promise<any[]> {
    const params = new URLSearchParams();
    if (projectId) params.set('project_id', projectId);
    return this.request(`/schedules?${params.toString()}`);
  }

  async createSchedule(data: {
    project_id?: string;
    title: string;
    freq?: '每日' | '每周' | '仅执行一次' | '自定义周期';
    cron?: string;
    partner?: string;
    action?: string;
    phase?: string;
    enabled?: boolean;
  }): Promise<any> {
    return this.request('/schedules', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async updateSchedule(scheduleId: string, data: Record<string, unknown>): Promise<any> {
    return this.request(`/schedules/${scheduleId}`, {
      method: 'PATCH',
      body: JSON.stringify(data),
    });
  }

  async runScheduleNow(scheduleId: string): Promise<{ ok: boolean; message: string; job_id?: string; deduped?: boolean }> {
    return this.request(`/schedules/${scheduleId}/run`, { method: 'POST' });
  }

  // P0-3：任务队列（入队后轮询进度）
  async getJob(jobId: string): Promise<any> {
    return this.request(`/jobs/${jobId}`);
  }

  async listJobs(params?: { status?: string; kind?: string; limit?: number }): Promise<any> {
    const q = new URLSearchParams();
    if (params?.status) q.set('status', params.status);
    if (params?.kind) q.set('kind', params.kind);
    if (params?.limit) q.set('limit', String(params.limit));
    return this.request(`/jobs?${q.toString()}`);
  }

  async cancelJob(jobId: string): Promise<any> {
    return this.request(`/jobs/${jobId}/cancel`, { method: 'POST' });
  }

  async listScheduleRuns(scheduleId?: string): Promise<any[]> {
    const params = new URLSearchParams();
    if (scheduleId) params.set('schedule_id', scheduleId);
    return this.request(`/schedules/runs?${params.toString()}`);
  }

  async deleteSchedule(scheduleId: string): Promise<{ ok: boolean }> {
    return this.request(`/schedules/${scheduleId}`, { method: 'DELETE' });
  }

  // ============== 网文工具：书名与简介 ==============

  async generateTitle(projectId: string, data: {
    genre: string;
    core_setting?: string;
    protagonist_name?: string;
    count?: number;
  }): Promise<{ titles: string[]; count: number }> {
    return this.request(`/projects/${projectId}/title/generate`, {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async selectTitle(projectId: string, data: { title: string }): Promise<{ ok: boolean; message: string }> {
    return this.request(`/projects/${projectId}/title/select`, {
      method: 'PUT',
      body: JSON.stringify(data),
    });
  }

  async generateIntro(projectId: string, data: {
    style?: string;
    length?: 'short' | 'medium' | 'long';
  }): Promise<{ intros: Record<string, string> }> {
    return this.request(`/projects/${projectId}/intro/generate`, {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async generateChapterTitle(projectId: string, data: {
    chapter_outline?: string;
    count?: number;
  }): Promise<{ titles: string[] }> {
    return this.request(`/projects/${projectId}/chapter-title/generate`, {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  // ============== 网文工具：敏感词管理 ==============

  async getSensitiveWords(projectId: string): Promise<{ words: string[]; count: number }> {
    return this.request(`/projects/${projectId}/sensitive-words`);
  }

  async addSensitiveWord(projectId: string, word: string): Promise<{ ok: boolean; message: string }> {
    return this.request(`/projects/${projectId}/sensitive-words`, {
      method: 'POST',
      body: JSON.stringify({ word }),
    });
  }

  async deleteSensitiveWord(projectId: string, word: string): Promise<{ ok: boolean; message: string }> {
    return this.request(`/projects/${projectId}/sensitive-words/${encodeURIComponent(word)}`, {
      method: 'DELETE',
    });
  }

  async checkSensitiveWords(projectId: string, text: string): Promise<{
    hits: string[];
    has_sensitive: boolean;
    count: number;
  }> {
    return this.request(`/projects/${projectId}/sensitive-words/check`, {
      method: 'POST',
      body: JSON.stringify({ text }),
    });
  }

  // ============== 网文工具：写作数据看板 ==============

  async getWritingStats(projectId: string): Promise<{
    today_words: number;
    week_words: number;
    total_words: number;
    streak_days: number;
    daily_stats: Array<{ date: string; words: number }>;
    best_hour: number;
    avg_daily: number;
  }> {
    return this.request(`/projects/${projectId}/writing-stats`);
  }

  async getWritingGoals(projectId: string): Promise<{
    daily_goal: number;
    weekly_goal: number;
    total_goal: number;
    current_words: number;
    progress: number;
  }> {
    return this.request(`/projects/${projectId}/writing-goals`);
  }

  // ============== 网文工具：设计器 ==============

  async cheatDesigner(projectId: string, data: { genre?: string }): Promise<{
    cheats: Array<{ name: string; description: string; advantage: string; risk: string }>;
  }> {
    return this.request(`/projects/${projectId}/tools/cheat-designer`, {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async villainDesigner(projectId: string, data: { genre?: string }): Promise<{
    villains: Array<{ type: string; name: string; motivation: string; weakness: string; how_to_defeat: string }>;
  }> {
    return this.request(`/projects/${projectId}/tools/villain-designer`, {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async coolPointDesigner(projectId: string, data: { genre?: string }): Promise<{
    cool_points: Array<{ name: string; description: string; effect: string; frequency: string }>;
  }> {
    return this.request(`/projects/${projectId}/tools/cool-point-designer`, {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async supportingCharacterDesigner(projectId: string, data: { genre?: string }): Promise<{
    characters: Array<{ type: string; name: string; role: string; relationship: string; arc: string }>;
  }> {
    return this.request(`/projects/${projectId}/tools/supporting-character-designer`, {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  // ============== 网文工具：写作辅助 ==============

  async stuckHelper(projectId: string, data: { current_plot?: string; stuck_point?: string }): Promise<{
    suggestions: Array<{ type: string; title: string; description: string }>;
  }> {
    return this.request(`/projects/${projectId}/tools/stuck-helper`, {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async inspirationGenerator(projectId: string, data: { genre?: string; count?: number }): Promise<{
    ideas: Array<{ category: string; title: string; description: string }>;
  }> {
    return this.request(`/projects/${projectId}/tools/inspiration-generator`, {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async repetitionDetector(projectId: string, text: string): Promise<{
    repeated_words: Array<{ word: string; count: number }>;
    total_words: number;
    repetition_ratio: number;
  }> {
    return this.request(`/projects/${projectId}/tools/repetition-detector`, {
      method: 'POST',
      body: JSON.stringify({ text }),
    });
  }

  async dialogueAnalyzer(projectId: string, text: string): Promise<{
    dialogue_ratio: number;
    dialogue_chars: number;
    narration_chars: number;
    evaluation: string;
  }> {
    return this.request(`/projects/${projectId}/tools/dialogue-analyzer`, {
      method: 'POST',
      body: JSON.stringify({ text }),
    });
  }

  // ============== 网文工具：关系与时间线 ==============

  async getRelationshipMap(projectId: string): Promise<{
    nodes: Array<{ id: string; name: string; type: string; description: string }>;
    edges: Array<{ source: string; target: string; relationship: string }>;
  }> {
    return this.request(`/projects/${projectId}/relationship-map`);
  }

  async getStoryTimeline(projectId: string): Promise<{
    events: Array<{ id: string; chapter: number; title: string; description: string; importance: string }>;
  }> {
    return this.request(`/projects/${projectId}/story-timeline`);
  }

  async addTimelineEvent(projectId: string, data: {
    chapter: number;
    title: string;
    description?: string;
    importance?: 'low' | 'medium' | 'high';
  }): Promise<{ ok: boolean; event: Record<string, unknown> }> {
    return this.request(`/projects/${projectId}/story-timeline`, {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async deleteTimelineEvent(projectId: string, eventId: string): Promise<{ ok: boolean; message: string }> {
    return this.request(`/projects/${projectId}/story-timeline/${eventId}`, {
      method: 'DELETE',
    });
  }

  // ============== 网文工具：评论与计划 ==============

  async analyzeComments(projectId: string, comments: string[]): Promise<{
    positive: number;
    negative: number;
    neutral: number;
    satisfaction: number;
    keywords: string[];
  }> {
    return this.request(`/projects/${projectId}/comments/analyze`, {
      method: 'POST',
      body: JSON.stringify({ comments }),
    });
  }

  async getWritingPlans(projectId: string): Promise<{
    plans: Array<{ id: string; title: string; description: string; target_date: string; status: string }>;
  }> {
    return this.request(`/projects/${projectId}/writing-plans`);
  }

  async createWritingPlan(projectId: string, data: {
    title: string;
    description?: string;
    target_date?: string;
  }): Promise<{ ok: boolean; plan: Record<string, unknown> }> {
    return this.request(`/projects/${projectId}/writing-plans`, {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async getUpdateReminder(projectId: string): Promise<{
    enabled: boolean;
    remind_time: string;
    remind_before: number;
    message: string;
  }> {
    return this.request(`/projects/${projectId}/update-reminder`);
  }

  async updateUpdateReminder(projectId: string, data: {
    enabled?: boolean;
    remind_time?: string;
    remind_before?: number;
    message?: string;
  }): Promise<{ ok: boolean; message: string }> {
    return this.request(`/projects/${projectId}/update-reminder`, {
      method: 'PUT',
      body: JSON.stringify(data),
    });
  }

  // ============== 章节健康 / 状态聚合（P0-3 / P0-5）==============

  async getChapterHealth(projectId: string): Promise<ChapterHealthReport> {
    return this.request(`/projects/${projectId}/chapter-health`);
  }

  async getChapterStatus(projectId: string, volume: number, chapter: number): Promise<{ success: boolean; chapter: ChapterStatus }> {
    return this.request(`/projects/${projectId}/chapter-status/${volume}/${chapter}`);
  }

  // ============== 真相建议回填队列（P0-2）==============

  async getTruthSuggestions(projectId: string, status?: string): Promise<{ success: boolean; suggestions: TruthSuggestion[]; pending: number }> {
    const qs = status ? `?status=${encodeURIComponent(status)}` : '';
    return this.request(`/projects/${projectId}/truth/suggestions${qs}`);
  }

  async refreshTruthSuggestions(projectId: string): Promise<{ success: boolean; added: number; pending: number; total: number }> {
    return this.request(`/projects/${projectId}/truth/suggestions/refresh`, { method: 'POST' });
  }

  async resolveTruthSuggestion(projectId: string, suggestionId: string, action: 'accept' | 'reject'): Promise<{ success: boolean; action: string; suggestion: TruthSuggestion; written: Record<string, unknown> }> {
    return this.request(`/projects/${projectId}/truth/suggestions/${suggestionId}/resolve`, {
      method: 'POST',
      body: JSON.stringify({ action }),
    });
  }
}

// ============== 章节健康 / 状态聚合类型 ==============

export interface ChapterHealthEntry {
  volume: number;
  chapter: number;
  title: string;
  file_path: string;
  words: number;
  status: 'reviewed' | 'draft' | 'empty';
  has_card: boolean;
  has_score: boolean;
  has_review: boolean;
  summary: { has_summary: boolean; stale: boolean; stale_reason: string };
  market_status: string;
  flags: string[];
  blocking: string[];
  word_rule: { min: number; max: number; best: number; internal_line: number };
}

export interface ChapterHealthSummary {
  total_chapters: number;
  total_words: number;
  reviewed: number;
  unreviewed: number;
  missing_card: number;
  no_score: number;
  summary_stale: number;
  missing_title: number;
  below_platform_min: number;
  above_platform_max: number;
  below_internal_line: number;
  withdrawn: number;
  live: number;
  missing_seq_chapters: { volume: number; chapter: number }[];
}

export interface ChapterHealthReport {
  platform: string;
  entries: ChapterHealthEntry[];
  volumes: { volume: number; chapters: ChapterHealthEntry[] }[];
  summary: ChapterHealthSummary;
}

export interface ChapterStatus extends ChapterHealthEntry {
  version_count: number;
}

export interface TruthSuggestionSlots {
  location: string | null;
  inventory: string[];
  abilities: string[];
  relations: { target: string; stance: string }[];
}

export interface TruthSuggestion {
  id: string;
  key: string;
  status: 'pending' | 'accepted' | 'rejected' | 'already_recorded';
  confidence: string;
  current_value: string;
  created_at: string;
  resolved_at: string;
  volume: number;
  chapter: number;
  character: string;
  field: string;
  value: string;
  hints: string[];
  slots?: TruthSuggestionSlots;
  source: string;
}

// 导出单例
export const api = new ApiClient();

// 导出类型
export type ApiClientType = InstanceType<typeof ApiClient>;
