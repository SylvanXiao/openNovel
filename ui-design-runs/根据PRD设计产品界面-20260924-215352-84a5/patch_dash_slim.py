# -*- coding: utf-8 -*-
import io
p = r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\console\index.html"
s = io.open(p, encoding='utf-8').read()

# ═══ 1. 本章内容卡 → 「继续创作」入口卡（去掉正文预览，与小说内容页去重）═══
old_ch = """          <!-- 本章内容 -->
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
          </div>"""
new_ch = """          <!-- 继续创作：快捷入口（详情在 小说内容 Tab） -->
          <div class="panel" style="margin-top:16px">
            <header><h2 class="serif">继续创作</h2><span class="sp"></span>
              <span class="tag ok">初稿中</span><span class="cnt">记忆上次编辑 · 第 5 章 星际快递风波</span></header>
            <div class="resume">
              <div class="res-line"><b>上次写到：</b>包裹上传送带时，封签上那枚暗红色的徽记——联盟邮政总局的密级印。</div>
              <div class="res-meta">初稿 1,240 / 2,600 字 · 最近保存 14:32 · 自动续写开启</div>
              <div class="chact" style="margin-top:12px">
                <button class="btn primary" data-go-view="novel">继续创作</button>
                <button class="btn" data-go-view="tasks">审校本章</button>
                <button class="btn" data-toast="查看章节大纲">章节大纲</button>
              </div>
            </div>
          </div>"""
assert old_ch in s
s = s.replace(old_ch, new_ch, 1)

# ═══ 2. 任务表精简：删非进行中 3 行（灵感卡片 / 反派动机 / 每周发布）═══
# 灵感卡片接线 行
import re
m1 = re.search(r'                    <tr data-st="设定" data-t="setup">\n                      <td><span class="ttl">灵感卡片接线（二期）.*?</tr>\n', s, re.S)
assert m1
s = s.replace(m1.group(0), '', 1)
m2 = re.search(r'                    <tr data-st="设定" data-t="setup">\n                      <td><span class="ttl">反派动机补全.*?</tr>\n', s, re.S)
assert m2
s = s.replace(m2.group(0), '', 1)
m3 = re.search(r'                    <tr data-st="连载" data-t="publish">.*?</tr>\n', s, re.S)
assert m3
s = s.replace(m3.group(0), '', 1)

# 表尾加「查看全部任务」（在 </tbody></table></div> 后、panel 结束前）
old_tfoot = """                  </tbody>
                </table>
              </div>
            </div>

            <div style="display:flex;flex-direction:column;gap:16px">"""
new_tfoot = """                  </tbody>
                </table>
              </div>
              <div class="tmore"><button class="btn" data-go-view="tasks">查看全部任务 →</button><span class="hint">工作台仅展示进行中，完整任务在 任务 Tab</span></div>
            </div>

            <div style="display:flex;flex-direction:column;gap:16px">"""
assert old_tfoot in s
s = s.replace(old_tfoot, new_tfoot, 1)

