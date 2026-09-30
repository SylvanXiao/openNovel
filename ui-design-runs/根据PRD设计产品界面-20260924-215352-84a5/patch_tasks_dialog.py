# -*- coding: utf-8 -*-
"""原型改造：多任务 / 多对话管理（参考豆包工作）
1) 顶栏 Tab 增加「任务」→ 工作台/任务/对话/定时任务/伙伴
2) 新增 v-tasks 任务中心（筛选 + 全量列表 + 任务详情右滑面板）
3) v-dialog 改双栏：左会话列表（新建/搜索/进行中/归档），右聊天窗
4) 侧栏「新工作任务」→ 跳任务中心
"""
import io

P = r'C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\console\index.html'
s = io.open(P, encoding='utf-8').read()
cnt = {}
def rep(old, new, tag, count=1):
    global s
    n = s.count(old)
    assert n >= count, f'{tag}: pattern not found ({n})'
    s = s.replace(old, new, count)
    cnt[tag] = n

# ── A. 侧栏「新工作任务」→ 任务中心 ──
rep('''    <a href="#" id="nav-task" data-toast="新工作任务：选阶段、指派伙伴、定模式档"><svg class="ic ic-plus"''',
    '''    <a href="#" data-go-view="tasks" data-toast="任务中心：全部任务一屏管理，多任务并行"><svg class="ic ic-plus"''',
    'A_sidebar_nav_task')

# ── B. 顶栏 Tab：插入「任务」Tab ──
rep('''      <button data-v="dialog"><svg class="ic ic-chat-text"''',
    '''      <button data-v="tasks"><svg class="ic ic-list-checks" viewBox="0 0 256 256" fill="currentColor"><path d="M224,128a8,8,0,0,1-8,8H128a8,8,0,0,1,0-16h88A8,8,0,0,1,224,128Zm-8-56H128a8,8,0,0,0,0,16h88a8,8,0,0,0,0-16Zm-88,104h88a8,8,0,0,0,0-16H128a8,8,0,0,0,0,16Zm-84-56a12,12,0,1,0,12,12A12,12,0,0,0,52,120Zm0-56a12,12,0,1,0,12,12A12,12,0,0,0,52,64Zm0,112a12,12,0,1,0,12,12A12,12,0,0,0,52,176Zm160,0h-88a8,8,0,0,0,0,16h88a8,8,0,0,0,0-16Z"/></svg>任务</button>
      <button data-v="dialog"><svg class="ic ic-chat-text"''',
    'B_tab_tasks')

