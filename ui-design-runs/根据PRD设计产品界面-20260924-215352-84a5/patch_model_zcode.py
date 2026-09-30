# -*- coding: utf-8 -*-
import io
p = r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\console\index.html"
s = io.open(p, encoding='utf-8').read()

# ── 1. v-model 重写（ZCode 风格：供应商分组 + 添加供应商）──
vstart = '<div class="view" id="v-model">'
vend = '        <!-- ══ 设置 · 外观视图 ══ -->'
i0 = s.index(vstart)
i1 = s.index(vend)
new_model = '''        <div class="view" id="v-model">
          <div class="pt-top">
            <div><h2>模型设置</h2><span class="cnt">管理模型供应商，配置后可在对话与任务中按场景选择使用。</span></div>
            <span class="sp"></span>
            <button class="btn primary" id="m-add">＋ 添加供应商</button>
          </div>
          <div class="kpis" style="grid-template-columns:repeat(4,1fr)">
            <div class="kpi"><div class="k">池内模型</div><div class="v" style="font-size:24px"><span class="num">4</span><em>家供应商</em></div><div class="foot"><span>官方 3 · 自定义 1 待启用</span></div></div>
            <div class="kpi"><div class="k">调度命中率</div><div class="v" style="font-size:24px"><span class="num">98.8%</span></div><div class="foot"><span>本周 3,412 次调用</span></div></div>
            <div class="kpi"><div class="k">今日消耗</div><div class="v" style="font-size:24px"><span class="num">¥13.6</span></div><div class="foot"><span>月预算 ¥300 · 剩余 86.4</span></div></div>
            <div class="kpi"><div class="k">健康降权</div><div class="v" style="font-size:24px"><span class="num">0</span><em>家</em></div><div class="foot"><span>成功率 ≥99.5%</span></div></div>
          </div>
          <div class="vendor-grp">
            <div class="grp-h"><b>官方供应商</b><span>平台预置 · 填入 API Key 即启用</span></div>
            <div class="vendors">
              <div class="vendor" data-toast="DeepSeek：已配置 · 快速档默认 V3，极致档 R1">
                <div class="vh"><span class="mk2" style="background:#2E6B63">DS</span>
                  <div><b>DeepSeek</b><span>deepseek-chat / deepseek-reasoner</span></div>
                  <span class="sp"></span><span class="tag ok">已启用</span></div>
                <div class="mods">
                  <div class="mod"><i style="background:var(--up)"></i><span class="mt">V3 · 快速</span><span class="cap">日常生成</span></div>
                  <div class="mod"><i style="background:var(--accent)"></i><span class="mt">R1 · 极致</span><span class="cap">推理/审校</span></div>
                </div></div>
              <div class="vendor" data-toast="OpenAI：已配置 · 均衡档 GPT-4o">
                <div class="vh"><span class="mk2" style="background:#3A4A63">GPT</span>
                  <div><b>OpenAI</b><span>gpt-4o</span></div>
                  <span class="sp"></span><span class="tag ok">已启用</span></div>
                <div class="mods">
                  <div class="mod"><i style="background:var(--up)"></i><span class="mt">GPT-4o · 均衡</span><span class="cap">剧情长文</span></div>
                </div></div>
              <div class="vendor" data-toast="Google：已配置 · Gemini-2.5 Flash 快速档">
                <div class="vh"><span class="mk2" style="background:#5B4BD1">GM</span>
                  <div><b>Google</b><span>gemini-2.5-flash</span></div>
                  <span class="sp"></span><span class="tag ok">已启用</span></div>
                <div class="mods">
                  <div class="mod"><i style="background:var(--up)"></i><span class="mt">Gemini 2.5 · 快速</span><span class="cap">灵感/改写</span></div>
                </div></div>
            </div>
          </div>
          <div class="vendor-grp">
            <div class="grp-h"><b>自定义供应商</b><span>OpenAI 兼容接口 · 支持 GLM / 通义 / Moonshot 等</span></div>
            <div class="vendors">
              <div class="vendor" data-toast="自定义：填写 Base URL + API Key 接入任意兼容模型">
                <div class="vh"><span class="mk2" style="background:#7C7262">＋</span>
                  <div><b>自定义接入</b><span>OpenAI 兼容接口</span></div>
                  <span class="sp"></span><span class="tag neu">未启用</span></div>
                <div class="mods"><div class="mod"><i style="background:var(--panel-2)"></i><span class="mt">GLM / 通义 / Moonshot …</span><span class="cap">手动指定</span></div></div></div>
            </div>
          </div>
          <div class="prio">
            <h3>调度优先级链</h3>
            <div class="chain">
              <span class="node hl">手动指定</span><span class="arr">→</span>
              <span class="node">项目级覆盖</span><span class="arr">→</span>
              <span class="node">场景模型</span><span class="arr">→</span>
              <span class="node">任务类型映射</span><span class="arr">→</span>
              <span class="node">池优先级</span>
            </div>
            <div class="note">任务创建时固化模型快照；执行中仅「模型停用 / Key 吊销」触发回退；成功率低于阈值自动降权并提示停用。预算超限可选：继续 / 降档 / 暂停。</div>
          </div>
        </div>

'''
s = s[:i0] + new_model + s[i1:]

