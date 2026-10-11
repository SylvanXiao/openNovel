# -*- coding: utf-8 -*-
"""腾讯云 DeepSeek 通道验证：章节对话（非流式）真实产出。可复跑，无副作用。"""
import json
import urllib.request
import urllib.parse

BASE = "http://127.0.0.1:8003"


def req(method, path, body=None, token=None):
    url = BASE + path
    data = json.dumps(body).encode("utf-8") if body is not None else None
    r = urllib.request.Request(url, data=data, method=method)
    r.add_header("Content-Type", "application/json")
    if token:
        r.add_header("Authorization", "Bearer " + token)
    try:
        with urllib.request.urlopen(r, timeout=180) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        return {"_http_error": e.code, "_body": e.read().decode("utf-8", "ignore")}


def main():
    # 1. 登录
    login = req("POST", "/auth/login", {"username": "demo", "password": "demo123456"})
    token = login.get("token") or (login.get("data") or {}).get("access_token")
    assert token, f"登录失败: {login}"

    # 2. 章节对话（笔墨角色 → role_model_mapping → deepseek/deepseek-flash → tokenhub）
    resp = req("POST", "/projects/34c603d4/chapter-chat", {
        "chapter_id": "1-1",
        "message": "请用一句话点评这一章的开头，并给出一个具体的修改建议。",
        "scope": "project",
    }, token)
    ok = resp.get("success")
    content = resp.get("response") or resp.get("content") or resp.get("reply") or ""
    print("CHAT_OK:", ok)
    print("CHAT_CONTENT:", content[:200].replace("\n", " "))
    if resp.get("error"):
        print("CHAT_ERROR:", resp.get("error"))
    assert ok and content.strip(), f"章节对话未真实产出: {resp}"


if __name__ == "__main__":
    main()
    print("RESULT: ALL_PASS")
