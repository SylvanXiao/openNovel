# -*- coding: utf-8 -*-
import json, urllib.request, urllib.error

BASE = 'http://127.0.0.1:8003'

def call(path, body=None, token=None, method=None):
    req = urllib.request.Request(BASE + path, data=json.dumps(body).encode() if body is not None else None,
                                 method=method or ('POST' if body is not None else 'GET'))
    req.add_header('Content-Type', 'application/json')
    if token:
        req.add_header('Authorization', 'Bearer ' + token)
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode())

st, r = call('/auth/login', {'username': 'demo', 'password': 'demo123456'})
tok = r['token']
print('login', st)

# 取真实书 ID
st0, mkt = call('/market/books', token=tok)
real_bid = mkt['items'][0]['id']
pid = mkt['items'][0].get('project_id') or '34c603d4'
print('real book:', real_bid)

# 1 normal publish (with project_id)
st1, d1 = call('/publish/books', {'title': '审核测试书', 'intro': '一本正常的小说简介', 'genre': '科幻', 'tags': ['测试'], 'project_id': pid}, tok)
print('normal publish:', st1, d1.get('title'))

# 2 ad-blocked publish
st2, d2 = call('/publish/books', {'title': '加微信领福利', 'intro': '扫码返利', 'genre': '科幻', 'tags': [], 'project_id': pid}, tok)
print('blocked publish:', st2, str(d2.get('detail', ''))[:80])

# 3 chapter publish with bad content (real book, vol1 ch99 不存在的章节号避免污染)
st3, d3 = call(f'/publish/chapters/{real_bid}/1/99/publish', {'title': '正常章节', 'content': '兼职刷单日结赚钱'}, tok)
print('blocked chapter:', st3, str(d3.get('detail', ''))[:80])

# 4 review blocked
st4, d4 = call(f'/market/books/{real_bid}/reviews', {'content': '这个作者搞诈骗', 'rating': 1}, tok)
print('blocked review:', st4, str(d4.get('detail', ''))[:80])

# 5 update book blocked
st5, d5 = call(f'/publish/books/{real_bid}', {'intro': '裸贷广告'}, tok, 'PUT')
print('blocked update:', st5, str(d5.get('detail', ''))[:80])

# 6 normal review passes
st6, d6 = call(f'/market/books/{real_bid}/reviews', {'content': '写得不错，期待更新', 'rating': 5}, tok)
print('normal review:', st6, d6.get('content'))

# 7 normal chapter with clean content passes (vol 1 ch 99 不存在 -> 先建书再发布? 用真实书已有章节则跳过；这里直接验证 clean content 走通: 用 99 号章节注册)
st7, d7 = call(f'/publish/chapters/{real_bid}/1/99/publish', {'title': '审核通过章节', 'content': '一片宁静的星空下，少年踏上旅途。'}, tok)
print('normal chapter:', st7, d7.get('status'))

print('DONE')