# ── 2. 添加供应商弹窗（插在 smodal 之后）──
s_end = '    <button class="btn primary" id="screate">创建定时任务</button></div>\n</div>'
mmodal = s_end + '''

<div class="modal" id="mmodal">
  <h3 class="serif">添加供应商</h3>
  <div class="sub">选择官方预设供应商（填入 API Key 即启用），或创建自定义供应商（OpenAI 兼容接口）。</div>
  <div class="grp-h"><b>官方预设</b></div>
  <div class="mgrid">
    <div class="mcard" data-toast="已选择 DeepSeek 预设 · 填入 API Key 即启用"><b>DS</b><span>DeepSeek</span></div>
    <div class="mcard" data-toast="已选择 OpenAI 预设 · 填入 API Key 即启用"><b>GPT</b><span>OpenAI</span></div>
    <div class="mcard" data-toast="已选择 Anthropic 预设 · 填入 API Key 即启用"><b>AN</b><span>Anthropic</span></div>
    <div class="mcard" data-toast="已选择 xAI 预设 · 填入 API Key 即启用"><b>xAI</b><span>xAI · Grok</span></div>
    <div class="mcard" data-toast="已选择 Google 预设 · 填入 API Key 即启用"><b>GM</b><span>Google</span></div>
    <div class="mcard" data-toast="已选择 Kimi 预设 · 填入 API Key 即启用"><b>KI</b><span>Kimi</span></div>
    <div class="mcard" data-toast="已选择 MiniMax 预设 · 填入 API Key 即启用"><b>MX</b><span>MiniMax</span></div>
    <div class="mcard" data-toast="已选择阿里云百炼预设 · 填入 API Key 即启用"><b>百</b><span>阿里云百炼</span></div>
    <div class="mcard" data-toast="已选择硅基流动预设 · 填入 API Key 即启用"><b>硅</b><span>硅基流动</span></div>
    <div class="mcard" data-toast="已选择 OpenRouter 预设 · 填入 API Key 即启用"><b>OR</b><span>OpenRouter</span></div>
  </div>
  <div class="grp-h"><b>自定义</b></div>
  <button class="btn" id="m-custom" data-toast="创建自定义供应商：填写 Base URL + API Key（OpenAI 兼容接口）">＋ 创建自定义供应商</button>
  <div class="acts"><button class="btn" data-close3>取消</button></div>
</div>'''
assert s_end in s, 'smodal end not found'
s = s.replace(s_end, mmodal, 1)

# ── 3. CSS：供应商分组 + 添加面板 ──
css_anchor = '/* ── 平台级视图：隐藏项目级顶栏控件 ── */'
css_block = '''/* ── 模型设置（ZCode 风格） ── */
.vendor-grp{margin-bottom:20px}
.grp-h{display:flex;align-items:baseline;gap:10px;margin-bottom:10px}
.grp-h b{font-size:13.5px;color:var(--ink)}
.grp-h span{font-size:12px;color:var(--ink-2)}
.mgrid{display:grid;grid-template-columns:repeat(5,1fr);gap:8px;margin-bottom:16px}
.mcard{border:1px solid var(--line);border-radius:8px;padding:10px;display:flex;align-items:center;gap:8px;cursor:pointer;background:var(--panel-2)}
.mcard:hover{border-color:var(--accent)}
.mcard b{width:30px;height:30px;border-radius:6px;display:flex;align-items:center;justify-content:center;font-size:13px;color:#fff;background:var(--accent);flex:none}
.mcard span{font-size:12.5px;color:var(--ink)}
/* ── 平台级视图：隐藏项目级顶栏控件 ── */'''
assert css_anchor in s
s = s.replace(css_anchor, css_block, 1)

# ── 4. JS：mmodal ──
js_anchor = '/* ── 主题快捷切换（深浅一键，完整管理在设置 · 外观） ── */'
js_block = '''/* ── 模型设置 · 添加供应商弹窗 ── */
const mmodal=document.getElementById('mmodal');
function openMModal(on){scrim.classList.toggle('on',on);mmodal.classList.toggle('on',on);}
document.getElementById('m-add').onclick=()=>openMModal(true);
document.querySelectorAll('[data-close3]').forEach(b=>b.onclick=()=>openMModal(false));
document.querySelectorAll('#mmodal .mcard').forEach(c=>c.onclick=()=>{openMModal(false);toast(c.dataset.toast);});
document.getElementById('m-custom').onclick=()=>{openMModal(false);toast(document.getElementById('m-custom').dataset.toast);};
/* ── 主题快捷切换（深浅一键，完整管理在设置 · 外观） ── */'''
assert js_anchor in s
s = s.replace(js_anchor, js_block, 1)

# scrim 关 mmodal
old_scrim = "scrim.onclick=()=>{openModal(false);openDModal(false);openPModal(false);openSModal(false);};"
new_scrim = "scrim.onclick=()=>{openModal(false);openDModal(false);openPModal(false);openSModal(false);openMModal(false);};"
assert old_scrim in s
s = s.replace(old_scrim, new_scrim, 1)

io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('model settings (zcode style) done')
