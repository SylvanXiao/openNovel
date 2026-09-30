# -*- coding: utf-8 -*-
import io
p = r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\console\index.html"
s = io.open(p, encoding='utf-8').read()

# ── 1. 顶栏移除三个状态演示按钮 ──
old_btns = '''      <button class="btn" data-go="empty">空状态</button>
      <button class="btn" data-go="loading">加载态</button>
      <button class="btn" data-go="error">异常态</button>
'''
assert old_btns in s
s = s.replace(old_btns, '', 1)

# ── 2. 平台级隐藏 CSS 移除 [data-go]（通用视图内演示按钮需显示）──
old_plat = 'body.plat .msel,body.plat [data-go],body.plat #tabs,body.plat #new{display:none}'
new_plat = 'body.plat .msel,body.plat #tabs,body.plat #new{display:none}'
assert old_plat in s
s = s.replace(old_plat, new_plat, 1)

# ── 3. 通用视图末尾新增「演示与调试」setsec ──
old_gen_end = '''            <button class="btn" style="margin-top:12px" data-toast="导出全部数据：项目 / 章节 / 设定打包为 OpenNovel 存档（演示）">导出全部数据</button>
          </div>
        </div>'''
new_gen_end = '''            <button class="btn" style="margin-top:12px" data-toast="导出全部数据：项目 / 章节 / 设定打包为 OpenNovel 存档（演示）">导出全部数据</button>
          </div>
          <div class="setsec">
            <h3>演示与调试</h3><div class="desc">预览不同页面状态（原型演示，正式版移除）</div>
            <div class="demo-row"><button class="btn" data-go="empty">空状态</button><button class="btn" data-go="loading">加载态</button><button class="btn" data-go="error">异常态</button></div>
          </div>
        </div>'''
assert old_gen_end in s
s = s.replace(old_gen_end, new_gen_end, 1)

# ── 4. CSS：演示按钮行 ──
old_css = '.gen-row b.on2{color:var(--accent)}'
new_css = old_css + '\n.demo-row{display:flex;gap:8px;margin-top:10px}'
assert old_css in s
s = s.replace(old_css, new_css, 1)

io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('topbar simplified, demo moved to general')
