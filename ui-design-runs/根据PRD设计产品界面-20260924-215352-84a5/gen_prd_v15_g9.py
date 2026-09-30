# -*- coding: utf-8 -*-
import io, os, tempfile
D = os.path.join(tempfile.gettempdir(), 'prd_v15')
content = '<li>P0 轻量版：按池内优先级顺序取第一个可用模型（不依赖映射表），用户可手动指定并临时覆盖；P1 增强：按「任务类型 × 场景 → 模式档（快速 / 均衡 / 极致）→ 默认模型映射」选模型（场景与任务类型合并为一张映射表，避免两套规则打架），映射缺失时按池内优先级顺序取第一个可用模型；调度优先级链（从高到低）：<b>模式档（快速 / 均衡 / 极致，最顶层输入）→ 手动指定（本次）→ 项目级覆盖 → 任务类型 × 场景映射（P1）→ 池内优先级（P0 兜底）</b>，能力标志为前置过滤（不具备所需能力不进候选），同级失败按池内顺序顺延回退</li>'
io.open(os.path.join(D, 'g9_sched.txt'), 'w', encoding='utf-8', newline='').write(content)
print('g9 rewritten as li,', len(content))
