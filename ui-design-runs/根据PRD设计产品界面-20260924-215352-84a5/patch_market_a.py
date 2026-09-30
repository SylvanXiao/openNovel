# -*- coding: utf-8 -*-
import io
p = r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\console\index.html"
s = io.open(p, encoding='utf-8').read()

# ═══ 1. 侧栏「创作工具」组加「小说市场」入口（平台级）═══
old_side_ability = '<a href="#" data-go-view="ability" title="能力：技能 / 插件 / MCP">'
new_side_ability = '<a href="#" data-go-view="market" title="小说市场：浏览平台已发布作品"><svg class="ic ic-storefront" viewBox="0 0 256 256" fill="currentColor"><path d="M232,88a8,8,0,0,1-2.34-5.66h0a8,8,0,0,0-2.33-5.65l-.2-.2c-.06-.05-.12-.11-.18-.16L188.9,41.51a8,8,0,0,0-11.31,0L163.29,55.78a7.93,7.93,0,0,1-6.29,2.19,8,8,0,0,1-5.63-3.05l-9.76-12.09a8,8,0,0,0-12.42,0L119.43,54.92a8,8,0,0,1-11.92,0L97.75,42.83a8,8,0,0,0-11.9,0L54.44,74.24a8,8,0,0,0-2.42,5.71v0A8,8,0,0,1,44,88h-4a8,8,0,0,0-8,8v40a8,8,0,0,0,8,8h4v72a8,8,0,0,0,8,8H80a8,8,0,0,0,8-8V168h80v56a8,8,0,0,0,8,8h28a8,8,0,0,0,8-8V144h4a8,8,0,0,0,8-8V96A8,8,0,0,0,232,88ZM40,128V96h40v32Zm56,72V40h8v56h40V40h8V200ZM96,80V40h40v40Zm120,48H176V96h40Zm0,80H168V160h48Z"/></svg><span>小说市场</span></a>\n    <a href="#" data-go-view="ability" title="能力：技能 / 插件 / MCP">'
assert old_side_ability in s
s = s.replace(old_side_ability, new_side_ability, 1)

# ═══ 2. 平台标题注册 market ═══
old_pt = "general:['通用 · 设置','平台级 · 账号 / 快捷键 / 数据与隐私']};"
new_pt = "general:['通用 · 设置','平台级 · 账号 / 快捷键 / 数据与隐私'],market:['小说市场 · 平台级','平台级 · 浏览作者发布的作品']};"
assert old_pt in s
s = s.replace(old_pt, new_pt, 1)

