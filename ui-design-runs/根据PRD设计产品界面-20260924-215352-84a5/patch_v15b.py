# -*- coding: utf-8 -*-
"""原型 v1.5b patch：设置·通用页细化（默认值 / 通知设置 / 回收站管理 / 导入数据）"""
import io
P = r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\console\index.html"
s = io.open(P, encoding='utf-8').read()

def rep(old, new, must=1):
    global s
    n = s.count(old)
    assert n == must, 'anchor %d != %d: %r' % (n, must, old[:60])
    s = s.replace(old, new)

# 1. 快捷键 setsec 后插入「默认值」
rep('''            <div class="gen-row"><span>切换深色 / 亮色</span><b>Ctrl / ⌘ + Shift + L</b></div>
          </div>
          <div class="setsec">
            <h3>数据与隐私</h3>''',
    '''            <div class="gen-row"><span>切换深色 / 亮色</span><b>Ctrl / ⌘ + Shift + L</b></div>
          </div>
          <div class="setsec">
            <h3>默认值</h3><div class="desc">新任务与新会话的初始配置</div>
            <div class="gen-row"><span>默认模型</span><b>自动调度（按任务类型 × 场景）</b><button class="btn sm" data-toast="默认模型：改为固定模型或自定义调度链（演示）">修改</button></div>
            <div class="gen-row"><span>默认档位</span><b>均衡（速度 × 质量平衡）</b></div>
            <div class="gen-row"><span>默认主题</span><b>跟随系统</b></div>
            <div class="gen-row"><span>默认伙伴</span><b>小队（7 位伙伴 · 全员就绪）</b></div>
          </div>
          <div class="setsec">
            <h3>数据与隐私</h3>''')

# 2. 数据与隐私：补导入数据按钮 + 导出后插回收站管理与通知设置
rep('''            <button class="btn" style="margin-top:12px" data-toast="导出全部数据：项目 / 章节 / 设定打包为 OpenNovel 存档（演示）">导出全部数据</button>
          </div>
          <div class="setsec">
            <h3>演示与调试</h3>''',
    '''            <div class="gen-row" style="margin-top:10px"><span>导入数据</span><button class="btn sm" data-toast="导入项目：从 OpenNovel 数据 / Markdown / 文档迁移项目与章节（演示）">选择文件</button></div>
            <button class="btn" style="margin-top:12px" data-toast="导出全部数据：项目 / 章节 / 设定打包为 OpenNovel 存档（演示）">导出全部数据</button>
          </div>
          <div class="setsec">
            <h3>通知设置</h3><div class="desc">通知渠道与免打扰（PRD 20.4）</div>
            <div class="gen-row"><span>站内通知</span><b class="on2">必达 · 不可关闭</b></div>
            <div class="gen-row"><span>邮件通知</span><button class="btn sm" data-toast="邮件通知：已开启，接收验收提醒与定时结果摘要（演示）">已开启</button></div>
            <div class="gen-row"><span>桌面推送</span><button class="btn sm" data-toast="桌面推送：待开放（P2）">待开放</button></div>
            <div class="gen-row"><span>免打扰时段</span><b>22:00 – 08:00 · 仅站内保留</b><button class="btn sm" data-toast="免打扰时段：修改起止时间（演示）">修改</button></div>
            <div class="gen-row"><span>未读角标</span><b class="on2">已开启</b></div>
          </div>
          <div class="setsec">
            <h3>回收站管理</h3><div class="desc">删除内容保留 90 天后自动清空（PRD 20.3）</div>
            <div class="gen-row"><span>项目</span><b>3 项 · 最早 09-25 删除</b><span class="sp"></span><button class="btn sm" id="genRecOpen">查看回收站</button></div>
            <div class="gen-row"><span>会话</span><b>4 项 · 最早 09-28 删除</b></div>
            <div class="gen-row"><span>章节</span><b>2 项 · 最早 09-27 删除</b></div>
            <div class="gen-row"><span>清空策略</span><b>90 天自动清空 · 彻底删除需二次确认</b><button class="btn sm" data-toast="清空策略：可改为 30 / 60 / 90 天（演示）">调整</button></div>
          </div>
          <div class="setsec">
            <h3>演示与调试</h3>''')

# 3. JS：回收站入口按钮
rep("/* ── v1.5：回收站 ── */",
    "/* ── v1.5：回收站 ── */\nconst genRecOpen=document.getElementById('genRecOpen');\nif(genRecOpen)genRecOpen.onclick=()=>{openRec();};")

io.open(P, 'w', encoding='utf-8').write(s)
print('OK v1.5b applied')