# ── C. 新增 v-tasks 视图（插在对话视图前） ──
v_tasks = '''        <!-- ══ 任务中心视图 ══ -->
        <div class="view" id="v-tasks">
          <div class="panel">
            <header><h2>任务中心</h2><span class="sp"></span>
              <div class="fbar">
                <span class="seg" id="tseg2"><span class="on">全部</span><span>进行中</span><span>排队</span><span>已完成</span><span>阻塞</span></span>
                <input class="fsearch" placeholder="搜索任务 / 伙伴 / 阶段…">
                <button class="btn primary" data-toast="新建任务：选阶段、指派伙伴、定模式档，多任务并行">＋ 新建任务</button>
              </div>
            </header>
            <div class="pad" style="padding-top:10px">
              <table>
                <thead><tr><th style="width:24%">任务</th><th>阶段</th><th>负责伙伴</th><th>模式档</th><th>模型</th><th>状态</th><th style="width:12%">进度 / 截止</th><th style="width:72px">操作</th></tr></thead>
                <tbody id="tbody2">
                  <tr data-t="t1">
                    <td><span class="ttl">第 5 章 · 星际快递风波<em class="sub2">初稿 · 目标 2,800 字 · 与青鸾的工作对话 3 条</em></span></td>
                    <td><span class="tag neu">章节</span></td>
                    <td><span class="av" style="background:#176C6B">青</span>青鸾</td>
                    <td><span class="tag ac">极致</span></td>
                    <td>DeepSeek-R1</td>
                    <td><span class="tag ok">进行中</span></td>
                    <td><span class="progbar"><i style="width:62%"></i></span><span class="num" style="font-size:12px">62%</span></td>
                    <td><span class="op" data-toast="打开任务详情与工作对话"><svg viewBox="0 0 256 256" fill="currentColor"><path d="M216,48H40A16,16,0,0,0,24,64V224a15.85,15.85,0,0,0,9.24,14.5A16.13,16.13,0,0,0,40,240a15.89,15.89,0,0,0,10.25-3.78l.09-.07L83,208H216a16,16,0,0,0,16-16V64A16,16,0,0,0,216,48ZM40,224h0ZM216,192H80a8,8,0,0,0-5.23,1.95L40,224V64H216ZM88,112a8,8,0,0,1,8-8h64a8,8,0,0,1,0,16H96A8,8,0,0,1,88,112Zm0,32a8,8,0,0,1,8-8h64a8,8,0,1,1,0,16H96A8,8,0,0,1,88,144Z"/></svg></span><span class="op" data-toast="更多操作：暂停 / 改派 / 归档"><svg viewBox="0 0 256 256" fill="currentColor"><path d="M128,96a12,12,0,1,0,12,12A12,12,0,0,0,128,96Zm0,44a12,12,0,1,0,12,12A12,12,0,0,0,128,140Zm0,44a12,12,0,1,0,12,12A12,12,0,0,0,128,184Z"/></svg></span></td>
                  </tr>
                  <tr data-t="t2">
                    <td><span class="ttl">章节标题润色<em class="sub2">12 章待润色 · 流萤离线，任务保持排队</em></span></td>
                    <td><span class="tag neu">章节</span></td>
                    <td><span class="av" style="background:#C4633F">流</span>流萤</td>
                    <td><span class="tag neu">快速</span></td>
                    <td>自动调度</td>
                    <td><span class="tag bad">阻塞 · 能力不符</span></td>
                    <td><span class="progbar"><i style="width:30%;background:var(--down)"></i></span><span class="num" style="font-size:12px">30%</span></td>
                    <td><span class="op" data-toast="查看阻塞原因：当前模型不支持标题创作，已建议切换"><svg viewBox="0 0 256 256" fill="currentColor"><path d="M128,24A104,104,0,1,0,232,128,104.11,104.11,0,0,0,128,24Zm0,192a88,88,0,1,1,88-88A88.1,88.1,0,0,1,128,216Zm0-104a8,8,0,0,0-8,8v40a8,8,0,0,0,16,0V120A8,8,0,0,0,128,112Zm-12-28a12,12,0,1,1,12,12A12,12,0,0,1,116,84Z"/></svg></span></td>
                  </tr>
                  <tr data-t="t3">
                    <td><span class="ttl">第 4 章伏笔核对<em class="sub2">3 处伏笔待确认 · 与夜枭的对话 2 条</em></span></td>
                    <td><span class="tag neu">审校</span></td>
                    <td><span class="av" style="background:#4B4561">夜</span>夜枭</td>
                    <td><span class="tag neu">快速</span></td>
                    <td>自动调度</td>
                    <td><span class="tag ok">进行中</span></td>
                    <td><span class="progbar"><i style="width:38%"></i></span><span class="num" style="font-size:12px">38%</span></td>
                    <td><span class="op" data-toast="打开任务详情与工作对话"><svg viewBox="0 0 256 256" fill="currentColor"><path d="M216,48H40A16,16,0,0,0,24,64V224a15.85,15.85,0,0,0,9.24,14.5A16.13,16.13,0,0,0,40,240a15.89,15.89,0,0,0,10.25-3.78l.09-.07L83,208H216a16,16,0,0,0,16-16V64A16,16,0,0,0,216,48ZM40,224h0ZM216,192H80a8,8,0,0,0-5.23,1.95L40,224V64H216ZM88,112a8,8,0,0,1,8-8h64a8,8,0,0,1,0,16H96A8,8,0,0,1,88,112Zm0,32a8,8,0,0,1,8-8h64a8,8,0,1,1,0,16H96A8,8,0,0,1,88,144Z"/></svg></span></td>
                  </tr>
                  <tr data-t="t4">
                    <td><span class="ttl">灵感卡片接线（二期）<em class="sub2">金句收藏 · 接口已就绪</em></span></td>
                    <td><span class="tag neu">设定</span></td>
                    <td><span class="av" style="background:#B77A16">星</span>星尘</td>
                    <td><span class="tag ac">均衡</span></td>
                    <td>Gemini-2.5</td>
                    <td><span class="tag ok">进行中</span></td>
                    <td><span class="progbar"><i style="width:80%"></i></span><span class="num" style="font-size:12px">80%</span></td>
                    <td><span class="op" data-toast="打开任务详情与工作对话"><svg viewBox="0 0 256 256" fill="currentColor"><path d="M216,48H40A16,16,0,0,0,24,64V224a15.85,15.85,0,0,0,9.24,14.5A16.13,16.13,0,0,0,40,240a15.89,15.89,0,0,0,10.25-3.78l.09-.07L83,208H216a16,16,0,0,0,16-16V64A16,16,0,0,0,216,48ZM40,224h0ZM216,192H80a8,8,0,0,0-5.23,1.95L40,224V64H216ZM88,112a8,8,0,0,1,8-8h64a8,8,0,0,1,0,16H96A8,8,0,0,1,88,112Zm0,32a8,8,0,0,1,8-8h64a8,8,0,1,1,0,16H96A8,8,0,0,1,88,144Z"/></svg></span></td>
                  </tr>
                  <tr data-t="t5">
                    <td><span class="ttl">反派动机补全<em class="sub2">人物卡 · 等待大纲确认，入队等待</em></span></td>
                    <td><span class="tag neu">设定</span></td>
                    <td><span class="av" style="background:#2F2B26">墨</span>墨渊</td>
                    <td><span class="tag neu">均衡</span></td>
                    <td>GPT-4o</td>
                    <td><span class="tag warn">排队</span></td>
                    <td><span class="progbar"><i style="width:0%"></i></span><span class="num" style="font-size:12px">0%</span></td>
                    <td><span class="op" data-toast="任务排队中：等待大纲确认后自动开始"><svg viewBox="0 0 256 256" fill="currentColor"><path d="M128,24A104,104,0,1,0,232,128,104.11,104.11,0,0,0,128,24Zm0,192a88,88,0,1,1,88-88A88.1,88.1,0,0,1,128,216Zm64-88a8,8,0,0,1-8,8H128a8,8,0,0,1-8-8V72a8,8,0,0,1,16,0v48h48A8,8,0,0,1,192,128Z"/></svg></span></td>
                  </tr>
                  <tr data-t="t6">
                    <td><span class="ttl">全书设定一致性检查<em class="sub2">批量任务 · 章节完成后触发</em></span></td>
                    <td><span class="tag neu">审校</span></td>
                    <td><span class="av" style="background:#B77A16">拾</span>拾光</td>
                    <td><span class="tag neu">均衡</span></td>
                    <td>自动调度</td>
                    <td><span class="tag warn">排队</span></td>
                    <td><span class="num" style="font-size:12px;color:var(--ink-3)">—</span></td>
                    <td><span class="op" data-toast="任务排队中：等待章节完成"><svg viewBox="0 0 256 256" fill="currentColor"><path d="M128,24A104,104,0,1,0,232,128,104.11,104.11,0,0,0,128,24Zm0,192a88,88,0,1,1,88-88A88.1,88.1,0,0,1,128,216Zm64-88a8,8,0,0,1-8,8H128a8,8,0,0,1-8-8V72a8,8,0,0,1,16,0v48h48A8,8,0,0,1,192,128Z"/></svg></span></td>
                  </tr>
                  <tr data-t="t7">
                    <td><span class="ttl">第 1–3 章审校<em class="sub2">已完成 · 产物见审校报告</em></span></td>
                    <td><span class="tag neu">审校</span></td>
                    <td><span class="av" style="background:#B77A16">拾</span>拾光</td>
                    <td><span class="tag ac">极致</span></td>
                    <td>DeepSeek-R1</td>
                    <td><span class="tag neu">已完成</span></td>
                    <td><span class="progbar"><i style="width:100%;background:var(--up)"></i></span><span class="num" style="font-size:12px">100%</span></td>
                    <td><span class="op" data-toast="查看产物与执行记录"><svg viewBox="0 0 256 256" fill="currentColor"><path d="M221.66,133.66l-72,72a8,8,0,0,1-11.32-11.32L196.69,136H40a8,8,0,0,1,0-16H196.69L138.34,61.66a8,8,0,0,1,11.32-11.32l72,72A8,8,0,0,1,221.66,133.66Z"/></svg></span></td>
                  </tr>
                  <tr data-t="t8">
                    <td><span class="ttl">每周定时发布检查<em class="sub2">周五 21:00 自动执行 · 已完结</em></span></td>
                    <td><span class="tag neu">连载</span></td>
                    <td><span class="av" style="background:#7C7262">⏱</span>定时任务</td>
                    <td><span class="tag neu">快速</span></td>
                    <td>DeepSeek-V3</td>
                    <td><span class="tag neu">已完成</span></td>
                    <td><span class="progbar"><i style="width:100%;background:var(--up)"></i></span><span class="num" style="font-size:12px">100%</span></td>
                    <td><span class="op" data-toast="查看执行记录"><svg viewBox="0 0 256 256" fill="currentColor"><path d="M221.66,133.66l-72,72a8,8,0,0,1-11.32-11.32L196.69,136H40a8,8,0,0,1,0-16H196.69L138.34,61.66a8,8,0,0,1,11.32-11.32l72,72A8,8,0,0,1,221.66,133.66Z"/></svg></span></td>
                  </tr>
                </tbody>
              </table>
              <div class="tfootbar"><span>共 14 个任务 · 进行中 6 · 排队 2 · 已完成 5 · 阻塞 1</span><span class="sp"></span><span class="cnt">已完成自动折叠，归档区保留 30 天 · 任务多开并行互不阻塞</span></div>
            </div>
          </div>
          <!-- 任务详情右滑面板（含该任务的工作对话） -->
          <div class="tdetail" id="tdetail">
            <div class="thd"><b>第 5 章 · 星际快递风波</b><span class="sp"></span><span class="tag ok">进行中</span><button class="iconbtn" data-toast="关闭详情" style="margin-left:6px">×</button></div>
            <div class="kv">
              <div class="row"><span>阶段</span><b>章节</b></div>
              <div class="row"><span>伙伴</span><b>主笔 · 青鸾</b></div>
              <div class="row"><span>档位</span><b>极致</b></div>
              <div class="row"><span>模型</span><b>DeepSeek-R1</b></div>
              <div class="row"><span>进度</span><b>62% · 目标 2,800 字</b></div>
              <div class="row"><span>产物</span><b>第 5 章初稿（待审）</b></div>
            </div>
            <div class="tsec"><b>任务工作对话</b><span class="cnt">与青鸾 · 3 条</span></div>
            <div class="tmsgs">
              <div class="tm-row"><span class="av" style="background:#176C6B">青</span><div><div class="tb">第 5 章开头直接从「星际快递延误」切入，先给读者一个悬念…</div><div class="tt num">14:02</div></div></div>
              <div class="tm-row me"><span class="av serif" style="background:var(--accent-2)">我</span><div><div class="tb">好，包裹先不揭晓，结尾再翻。让橘猫抢一次驾驶舱。</div><div class="tt num">14:05</div></div></div>
              <div class="tm-row"><span class="av" style="background:#176C6B">青</span><div><div class="tb">可以，接上第 3 章「头盔密码」伏笔，初稿预计 18:30 前出。</div><div class="tt num">14:06</div></div></div>
            </div>
            <button class="btn primary block" data-toast="在对话 Tab 打开该任务会话">打开完整对话</button>
            <div class="tbtns">
              <button class="btn" data-toast="任务暂停：保留进度与对话">暂停</button>
              <button class="btn" data-toast="改派：选择其他伙伴接手">改派</button>
              <button class="btn" data-toast="归档：移入已完成区">归档</button>
            </div>
          </div>
        </div>

'''
rep('<!-- ══ 对话视图 ══ -->', v_tasks + '        <!-- ══ 对话视图 ══ -->', 'C_view_tasks')

