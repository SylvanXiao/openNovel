# -*- coding: utf-8 -*-
import io
p = r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\console\index.html"
s = io.open(p, encoding='utf-8').read()

# ── 1. 顶栏定时任务 Tab 加 id（上下文感知）──
old_tab = '      <button data-v="sched"><svg class="ic ic-clock"'
new_tab = '      <button data-v="sched" id="schedTab"><svg class="ic ic-clock"'
assert old_tab in s
s = s.replace(old_tab, new_tab, 1)

# ── 2. 通用视图绑定：定时任务 Tab 按上下文跳转 ──
old_bind = """document.querySelectorAll('#tabs button,[data-go-view]').forEach(el=>el.addEventListener('click',e=>{
  e.preventDefault();const v=el.dataset.v||el.dataset.goView;goView(v);}));"""
new_bind = """document.querySelectorAll('#tabs button,[data-go-view]').forEach(el=>el.addEventListener('click',e=>{
  e.preventDefault();const v=el.dataset.v||el.dataset.goView;
  if(el.id==='schedTab'){goView(document.body.classList.contains('plat')?'sched':'prj-sched');return;}
  goView(v);}));"""
assert old_bind in s
s = s.replace(old_bind, new_bind, 1)

# ── 3. CSS：本章内容卡片 ──
old_css = '/* 定时视图 */'
new_css = """.chpre{padding:14px 18px;border:1px solid var(--border);border-radius:var(--r-card);background:var(--bg);position:relative;max-height:152px;overflow:hidden}
.chpre p{font-size:14px;line-height:1.9;color:var(--ink-2);margin:0 0 8px;text-indent:2em}
.chpre::after{content:'';position:absolute;left:0;right:0;bottom:0;height:38px;background:linear-gradient(transparent,var(--bg))}
.chact{display:flex;gap:8px;align-items:center;margin-top:12px}
.chact .hint{font-size:12px;color:var(--ink-3)}

/* 定时视图 */"""
assert old_css in s
s = s.replace(old_css, new_css, 1)

# ── 4. 工作台插入「本章内容」卡片（KPI 区之后、创作流程之前）──
anchor = """          </div>

          <!-- 创作流程：8 阶段 -->"""
chapter = """          </div>

          <!-- 本章内容 -->
          <div class="panel" style="margin-top:16px">
            <header><h2 class="serif">本章内容 · 第 5 章 星际快递风波</h2><span class="sp"></span>
              <span class="tag ok">初稿中</span><span class="cnt">1,240 / 2,600 字</span></header>
            <div class="chpre">
              <p>傍晚六点的鸽巢站像一只巨大的铁肺，在暮色里一收一放。萧远行把签收单塞回工牌夹层，抬头看了眼穹顶屏——离最后一班信使号离港还有四十分钟。</p>
              <p>“星历 213 年第 117 单，”柜台后的仿生职员报出流水号，声音里带着电流的毛边，“收件人：白狐座 3 号公寓，602 室。寄件人栏……”它顿了顿，“空白。”</p>
              <p>萧远行皱了皱眉。空白单在鸽巢站不常见，但也不算罕见——真正让他警觉的，是包裹上传送带时，封签上那枚暗红色的徽记。他认得它：联盟邮政总局的密级印，上一次出现，还是在第十二舰队失联案里。</p>
            </div>
            <div class="chact">
              <button class="btn primary" data-toast="继续创作：接续本章初稿">继续创作</button>
              <button class="btn" data-toast="审校本章：由拾光执行">审校</button>
              <button class="btn" data-toast="查看章节大纲">章节大纲</button>
              <span class="sp"></span>
              <span class="hint">最近保存 14:32 · 自动续写开启</span>
            </div>
          </div>

          <!-- 创作流程：8 阶段 -->"""
assert anchor in s
s = s.replace(anchor, chapter, 1)

io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('sched tab context-aware + chapter content card added')