# ═══ 3. 右列删除：创作团队 panel + 模型调度 panel → 主列加「创作小队」迷你卡 ═══
old_right = """            <div style="display:flex;flex-direction:column;gap:16px">
              <!-- 伙伴 -->
              <div class="panel">
                <header><h2>创作团队</h2><span class="sp"></span><span class="cnt">7 位伙伴 · 5 在线</span></header>
                <div class="parts">
                  <div class="part" data-toast="主笔 · 青鸾：负责章节初稿与剧情主线">
                    <span class="av2" style="background:#176C6B">青<span class="stt" style="background:var(--up)"></span></span>
                    <span class="meta"><b>青鸾 · 主笔</b><span>第 5 章星际快递风波</span></span>
                    <span class="role">写作</span></div>
                  <div class="part" data-toast="设定 · 墨渊：世界观与设定库，跨任务记忆">
                    <span class="av2" style="background:#2F2B26">墨<span class="stt" style="background:var(--up)"></span></span>
                    <span class="meta"><b>墨渊 · 设定</b><span>反派动机补全</span></span>
                    <span class="role">设定</span></div>
                  <div class="part" data-toast="审校 · 拾光：全文审校与语病修复">
                    <span class="av2" style="background:#B77A16">拾<span class="stt" style="background:var(--up)"></span></span>
                    <span class="meta"><b>拾光 · 审校</b><span>第 1–3 章审校中</span></span>
                    <span class="role">审校</span></div>
                  <div class="part" data-toast="文风 · 流萤：文风一致性检测">
                    <span class="av2" style="background:#C4633F">流<span class="stt" style="background:var(--panel-2)"></span></span>
                    <span class="meta"><b>流萤 · 文风</b><span>章节标题润色</span></span>
                    <span class="role">文风</span></div>
                </div>
              </div>
              <!-- 模型调度 -->
              <div class="panel">
                <header><h2>模型自动调度</h2><span class="sp"></span><span class="cnt">98.8% 命中</span></header>
                <div class="schedwrap">
                  <div class="donut"><i><b class="num">98.8%</b><span>调度命中率</span></i></div>
                  <div class="lg">
                    <span><i style="background:var(--accent)"></i>自动命中　<b class="num">3,371</b></span>
                    <span><i style="background:var(--warn)"></i>回退　<b class="num">41</b> 次</span>
                    <span><i style="background:var(--panel-2)"></i>手动指定　<b class="num">3</b> 次</span>
                  </div>
                </div>
                <div class="models">
                  <div class="mrow"><span class="mk2" style="background:#2E6B63">DS</span>
                    <span class="info"><b>DeepSeek-V3</b><span>快速档 · 健康</span></span>
                    <span class="tok">今日 2.4M<b>tokens</b></span></div>
                  <div class="mrow"><span class="mk2" style="background:#2E6B63">R1</span>
                    <span class="info"><b>DeepSeek-R1</b><span>极致档 · 推理 · 健康</span></span>
                    <span class="tok">今日 0.8M<b>tokens</b></span></div>
                  <div class="mrow"><span class="mk2" style="background:#3A4A63">GPT</span>
                    <span class="info"><b>GPT-4o</b><span>均衡档 · 健康</span></span>
                    <span class="tok">今日 0.4M<b>tokens</b></span></div>
                  <div class="mrow"><span class="mk2" style="background:#5B4BD1">GM</span>
                    <span class="info"><b>Gemini-2.5 Flash</b><span>快速档 · 健康</span></span>
                    <span class="tok">今日 0.2M<b>tokens</b></span></div>
                </div>
              </div>
            </div>
          </div>
        </div>"""
new_right = """            <!-- 创作小队：平台级伙伴的当前项目使用视图（配置入口在 能力 → 伙伴） -->
            <div class="panel">
              <header><h2 class="serif">创作小队</h2><span class="sp"></span><span class="cnt">7 位伙伴 · 5 在线</span></header>
              <div class="squad">
                <span class="av2" style="background:#176C6B" data-toast="主笔 · 青鸾：章节初稿与剧情主线">青<span class="stt" style="background:var(--up)"></span></span>
                <span class="av2" style="background:#2F2B26" data-toast="设定 · 墨渊：世界观与设定库">墨<span class="stt" style="background:var(--up)"></span></span>
                <span class="av2" style="background:#B77A16" data-toast="审校 · 拾光：全文审校与语病修复">拾<span class="stt" style="background:var(--up)"></span></span>
                <span class="av2" style="background:#C4633F" data-toast="文风 · 流萤：文风一致性检测">流<span class="stt" style="background:var(--panel-2)"></span></span>
                <span class="av2" style="background:#4B4561" data-toast="伏笔 · 夜枭：伏笔与暗线">夜<span class="stt" style="background:var(--up)"></span></span>
                <span class="av2" style="background:#8A6FA0" data-toast="查重 · 白泽：内容查重">白<span class="stt" style="background:var(--panel-2)"></span></span>
                <span class="av2" style="background:#5B7A99" data-toast="灵感 · 星尘：灵感与金句">星<span class="stt" style="background:var(--up)"></span></span>
                <span class="sp"></span>
                <button class="btn" data-go-view="ability">配置伙伴</button>
              </div>
            </div>
          </div>
        </div>"""
assert old_right in s
s = s.replace(old_right, new_right, 1)

# ═══ 4. CSS：resume / squad / tmore ═══
old_css = '/* ── 小说内容视图：章节 / 内容 / 对话 三栏 ── */'
new_css = """.resume{display:flex;flex-direction:column;gap:4px}
.res-line{font-size:13.5px;color:var(--ink-2);line-height:1.7}
.res-line b{color:var(--ink-1);font-weight:600}
.res-meta{font-size:11.5px;color:var(--ink-3)}
.tmore{display:flex;align-items:center;gap:10px;padding:10px 14px 4px}
.tmore .hint{font-size:11.5px;color:var(--ink-3)}
.squad{display:flex;align-items:center;gap:10px;padding:10px 2px}
.squad .av2{position:relative}

/* ── 小说内容视图：章节 / 内容 / 对话 三栏 ── */"""
assert old_css in s
s = s.replace(old_css, new_css, 1)

io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('dash slimmed')