# ── D. v-dialog 改双栏：会话列表 + 聊天窗 ──
dlg_old_start = '''        <!-- ══ 对话视图 ══ -->
        <div class="view" id="v-dialog">
          <div class="panel">
            <header><h2>与主笔 · 青鸾的对话</h2><span class="sp"></span><span class="cnt">上下文已注入：设定库 + 大纲 + 第 4 章</span></header>'''
dlg_new_start = '''        <!-- ══ 对话视图：会话列表 + 聊天窗 ══ -->
        <div class="view" id="v-dialog">
          <div class="dlg">
            <div class="convs" id="convs">
              <div class="conv-head"><b>对话</b><button class="btn primary sm" data-toast="新建对话：与伙伴 / 项目创建新会话，多对话并行">＋ 新建对话</button></div>
              <input class="fsearch" placeholder="搜索对话 / 伙伴…">
              <div class="conv-grp">进行中</div>
              <div class="conv on" data-toast="切换到该会话"><span class="av" style="background:#176C6B">青</span><div class="meta"><b>与主笔 · 青鸾</b><span>第 5 章开头切入 · 3 条新消息</span></div><span class="tm num">现在</span></div>
              <div class="conv" data-toast="切换到该会话"><span class="av" style="background:#4B4561">夜</span><div class="meta"><b>伏笔核对 · 夜枭</b><span>3 处伏笔待确认</span></div><span class="tm num">13:52</span></div>
              <div class="conv" data-toast="切换到该会话"><span class="av" style="background:#2F2B26">墨</span><div class="meta"><b>反派动机 · 墨渊</b><span>大纲已更新，请复核人物卡</span></div><span class="tm num">13:40</span></div>
              <div class="conv" data-toast="切换到该会话"><span class="av serif" style="background:var(--accent-2)">策</span><div class="meta"><b>创作策划（自由对话）</b><span>帮我想 10 个冲突升级的点子</span></div><span class="tm num">昨天</span></div>
              <div class="conv-grp">归档</div>
              <div class="conv muted" data-toast="查看归档会话"><span class="av" style="background:#B77A16">拾</span><div class="meta"><b>第 1–3 章审校 · 拾光</b><span>已归档 · 09-18</span></div></div>
              <div class="conv muted" data-toast="查看归档会话"><span class="av" style="background:#C4633F">流</span><div class="meta"><b>文风校准 · 流萤</b><span>已归档 · 09-10</span></div></div>
            </div>
            <div class="dlg-main">
          <div class="panel">
            <header><h2>与主笔 · 青鸾的对话</h2><span class="sp"></span><span class="cnt">上下文已注入：设定库 + 大纲 + 第 4 章</span>
              <button class="iconbtn" data-toast="会话操作：置顶 / 归档 / 删除"><svg viewBox="0 0 256 256" fill="currentColor"><path d="M128,96a12,12,0,1,0,12,12A12,12,0,0,0,128,96Zm0,44a12,12,0,1,0,12,12A12,12,0,0,0,128,140Zm0,44a12,12,0,1,0,12,12A12,12,0,0,0,128,184Z"/></svg></button></header>'''
