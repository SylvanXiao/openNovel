# -*- coding: utf-8 -*-
"""UI 端到端验证：登录 → workspace → 🎬媒体弹窗 → 出图 → 出视频任务。
凭据 test/test123；结果截图存 ui_shots/。"""
import sys, io, json, time
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
from playwright.sync_api import sync_playwright

BASE = 'http://localhost:3000'
api_log = []

def watch(resp):
    u = resp.url
    if any(k in u for k in ('/generate-image', '/generate-video', '/video-status')):
        try:
            body = resp.json()
        except Exception:
            body = '<non-json>'
        api_log.append({'url': u.split('/projects/')[-1], 'status': resp.status, 'body': str(body)[:300]})
        print(f"[API] {resp.status} {u.split('/projects/')[-1]} -> {str(body)[:200]}")

def close_overlays(page, max_rounds=6):
    keywords = ['跳过', '知道了', '我知道了', '开始创作', '关闭', '以后再说', '不再显示']
    for _ in range(max_rounds):
        if page.locator('button[title*="媒体生成"]').is_visible():
            return True
        clicked = False
        for kw in keywords:
            loc = page.locator(f'button:has-text("{kw}")')
            if loc.count() > 0 and loc.first.is_visible():
                try:
                    loc.first.click()
                    clicked = True
                    page.wait_for_timeout(600)
                    break
                except Exception:
                    pass
        if not clicked:
            page.keyboard.press('Escape')
            page.wait_for_timeout(400)
    return page.locator('button[title*="媒体生成"]').is_visible()

with sync_playwright() as p:
    try:
        browser = p.chromium.launch(headless=True)
    except Exception:
        browser = p.chromium.launch(headless=True, channel='msedge')
    page = browser.new_page(viewport={'width': 1440, 'height': 900})
    page.on('response', watch)
    errors = []
    page.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)

    # 1. 登录
    page.goto(BASE + '/login', timeout=60000)
    page.wait_for_load_state('networkidle')
    page.fill('input[autocomplete="username"]', 'test')
    page.fill('input[autocomplete="current-password"]', 'test123')
    page.click('button[type="submit"]')
    page.wait_for_timeout(2500)
    print('STEP1 login ->', page.url)

    # 2. 预置：跳过新手引导
    page.evaluate("localStorage.setItem('opennovel-guide-seen','1')")
    page.goto(BASE + '/workspace', timeout=60000)
    page.wait_for_load_state('networkidle')
    page.wait_for_timeout(4000)
    print('STEP2 workspace ->', page.url)
    page.screenshot(path='ui_shots/04_workspace.png')

    ok = close_overlays(page)
    print('STEP2 media button visible:', ok)
    if not ok:
        page.screenshot(path='ui_shots/04b_workspace_stuck.png', full_page=True)
        print('FATAL: media button never visible')
        print('\n--- CONSOLE ERRORS ---')
        for e in errors[:10]: print(e)
        browser.close(); sys.exit(2)

    # 3. 打开媒体弹窗
    page.click('button[title*="媒体生成"]')
    page.wait_for_selector('text=生成图像', timeout=10000)
    page.screenshot(path='ui_shots/05_media_modal.png')
    print('STEP3 media modal open')

    # 4. 图像生成
    page.fill('textarea[placeholder*="水墨风格的猫"]', '一只水墨风格的猫坐在窗台看雨，雨滴顺着玻璃滑落')
    t0 = time.time()
    page.click('button:has-text("生成图像")')
    img_ok = False
    try:
        page.wait_for_selector('img[alt="generated"]', timeout=180000)
        img_ok = True
        print(f'STEP4 image generated in {time.time()-t0:.1f}s')
    except Exception:
        err = page.locator('p.text-red-500').first
        print('STEP4 image FAILED after', f'{time.time()-t0:.1f}s', 'err=', err.inner_text() if err.count() else 'N/A')
    page.screenshot(path='ui_shots/06_image_result.png', full_page=True)

    # 5. 视频任务
    page.click('button:text-is("视频")')
    page.wait_for_selector('textarea[placeholder*="清晨云雾"]', timeout=5000)
    page.fill('textarea[placeholder*="清晨云雾"]', '清晨云雾中的山脉，航拍镜头缓慢推进，光影流动')
    t0 = time.time()
    page.click('button:has-text("生成视频（异步任务）")')
    v_created = False
    try:
        page.wait_for_selector('text=/任务 .+ 状态：/', timeout=60000)
        v_created = True
        print(f'STEP5 video task created in {time.time()-t0:.1f}s')
    except Exception:
        err = page.locator('p.text-red-500').first
        print('STEP5 video create FAILED err=', err.inner_text() if err.count() else 'N/A')

    v_final = 'timeout'
    if v_created:
        deadline = time.time() + 300
        while time.time() < deadline:
            body = ' '.join(page.locator('body').inner_text().split())
            if 'completed' in body or '生成失败' in body:
                v_final = 'completed' if 'completed' in body else 'failed'
                break
            page.wait_for_timeout(3000)
        print(f'STEP5 video final status: {v_final} (waited {time.time()-t0:.0f}s)')
    page.screenshot(path='ui_shots/07_video_result.png', full_page=True)

    print('\n--- API CALLS ---')
    for a in api_log: print(a)
    print('\n--- CONSOLE ERRORS ---')
    for e in errors[:10]: print(e)
    browser.close()

print('\nE2E DONE img_ok=%s video=%s' % (img_ok, v_final if v_created else 'not_created'))
