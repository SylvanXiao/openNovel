"use client";

import React, { useEffect, useRef, useState } from "react";
import { api } from "@/lib/api";
import { X, Image as ImageIcon, Clapperboard, Loader2 } from "lucide-react";

type ImageResult = {
  url: string | null;
  b64_json: string | null;
  revised_prompt?: string | null;
  model: string;
};
type VideoTask = { video_id: string | null; model: string; poll_path?: string };
type VideoStatus = { status?: string | null; video_url?: string | null; error?: unknown };

interface MediaStudioProps {
  projectId: string;
  open: boolean;
  onClose: () => void;
}

const SIZES = ["1K", "2K", "3K", "4K"];
const RATIOS = ["1:1", "3:4", "4:3", "16:9", "9:16", "2:3", "3:2", "21:9"];
const ASPECTS = ["16:9", "9:16", "1:1", "4:3", "3:4", "21:9"];
const MODES: Array<{ v: "text" | "keyframe" | "reference"; label: string }> = [
  { v: "text", label: "文生视频" },
  { v: "keyframe", label: "关键帧" },
  { v: "reference", label: "参考素材" },
];

// 把多行 / 逗号分隔的 URL 文本解析成数组
function splitList(text: string): string[] {
  return text
    .split(/[\n,]/)
    .map((s) => s.trim())
    .filter(Boolean);
}

const inputCls =
  "w-full rounded-lg border px-3 py-2 text-sm outline-none focus:ring-2 transition " +
  "border-[var(--border)] bg-[var(--card)] " +
  "text-gray-900 dark:text-gray-100 focus:ring-[var(--ring)]";
const labelCls = "block text-xs font-medium mb-1 text-[var(--muted-foreground)] dark:text-[var(--muted-foreground)]";

