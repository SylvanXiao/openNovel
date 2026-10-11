# -*- coding: utf-8 -*-
"""本地能力 · 命令式示例：读取 stdin JSON {project_id, project_dir, action, instruction, params}，
统计项目已写章节数与总字数，输出 JSON。演示「本地添加插件/技能 → 运行时真实执行」挂载。"""
import sys, os, json

def main():
    raw = sys.stdin.read()
    data = json.loads(raw) if raw.strip() else {}
    root = data.get("project_dir") or ""
    chapters, total = 0, 0
    if root and os.path.isdir(root):
        chap_dir = os.path.join(root, "章节")
        if os.path.isdir(chap_dir):
            for vol in sorted(os.listdir(chap_dir)):
                vdir = os.path.join(chap_dir, vol)
                if not os.path.isdir(vdir):
                    continue
                for fn in sorted(os.listdir(vdir)):
                    if not fn.endswith(".md"):
                        continue
                    chapters += 1
                    try:
                        with open(os.path.join(vdir, fn), "r", encoding="utf-8") as f:
                            total += len(f.read())
                    except Exception:
                        continue
    print(json.dumps({"chapters": chapters, "chars": total,
                      "project_id": data.get("project_id", ""),
                      "action": data.get("action", "")}, ensure_ascii=False))

if __name__ == "__main__":
    main()