rep(dlg_old_start, dlg_new_start, 'D_dialog_left')

# 聊天窗收尾：在 composer 之后补右栏闭合
dlg_old_end = '''            <div class="composer">
              <input id="msginput" placeholder="给主笔发消息，或 @伙伴 转派任务…">
              <button class="sendbtn" id="send"><svg viewBox="0 0 256 256" fill="currentColor"><path d="M200,32a8,8,0,0,0-8,8V72H56a16,16,0,0,0-16,16v32a8,8,0,0,0,16,0V88H192v32a8,8,0,0,0,13.66,5.66l48-48a8,8,0,0,0,0-11.32l-48-48A8,8,0,0,0,200,32Z" transform="translate(256) rotate(180)"/></svg></button>
            </div>
          </div>
        </div>
'''
dlg_new_end = '''            <div class="composer">
              <input id="msginput" placeholder="给主笔发消息，或 @伙伴 转派任务…">
              <button class="sendbtn" id="send"><svg viewBox="0 0 256 256" fill="currentColor"><path d="M200,32a8,8,0,0,0-8,8V72H56a16,16,0,0,0-16,16v32a8,8,0,0,0,16,0V88H192v32a8,8,0,0,0,13.66,5.66l48-48a8,8,0,0,0,0-11.32l-48-48A8,8,0,0,0,200,32Z" transform="translate(256) rotate(180)"/></svg></button>
            </div>
          </div>
            </div>
          </div>
        </div>
'''
rep(dlg_old_end, dlg_new_end, 'D_dialog_right')

