// workspace 页面共享工具与常量（从 page.tsx 拆分）

// 协调者角色
export const COORDINATOR = {
  id: 'coordinator',
  name: '流光',
  role: '创作协调者',
  description: '接收您的指令，协调AI团队完成任务',
  icon: '🤖',
  color: '#3B82F6',
};

// 消息ID计数器（确保唯一性）
let messageIdCounter = 0;
export const generateMessageId = () => {
  const random = Math.random().toString(36).substring(2, 8);
  return `msg-${Date.now()}-${++messageIdCounter}-${random}`;
};

// 后端 API 地址（统一取自 src/lib/apiBase.ts，默认同源 /api 代理）
import { API_BASE } from '@/lib/apiBase';

export const API_URL = API_BASE;
