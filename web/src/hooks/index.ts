export { useChatEngine, SLASH_COMMANDS, AGENT_MAP } from './useChatEngine';
export type { ChatMessage as ChatEngineMessage, ChatEngineState, UseChatEngineOptions } from './useChatEngine';

export { useChapterContext, CHAPTER_STATUS_LABELS, getScoreColor } from './useChapterContext';
export type { ChapterMetadata, ChapterContent, UseChapterContextOptions } from './useChapterContext';

export { useChapterVersions } from './useChapterVersions';
export type { ChapterVersion, VersionDiff, VersionCompareResult } from './useChapterVersions';

export { useChapterDialog } from './useChapterDialog';
export type { ChatAnnotation, UseChapterDialogOptions } from './useChapterDialog';

export { useChapterReview } from './useChapterReview';
export type { ReviewIssue, ReviewResult } from './useChapterReview';

export { useNewWorkspace } from './useNewWorkspace';

export { useChapterChat } from './useChapterChat';

export { useChapterLogs } from './useChapterLogs';

export type { ChatMessage, ReviewData, ChapterLog, WorkspaceChapter } from '@/types/workspace';
