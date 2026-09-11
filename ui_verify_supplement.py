# -*- coding: utf-8 -*-
"""补充验证：图像 <img> 真实渲染 (naturalWidth)；视频任务重试(最多3次)。"""
import sys, io, time
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
from playwright.sync_api import sync_playwright

BASE = 'http://localhost:3000'

def watch(resp):
    u = resp.url
    if any(k in u for k in ('/generate-image', '/generate-video', '/video-status')):
        try:
            body = resp.json()
        except Exception:
            body = '<non-json>'
        print(f"[API] {resp.status} {u.split('/projects/')[-1]} -> {str(body)[:160]}")

with sync_playwright() as p:
    try:
        browser = p.chromium.launch(headless=True)
    except Exception:
        browser = p.chromium.launch(headless=True, channel='msedge')
    page = browser.new_page(viewport={'width': 1440, 'height': 900})
    page.on('response', watch)

    page.goto(BASE + '/login', timeout=60000)
    page.wait_for_load_state('networkidle')
    page.fill('input[autocomplete="username"]', 'test')
    page.fill('input[autocomplete="current-password"]', 'test123')
    page.click('button[type="submit"]')
    page.wait_for_url('**/workspace**', timeout=20000)
    page.wait_for_load_state('networkidle')
    page.wait_for_timeout(3000)
    page.evaluate("localStorage.setItem('opennovel-guide-seen','1')")

    page.click('button[title*="媒体生成"]')
    page.wait_for_selector('text=生成图像', timeout=10000)

    # --- 图像：等待 <img> 完整加载并测 naturalWidth（含重试） ---
    page.fill('textarea[placeholder*="水墨风格的猫"]', '一只水墨风格的猫坐在窗台看雨')
    img_ok = False
    for attempt in range(1, 4):
        print(f'--- image attempt {attempt} ---')
        page.click('button:has-text("生成图像")')
        try:
            page.wait_for_selector('img[alt="generated"]', timeout=120000)
            img_ok = True
            print('src:', page.evaluate("document.querySelector('img[alt=\"generated\"]').src")[:120])
            break
        except Exception:
            err = page.locator('p.text-red-500').first
            print(f'attempt {attempt} failed:', (err.inner_text() if err.count() else 'N/A')[:120])
            page.wait_for_timeout(10000)

    if img_ok:
        try:
            page.wait_for_function(
                "() => { const i = document.querySelector('img[alt=\"generated\"]'); return i && i.complete && i.naturalWidth > 0; }",
                timeout=30000)
            w = page.evaluate("document.querySelector('img[alt=\"generated\"]').naturalWidth")
            h = page.evaluate("document.querySelector('img[alt=\"generated\"]').naturalHeight")
            print(f'IMG RENDERED: {w}x{h}')
        except Exception:
            print('IMG element present but NOT fully loaded within 30s (remote URL unreachable from browser?)')
        page.wait_for_timeout(1000)
        page.screenshot(path='ui_shots/08_image_rendered.png')
    else:
        print('IMAGE generation failed after retries')

    # --- 视频：重试最多 3 次 ---
    page.click('button:text-is("视频")')
    page.wait_for_selector('textarea[placeholder*="清晨云雾"]', timeout=5000)
    page.fill('textarea[placeholder*="清晨云雾"]', '清晨云雾中的山脉，航拍镜头缓慢推进，光影流动')

    v_created = False
    for attempt in range(1, 4):
        print(f'--- video attempt {attempt} ---')
        page.click('button:has-text("生成视频（异步任务）")')
        try:
            page.wait_for_selector('text=/任务 .+ 状态：/', timeout=60000)
            v_created = True
            print(f'attempt {attempt}: task created')
            break
        except Exception:
            err = page.locator('p.text-red-500').first
            msg = err.inner_text() if err.count() else 'N/A'
            print(f'attempt {attempt} failed: {msg[:120]}')
            if attempt < 3:
                page.wait_for_timeout(30000)  # 等 30s 再试
                # 清除上次的错误信息状态：重新点一次前先等按钮可用
                page.wait_for_function("() => !document.querySelector('button.disabled')", timeout=10000)

    v_final = 'timeout'
    if v_created:
        t0 = time.time()
        deadline = t0 + 300
        while time.time() < deadline:
            body = ' '.join(page.locator('body').inner_text().split())
            if 'completed' in body:
                v_final = 'completed'; break
            if '生成失败' in body:
                v_final = 'failed'; break
            page.wait_for_timeout(3000)
        print(f'video final: {v_final} (waited {time.time()-t0:.0f}s)')
    page.screenshot(path='ui_shots/09_video_final.png', full_page=True)
    browser.close()

print('\nSUPPLEMENT DONE img_rendered_checked video=%s' % (v_final if v_created else 'not_created'))
