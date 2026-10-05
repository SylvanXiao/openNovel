# -*- coding: utf-8 -*-
"""原型 v1.5c patch：小说市场书评评分（P2 提前落地）
- 发现页卡片加星级
- 详情头加均分 + 去评分
- 详情页阅读区下加书评 panel（列表 + 写书评 + 空态）
"""
import io
P = r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\console\index.html"
s = io.open(P, encoding='utf-8').read()

def rep(old, new, must=1):
    global s
    n = s.count(old)
    assert n == must, 'anchor %d != %d: %r' % (n, must, old[:60])
    s = s.replace(old, new)

# 1. 卡片星级（8 张卡，评分各不相同）
cards = [
    ('<div class="mkfoot"><span class="tag ok">连载中</span><span>4 章</span><span>追更 3.2k</span><span>热度 86万</span></div>', '<div class="mkfoot"><span class="tag ok">连载中</span><span class="ms">★4.8</span><span>4 章</span><span>追更 3.2k</span><span>热度 86万</span></div>'),
    ('<div class="mkfoot"><span class="tag ok">连载中</span><span>128 章</span><span>追更 12.8k</span><span>热度 320万</span></div>', '<div class="mkfoot"><span class="tag ok">连载中</span><span class="ms">★4.9</span><span>128 章</span><span>追更 12.8k</span><span>热度 320万</span></div>'),
    ('<div class="mkfoot"><span class="tag ok">连载中</span><span>56 章</span><span>追更 8.6k</span><span>热度 145万</span></div>', '<div class="mkfoot"><span class="tag ok">连载中</span><span class="ms">★4.6</span><span>56 章</span><span>追更 8.6k</span><span>热度 145万</span></div>'),
    ('<div class="mkfoot"><span class="tag neu">已完结</span><span>88 章</span><span>追更 15.4k</span><span>热度 268万</span></div>', '<div class="mkfoot"><span class="tag neu">已完结</span><span class="ms">★4.7</span><span>88 章</span><span>追更 15.4k</span><span>热度 268万</span></div>'),
    ('<div class="mkfoot"><span class="tag ok">连载中</span><span>34 章</span><span>追更 5.2k</span><span>热度 92万</span></div>', '<div class="mkfoot"><span class="tag ok">连载中</span><span class="ms">★4.5</span><span>34 章</span><span>追更 5.2k</span><span>热度 92万</span></div>'),
    ('<div class="mkfoot"><span class="tag ok">连载中</span><span>210 章</span><span>追更 22.1k</span><span>热度 540万</span></div>', '<div class="mkfoot"><span class="tag ok">连载中</span><span class="ms">★4.9</span><span>210 章</span><span>追更 22.1k</span><span>热度 540万</span></div>'),
    ('<div class="mkfoot"><span class="tag neu">已完结</span><span>42 章</span><span>追更 9.8k</span><span>热度 176万</span></div>', '<div class="mkfoot"><span class="tag neu">已完结</span><span class="ms">★4.6</span><span>42 章</span><span>追更 9.8k</span><span>热度 176万</span></div>'),
    ('<div class="mkfoot"><span class="tag warn">审核中</span><span>0 章</span><span>追更 —</span><span>热度 —</span></div>', '<div class="mkfoot"><span class="tag warn">审核中</span><span class="ms">—</span><span>0 章</span><span>追更 —</span><span>热度 —</span></div>'),
]
for o, n in cards:
    rep(o, n)

# 2. 详情头：统计行加评分 + 右侧加「去评分」按钮
rep('''                <div class="mk-stats"><span id="mkAuthor">肖辉 · 作者</span><span id="mkStats">连载中 · 4 章 · 追更 3.2k · 热度 86万</span></div>
              </div>
              <span class="sp"></span>''',
    '''                <div class="mk-stats"><span id="mkAuthor">肖辉 · 作者</span><span id="mkStats">连载中 · 4 章 · 追更 3.2k · 热度 86万</span><span class="ms big" id="mkScore">★ 4.8 · 326 人评分</span></div>
              </div>
              <span class="sp"></span>
              <button class="btn" id="mkRateBtn" data-toast="评分已提交：★★★★★ 5.0（演示）">去评分</button>''')

# 3. 阅读区后插书评 panel（mkt-book 闭合前）
rep('''              </section>
            </div>
          </div>
        </div>

        <!-- ══ 发布视图：作品上架 + 章节发布 + 连载计划 ══ -->''',
    '''              </section>
            </div>
            <div class="mkt-comments">
              <header><h3>书评</h3><span class="cnt" id="mkCmtCnt">326 人评分 · 均分 ★4.8</span><span class="sp"></span><button class="btn sm" id="mkCmtBtn" data-toast="写书评：星级 + 短评，发布后即时可见（演示）">写书评</button></header>
              <div class="cmt-item"><span class="cmt-av" style="background:linear-gradient(140deg,#176C6B,#0F4C4B)">枕</span><div class="cmt-mid"><div class="cmt-hd"><b>枕上书虫</b><span class="ms">★★★★★</span><span class="cnt">09-28</span><span class="sp"></span><button class="btn sm" data-toast="已点赞（演示）">赞 128</button></div><p>星际快递 + 旧案谜团，轻幽默外壳下伏笔埋得很稳，第 4 章反转有惊喜。</p></div></div>
              <div class="cmt-item"><span class="cmt-av" style="background:linear-gradient(140deg,#8A6FA0,#5B3A6E)">鸽</span><div class="cmt-mid"><div class="cmt-hd"><b>鸽巢常客</b><span class="ms">★★★★☆</span><span class="cnt">09-30</span><span class="sp"></span><button class="btn sm" data-toast="已点赞（演示）">赞 46</button></div><p>节奏舒服，主角立得住。希望下一章别拖更。</p></div></div>
              <div class="cmt-more" id="mkCmtMore">查看全部 32 条书评 →</div>
            </div>
          </div>
        </div>

        <!-- ══ 发布视图：作品上架 + 章节发布 + 连载计划 ══ -->''')

# 4. CSS：星级与书评样式（插在 .mkcard:hover 样式后）
rep('''.mkcard:hover{box-shadow:0 8px 22px rgba(0,0,0,.12);border-color:var(--accent)}''',
    '''.mkcard:hover{box-shadow:0 8px 22px rgba(0,0,0,.12);border-color:var(--accent)}
            .ms{color:#D99A2B;font-weight:600;letter-spacing:.3px}
            .ms.big{font-size:13.5px}
            .mkt-comments{margin-top:14px;background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:14px 16px}
            .mkt-comments header{display:flex;align-items:center;gap:8px;margin-bottom:10px}
            .mkt-comments .cmt-item{display:flex;gap:10px;padding:10px 0;border-top:1px dashed var(--line)}
            .mkt-comments .cmt-item:first-of-type{border-top:0}
            .cmt-av{width:30px;height:30px;border-radius:50%;flex:none;display:flex;align-items:center;justify-content:center;color:#fff;font-size:13px;font-family:var(--serif)}
            .cmt-mid{flex:1;min-width:0}
            .cmt-hd{display:flex;align-items:center;gap:8px;font-size:12.5px}
            .cmt-mid p{margin:4px 0 0;color:var(--ink-2);font-size:13px;line-height:1.65}
            .cmt-more{text-align:center;color:var(--accent);font-size:12.5px;padding:8px 0 2px;cursor:pointer}''')

io.open(P, 'w', encoding='utf-8').write(s)
print('OK v1.5c applied')
