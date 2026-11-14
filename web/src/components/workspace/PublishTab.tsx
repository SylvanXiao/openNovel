"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { api } from "@/lib/api";

const STATUS_LABEL: Record<string, { text: string; color: string; bg: string }> = {
  "已发布": { text: "已发布", color: "#059669", bg: "color-mix(in srgb, #059669 10%, transparent)" },
  "已撤回": { text: "已撤回", color: "#dc2626", bg: "color-mix(in srgb, #dc2626 10%, transparent)" },
  "已上架": { text: "连载中", color: "#176c6b", bg: "color-mix(in srgb, #176c6b 10%, transparent)" },
  "已下架": { text: "已下架", color: "#6b7280", bg: "color-mix(in srgb, #6b7280 10%, transparent)" },
};

function fmt(ts?: string | null): string {
  if (!ts) return "—";
  const d = new Date(ts).getTime();
  if (Number.isNaN(d)) return "—";
  const dt = new Date(d);
  const p = (n: number) => String(n).padStart(2, "0");
  return `${p(dt.getMonth() + 1)}-${p(dt.getDate())} ${p(dt.getHours())}:${p(dt.getMinutes())}`;
}

interface Book {
  id: string;
  project_id: string;
  title: string;
  author: string;
  genre?: string;
  tags?: string[];
  intro?: string;
  status: string;
  chapters?: any[];
}