# ═══ 3. 市场视图（插在发布视图前）═══
old_anchor = '        <!-- ══ 发布视图：作品上架 + 章节发布 + 连载计划 ══ -->'
mkt_v = '''        <!-- ══ 小说市场：首页 + 作品详情阅读 ══ -->
        <div class="view" id="v-market">
          <div class="mkt-home">
            <div class="mkt-top">
              <div class="mkt-head"><h2 class="serif">小说市场</h2><span class="cnt">今日新上架 12 部 · 在线读者 2.4 万</span></div>
              <div class="mkt-filters">
                <span class="seg" id="mktSeg"><span class="on">全部</span><span>科幻</span><span>悬疑</span><span>都市</span><span>玄幻</span><span>古言</span><span>已完结</span></span>
                <span class="sp"></span>
                <span class="seg" id="mktSort"><span class="on">最新上架</span><span>热度</span><span>追更最多</span></span>
                <input class="inp" style="width:190px" placeholder="搜索书名 / 作者 / 标签">
              </div>
            </div>
            <div class="mkt-grid" id="mktGrid">
              <div class="mkcard" data-bk="xiao" data-cat="科幻">
                <div class="mkcover" style="background:linear-gradient(135deg,#176C6B,#0F4C4B)">萧</div>
                <div class="mkinfo"><b>萧远行传奇</b><span class="mkauth">肖辉 · 科幻</span><p>鸽巢站信使的星际快递与旧案谜团。第 5 章连载中。</p></div>
                <div class="mkfoot"><span class="tag ok">连载中</span><span>4 章</span><span>追更 3.2k</span><span>热度 86万</span></div>
              </div>
              <div class="mkcard" data-bk="xinghai" data-cat="科幻">
                <div class="mkcover" style="background:linear-gradient(135deg,#3A4A63,#1E2A3A)">星</div>
                <div class="mkinfo"><b>星海拾荒人</b><span class="mkauth">洛长风 · 科幻</span><p>拾荒者驾驶锈铁船在碎星带讨生活，直到捞起一枚活体AI。</p></div>
                <div class="mkfoot"><span class="tag ok">连载中</span><span>128 章</span><span>追更 12.8k</span><span>热度 320万</span></div>
              </div>
              <div class="mkcard" data-bk="changan" data-cat="古言">
                <div class="mkcover" style="background:linear-gradient(135deg,#8A6FA0,#5B3A6E)">长</div>
                <div class="mkinfo"><b>长安夜雨录</b><span class="mkauth">顾清欢 · 古言</span><p>雨夜长安，更鼓声里藏着旧年冤案与一场错位的婚约。</p></div>
                <div class="mkfoot"><span class="tag ok">连载中</span><span>56 章</span><span>追更 8.6k</span><span>热度 145万</span></div>
              </div>
              <div class="mkcard" data-bk="lifadian" data-cat="都市">
                <div class="mkcover" style="background:linear-gradient(135deg,#2F2B26,#4A4238)">深</div>
                <div class="mkinfo"><b>深巷理发店</b><span class="mkauth">白夜行 · 都市灵异</span><p>每把剪刀都剪掉一段执念。88 章全本完结，放心追。</p></div>
                <div class="mkfoot"><span class="tag neu">已完结</span><span>88 章</span><span>追更 15.4k</span><span>热度 268万</span></div>
              </div>
              <div class="mkcard" data-bk="huangyuan" data-cat="科幻">
                <div class="mkcover" style="background:linear-gradient(135deg,#5B4BD1,#2E2A6E)">荒</div>
                <div class="mkinfo"><b>荒原电台</b><span class="mkauth">苏木 · 废土</span><p>末世第七年，最后一座电台每晚播报「今日无人来信」。</p></div>
                <div class="mkfoot"><span class="tag ok">连载中</span><span>34 章</span><span>追更 5.2k</span><span>热度 92万</span></div>
              </div>
              <div class="mkcard" data-bk="dangpu" data-cat="玄幻">
                <div class="mkcover" style="background:linear-gradient(135deg,#B77A16,#8A5A0E)">异</div>
                <div class="mkinfo"><b>异界当铺</b><span class="mkauth">沉舟 · 玄幻</span><p>当铺不收金玉，只收记忆、气运与来世。三界唯一分号。</p></div>
                <div class="mkfoot"><span class="tag ok">连载中</span><span>210 章</span><span>追更 22.1k</span><span>热度 540万</span></div>
              </div>
              <div class="mkcard" data-bk="wuye" data-cat="悬疑">
                <div class="mkcover" style="background:linear-gradient(135deg,#4B4561,#26223A)">午</div>
                <div class="mkinfo"><b>午夜图书馆</b><span class="mkauth">林晚 · 悬疑</span><p>凌晨的图书馆不借书，只借「还没发生的噩梦」。</p></div>
                <div class="mkfoot"><span class="tag neu">已完结</span><span>42 章</span><span>追更 9.8k</span><span>热度 176万</span></div>
              </div>
              <div class="mkcard" data-bk="wudu" data-cat="都市">
                <div class="mkcover" style="background:linear-gradient(135deg,#C4633F,#7A3A22)">雾</div>
                <div class="mkinfo"><b>雾都来信</b><span class="mkauth">肖辉 · 悬疑</span><p>冷硬的雾都里，每封信都指向一桩未结的案。</p></div>
                <div class="mkfoot"><span class="tag warn">审核中</span><span>0 章</span><span>追更 —</span><span>热度 —</span></div>
              </div>
            </div>
          </div>

          <div class="mkt-book" id="mktBook" style="display:none">
            <div class="mkt-back"><button class="btn sm" id="mktBack">← 返回市场</button></div>
            <div class="mkt-book-hd">
              <div class="pub-cover" id="mkCover" style="width:88px;height:118px;font-size:28px">萧</div>
              <div class="pub-info">
                <h3 id="mkTitle" class="serif">萧远行传奇</h3>
                <div class="pub-tags" id="mkTags"></div>
                <p id="mkDesc">鸽巢站的信使萧远行，在星际快递与旧案谜团之间奔走。</p>
                <div class="mk-stats"><span id="mkAuthor">肖辉 · 作者</span><span id="mkStats">连载中 · 4 章 · 追更 3.2k · 热度 86万</span></div>
              </div>
              <span class="sp"></span>
              <button class="btn primary" data-toast="已加入追更 · 新章节发布会提醒你（演示）">追更</button>
              <button class="btn" data-toast="已收藏（演示）">收藏</button>
            </div>
            <div class="mkt-read">
              <aside class="mkt-toc">
                <div class="nchd">章节目录<span class="cnt" id="mkTocCnt">4 章</span></div>
                <div id="mkToc"></div>
              </aside>
              <section class="mkt-body">
                <div class="mkt-nvbar"><button class="btn sm" id="mkPrev">← 上一章</button><span class="sp"></span><span id="mkChTitle" style="font-size:15px;font-family:var(--serif);color:var(--ink-1)">第 1 章 · 初入鸽巢站</span><span class="sp"></span><button class="btn sm" id="mkNext">下一章 →</button></div>
                <div class="mkt-text" id="mkBody"></div>
              </section>
            </div>
          </div>
        </div>

        <!-- ══ 发布视图：作品上架 + 章节发布 + 连载计划 ══ -->'''
