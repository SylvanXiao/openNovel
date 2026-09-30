# -*- coding: utf-8 -*-
import io
p = r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\console\index.html"
s = io.open(p, encoding='utf-8').read()

# ── 1. 工作台定时任务统计卡：点击进入项目级定时任务视图 ──
old_k = '              <div class="k"><span>定时任务</span><span>正在运行 <b class="num">3</b> 个</span></div>'
new_k = '              <div class="k" data-go-view="prj-sched" style="cursor:pointer" title="查看本项目定时任务"><span>定时任务</span><span>正在运行 <b class="num">3</b> 个</span></div>'
assert old_k in s
s = s.replace(old_k, new_k, 1)

# ── 2. 新增项目级定时任务视图（插在平台级 sched 视图之前）──
anchor = '        <!-- ══ 定时任务视图 ══ -->'
v = '''        <!-- ══ 项目级定时任务视图（工作台统计卡进入） ══ -->
        <div class="view" id="v-prj-sched">
          <div class="vhead">
            <div><h2>定时任务 · 萧远行传奇</h2><span class="cnt">本项目专属定时任务 · 随项目执行，不影响其他项目</span></div>
            <button class="btn primary" data-toast="新建项目定时任务：选择执行动作 / 触发时间">＋ 新建项目定时任务</button>
          </div>
          <div class="card">
            <header><h2>本项目定时任务</h2><span class="sp"></span><span class="cnt">4 个任务 · 3 个运行中</span></header>
            <div class="tblw"><table class="tbl">
              <thead><tr><th>任务</th><th>计划</th><th>执行动作</th><th>负责伙伴</th><th>状态</th><th></th></tr></thead>
              <tbody>
                <tr><td><b>自动续写 · 第 6 章初稿</b></td><td>每日 21:00</td><td>按大纲续写 2,600 字</td><td><span class="av" style="background:#B08968">青</span>主笔 · 青鸾</td><td><span class="tag ok">运行中</span></td><td><button class="op" data-toast="编辑项目定时任务">⋯</button></td></tr>
                <tr><td><b>章节审校提醒</b></td><td>每日 09:00</td><td>审校待审章节并出报告</td><td><span class="av" style="background:#7C9A6D">拾</span>审校 · 拾光</td><td><span class="tag ok">运行中</span></td><td><button class="op" data-toast="编辑项目定时任务">⋯</button></td></tr>
                <tr><td><b>连载发布检查</b></td><td>每周五 20:00</td><td>检查连载节奏并推送发布提醒</td><td><span class="av" style="background:#8A6FA0">流</span>文风 · 流萤</td><td><span class="tag ok">运行中</span></td><td><button class="op" data-toast="编辑项目定时任务">⋯</button></td></tr>
                <tr><td><b>月度创作复盘</b></td><td>每月 1 日 10:00</td><td>汇总本月产出与数据复盘</td><td><span class="av" style="background:#5B7A99">夜</span>伏笔 · 夜枭</td><td><span class="tag">已暂停</span></td><td><button class="op" data-toast="编辑项目定时任务">⋯</button></td></tr>
              </tbody>
            </table></div>
          </div>
        </div>

        <!-- ══ 定时任务视图 ══ -->'''
assert anchor in s
s = s.replace(anchor, v, 1)

io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('project-level sched view added')