# ── E. CSS：会话列表 / 任务中心 / 详情面板 ──
css = '''
/* 会话列表（对话 Tab 左栏） */
.dlg{display:grid;grid-template-columns:268px 1fr;gap:16px;align-items:start}
@media(max-width:1280px){.dlg{grid-template-columns:224px 1fr}}
.convs{background:var(--bg);border:1px solid var(--border);border-radius:var(--r-shell);padding:10px;display:flex;flex-direction:column;gap:2px;max-height:calc(100vh - 252px);overflow:auto}
.conv-head{display:flex;align-items:center;justify-content:space-between;padding:4px 4px 10px}
.conv-head b{font-size:14px;color:var(--ink-1)}
.btn.sm{padding:5px 10px;font-size:12px}
.fsearch{width:100%;padding:7px 10px;border:1px solid var(--border);border-radius:var(--r-ctl);background:var(--panel);font-size:12.5px;margin-bottom:8px;color:var(--ink-1)}
.fsearch::placeholder{color:var(--ink-3)}
.conv-grp{font-size:11px;color:var(--ink-3);padding:10px 8px 4px;letter-spacing:.08em}
.conv{display:flex;align-items:center;gap:9px;padding:8px;border-radius:var(--r-ctl);cursor:pointer}
.conv:hover{background:var(--panel-2)}
.conv.on{background:var(--accent-soft)}
.conv.muted{opacity:.55}
.conv .av{width:30px;height:30px;border-radius:50%;flex:none;display:flex;align-items:center;justify-content:center;color:#fff;font-size:12px}
.conv .meta{flex:1;min-width:0}
.conv .meta b{display:block;font-size:12.5px;color:var(--ink-1);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.conv .meta span{font-size:11px;color:var(--ink-3);display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.conv .tm{font-size:10.5px;color:var(--ink-3);flex:none}
.dlg-main .panel{min-height:560px}
/* 任务中心 */
.fbar{display:flex;align-items:center;gap:10px}
.fbar .fsearch{width:190px;margin:0}
.tfootbar{display:flex;align-items:center;gap:12px;padding:10px 2px 0;font-size:12px;color:var(--ink-3)}
/* 任务详情右滑面板 */
.tdetail{position:fixed;right:0;top:0;bottom:0;width:372px;background:var(--bg);border-left:1px solid var(--border);box-shadow:var(--sh-float);z-index:70;padding:20px;overflow:auto;transform:translateX(105%);transition:transform .22s;display:flex;flex-direction:column;gap:14px}
.tdetail.on{transform:none}
.tdetail .thd{display:flex;align-items:center;gap:10px}
.tdetail .thd b{font-size:15px;color:var(--ink-1)}
.tdetail .kv{display:flex;flex-direction:column;gap:8px;border:1px solid var(--border);border-radius:var(--r-shell);padding:12px;background:var(--card)}
.tdetail .kv .row{display:flex;justify-content:space-between;font-size:13px}
.tdetail .kv .row span{color:var(--ink-3)}
.tdetail .tsec{display:flex;align-items:center;justify-content:space-between;padding-top:4px}
.tdetail .tsec b{font-size:14px}
.tdetail .tmsgs{display:flex;flex-direction:column;gap:10px;border:1px solid var(--border);border-radius:var(--r-shell);padding:12px;background:var(--card)}
.tdetail .tm-row{display:flex;gap:8px;align-items:flex-start}
.tdetail .tm-row.me{flex-direction:row-reverse}
.tdetail .tm-row .av{width:26px;height:26px;border-radius:50%;flex:none;display:flex;align-items:center;justify-content:center;color:#fff;font-size:11px}
.tdetail .tm-row .tb{background:var(--panel-2);border-radius:8px;padding:6px 9px;font-size:12px;line-height:1.55}
.tdetail .tm-row.me .tb{background:var(--accent-soft)}
.tdetail .tm-row .tt{font-size:10.5px;color:var(--ink-3);margin-top:2px}
.tdetail .btn.block{width:100%}
.tdetail .tbtns{display:grid;grid-template-columns:repeat(3,1fr);gap:8px}
'''
rep('\n</style>', css + '\n</style>', 'E_css')

# ── F. JS：hash 路由 #tasks / #tasks-open / #tasks-close；tdetail 开关 ──
js = '''
/* ── 任务详情面板 ── */
const tdetail=document.getElementById('tdetail');
function setDetail(on){tdetail.classList.toggle('on',on);}
document.querySelectorAll('#tbody2 tr').forEach(tr=>tr.addEventListener('click',e=>{
  if(e.target.closest('.op'))return;
  setDetail(true);
  document.querySelectorAll('#tbody2 tr').forEach(r=>r.classList.toggle('on',r===tr));
}));
document.addEventListener('click',e=>{
  if(!tdetail.contains(e.target))setDetail(false);
});
'''
rep('/* ── 主题快捷切换（深浅一键，完整管理在设置 · 外观） ── */',
    js + '/* ── 主题快捷切换（深浅一键，完整管理在设置 · 外观） ── */', 'F_js')

rep("  else if(h==='acct'){setAcct(true);}",
    "  else if(h==='acct'){setAcct(true);}\n  else if(h==='tasks-open'){setDetail(true);}",
    'G_hash_open')

io.open(P, 'w', encoding='utf-8', newline='').write(s)
print('OK', len(s))
for k, v in cnt.items():
    print(k, v)
