# -*- coding: utf-8 -*-
import io
p = r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\console\index.html"
s = io.open(p, encoding='utf-8').read()

# 1. 顶部副文案：平台级伙伴库（归属平台、项目按需调用）
old = '<div><h2>伙伴 · 团队智能体</h2><span class="cnt">平台级配置：默认小队 = 当前小说创作团队 · 保存后全局生效</span></div>'
new = '<div><h2>伙伴 · 平台级智能体库</h2><span class="cnt">伙伴归属平台、全局共享；项目按需调用，产出数据按项目归属</span></div>'
assert old in s
s = s.replace(old, new, 1)

# 2. KPI 口径改全局
old_k = '<div class="kpi"><div class="k">本周产出</div><div class="v" style="font-size:24px"><span class="num">12,480</span><em>字</em></div><div class="foot"><span>主笔贡献 58%</span></div></div>'
new_k = '<div class="kpi"><div class="k">全平台本周产出</div><div class="v" style="font-size:24px"><span class="num">12,480</span><em>字</em></div><div class="foot"><span>所有项目合计 · 主笔贡献 58%</span></div></div>'
assert old_k in s
s = s.replace(old_k, new_k, 1)

old_k2 = '<div class="kpi"><div class="k">协作任务</div><div class="v" style="font-size:24px"><span class="num">31</span><em>次</em></div><div class="foot"><span>本周 · 平均 2.4 位参与</span></div></div>'
new_k2 = '<div class="kpi"><div class="k">跨项目协作</div><div class="v" style="font-size:24px"><span class="num">31</span><em>次</em></div><div class="foot"><span>本周 · 平均 2.4 位参与</span></div></div>'
assert old_k2 in s
s = s.replace(old_k2, new_k2, 1)

# 3. 各伙伴卡片加「服务项目」行（体现伙伴×项目使用关系）
card_add = {
 '青鸾': '<div class="ptcfg"><span class="k">项目</span><span class="chips sm"><span class="chip sm">萧远行传奇</span><span class="chip sm">雾都来信</span></span></div>',
 '墨渊': '<div class="ptcfg"><span class="k">项目</span><span class="chips sm"><span class="chip sm">萧远行传奇</span><span class="chip sm">雾都来信</span></span></div>',
 '拾光': '<div class="ptcfg"><span class="k">项目</span><span class="chips sm"><span class="chip sm">萧远行传奇</span><span class="chip sm">雾都来信</span></span></div>',
 '流萤': '<div class="ptcfg"><span class="k">项目</span><span class="chips sm"><span class="chip sm">萧远行传奇</span><span class="chip sm">雾都来信</span></span></div>',
 '夜枭': '<div class="ptcfg"><span class="k">项目</span><span class="chips sm"><span class="chip sm">萧远行传奇</span></span></div>',
 '白泽': '<div class="ptcfg"><span class="k">项目</span><span class="chips sm"><span class="chip sm">萧远行传奇</span></span></div>',
 '星尘': '<div class="ptcfg"><span class="k">项目</span><span class="chips sm"><span class="chip sm">萧远行传奇</span></span></div>',
}
for nm, row in card_add.items():
    old_row = '<div class="ptcfg"><span class="k">模型</span>'
    # 找到该伙伴卡片内 模型 行之前的记忆行位置：把新行插到 记忆行 之后（ptmeta 之前）
    # 简化：在 <div class="ptmeta"> 之前插入，但要限定在该卡片内。
    card_start = s.index('<div class="pt-card" data-name="'+nm+'"')
    card_end = s.index('</div>', s.index('<button class="btn sm" data-pedit="'+nm+'">编辑配置</button>', card_start))
    seg = s[card_start:card_end]
    assert '<div class="ptmeta">' in seg, nm
    seg_new = seg.replace('<div class="ptmeta">', row + '\n              <div class="ptmeta">', 1)
    s = s[:card_start] + seg_new + s[card_end:]

# 4. 小队卡片：平台级语义
old_sq = '<div><b>当前小说创作小队</b><span>工作空间的默认智能体小队，由队长统筹安排成员间的协作 · 7 位成员</span></div>'
new_sq = '<div><b>创作小队 · 平台级</b><span>平台默认智能体小队，队长统筹协作；各项目按需调用成员 · 7 位成员</span></div>'
assert old_sq in s
s = s.replace(old_sq, new_sq, 1)

# 5. 配置弹窗副文案：平台级伙伴库
old_ps = '<div class="sub">平台级智能体配置，保存后全局生效；「自动调度」按场景自动选模型。</div>'
new_ps = '<div class="sub">平台级伙伴库：伙伴归属平台，各项目按需调用；保存后全局生效，「自动调度」按场景自动选模型。</div>'
assert old_ps in s
s = s.replace(old_ps, new_ps, 1)

# 6. 记忆共享文案微调（平台级全局沉淀）
old_mem = '<label class="chk"><input type="checkbox" id="p-mem" checked>记忆共享（跨任务学习，全局沉淀设定与偏好）</label>'
new_mem = '<label class="chk"><input type="checkbox" id="p-mem" checked>记忆共享（平台级沉淀，跨项目学习设定与偏好）</label>'
assert old_mem in s
s = s.replace(old_mem, new_mem, 1)

# 7. header 平台副标题（goView platTitles）
old_pt = "partners:['伙伴 · 团队智能体','平台级 · 默认小队 = 当前小说创作团队'],"
new_pt = "partners:['伙伴 · 平台级智能体库','平台级 · 归属平台 · 项目按需调用'],"
assert old_pt in s
s = s.replace(old_pt, new_pt, 1)

io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('partner global semantics done')
