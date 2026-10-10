# -*- coding: utf-8 -*-
"""商用第一层验证脚本：账号安全 + 作品归属 + 数据持久化（重启后仍存在）"""
import json
import urllib.request
import urllib.error

BASE = "http://127.0.0.1:8003"


def call(method, path, body=None, token=None):
    url = BASE + path
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", "Bearer " + token)
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode("utf-8"))
        except Exception:
            return e.code, {}


results = []


def rec(name, ok, detail=""):
    results.append((name, ok, detail))
    print(("PASS" if ok else "FAIL"), name, detail)


# 1. 登录 demo
st, r = call("POST", "/auth/login", {"username": "demo", "password": "demo123456"})
tok = r.get("token", "") if st == 200 else ""
rec("demo 登录", st == 200 and bool(tok), f"st={st}")

# 2. token 续期：新旧 token 同时有效（多端不互踢）
st2, r2 = call("POST", "/auth/refresh", token=tok)
new_tok = r2.get("token", "") if st2 == 200 else ""
st_old, _ = call("GET", "/auth/me", token=tok)
st_new, _ = call("GET", "/auth/me", token=new_tok)
rec("token 滚动续期(旧token保留)", st2 == 200 and st_old == 200 and st_new == 200, f"refresh={st2} old_me={st_old} new_me={st_new}")

# 3. 注册校验
import time
uname = "t_%d" % int(time.time())
st3, r3 = call("POST", "/auth/register", {"username": uname, "password": "abcdefg"})          # 密码 <8
st4, r4 = call("POST", "/auth/register", {"username": uname, "password": "12345678"})          # 纯数字
st5, r5 = call("POST", "/auth/register", {"username": "x", "password": "abc12345"})            # 用户名过短
st6, r6 = call("POST", "/auth/register", {"username": uname, "password": "abc12345"})          # 合法 → 成功
rec("注册参数校验", st3 == 400 and st4 == 400 and st5 == 400 and st6 == 200,
   f"short={st3} digit={st4} shortuser={st5} ok={st6}")
u2_token = r6.get("token", "") if st6 == 200 else ""

# 4. 登录限流：临时用户连续 5 次错密码 → 第 6 次被限流
rate_user = "rt_%d" % int(time.time())
fails = [call("POST", "/auth/login", {"username": rate_user, "password": "wrong123"})[0] for _ in range(5)]
st7, r7 = call("POST", "/auth/login", {"username": rate_user, "password": "wrong123"})
rec("登录失败限流", all(s == 401 for s in fails) and st7 == 401 and "失败次数过多" in str(r7),
   f"fails={fails} locked={st7} msg={r7.get('error','')[:20]}")

# 5. 作品归属校验（用新 token）
st8, r8 = call("POST", "/publish/books", {
    "project_id": "34c603d4", "title": "归属测试书_%d" % int(time.time()),
    "genre": "科幻", "tags": ["测试"], "intro": "归属校验用",
}, token=new_tok)
bid = r8.get("id", "") if st8 == 200 else ""
st9, r9 = call("PUT", f"/publish/books/{bid}", {"title": "被他人篡改"}, token=u2_token)
st10, _ = call("PUT", f"/publish/books/{bid}", {"title": "归属测试书_改名"}, token=new_tok)
rec("作品归属校验(非owner 403)", st8 == 200 and st9 == 403 and st10 == 200,
   f"create={st8} other_edit={st9} owner_edit={st10}")

# 6. 持久化：市场书库可读（重启后数据仍在 SQLite）
st11, r11 = call("GET", "/market/books", token=new_tok)
cnt = len(r11) if st11 == 200 else -1
rec("市场书库可读(重启后持久)", st11 == 200 and cnt >= 6, f"books={cnt}")

print("\n=== SUMMARY ===")
print("TOTAL", len(results), "PASS", sum(1 for _, ok, _ in results if ok), "FAIL", sum(1 for _, ok, _ in results if not ok))
