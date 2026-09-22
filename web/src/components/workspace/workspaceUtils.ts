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

// 后端 API 地址（与 src/lib/api.ts 保持一致；后端默认端口 8003）
export const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8003';
