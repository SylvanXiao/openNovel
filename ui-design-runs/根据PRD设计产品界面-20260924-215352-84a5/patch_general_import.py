# -*- coding: utf-8 -*-
import io
p = r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\console\index.html"
s = io.open(p, encoding='utf-8').read()

# ── 1. 删除侧栏创作工具区的「定时任务」入口（保留底部账号 + 顶栏 Tab）──
old_sched_a = '''    <a href="#" data-go-view="sched" title="定时任务：平台级中心，可创建项目级定时任务"><svg class="ic ic-clock" viewBox="0 0 256 256" fill="currentColor"><path d="M128,24A104,104,0,1,0,232,128,104.11,104.11,0,0,0,128,24Zm0,192a88,88,0,1,1,88-88A88.1,88.1,0,0,1,128,216Zm64-88a8,8,0,0,1-8,8H128a8,8,0,0,1-8-8V72a8,8,0,0,1,16,0v48h48A8,8,0,0,1,192,128Z"/></svg><span>定时任务</span></a>
'''
assert old_sched_a in s
s = s.replace(old_sched_a, '', 1)

# ── 2. 底部账号「通用」→ 真实视图 data-go-view="general" ──
old_gen = '      <a href="#" data-toast="通用：账号、快捷键、数据与隐私" class="acct-item"><span class="ac-ic" style="background:#7C7262">•••</span><span>通用</span></a>'
new_gen = '      <a href="#" data-go-view="general" class="acct-item"><span class="ac-ic" style="background:#7C7262">•••</span><span>通用</span></a>'
assert old_gen in s
s = s.replace(old_gen, new_gen, 1)

# ── 3. 底部账号移除「导入数据」（移到项目区）──
old_imp = '      <a href="#" data-toast="导入：从现有 OpenNovel 数据 / Markdown / 文档迁移项目与章节" class="acct-item"><span class="ac-ic" style="background:#2E6B63">⇧</span><span>导入数据</span></a>\n'
assert old_imp in s
s = s.replace(old_imp, '', 1)

# ── 4. 我的项目组标题：新建项目旁加「导入项目」入口 ──
old_grp = '    <div class="grp row"><span>我的项目</span><button class="grp-plus" data-toast="新建项目：选择空白稿本或导入大纲" title="新建项目">＋</button></div>'
new_grp = '    <div class="grp row"><span>我的项目</span><span class="sp"></span><button class="grp-plus" data-toast="导入项目：从 OpenNovel 数据 / Markdown / 文档迁移项目与章节" title="导入项目">⇧</button><button class="grp-plus" data-toast="新建项目：选择空白稿本或导入大纲" title="新建项目">＋</button></div>'
assert old_grp in s
s = s.replace(old_grp, new_grp, 1)

# ── 5. platTitles 增加 general ──
old_pt = "appearance:['外观','平台级 · 主题与阅读风格']};"
new_pt = "appearance:['外观','平台级 · 主题与阅读风格'],general:['通用 · 设置','平台级 · 账号 / 快捷键 / 数据与隐私']};"
assert old_pt in s
s = s.replace(old_pt, new_pt, 1)

# ── 6. CSS：通用视图行样式（.theme-grid 定义后）──
old_css = '.theme-grid{display:grid;grid-template-columns:repeat(3,1fr);gap:14px}'
new_css = old_css + "\n.gen-card{display:flex;align-items:center;gap:12px;padding:12px;border:1px solid var(--border);border-radius:var(--r-shell);background:var(--card);font-size:13px;margin-top:10px}\n.gen-card .av{width:38px;height:38px;border-radius:50%;flex:none;display:grid;place-items:center;color:#fff;font-size:15px}\n.gen-card div{flex:1;min-width:0}\n.gen-card b{display:block;font-size:13.5px;color:var(--ink-1)}\n.gen-card span{font-size:11.5px;color:var(--ink-3)}\n.gen-row{display:flex;justify-content:space-between;align-items:center;padding:10px 12px;border:1px solid var(--border);border-radius:var(--r-shell);background:var(--card);font-size:13px;margin-top:8px}\n.gen-row b{color:var(--ink-1);font-weight:600}\n.gen-row b.on2{color:var(--accent)}"
assert old_css in s
s = s.replace(old_css, new_css, 1)

# ── 7. 插入 v-general 视图（v-appearance 之后、</section> 之后）──
anchor = '''        <div class="view" id="v-appearance">'''
i_va = s.index(anchor)
# 找 v-appearance section 结束（</section> 在 v-appearance 内容后第一个出现）
i_sec = s.index('</section>', i_va)
vgen = '''
        <!-- ══ 设置 · 通用视图 ══ -->
        <div class="view" id="v-general">
          <div class="crumb"><span>设置</span><span>›</span><b>通用</b></div>
          <div class="setsec">
            <h3>账号与安全</h3><div class="desc">个人账号与登录设备管理</div>
            <div class="gen-card"><span class="av serif" style="background:linear-gradient(140deg,var(--accent),#0E4A49)">肖</span><div><b>肖辉 · 作者</b><span>sh@opennovel.dev · 个人版 · Pro</span></div><span class="sp"></span><button class="btn sm" data-toast="账号安全：修改密码 / 二次验证（演示）">管理账号</button></div>
            <div class="gen-row"><span>登录设备</span><b>Windows 桌面端 · 当前设备</b></div>
            <div class="gen-row"><span>上次登录</span><b>今天 14:32 · 上海</b></div>
          </div>
          <div class="setsec">
            <h3>快捷键</h3><div class="desc">创作与任务常用操作</div>
            <div class="gen-row"><span>新建工作任务</span><b>Ctrl / ⌘ + K</b></div>
            <div class="gen-row"><span>新建对话</span><b>Ctrl / ⌘ + N</b></div>
            <div class="gen-row"><span>保存当前章节</span><b>Ctrl / ⌘ + S</b></div>
            <div class="gen-row"><span>发送对话消息</span><b>Ctrl / ⌘ + Enter</b></div>
            <div class="gen-row"><span>切换深色 / 亮色</span><b>Ctrl / ⌘ + Shift + L</b></div>
          </div>
          <div class="setsec">
            <h3>数据与隐私</h3><div class="desc">本地数据与云同步策略</div>
            <div class="gen-row"><span>本地数据目录</span><b>OpenNovel / data</b></div>
            <div class="gen-row"><span>云同步</span><b class="on2">已开启</b></div>
            <div class="gen-row"><span>自动保存间隔</span><b>每 2 分钟</b></div>
            <div class="gen-row"><span>匿名用量统计</span><b class="on2">已开启</b></div>
            <button class="btn" style="margin-top:12px" data-toast="导出全部数据：项目 / 章节 / 设定打包为 OpenNovel 存档（演示）">导出全部数据</button>
          </div>
        </div>
'''
s = s[:i_sec] + '</section>' + vgen + s[i_sec+len('</section>'):]

io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('general view + import move + sched entry removed')
