/**
 * OpenNovel API Response Zod Schemas
 * 用于验证 API 响应数据
 */
import { z } from 'zod';

// 基础类型 schemas
export const ProjectSchema = z.object({
  project_id: z.string(),
  name: z.string(),
  book_name: z.string().nullable().optional(),
  cover: z.string().nullable().optional(),
  owner_id: z.string().nullable().optional(),
  genre: z.string(),
  style: z.string(),
  target_words: z.number(),
  current_words: z.number(),
  actual_words: z.number().optional(),
  chapter_words: z.number(),
  volume_count: z.number(),
  status: z.string(),
  created_at: z.string(),
  volumes: z.array(z.object({
    id: z.string(),
    number: z.number(),
    name: z.string(),
    chapters: z.array(z.object({
      id: z.string(),
      number: z.number(),
      title: z.string(),
      word_count: z.number(),
      status: z.enum(['draft', 'reviewing', 'completed']),
    })),
  })).optional().default([]),
});

// 后端实际响应外壳（与 API 实现对齐）
export const ProjectListEnvelope = z.object({
  projects: z.array(ProjectSchema),
  success: z.boolean().optional(),
});

export const ProjectEnvelope = z.object({
  project: ProjectSchema,
  // create 端点恒返回 success:true；补默认值让推断类型为必填 boolean，
  // 与 api.ts 的返回签名对齐（optional 会推断成 boolean|undefined，触发 TS2322）。
  success: z.boolean().default(true),
  needs_book_name: z.boolean().optional(),
});

export const HealthEnvelope = z.object({
  status: z.string(),
  agents_loaded: z.number(),
});

export const VolumeSchema = z.object({
  id: z.string(),
  number: z.number(),
  name: z.string(),
  chapters: z.array(z.object({
    id: z.string(),
    number: z.number(),
    title: z.string(),
    word_count: z.number(),
    status: z.enum(['draft', 'reviewing', 'completed']),
  })),
});

export const ChapterSchema = z.object({
  id: z.string(),
  number: z.number(),
  title: z.string(),
  word_count: z.number(),
  status: z.enum(['draft', 'reviewing', 'completed']),
});

export const AgentSchema = z.object({
  id: z.string(),
  name: z.string(),
  role: z.string(),
  description: z.string(),
  color: z.string(),
  icon: z.string(),
  status: z.enum(['idle', 'working', 'completed', 'error']),
});

export const MessageSchema = z.object({
  id: z.string(),
  fromAgent: z.string(),
  toAgent: z.string().optional(),
  content: z.string(),
  timestamp: z.union([z.date(), z.string()]),
  type: z.enum(['chat', 'task', 'notification']),
});

// 通用响应 schemas
export const ApiResponseSchema = <T extends z.ZodType>(dataSchema: T) =>
  z.object({
    success: z.boolean(),
    data: dataSchema.optional(),
    detail: z.string().optional(),
  });

export const ListResponseSchema = <T extends z.ZodType>(itemSchema: T) =>
  z.object({
    success: z.boolean(),
    data: z.array(itemSchema),
    total: z.number().optional(),
    page: z.number().optional(),
    page_size: z.number().optional(),
  });

// 特定 API 响应 schemas
export const ProjectListResponse = ListResponseSchema(ProjectSchema);
export const ProjectDetailResponse = ApiResponseSchema(ProjectSchema);
export const ChapterListResponse = ListResponseSchema(ChapterSchema);
export const ChapterDetailResponse = ApiResponseSchema(ChapterSchema);
export const AgentListResponse = ListResponseSchema(AgentSchema);

// 认证相关
export const LoginRequestSchema = z.object({
  username: z.string().min(1),
  password: z.string().min(1),
});

export const RegisterRequestSchema = z.object({
  username: z.string().min(3).max(32),
  password: z.string().min(6),
  email: z.string().email().optional(),
});

export const AuthResponseSchema = z.object({
  success: z.boolean(),
  token: z.string().optional(),
  user: z.object({
    id: z.string(),
    username: z.string(),
    email: z.string().optional(),
  }).optional(),
  detail: z.string().optional(),
});

// 聊天相关
export const ChatRequestSchema = z.object({
  message: z.string().min(1).max(5000),
  project_id: z.string().optional(),
  context: z.record(z.string(), z.unknown()).optional(),
});

export const ChatResponseSchema = z.object({
  success: z.boolean(),
  response: z.string().optional(),
  action: z.string().optional(),
  params: z.record(z.string(), z.unknown()).optional(),
  reply: z.string().optional(),
});

// 审核相关
export const ReviewRequestSchema = z.object({
  volume: z.number().int().positive(),
  chapter: z.number().int().positive(),
  review_type: z.enum(['all', 'plot', 'character', 'writing', 'consistency']),
});

export const ReviewResponseSchema = z.object({
  success: z.boolean(),
  score: z.number().optional(),
  issues: z.array(z.object({
    id: z.string(),
    type: z.enum(['issue', 'suggestion', 'praise']),
    category: z.string(),
    location: z.string(),
    original: z.string(),
    suggested: z.string(),
    reason: z.string(),
  })).optional(),
  summary: z.string().optional(),
});

// 意图识别
export const IntentRecognitionRequestSchema = z.object({
  user_input: z.string().min(1),
  project_id: z.string(),
  current_phase: z.string().optional(),
  has_chapters: z.boolean().optional(),
});

export const IntentRecognitionResponseSchema = z.object({
  success: z.boolean(),
  intent: z.string(),
  action: z.string().optional(),
  params: z.record(z.string(), z.unknown()).optional(),
  reply: z.string().optional(),
  confidence: z.number().optional(),
});

// 导出类型
export type Project = z.infer<typeof ProjectSchema>;
export type Volume = z.infer<typeof VolumeSchema>;
export type Chapter = z.infer<typeof ChapterSchema>;
export type Agent = z.infer<typeof AgentSchema>;
export type Message = z.infer<typeof MessageSchema>;
export type LoginRequest = z.infer<typeof LoginRequestSchema>;
export type RegisterRequest = z.infer<typeof RegisterRequestSchema>;
export type AuthResponse = z.infer<typeof AuthResponseSchema>;
export type ChatRequest = z.infer<typeof ChatRequestSchema>;
export type ChatResponse = z.infer<typeof ChatResponseSchema>;
export type ReviewRequest = z.infer<typeof ReviewRequestSchema>;
export type ReviewResponse = z.infer<typeof ReviewResponseSchema>;
export type IntentRecognitionRequest = z.infer<typeof IntentRecognitionRequestSchema>;
export type IntentRecognitionResponse = z.infer<typeof IntentRecognitionResponseSchema>;

// 验证工具函数
export function validateResponse<S extends z.ZodType>(schema: S, data: unknown): z.output<S> {
  // 用 z.output 而非 z.ZodType<T>：后者会把带 .default()/transform 的 schema
  // 推断成输入类型（字段仍 optional），与业务签名里的必填字段冲突。
  return schema.parse(data) as z.output<S>;
}

export function safeValidateResponse<T>(
  schema: z.ZodType<T>,
  data: unknown
): { success: true; data: T } | { success: false; error: z.ZodError } {
  const result = schema.safeParse(data);
  if (result.success) {
    return { success: true, data: result.data };
  }
  return { success: false, error: result.error };
}