# -*- coding: utf-8 -*-
import io
p = r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\console\index.html"
s = io.open(p, encoding='utf-8').read()

# ═══ 1. 市场顶部改造：发现 / 追更 / 收藏 Tab ═══
old_top = '''            <div class="mkt-top">
              <div class="mkt-head"><h2 class="serif">小说市场</h2><span class="cnt">今日新上架 12 部 · 在线读者 2.4 万</span></div>
              <div class="mkt-filters">
                <span class="seg" id="mktSeg"><span class="on">全部</span><span>科幻</span><span>悬疑</span><span>都市</span><span>玄幻</span><span>古言</span><span>已完结</span></span>
                <span class="sp"></span>
                <span class="seg" id="mktSort"><span class="on">最新上架</span><span>热度</span><span>追更最多</span></span>
                <input class="inp" style="width:190px" placeholder="搜索书名 / 作者 / 标签">
              </div>
            </div>'''
new_top = '''            <div class="mkt-top">
              <div class="mkt-head"><h2 class="serif">小说市场</h2><span class="cnt">今日新上架 12 部 · 在线读者 2.4 万</span></div>
              <div class="mkt-filters">
                <span class="seg" id="mktTabs"><span class="on" data-mt="discover">发现</span><span data-mt="follow">追更</span><span data-mt="star">收藏</span></span>
                <span class="sp"></span>
                <span class="seg" id="mktSeg"><span class="on">全部</span><span>科幻</span><span>悬疑</span><span>都市</span><span>玄幻</span><span>古言</span><span>已完结</span></span>
                <span class="seg" id="mktSort"><span class="on">最新上架</span><span>热度</span><span>追更最多</span></span>
                <input class="inp" style="width:190px" placeholder="搜索书名 / 作者 / 标签">
              </div>
            </div>
            <div id="mktFollow" style="display:none"></div>
            <div id="mktStar" style="display:none"></div>'''
assert old_top in s
s = s.replace(old_top, new_top, 1)

# 市场卡片网格包一层 mktDiscover（tab 联动用）
old_grid = '            <div class="mkt-grid" id="mktGrid">'
new_grid = '            <div class="mkt-grid" id="mktGrid">'
assert old_grid in s
# 网格结束：找到网格关闭后紧跟 </div>（mkt-home）的位置
old_grid_end = '''            </div>
          </div>

          <div class="mkt-book" id="mktBook" style="display:none">'''
new_grid_end = '''            </div>
            <div class="mkt-empty" id="mktEmpty" style="display:none">该分类下暂无作品</div>
          </div>

          <div class="mkt-book" id="mktBook" style="display:none">'''
assert old_grid_end in s
s = s.replace(old_grid_end, new_grid_end, 1)

# ═══ 2. 详情「追更 / 收藏」按钮加 id（联动用）═══
old_btns = '''              <button class="btn primary" data-toast="已加入追更 · 新章节发布会提醒你（演示）">追更</button>
              <button class="btn" data-toast="已收藏（演示）">收藏</button>'''
new_btns = '''              <button class="btn primary" id="mkFollowBtn" data-toast="已加入追更 · 新章节发布会提醒你（演示）">追更</button>
              <button class="btn" id="mkStarBtn" data-toast="已收藏（演示）">收藏</button>'''
assert old_btns in s
s = s.replace(old_btns, new_btns, 1)

# ═══ 3. CSS：追更 / 收藏列表行 ═══
old_css = '/* ── 小说内容视图：章节 / 内容 / 对话 三栏 ── */'
new_css = """.mkt-list{display:flex;flex-direction:column;gap:10px}
.mkrow{display:flex;align-items:center;gap:14px;border:1px solid var(--line);border-radius:12px;padding:12px 14px;cursor:pointer;background:var(--card)}
.mkrow:hover{border-color:var(--accent)}
.mkrow .mkcover{height:56px;width:40px;border-radius:6px;font-size:18px;flex:none}
.mkrow .mkinfo{flex:1;min-width:0}
.mkrow .mkinfo b{font-size:14px;color:var(--ink-1)}
.mkrow .mkinfo p{font-size:12px;color:var(--ink-2);margin:2px 0 0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.mkrow .mkstate{display:flex;align-items:center;gap:8px}
.mkempty{padding:40px 0;text-align:center;color:var(--ink-3);font-size:13px}

/* ── 小说内容视图：章节 / 内容 / 对话 三栏 ── */"""
assert old_css in s
s = s.replace(old_css, new_css, 1)

io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('market tabs html done')