export const MediaStudio: React.FC<MediaStudioProps> = ({ projectId, open, onClose }) => {
  const [tab, setTab] = useState<"image" | "video">("image");

  // ---- 图像 ----
  const [imgPrompt, setImgPrompt] = useState("");
  const [imgSize, setImgSize] = useState("2K");
  const [imgRatio, setImgRatio] = useState("1:1");
  const [imgRefs, setImgRefs] = useState("");
  const [imgBusy, setImgBusy] = useState(false);
  const [imgResult, setImgResult] = useState<ImageResult | null>(null);
  const [imgError, setImgError] = useState<string>("");

  // ---- 视频 ----
  const [vPrompt, setVPrompt] = useState("");
  const [vMode, setVMode] = useState<"text" | "keyframe" | "reference">("text");
  const [vSeconds, setVSeconds] = useState("5");
  const [vAspect, setVAspect] = useState("16:9");
  const [vFirst, setVFirst] = useState("");
  const [vLast, setVLast] = useState("");
  const [vRefs, setVRefs] = useState("");
  const [vAudios, setVAudios] = useState("");
  const [vBusy, setVBusy] = useState(false);
  const [vTask, setVTask] = useState<VideoTask | null>(null);
  const [vStatus, setVStatus] = useState<VideoStatus | null>(null);
  const [vError, setVError] = useState<string>("");

  const pollRef = useRef<number | null>(null);

  // 视频状态轮询：任务创建后每 3s 查一次，完成/失败或关闭时停
  useEffect(() => {
    if (!open || !vTask?.video_id || vStatus?.status === "completed" || vStatus?.status === "failed") {
      return;
    }
    let stopped = false;
    const tick = async () => {
      if (stopped) return;
      try {
        const s = await api.getVideoStatus(projectId, vTask.video_id as string);
        setVStatus({ status: s.status, video_url: s.video_url, error: s.error });
      } catch (e) {
        // 单次轮询失败忽略，等下一轮
        if (!stopped) setVError((prev) => prev || "轮询失败：" + (e as Error).message);
      }
    };
    tick();
    pollRef.current = window.setInterval(tick, 3000);
    return () => {
      stopped = true;
      if (pollRef.current) window.clearInterval(pollRef.current);
    };
  }, [open, projectId, vTask, vStatus?.status]);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  if (!open) return null;

  const imgSrc = imgResult?.b64_json
    ? `data:image/png;base64,${imgResult.b64_json}`
    : imgResult?.url || "";

  const handleImage = async () => {
    if (!imgPrompt.trim()) return setImgError("请填写提示词");
    setImgBusy(true);
    setImgError("");
    setImgResult(null);
    try {
      const refs = splitList(imgRefs);
      const res = await api.generateImage(projectId, {
        prompt: imgPrompt.trim(),
        size: imgSize,
        ratio: imgRatio,
        image: refs.length ? refs : undefined,
      });
      setImgResult(res);
      if (!res.url && !res.b64_json) setImgError("生成成功但未返回图片");
    } catch (e) {
      setImgError((e as Error).message || "生成失败");
    } finally {
      setImgBusy(false);
    }
  };

  const handleVideo = async () => {
    if (!vPrompt.trim()) return setVError("请填写提示词");
    setVBusy(true);
    setVError("");
    setVStatus(null);
    try {
      const payload: Parameters<typeof api.createVideo>[1] = {
        prompt: vPrompt.trim(),
        mode: vMode,
        seconds: vSeconds,
        aspect_ratio: vAspect,
      };
      if (vMode === "keyframe") {
        if (vFirst.trim()) payload.first_frame = vFirst.trim();
        if (vLast.trim()) payload.last_frame = vLast.trim();
      } else if (vMode === "reference") {
        const imgs = splitList(vRefs);
        const auds = splitList(vAudios);
        if (imgs.length) payload.images = imgs;
        if (auds.length) payload.audios = auds;
      }
      const task = await api.createVideo(projectId, payload);
      if (!task.video_id) throw new Error("未返回视频任务 ID");
      setVTask(task);
      setVStatus({ status: "pending" });
    } catch (e) {
      setVTask(null);
      setVError((e as Error).message || "创建视频任务失败");
    } finally {
      setVBusy(false);
    }
  };

  const videoDone = vStatus?.status === "completed";
  const videoFailed = vStatus?.status === "failed";

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/40"
      onClick={onClose}
    >
      <div
        className="w-full max-w-2xl max-h-[90vh] overflow-y-auto rounded-2xl shadow-2xl border bg-[var(--card)] border-[var(--border)]"
        onClick={(e) => e.stopPropagation()}
      >
        {/* 头部 */}
        <div className="flex items-center justify-between px-5 py-3 border-b border-[var(--border)]">
          <div className="flex items-center gap-2 font-semibold text-gray-900 dark:text-gray-100">
            <Clapperboard size={18} style={{ color: "var(--primary)" }} />
            媒体生成
            <span className="text-xs font-normal text-[var(--muted-foreground)]">Agnes</span>
          </div>
          <button onClick={onClose} className="p-1 rounded hover:bg-gray-100 dark:hover:bg-gray-700">
            <X size={18} className="text-[var(--muted-foreground)] dark:text-[var(--muted-foreground)]" />
          </button>
        </div>

        {/* Tab */}
        <div className="px-5 pt-3 flex gap-1 border-b border-[var(--border)]">
          {(["image", "video"] as const).map((t) => (
            <button
              key={t}
              onClick={() => setTab(t)}
              className={`px-3 py-1.5 text-sm rounded-t-md ${
                tab === t
                  ? "bg-[var(--muted)] dark:bg-gray-800 text-gray-900 dark:text-gray-100 font-medium border-b-2 border-[var(--primary)]"
                  : "text-[var(--muted-foreground)] dark:text-[var(--muted-foreground)]"
              }`}
            >
              {t === "image" ? "图像" : "视频"}
            </button>
          ))}
        </div>

        {/* 图像 */}
        {tab === "image" && (
          <div className="p-5 space-y-3">
            <div>
              <label className={labelCls}>提示词</label>
              <textarea
                rows={2}
                className={inputCls}
                placeholder="例如：一只水墨风格的猫坐在窗台看雨"
                value={imgPrompt}
                onChange={(e) => setImgPrompt(e.target.value)}
              />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className={labelCls}>尺寸</label>
                <select className={inputCls} value={imgSize} onChange={(e) => setImgSize(e.target.value)}>
                  {SIZES.map((s) => (
                    <option key={s} value={s}>{s}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className={labelCls}>宽高比</label>
                <select className={inputCls} value={imgRatio} onChange={(e) => setImgRatio(e.target.value)}>
                  {RATIOS.map((r) => (
                    <option key={r} value={r}>{r}</option>
                  ))}
                </select>
              </div>
            </div>
            <div>
              <label className={labelCls}>参考图 URL（可选，每行一个；≥2 张自动走多图模型）</label>
              <textarea rows={2} className={inputCls} value={imgRefs} onChange={(e) => setImgRefs(e.target.value)} />
            </div>
            <button
              onClick={handleImage}
              disabled={imgBusy}
              className="w-full flex items-center justify-center gap-2 rounded-lg px-4 py-2 text-sm font-medium text-white transition disabled:opacity-60"
              style={{ backgroundColor: "var(--primary)" }}
            >
              {imgBusy ? <Loader2 size={16} className="animate-spin" /> : <ImageIcon size={16} />}
              {imgBusy ? "生成中…" : "生成图像"}
            </button>

            {imgError && <p className="text-sm text-red-500">{imgError}</p>}
            {imgResult && (
              <div className="rounded-lg border border-[var(--border)] p-3 space-y-2">
                {imgSrc ? (
                  <img src={imgSrc} alt="generated" className="max-h-72 mx-auto rounded-lg" />
                ) : (
                  <p className="text-sm text-[var(--muted-foreground)]">未返回图片</p>
                )}
                <div className="flex items-center justify-between text-xs text-[var(--muted-foreground)] dark:text-[var(--muted-foreground)]">
                  <span>模型：{imgResult.model}</span>
                  {imgResult.url && (
                    <a href={imgResult.url} target="_blank" rel="noreferrer" className="text-[var(--primary)] hover:underline">
                      下载 / 新窗打开
                    </a>
                  )}
                </div>
              </div>
            )}
          </div>
        )}

        {/* 视频 */}
        {tab === "video" && (
          <div className="p-5 space-y-3">
            <div>
              <label className={labelCls}>提示词</label>
              <textarea
                rows={2}
                className={inputCls}
                placeholder="例如：清晨云雾中的山脉，航拍镜头"
                value={vPrompt}
                onChange={(e) => setVPrompt(e.target.value)}
              />
            </div>
            <div className="grid grid-cols-3 gap-3">
              <div>
                <label className={labelCls}>模式</label>
                <select
                  className={inputCls}
                  value={vMode}
                  onChange={(e) => setVMode(e.target.value as "text" | "keyframe" | "reference")}
                >
                  {MODES.map((m) => (
                    <option key={m.v} value={m.v}>{m.label}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className={labelCls}>时长(秒)</label>
                <select className={inputCls} value={vSeconds} onChange={(e) => setVSeconds(e.target.value)}>
                  {["4", "5", "6", "8", "10", "12"].map((s) => (
                    <option key={s} value={s}>{s}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className={labelCls}>宽高比</label>
                <select className={inputCls} value={vAspect} onChange={(e) => setVAspect(e.target.value)}>
                  {ASPECTS.map((a) => (
                    <option key={a} value={a}>{a}</option>
                  ))}
                </select>
              </div>
            </div>

            {vMode === "keyframe" && (
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className={labelCls}>首帧图 URL</label>
                  <input className={inputCls} value={vFirst} onChange={(e) => setVFirst(e.target.value)} />
                </div>
                <div>
                  <label className={labelCls}>末帧图 URL</label>
                  <input className={inputCls} value={vLast} onChange={(e) => setVLast(e.target.value)} />
                </div>
              </div>
            )}
            {vMode === "reference" && (
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className={labelCls}>参考图 URL（≤5，每行一个）</label>
                  <textarea rows={2} className={inputCls} value={vRefs} onChange={(e) => setVRefs(e.target.value)} />
                </div>
                <div>
                  <label className={labelCls}>参考音频 URL（≤3，每行一个）</label>
                  <textarea rows={2} className={inputCls} value={vAudios} onChange={(e) => setVAudios(e.target.value)} />
                </div>
              </div>
            )}

            <button
              onClick={handleVideo}
              disabled={vBusy}
              className="w-full flex items-center justify-center gap-2 rounded-lg px-4 py-2 text-sm font-medium text-white transition disabled:opacity-60"
              style={{ backgroundColor: "var(--primary)" }}
            >
              {vBusy ? <Loader2 size={16} className="animate-spin" /> : <Clapperboard size={16} />}
              {vBusy ? "创建中…" : "生成视频（异步任务）"}
            </button>

            {vError && <p className="text-sm text-red-500">{vError}</p>}

            {vTask && (
              <div className="rounded-lg border border-[var(--border)] p-3 space-y-2">
                <div className="text-xs text-[var(--muted-foreground)] dark:text-[var(--muted-foreground)]">
                  任务 {vTask.video_id} · 状态：
                  <span className={videoDone ? "text-green-500" : videoFailed ? "text-red-500" : "text-[var(--primary)]"}>
                    {vStatus?.status || "pending"}
                  </span>
                </div>
                {videoDone && vStatus?.video_url ? (
                  <video src={vStatus.video_url as string} controls className="w-full rounded-lg max-h-80" />
                ) : videoFailed ? (
                  <p className="text-sm text-red-500">
                    生成失败：{String(vStatus?.error || "未知错误")}
                  </p>
                ) : (
                  <p className="text-sm text-[var(--muted-foreground)] dark:text-[var(--muted-foreground)]">
                    <Loader2 size={14} className="inline animate-spin mr-1" />
                    生成中，自动轮询结果…
                  </p>
                )}
                {videoDone && vStatus?.video_url && (
                  <a
                    href={vStatus.video_url as string}
                    target="_blank"
                    rel="noreferrer"
                    className="block text-xs text-[var(--primary)] hover:underline"
                  >
                    在新窗口打开视频
                  </a>
                )}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
};