export default function PublishTab({
  projectId,
  projectName,
  projectGenre,
  projectStyle,
}: {
  projectId: string;
  projectName: string;
  projectGenre?: string;
  projectStyle?: string;
}) {
  const [chapters, setChapters] = useState<any[]>([]);
  const [books, setBooks] = useState<Book[]>([]);
  const [schedules, setSchedules] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [msg, setMsg] = useState("");
  const [busy, setBusy] = useState(false);
  const [editOpen, setEditOpen] = useState(false);
  const [editForm, setEditForm] = useState({ title: "", intro: "", tags: "", genre: "" });

  // 同一项目历史上可能有多本书（下架后用错入口会新建空书）。取章节最多的那本，
  // 避免界面挂到一本 0 章的空书上、把正文里的 28 章显示成「未发布」。
  const book = useMemo(() => {
    const same = books.filter((b) => b.project_id === projectId);
    if (same.length <= 1) return same[0];
    return [...same].sort((a, b) => (b.chapters?.length || 0) - (a.chapters?.length || 0))[0];
  }, [books, projectId]);

  const pubMap = useMemo(() => {
    const m = new Map<string, any>();
    (book?.chapters || []).forEach((c: any) => m.set(`${c.vol}:${c.ch}`, c));
    return m;
  }, [book]);

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [ch, bk, sd] = await Promise.all([
        api.listChapters(projectId),
        // 作者端必须读自己的全量书单：/market/books 只返回已上架的书，
        // 下架后作者会看不到自己的书，界面按「未上架」渲染，再点「上架」就新建空书。
        api.myBooks(),
        api.listSchedules(projectId),
      ]);
      setChapters((ch as any)?.chapters || []);
      // discoverBooks 返回 {items,total}（市场分页结构），兼容数组/对象两种形态
      const booksRaw: any = bk as any;
      setBooks(Array.isArray(booksRaw) ? (booksRaw as any[]) : ((booksRaw?.items as any[]) || []));
      setSchedules(Array.isArray(sd) ? (sd as any[]) : []);
    } catch (e: any) {
      setError(e.message || "加载失败");
    } finally {
      setLoading(false);
    }
  }, [projectId]);

  useEffect(() => { load(); }, [load]);

  const flash = (t: string) => { setMsg(t); setTimeout(() => setMsg(""), 2600); };

  const requireBook = (): Book | null => {
    if (!book) { flash("请先「上架作品」再发布章节"); return null; }
    return book;
  };

  const doPublishBook = async () => {
    setBusy(true);
    try {
      if (book) {
        if (book.status === "已下架") {
          await api.relistBook(book.id);
          flash("作品已重新上架");
        } else {
          flash("作品已上架");
        }
      } else {
        await api.publishBook({
          project_id: projectId,
          title: projectName,
          author: "匿名作者",
          genre: projectGenre || "科幻",
          tags: (projectStyle ? [projectStyle] : []),
          intro: "AI 创作 · 连载中",
        });
        flash("作品已提交本平台（已上架）");
      }
      load();
    } catch (e: any) {
      setError(e.message || "操作失败");
    } finally {
      setBusy(false);
    }
  };

  const doDownBook = async () => {
    if (!book) return;
    setBusy(true);
    try {
      await api.takeDownBook(book.id);
      flash("作品已下架（读者端不可见）");
      load();
    } catch (e: any) {
      setError(e.message || "操作失败");
    } finally {
      setBusy(false);
    }
  };

  const openEdit = () => {
    if (!book) { flash("请先上架作品"); return; }
    setEditForm({
      title: book.title || "",
      intro: book.intro || "",
      tags: (book.tags || []).join("，"),
      genre: book.genre || "",
    });
    setEditOpen(true);
  };

  const saveEdit = async () => {
    if (!book) return;
    setBusy(true);
    try {
      await api.updateBook(book.id, {
        title: editForm.title || book.title,
        intro: editForm.intro,
        tags: editForm.tags.split(/[，,]/).map((s) => s.trim()).filter(Boolean),
        genre: editForm.genre || book.genre,
      });
      setEditOpen(false);
      flash("作品信息已更新");
      load();
    } catch (e: any) {
      setError(e.message || "保存失败");
    } finally {
      setBusy(false);
    }
  };

  const chapterAction = async (vol: number, ch: number, kind: "publish" | "withdraw" | "reissue") => {
    const b = requireBook();
    if (!b) return;
    const local = chapters.find((c) => c.volume === vol && c.chapter === ch);
    setBusy(true);
    try {
      if (kind === "publish") {
        // 字数由服务端按正文重算，前端只提交标题，避免本地口径与服务端口径打架
        await api.publishChapter(b.id, vol, ch, {
          title: local?.title || `第 ${ch} 章`,
        });
        flash(`第 ${ch} 章已发布`);
      } else if (kind === "withdraw") {
        await api.withdrawChapter(b.id, vol, ch);
        flash(`第 ${ch} 章已撤回`);
      } else {
        await api.reissueChapter(b.id, vol, ch);
        flash(`第 ${ch} 章已重发`);
      }
      load();
    } catch (e: any) {
      setError(e.message || "操作失败");
    } finally {
      setBusy(false);
    }
  };

  const stat = (label: string, text: string) => (
    <div className="flex-1 min-w-[150px]">
      <b className="block text-xs" style={{ color: "var(--muted-foreground)" }}>{label}</b>
      <span className="block text-sm mt-1" style={{ color: "var(--foreground)" }}>{text}</span>
    </div>
  );

  return (
    <div className="p-4 space-y-4 max-w-[1400px]">
      {msg && (
        <div className="px-3 py-2 rounded-lg text-xs" style={{ backgroundColor: "color-mix(in srgb, var(--primary) 10%, transparent)", color: "var(--primary)" }}>
          {msg}
        </div>
      )}
      {error && (
        <div className="px-3 py-2 rounded-lg text-xs" style={{ backgroundColor: "#fee2e2", color: "#dc2626" }}>
          {error} <button onClick={() => { setError(""); load(); }} style={{ marginLeft: 8, textDecoration: "underline" }}>重试</button>
        </div>
      )}
      {loading && <p className="text-xs" style={{ color: "var(--muted-foreground)" }}>加载中…</p>}

      {/* 作品上架 */}
      <div className="rounded-lg border" style={{ borderColor: "var(--border)", backgroundColor: "var(--card)" }}>
        <div className="flex items-center gap-2 px-4 py-3 border-b" style={{ borderColor: "var(--border)" }}>
          <h2 className="text-sm font-semibold serif" style={{ color: "var(--foreground)" }}>作品上架</h2>
          <span className="ml-auto flex items-center gap-2">
            {book && (
              <span className="px-2 py-0.5 text-[11px] rounded" style={{ color: STATUS_LABEL[book.status]?.color || "var(--foreground)", backgroundColor: STATUS_LABEL[book.status]?.bg || "var(--muted)" }}>
                {STATUS_LABEL[book.status]?.text || book.status}
              </span>
            )}
            <span className="text-[11px]" style={{ color: "var(--muted-foreground)" }}>发布于本平台 · 对外可见</span>
          </span>
        </div>
        <div className="p-4">
          <div className="flex items-center gap-4 flex-wrap">
            <div className="w-14 h-[74px] rounded-lg flex items-center justify-center text-lg font-bold serif text-white shrink-0" style={{ background: "linear-gradient(135deg, var(--primary), #2b7a78)" }}>
              {projectName.slice(0, 1)}
            </div>
            <div className="min-w-0">
              <h3 className="text-lg font-semibold serif" style={{ color: "var(--foreground)" }}>{book?.title || projectName}</h3>
              <div className="flex gap-1.5 mt-1 flex-wrap">
                {(book?.tags?.length ? book.tags : [projectGenre, projectStyle].filter(Boolean)).map((t: string | undefined, i: number) => (
                  <span key={i} className="text-[11px] px-2 py-0.5 rounded" style={{ backgroundColor: "var(--muted)", color: "var(--muted-foreground)" }}>{t}</span>
                ))}
              </div>
              <p className="text-xs mt-1.5" style={{ color: "var(--muted-foreground)" }}>{book?.intro || "AI 创作 · 连载中"}</p>
            </div>
            <div className="ml-auto flex gap-2 flex-wrap">
              <button onClick={openEdit} className="px-3 py-1.5 text-sm rounded-lg border" style={{ borderColor: "var(--border)", color: "var(--foreground)" }}>编辑信息</button>
              {/* 已上架时这不是动作而是状态：以前仍可点击，作者会以为能重复提交 */}
              <button onClick={doPublishBook} disabled={busy || book?.status === "已上架"} className="px-3 py-1.5 text-sm rounded-lg font-medium"
                style={book?.status === "已上架"
                  ? { backgroundColor: "var(--muted)", color: "var(--muted-foreground)", cursor: "not-allowed" }
                  : { backgroundColor: "var(--primary)", color: "#fff" }}>
                {book ? (book.status === "已下架" ? "重新上架" : "已上架") : "上架"}
              </button>
              {book && book.status === "已上架" && (
                <button onClick={doDownBook} disabled={busy} className="px-3 py-1.5 text-sm rounded-lg border" style={{ borderColor: "#fca5a5", color: "#dc2626" }}>下架作品</button>
              )}
            </div>
          </div>
        </div>
      </div>

      {/* 章节发布 */}
      <div className="rounded-lg border" style={{ borderColor: "var(--border)", backgroundColor: "var(--card)" }}>
        <div className="flex items-center gap-2 px-4 py-3 border-b" style={{ borderColor: "var(--border)" }}>
          <h2 className="text-sm font-semibold serif" style={{ color: "var(--foreground)" }}>章节发布</h2>
          <span className="text-[11px]" style={{ color: "var(--muted-foreground)" }}>共 {chapters.length} 章 · 发布后读者可在小说市场阅读</span>
        </div>
        <div className="p-4 overflow-x-auto">
          <table className="w-full text-sm" style={{ borderCollapse: "collapse" }}>
            <thead>
              <tr className="text-left" style={{ color: "var(--muted-foreground)" }}>
                <th className="py-2 pr-3 font-medium w-16">章节</th>
                <th className="py-2 pr-3 font-medium w-1/3">标题</th>
                <th className="py-2 pr-3 font-medium">状态</th>
                <th className="py-2 pr-3 font-medium w-32">发布时间</th>
                <th className="py-2 font-medium w-28">操作</th>
              </tr>
            </thead>
            <tbody>
              {chapters.length === 0 && (
                <tr><td colSpan={5} className="py-6 text-center text-xs" style={{ color: "var(--muted-foreground)" }}>暂无章节，先去「小说内容」创作。</td></tr>
              )}
              {chapters.map((c) => {
                const pub = pubMap.get(`${c.volume}:${c.chapter}`);
                const st = pub?.status || "未发布";
                const stl = STATUS_LABEL[st] || { text: "未发布", color: "var(--muted-foreground)", bg: "var(--muted)" };
                return (
                  <tr key={`${c.volume}-${c.chapter}`} style={{ borderTop: "1px solid var(--border)" }}>
                    <td className="py-2.5 pr-3" style={{ color: "var(--foreground)" }}>第 {c.chapter} 章</td>
                    <td className="py-2.5 pr-3" style={{ color: "var(--foreground)" }}>{c.title || "（未命名）"}</td>
                    <td className="py-2.5 pr-3">
                      <span className="px-2 py-0.5 text-[11px] rounded" style={{ color: stl.color, backgroundColor: stl.bg }}>{stl.text}</span>
                    </td>
                    <td className="py-2.5 pr-3 text-xs" style={{ color: "var(--muted-foreground)" }}>{fmt(pub?.published_at)}</td>
                    <td className="py-2.5">
                      {st === "未发布" ? (
                        <button onClick={() => chapterAction(c.volume, c.chapter, "publish")} disabled={busy} className="text-xs px-2.5 py-1 rounded-md text-white" style={{ backgroundColor: "var(--primary)" }}>发布</button>
                      ) : st === "已发布" ? (
                        <button onClick={() => chapterAction(c.volume, c.chapter, "withdraw")} disabled={busy} className="text-xs px-2.5 py-1 rounded-md border" style={{ borderColor: "var(--border)", color: "var(--muted-foreground)" }}>撤回</button>
                      ) : (
                        <button onClick={() => chapterAction(c.volume, c.chapter, "reissue")} disabled={busy} className="text-xs px-2.5 py-1 rounded-md border" style={{ borderColor: "var(--border)", color: "var(--muted-foreground)" }}>重发</button>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>

      {/* 连载计划 */}
      <div className="rounded-lg border" style={{ borderColor: "var(--border)", backgroundColor: "var(--card)" }}>
        <div className="flex items-center gap-2 px-4 py-3 border-b" style={{ borderColor: "var(--border)" }}>
          <h2 className="text-sm font-semibold serif" style={{ color: "var(--foreground)" }}>连载计划</h2>
          <span className="ml-auto text-[11px]" style={{ color: "var(--muted-foreground)" }}>
            每日 1 章 · 手动发布{ schedules.length ? ` · 关联 ${schedules.length} 个定时任务` : "" }
          </span>
        </div>
        <div className="p-4 flex gap-6 flex-wrap">
          {stat("更新频率", "每日 1 章 · 周一至周日")}
          {/* 这三行以前是写死的常量：明明没有自动发布，也照样显示"已开启"，
              作者会以为不点按钮也会发出去。这里改成由真实数据驱动的状态。 */}
          {stat("自动发布", "未开启 · 本产品不做无人值守发布，每章由你手动点发布")}
          {stat("发布前检查", "会标出未审校的章节，是否继续发布由你决定")}
          {(() => {
            const unreviewed = chapters.filter((c: any) => c.status === "draft").length;
            if (!unreviewed) return null;
            return (
              <div className="flex-1 min-w-[200px]">
                <b className="block text-xs" style={{ color: "var(--muted-foreground)" }}>未审校章节</b>
                <span className="block text-sm mt-1" style={{ color: "#b45309" }}>{unreviewed} 章（有正文但还没跑审校）</span>
              </div>
            );
          })()}
          {schedules.length > 0 && (
            <div className="flex-1 min-w-[200px]">
              <b className="block text-xs" style={{ color: "var(--muted-foreground)" }}>关联定时任务</b>
              <div className="mt-1 space-y-1">
                {schedules.slice(0, 3).map((s) => (
                  <div key={s.id || s.schedule_id} className="text-xs flex items-center gap-2" style={{ color: "var(--foreground)" }}>
                    <span className="w-1.5 h-1.5 rounded-full" style={{ backgroundColor: s.enabled ? "#059669" : "#9ca3af" }} />
                    {s.title || s.name}
                    <span style={{ color: "var(--muted-foreground)" }}>{s.enabled ? "已启用" : "已停用"}</span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>

      {/* 编辑信息弹窗 */}
      {editOpen && book && (
        <div className="fixed inset-0 z-50 flex items-center justify-center" style={{ backgroundColor: "rgba(0,0,0,.35)" }} onClick={() => setEditOpen(false)}>
          <div className="w-[440px] max-w-[92vw] rounded-xl p-5 shadow-xl" style={{ backgroundColor: "var(--card)", border: "1px solid var(--border)" }} onClick={(e) => e.stopPropagation()}>
            <h3 className="text-base font-semibold serif mb-3" style={{ color: "var(--foreground)" }}>编辑作品信息</h3>
            <label className="block text-xs mb-1" style={{ color: "var(--muted-foreground)" }}>标题</label>
            <input value={editForm.title} onChange={(e) => setEditForm({ ...editForm, title: e.target.value })} className="w-full px-3 py-2 mb-3 text-sm rounded-lg border outline-none" style={{ borderColor: "var(--border)", background: "var(--background)", color: "var(--foreground)" }} />
            <label className="block text-xs mb-1" style={{ color: "var(--muted-foreground)" }}>简介</label>
            <textarea rows={3} value={editForm.intro} onChange={(e) => setEditForm({ ...editForm, intro: e.target.value })} className="w-full px-3 py-2 mb-3 text-sm rounded-lg border outline-none resize-none" style={{ borderColor: "var(--border)", background: "var(--background)", color: "var(--foreground)" }} />
            <label className="block text-xs mb-1" style={{ color: "var(--muted-foreground)" }}>标签（逗号分隔）</label>
            <input value={editForm.tags} onChange={(e) => setEditForm({ ...editForm, tags: e.target.value })} className="w-full px-3 py-2 mb-3 text-sm rounded-lg border outline-none" style={{ borderColor: "var(--border)", background: "var(--background)", color: "var(--foreground)" }} />
            <label className="block text-xs mb-1" style={{ color: "var(--muted-foreground)" }}>分类</label>
            <input value={editForm.genre} onChange={(e) => setEditForm({ ...editForm, genre: e.target.value })} className="w-full px-3 py-2 mb-4 text-sm rounded-lg border outline-none" style={{ borderColor: "var(--border)", background: "var(--background)", color: "var(--foreground)" }} />
            <div className="flex justify-end gap-2">
              <button onClick={() => setEditOpen(false)} className="px-4 py-2 text-sm rounded-lg border" style={{ borderColor: "var(--border)", color: "var(--foreground)" }}>取消</button>
              <button onClick={saveEdit} disabled={busy} className="px-4 py-2 text-sm rounded-lg text-white" style={{ backgroundColor: "var(--primary)" }}>保存</button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
