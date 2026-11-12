import Link from "next/link";

/**
 * 统一 404：Next 默认的 not-found 页是黑底白字，切到本项目的米白/深色主题后非常突兀。
 * 这里用主题变量重画，任何不存在的地址都会落到这一页并给一条回得去的路。
 */
export default function NotFound() {
  return (
    <div
      className="min-h-screen flex flex-col items-center justify-center px-6"
      style={{ backgroundColor: "var(--background)", color: "var(--foreground)" }}
    >
      <div
        className="text-[64px] leading-none"
        style={{ fontFamily: "var(--font-serif)", color: "var(--primary)" }}
      >
        404
      </div>
      <p className="mt-4 text-sm" style={{ color: "var(--muted-foreground)" }}>
        这个地址不存在，可能已经被移动或删除了。
      </p>
      <Link
        href="/projects"
        className="mt-6 inline-flex items-center rounded-md px-4 py-2 text-sm"
        style={{ backgroundColor: "var(--primary)", color: "var(--primary-foreground)" }}
      >
        回到我的项目
      </Link>
    </div>
  );
}
