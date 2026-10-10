# -*- coding: utf-8 -*-
"""PATCH 编辑 + POST import 全链路实测（绕开 PowerShell 中文乱码）"""
import json, urllib.request, urllib.error

BASE = "http://127.0.0.1:8003"

def req(method, path, body=None, token=None):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    r = urllib.request.Request(BASE + path, data=data, method=method)
    r.add_header("Content-Type", "application/json")
    if token:
        r.add_header("Authorization", "Bearer " + token)
    try:
        with urllib.request.urlopen(r, timeout=20) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode("utf-8") or "{}")

# 1) 登录
s, d = req("POST", "/auth/login", {"username": "demo", "password": "demo123456"})
print("login:", s, d.get("token") and "OK")
tok = d.get("token")

# 2) PATCH 编辑现有项目 34c603d4
s, d = req("PATCH", "/projects/34c603d4", {"name": "萧远行传奇", "style": "热血"}, tok)
print("patch:", s, d.get("success"), d.get("project", {}).get("name"), d.get("project", {}).get("style"))

# 3) import 导入
imp = {
    "name": "导入测试本",
    "genre": "玄幻",
    "style": "热血",
    "target_words": 300000,
    "chapter_words": 2500,
    "volume_count": 4,
    "idea": "导入的创作构思",
}
s, d = req("POST", "/projects/import", {"project": imp, "idea": "导入的创作构思"}, tok)
print("import:", s, d.get("success"), d.get("project", {}).get("project_id"), d.get("project", {}).get("name"))
pid = d.get("project", {}).get("project_id")

# 4) 列表确认归属
s, d = req("GET", "/projects", None, tok)
names = [p.get("name") for p in d.get("projects", [])]
print("list contains imported:", "导入测试本" in names, "total:", len(names))

# 5) 回收站链路复用：软删导入项目 → 彻底删除（清理）
if pid:
    s, d = req("DELETE", f"/projects/{pid}", None, tok)
    print("soft-del:", s, d.get("success"))
    s, d = req("DELETE", f"/projects/{pid}/permanent", None, tok)
    print("permanent:", s, d.get("success"))
    s, d = req("GET", "/projects?scope=recycle", None, tok)
    ids = [p.get("project_id") for p in d.get("projects", [])]
    print("recycle clean:", pid not in ids)