assert old_anchor in s
s = s.replace(old_anchor, mkt_v, 1)

# ═══ 4. CSS ═══
old_css = '/* ── 小说内容视图：章节 / 内容 / 对话 三栏 ── */'
new_css = """.mkt-home{display:flex;flex-direction:column;gap:14px}
.mkt-head{display:flex;align-items:baseline;gap:10px}
.mkt-head h2{font-size:18px;color:var(--ink-1)}
.mkt-head .cnt{font-size:12px;color:var(--ink-3)}
.mkt-filters{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.mkt-grid{display:grid;grid-template-columns:repeat(4,1fr);gap:14px}
@media (max-width:1280px){.mkt-grid{grid-template-columns:repeat(3,1fr)}}
@media (max-width:900px){.mkt-grid{grid-template-columns:repeat(2,1fr)}}
.mkcard{border:1px solid var(--line);border-radius:12px;padding:12px;display:flex;flex-direction:column;gap:10px;cursor:pointer;background:var(--card);transition:box-shadow .15s}
.mkcard:hover{box-shadow:0 8px 22px rgba(0,0,0,.12);border-color:var(--accent)}
.mkcover{height:130px;border-radius:8px;display:flex;align-items:center;justify-content:center;color:#fff;font-size:34px;font-weight:700;font-family:var(--serif)}
.mkinfo{display:flex;flex-direction:column;gap:3px}
.mkinfo b{font-size:14px;color:var(--ink-1)}
.mkinfo .mkauth{font-size:11.5px;color:var(--ink-3)}
.mkinfo p{font-size:12px;color:var(--ink-2);line-height:1.55;margin:0;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.mkfoot{display:flex;align-items:center;gap:8px;font-size:11px;color:var(--ink-3);flex-wrap:wrap}
.mkfoot .tag{font-size:10.5px}
.mkt-book{display:flex;flex-direction:column;gap:14px}
.mkt-back{display:flex}
.mkt-book-hd{display:flex;gap:16px;align-items:center;padding:10px 2px}
.mk-stats{display:flex;gap:12px;font-size:12px;color:var(--ink-2);flex-wrap:wrap}
.mk-stats b{color:var(--ink-1)}
.mkt-read{display:flex;min-height:0;gap:0;border:1px solid var(--line);border-radius:14px;overflow:hidden;background:var(--card)}
.mkt-toc{width:220px;flex:none;border-right:1px solid var(--line);padding:14px 10px;display:flex;flex-direction:column;gap:4px;max-height:520px;overflow:auto}
.mkt-toc .nchd{font-size:12.5px;font-weight:600;color:var(--ink-2);padding:4px 8px 10px;display:flex;justify-content:space-between}
.mkt-toc .nci{font-size:13px}
.mkt-body{flex:1;min-width:0;display:flex;flex-direction:column}
.mkt-nvbar{display:flex;align-items:center;gap:10px;padding:12px 16px;border-bottom:1px solid var(--line)}
.mkt-text{flex:1;padding:22px 34px;font-size:15px;line-height:2;color:var(--ink-1);max-height:480px;overflow:auto;white-space:pre-wrap}

/* ── 小说内容视图：章节 / 内容 / 对话 三栏 ── */"""
assert old_css in s
s = s.replace(old_css, new_css, 1)

io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('market added')
