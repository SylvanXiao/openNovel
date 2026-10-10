# -*- coding: utf-8 -*-
"""三档自动调用策略验证：档位读写 + 只读能力分档 + 发布能力确认/执行。"""
import json
import urllib.request

BASE = "http://localhost:8003"
TOKEN = ""


def req(method, path, body=None, headers=None):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    h = {"Content-Type": "application/json", **({} if headers is None else headers)}
    r = urllib.request.Request(BASE + path, data=data, method=method, headers=h)
    try:
        with urllib.request.urlopen(r, timeout=30) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode("utf-8"))
        except Exception:
            return e.code, {}


def login():
    global TOKEN
    s, r = req("POST", "/auth/login", {"username": "demo", "password": "demo123456"})
    TOKEN = r["token"]
    return s, r


def auth_headers():
    return {"Authorization": "Bearer " + TOKEN}


results = []

# 1. 登录 + 默认档位
s, r = login()
results.append(("登录", s))
s, r = req("GET", "/agent/policy", headers=auth_headers())
results.append(("默认档位", s, r.get("policy")))
default_pol = r.get("policy")

# 2. 档位切换 C（全部确认）
s, r = req("PUT", "/agent/policy", {"policy": "confirm"}, auth_headers())
results.append(("切到C", s, r.get("policy")))
s, r = req("GET", "/agent/policy", headers=auth_headers())
results.append(("C读取", s, r.get("policy")))

# 3. C 档：只读能力 query_setting → confirm 预览（不执行）
s, r = req("POST", "/intent/execute", {"project_id": "34c603d4", "intent": {"action": "query_setting", "params": {}, "reply": "查一下设定"}}, auth_headers())
results.append(("C档只读", s, r.get("policy"), r.get("requires_confirmation"), r.get("capability")))

# 4. C 档：确认后执行 query_setting（confirmed=true 放行）
s, r = req("POST", "/intent/execute", {"project_id": "34c603d4", "confirmed": True, "intent": {"action": "query_setting", "params": {}, "reply": "查一下设定"}}, auth_headers())
results.append(("C档确认后执行", s, r.get("policy"), r.get("success"), (r.get("result_text") or "")[:30]))

# 5. B 档（默认）：只读能力 → 自动执行
s, r = req("PUT", "/agent/policy", {"policy": "balanced"}, auth_headers())
results.append(("切回B", s))
s, r = req("POST", "/intent/execute", {"project_id": "34c603d4", "intent": {"action": "query_setting", "params": {}, "reply": "查设定"}}, auth_headers())
results.append(("B档只读自动", s, r.get("policy"), r.get("requires_confirmation"), (r.get("result_text") or "")[:30]))

# 6. B 档：publish（外部副作用）→ confirm 预览
s, r = req("POST", "/intent/execute", {"project_id": "34c603d4", "intent": {"action": "publish", "params": {"title": "三档策略测试书"}, "reply": "发布"}}, auth_headers())
results.append(("B档发布预览", s, r.get("policy"), r.get("requires_confirmation"), r.get("capability")))

# 7. B 档：确认后执行 publish（真实建书，审核通过）→ 清理（下架测试书）
s, r = req("POST", "/intent/execute", {"project_id": "34c603d4", "confirmed": True, "intent": {"action": "publish", "params": {"title": "三档策略测试书", "genre": "科幻"}, "reply": "发布"}}, auth_headers())
results.append(("B档发布确认执行", s, r.get("success"), (r.get("result_text") or "")[:30]))
book_id = r.get("book_id")
if book_id:
    s2, r2 = req("POST", f"/publish/books/{book_id}/down", headers=auth_headers())
    results.append(("清理测试书", s2))

# 8. A 档：publish 直接自动执行（不确认）
s, r = req("PUT", "/agent/policy", {"policy": "auto"}, auth_headers())
results.append(("切到A", s))
s, r = req("POST", "/intent/execute", {"project_id": "34c603d4", "intent": {"action": "publish", "params": {"title": "三档策略测试书A档", "genre": "科幻"}, "reply": "发布"}}, auth_headers())
results.append(("A档发布自动", s, r.get("policy"), r.get("requires_confirmation"), (r.get("result_text") or "")[:30]))
book_id2 = r.get("book_id")
if book_id2:
    s2, r2 = req("POST", f"/publish/books/{book_id2}/down", headers=auth_headers())
    results.append(("清理测试书A", s2))

# 9. 回归默认档位 B
s, r = req("PUT", "/agent/policy", {"policy": "balanced"}, auth_headers())
results.append(("回归B", s, r.get("policy")))

for row in results:
    print(json.dumps(row, ensure_ascii=False))
