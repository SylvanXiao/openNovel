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

// ===== 正文字数（唯一口径，与后端完全一致） =====
// 对应 src/utils/word_stats.py::strip_chapter_title_line
//    + src/utils/output_cleaner.py::count_effective_chars
// 口径：先去掉首部章节标题行，再数 汉字 + 中文标点 + 英文/数字 token，各计 1。
// 前端若改用"去空白长度"，同一章会多算标题行那十几个字（3,712 vs 3,697），
// 于是顶栏和底部状态条出现两个字数。
const CN_NUM_RE = '[0-9一二三四五六七八九十百千零]+';
const TITLE_HEAD_RE = new RegExp(`^第${CN_NUM_RE}卷\\s*第${CN_NUM_RE}章|^第${CN_NUM_RE}章`);
const MD_PREFIX_RE = /^#{1,6}\s*/;

export function stripChapterTitleLine(content: string): string {
  if (!content) return content;
  const lines = content.split('\n');
  for (let i = 0; i < Math.min(3, lines.length); i++) {
    const s = (lines[i] || '').trim();
    if (!s || s === '---') continue;
    const text = s.replace(MD_PREFIX_RE, '').trim();
    if (TITLE_HEAD_RE.test(text)) {
      return [...lines.slice(0, i), ...lines.slice(i + 1)].join('\n');
    }
    break;
  }
  return content;
}

export function countEffectiveChars(content: string): number {
  if (!content) return 0;
  const body = stripChapterTitleLine(content)
    .replace(/^[#>\-\*\+]+\s*/gm, '')
    .replace(/```/g, '');
  const cjk = body.match(/[\u4e00-\u9fff]/g)?.length || 0;
  const cnPunct = body.match(/[，。！？；：、·…—–「」『』“”‘’（）《》〈〉【】]/g)?.length || 0;
  const tokens = body.match(/[A-Za-z]+|[0-9]+/g)?.length || 0;
  return cjk + cnPunct + tokens;
}
