export interface ChatMessage {
  id: string;
  type: "user" | "assistant" | "system";
  role?: string;
  content: string;
  timestamp: number;
  chapterId?: string;
  annotations?: ChatAnnotation[];
}

export interface ChatAnnotation {
  id: string;
  type: "suggestion" | "question" | "reference";
  start: number;
  end: number;
  content: string;
  resolved?: boolean;
}

export interface ReviewIssue {
  id?: string;
  type: "error" | "warning" | "suggestion";
  category: string;
  location: string;
  original: string;
  suggested: string;
  reason: string;
}

export interface ReviewData {
  score: number;
  issues: ReviewIssue[];
  summary: string;
  /** 正文未改动、直接复用了上次审校结果 */
  cached?: boolean;
  /** 这次结果对应的审校时间（ISO） */
  review_time?: string;
}

export interface ReviewResult {
  success: boolean;
  score?: number;
  issues?: ReviewIssue[];
  summary?: string;
  error?: string;
}

export interface ChapterVersion {
  version_id: string;
  version?: string;
  filename?: string;
  title: string;
  word_count: number;
  created_at: string;
  content?: string;
  creator_type?: "ai" | "user" | "system";
  creator?: string;
  action?: string;
  description?: string;
  changes?: {
    added: number;
    removed: number;
    net: number;
  };
}

export interface VersionDiff {
  type: "replace" | "add" | "remove";
  line: number;
  old_content?: string;
  new_content?: string;
  reason?: string;
}

export interface VersionCompareResult {
  from_version: string;
  to_version: string;
  stats: {
    added: number;
    removed: number;
    from_words: number;
    to_words: number;
  };
  diff: VersionDiff[];
}

export interface ChapterLog {
  timestamp: string;
  volume: number;
  chapter: number;
  action: string;
  original?: string;
  suggested?: string;
  reason?: string;
  version_id?: string;
  user: string;
}

export interface WorkspaceChapter {
  volume: number;
  chapter: number;
  title: string;
  word_count: number;
  has_title: boolean;
  /** 后端按真实产物给出的状态：有审核记录 reviewed / 有正文 draft / 无正文 empty */
  status?: 'reviewed' | 'draft' | 'empty';
  modified_at?: string | number;
}
