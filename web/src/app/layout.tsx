import type { Metadata } from "next";
import { Inter, Noto_Serif_SC } from "next/font/google";
import "./globals.css";

const inter = Inter({
  subsets: ["latin"],
  variable: "--font-sans",
});

const notoSerif = Noto_Serif_SC({
  subsets: ["latin"],
  weight: ["400", "700"],
  variable: "--font-serif",
});

// 首屏主题脚本：在 React 水合之前读取 localStorage 设置 data-theme，
// 避免深色主题用户刷新时出现浅色闪烁（FOUC）。
// 必须作为内联 script 放在 <head>，且在 globals.css 之后、body 渲染之前执行。
const themeInitScript = `
(function() {
  try {
    var t = localStorage.getItem('opennovel_theme');
    if (t && ['minimal','cyberpunk','book','dark'].indexOf(t) !== -1) {
      document.documentElement.setAttribute('data-theme', t);
    }
  } catch (e) {}
})();
`;

export const metadata: Metadata = {
  title: "OpenNovel - AI小说家",
  description: "AI驱动的小说创作助手，7个专业AI角色协作，从世界观到章节，一站式创作体验",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="zh-CN" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: themeInitScript }} />
      </head>
      <body className={`${inter.variable} ${notoSerif.variable} antialiased`}>
        {children}
      </body>
    </html>
  );
}
