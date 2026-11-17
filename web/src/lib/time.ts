/**
 * 后端时间戳统一按 UTC 写入，但很多字段序列化出来不带时区标记
 * （例：2026-11-17T02:16:29.58944）。浏览器 `new Date()` 会把这种字符串
 * 按本地时区解析，导致显示比真实时间早 8 小时（东八区）。
 * 这里统一给无时区标记的字符串补 Z，再交给 Date 解析。
 */
export function parseServerTime(ts?: string | null): Date | null {
  if (!ts) return null;
  const s = String(ts).trim();
  if (!s) return null;
  const hasZone = /[zZ]$|[+-]\d{2}:\d{2}$|[+-]\d{4}$/.test(s);
  const d = new Date(hasZone ? s : `${s}Z`);
  return Number.isNaN(d.getTime()) ? null : d;
}

/** MM-DD HH:mm（本地时区） */
export function fmtMonthDayTime(ts?: string | null): string {
  const d = parseServerTime(ts);
  if (!d) return "—";
  const p = (n: number) => String(n).padStart(2, "0");
  return `${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}`;
}

/** 相对时间：刚刚 / N 分钟前 / N 小时前 / 昨天 / N 天前（本地时区） */
export function relTime(ts?: string | null): string {
  const d = parseServerTime(ts);
  if (!d) return "—";
  const diff = Date.now() - d.getTime();
  if (diff < 0) return "刚刚";
  const m = Math.floor(diff / 60000);
  if (m < 1) return "刚刚";
  if (m < 60) return `${m} 分钟前`;
  const h = Math.floor(m / 60);
  if (h < 24) return `${h} 小时前`;
  const dd = Math.floor(h / 24);
  if (dd === 1) return "昨天";
  return `${dd} 天前`;
}
