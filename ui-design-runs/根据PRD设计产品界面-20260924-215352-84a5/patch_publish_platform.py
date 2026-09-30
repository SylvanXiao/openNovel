# -*- coding: utf-8 -*-
import io
p = r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\console\index.html"
s = io.open(p, encoding='utf-8').read()

# ═══ 1. 顶栏新增「发布」Tab（对话 与 定时任务 之间）═══
old_tab = '      <button data-v="sched" id="schedTab"><svg class="ic ic-clock"'
new_tab = '''      <button data-v="publish"><svg class="ic ic-rocket" viewBox="0 0 256 256" fill="currentColor"><path d="M221.66,133.66l-72,72a8,8,0,0,1-11.32-11.32L196.69,136H40a8,8,0,0,1,0-16H196.69L138.34,61.66a8,8,0,0,1,11.32-11.32l72,72A8,8,0,0,1,221.66,133.66Z"/></svg>发布</button>
      <button data-v="sched"><svg class="ic ic-clock"'''
assert old_tab in s
s = s.replace(old_tab, new_tab, 1)

# ═══ 2. 发布视图（插在小说内容视图前）═══
old_anchor = '        <!-- ══ 小说内容视图：章节列表 + 内容编辑 + 章节对话 ══ -->'
pub_v = '''        <!-- ══ 发布视图：作品上架 + 章节发布 + 连载计划 ══ -->
        <div class="view" id="v-publish">
          <div class="pub-wrap">
            <div class="panel">
              <header><h2 class="serif">作品上架</h2><span class="sp"></span><span class="tag ok">连载中</span><span class="cnt">发布于本平台 · 对外可见</span></header>
              <div class="pub-book">
                <div class="pub-cover">萧</div>
                <div class="pub-info">
                  <h3>萧远行传奇</h3>
                  <div class="pub-tags"><span class="tag neu">科幻</span><span class="tag neu">轻松幽默</span><span class="tag neu">星际快递</span></div>
                  <p>鸽巢站的信使萧远行，在星际快递与旧案谜团之间奔走。第 5 章连载中，全书 6 章。</p>
                </div>
                <span class="sp"></span>
                <button class="btn" data-toast="编辑作品信息：封面 / 简介 / 分类（演示）">编辑信息</button>
                <button class="btn primary" data-toast="作品已提交本平台审核（演示）">上架</button>
              </div>
            </div>

            <div class="panel">
              <header><h2>章节发布</h2><span class="sp"></span>
                <button class="btn sm" data-toast="批量发布：已选章节将依次发布（演示）">批量发布</button>
                <button class="btn sm primary" id="pubSchedBtn" data-toast="已创建项目定时任务：每日 21:00 发布最新章节，可在 定时任务 Tab 管理（演示）">定时发布</button>
              </header>
              <div class="pad">
                <table>
                  <thead><tr><th style="width:14%">章节</th><th style="width:34%">标题</th><th>状态</th><th style="width:22%">发布时间</th><th style="width:70px"></th></tr></thead>
                  <tbody id="pubtbody">
                    <tr data-pub="done"><td>第 1 章</td><td><span class="ttl">初入鸽巢站</span></td><td><span class="tag ok">已发布</span></td><td>09-20 21:00</td><td><span class="op" data-toast="已下架（演示）">下架</span></td></tr>
                    <tr data-pub="done"><td>第 2 章</td><td><span class="ttl">第一单生意</span></td><td><span class="tag ok">已发布</span></td><td>09-21 21:00</td><td><span class="op" data-toast="已下架（演示）">下架</span></td></tr>
                    <tr data-pub="done"><td>第 3 章</td><td><span class="ttl">头盔密码</span></td><td><span class="tag ok">已发布</span></td><td>09-22 21:00</td><td><span class="op" data-toast="已下架（演示）">下架</span></td></tr>
                    <tr data-pub="done"><td>第 4 章</td><td><span class="ttl">伏笔与暗线</span></td><td><span class="tag ok">已发布</span></td><td>09-23 21:00</td><td><span class="op" data-toast="已下架（演示）">下架</span></td></tr>
                    <tr data-pub="todo"><td>第 5 章</td><td><span class="ttl">星际快递风波<em class="sub2">初稿中 · 待预检</em></span></td><td><span class="tag warn">待发布</span></td><td>—</td><td><span class="op" data-toast="预检通过并发布（演示）">发布</span></td></tr>
                    <tr data-pub="none"><td>第 6 章</td><td><span class="ttl">（未创作）</span></td><td><span class="tag neu">未创作</span></td><td>—</td><td><span class="op dim">—</span></td></tr>
                  </tbody>
                </table>
              </div>
            </div>

            <div class="panel">
              <header><h2 class="serif">连载计划</h2><span class="sp"></span><span class="cnt">每日 1 章 · 21:00 自动发布</span></header>
              <div class="planrow">
                <div class="plan-item"><b>更新频率</b><span>每日 1 章 · 周一至周日</span></div>
                <div class="plan-item"><b>自动发布</b><span>新章节完成后自动预检并发布<span class="tag ok">已开启</span></span></div>
                <div class="plan-item"><b>预检规则</b><span>敏感词 / 格式 / 字数下限 · 未通过则挂起等待确认</span></div>
                <div class="plan-item"><b>关联定时任务</b><span>每日 21:00 发布最新章节<span class="tag neu">已关联</span></span></div>
                <span class="sp"></span>
                <button class="btn" data-toast="修改连载计划：频率 / 时段（演示）">修改计划</button>
              </div>
            </div>
          </div>
        </div>

        <!-- ══ 小说内容视图：章节列表 + 内容编辑 + 章节对话 ══ -->'''
assert old_anchor in s
s = s.replace(old_anchor, pub_v, 1)

# ═══ 3. CSS ═══
old_css = '/* ── 小说内容视图：章节 / 内容 / 对话 三栏 ── */'
new_css = """.pub-wrap{display:flex;flex-direction:column;gap:16px}
.pub-book{display:flex;gap:16px;align-items:center;padding:6px 2px}
.pub-cover{width:76px;height:102px;border-radius:8px;background:linear-gradient(135deg,#176C6B,#0F4C4B);display:flex;align-items:center;justify-content:center;color:#fff;font-size:24px;font-weight:700;font-family:var(--serif);box-shadow:0 6px 16px rgba(23,108,107,.28);flex:none}
.pub-info{flex:1;min-width:0;display:flex;flex-direction:column;gap:6px}
.pub-info h3{font-size:16px;color:var(--ink-1);font-family:var(--serif)}
.pub-info p{font-size:12.5px;color:var(--ink-2);line-height:1.6;margin:0}
.pub-tags{display:flex;gap:6px;flex-wrap:wrap}
.planrow{display:flex;align-items:center;gap:26px;padding:6px 2px;flex-wrap:wrap}
.plan-item{display:flex;flex-direction:column;gap:3px;min-width:150px}
.plan-item b{font-size:11.5px;color:var(--ink-3);font-weight:600}
.plan-item span{font-size:13px;color:var(--ink-1);display:flex;align-items:center;gap:6px;flex-wrap:wrap}

/* ── 小说内容视图：章节 / 内容 / 对话 三栏 ── */"""
assert old_css in s
s = s.replace(old_css, new_css, 1)

io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('publish view added')
