# -*- coding: utf-8 -*-
import io
p = r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\console\index.html"
s = io.open(p, encoding='utf-8').read()

# ═══ 1. Tab 独立成行：从 .mkt-filters 移到标题下方 ═══
old_filters = '''              <div class="mkt-filters">
                <span class="seg" id="mktTabs"><span class="on" data-mt="discover">发现</span><span data-mt="follow">追更</span><span data-mt="star">收藏</span></span>
                <span class="sp"></span>
                <span class="seg" id="mktSeg"><span class="on">全部</span><span>科幻</span><span>悬疑</span><span>都市</span><span>玄幻</span><span>古言</span><span>已完结</span></span>
                <span class="seg" id="mktSort"><span class="on">最新上架</span><span>热度</span><span>追更最多</span></span>
                <input class="inp" style="width:190px" placeholder="搜索书名 / 作者 / 标签">
              </div>'''
new_filters = '''              <div class="mkt-tabsrow">
                <span class="seg" id="mktTabs"><span class="on" data-mt="discover">发现</span><span data-mt="follow">追更</span><span data-mt="star">收藏</span></span>
                <span class="sp"></span><span class="hint">发现 = 浏览全部作品；追更 = 我追更的连载；收藏 = 我收藏的作品</span>
              </div>
              <div class="mkt-filters">
                <span class="seg" id="mktSeg"><span class="on">全部</span><span>科幻</span><span>悬疑</span><span>都市</span><span>玄幻</span><span>古言</span><span>已完结</span></span>
                <span class="seg" id="mktSort"><span class="on">最新上架</span><span>热度</span><span>追更最多</span></span>
                <input class="inp" style="width:190px" placeholder="搜索书名 / 作者 / 标签">
              </div>'''
assert old_filters in s
s = s.replace(old_filters, new_filters, 1)

# ═══ 2. 详情返回行：面包屑式返回 ═══
old_back = '''            <div class="mkt-back"><button class="btn sm" id="mktBack">← 返回市场</button></div>'''
new_back = '''            <div class="mkt-back"><button class="btn sm" id="mktBack">← 返回市场</button><span class="hint" id="mktCrumb">小说市场</span></div>'''
assert old_back in s
s = s.replace(old_back, new_back, 1)

# ═══ 3. CSS：tabsrow ═══
old_css = '/* ── 小说内容视图：章节 / 内容 / 对话 三栏 ── */'
new_css = """.mkt-tabsrow{display:flex;align-items:center;gap:10px}
.mkt-tabsrow .hint{font-size:11.5px;color:var(--ink-3)}
.mkt-back{display:flex;align-items:center;gap:10px}
.mkt-back .hint{font-size:12px;color:var(--ink-3);font-weight:600}
.mkt-back .hint::before{content:'/';margin-right:4px;color:var(--ink-4)}

/* ── 小说内容视图：章节 / 内容 / 对话 三栏 ── */"""
assert old_css in s
s = s.replace(old_css, new_css, 1)

io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('mkt layout fixed')
