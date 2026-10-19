/**
 * 后端 API 基地址（唯一来源，避免各处硬编码 http://localhost:8003）
 *
 * - 默认 '/api'：与 next.config.mjs 的 rewrite 配套，浏览器同源请求由
 *   Next 服务端代理到 BACKEND_URL（默认 http://localhost:8003）。
 *   这样同一份前端构建在「本机 / Docker / 远程服务器」下都能工作，
 *   不再依赖浏览器直连后端端口，也无需在构建期注入地址。
 * - 若确有需要让浏览器直连后端（如后端独立域名），设置构建期环境变量
 *   NEXT_PUBLIC_API_URL=http://host:8003 即可覆盖。
 */
export const API_BASE: string = process.env.NEXT_PUBLIC_API_URL || '/api';
