# -*- coding: utf-8 -*-
import io
p = r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\console\index.html"
s = io.open(p, encoding='utf-8').read()

# ═══ 6. CSS：项目更多菜单 + 小说内容三栏 ═══
old_css = '/* 定时视图 */'
new_css = """.prj-more-menu{position:fixed;min-width:140px;background:var(--card);border:1px solid var(--line);border-radius:10px;box-shadow:0 8px 24px rgba(0,0,0,.14);padding:5px;display:none;z-index:130}
.prj-more-menu.on{display:block}
.prj-more-menu .mi{padding:8px 10px;border-radius:7px;cursor:pointer;font-size:12.5px;color:var(--ink-2)}
.prj-more-menu .mi:hover{background:var(--panel-2);color:var(--ink-1)}

/* ── 小说内容视图：章节 / 内容 / 对话 三栏 ── */
.novel-wrap{display:flex;height:100%;min-height:0}
.nchs{width:212px;flex:none;border-right:1px solid var(--border);overflow:auto;padding:14px 10px;display:flex;flex-direction:column;gap:4px}
.nchd{font-size:12.5px;font-weight:600;color:var(--ink-2);padding:4px 8px 10px;display:flex;justify-content:space-between;align-items:center}
.nchd .cnt{font-weight:400;color:var(--ink-3);font-size:11px}
.nci{padding:10px 12px;border-radius:10px;cursor:pointer;display:flex;flex-direction:column;gap:2px;border:1px solid transparent}
.nci:hover{background:var(--panel-2)}
.nci.on{background:var(--accent-soft);border-color:var(--accent)}
.nci b{font-size:13px;color:var(--ink-1)}
.nci span{font-size:12px;color:var(--ink-2)}
.nci em{font-size:11px;color:var(--ink-3);font-style:normal}
.nci.dim{opacity:.55}
.nbody{flex:1;min-width:0;display:flex;flex-direction:column;padding:16px 18px;gap:12px}
.nbhd{display:flex;align-items:center;gap:10px}
.nbhd h2{font-size:17px;color:var(--ink-1);font-family:var(--serif)}
.nedit{flex:1;resize:none;border:1px solid var(--border);border-radius:12px;background:var(--bg);padding:16px 18px;font-size:14px;line-height:1.9;color:var(--ink-1);font-family:inherit;outline:none}
.nedit:focus{border-color:var(--accent);box-shadow:0 0 0 2px var(--accent-soft)}
.nbfoot{display:flex;gap:8px;font-size:11.5px;color:var(--ink-3)}
.nchat{width:302px;flex:none;border-left:1px solid var(--border);display:flex;flex-direction:column;min-height:0}
.nchat header{padding:12px 14px;border-bottom:1px solid var(--border);display:flex;flex-direction:column;gap:2px}
.nchat header h2{font-size:14px;color:var(--ink-1)}
.nchat header .cnt{font-size:11px;color:var(--ink-3)}
.nmsgs{flex:1;overflow:auto;padding:12px 14px;display:flex;flex-direction:column;gap:10px}
.msg{max-width:88%;padding:9px 12px;border-radius:12px;font-size:13px;line-height:1.65;color:var(--ink-1)}
.msg b{display:block;font-size:11px;margin-bottom:3px}
.msg.them{background:var(--panel-2);align-self:flex-start}
.msg.them b{color:var(--accent)}
.msg.me{background:var(--accent);color:var(--on-accent);align-self:flex-end}
.msg.me b{opacity:.75}
.nchat .composer{border-top:1px solid var(--border)}

/* 定时视图 */"""
assert old_css in s
s = s.replace(old_css, new_css, 1)

# ═══ 7. JS：项目更多菜单 + 章节切换 + cmodel2 模型切换 ═══
old_js_anchor = "/* ── 项目操作菜单（重命名 / 归档 / 删除） ── */"
new_js = """/* ── 我的项目：⋯ 更多操作菜单（导入 / 新建 / 回收站） ── */
const prjMoreBtn=document.getElementById('prjMoreBtn'),prjMoreMenu=document.getElementById('prjMoreMenu');
prjMoreBtn.onclick=e=>{
  e.stopPropagation();
  if(prjMoreMenu.classList.contains('on')){prjMoreMenu.classList.remove('on');return;}
  const r=prjMoreBtn.getBoundingClientRect();
  prjMoreMenu.style.top=(r.bottom+4)+'px';
  prjMoreMenu.style.left=Math.max(8,r.left)+'px';
  prjMoreMenu.classList.add('on');
};
prjMoreMenu.querySelectorAll('.mi').forEach(mi=>mi.onclick=()=>{
  const a=mi.dataset.pm;
  toast(a==='import'?'导入项目：从 OpenNovel 数据 / Markdown / 文档迁移项目与章节':a==='new'?'新建项目：选择空白稿本或导入大纲':'回收站：0 个项目 · 删除后保留 90 天，到期自动清空');
  prjMoreMenu.classList.remove('on');
});
document.addEventListener('click',e=>{
  if(!prjMoreMenu.contains(e.target)&&e.target!==prjMoreBtn)prjMoreMenu.classList.remove('on');
});

/* ── 小说内容：章节切换 ── */
const nvChs={1:['第 1 章 · 初入鸽巢站','已完成','2,812 / 2,600 字','信使执照考完的第三天，萧远行拿到了鸽巢站的工牌。铁皮柜台后头一次有他的格子，编号 117，比上一个持牌人少了半截漆。'],2:['第 2 章 · 第一单生意','已完成','2,604 / 2,600 字','第一单生意是送一枚婚戒去白狐座。收件人隔着门缝接走包裹，多给了五块钱小费，说这是他的幸运单。'],3:['第 3 章 · 头盔密码','已完成','2,790 / 2,600 字','那头盔是萧远行在废件箱里翻出来的，侧面的铭牌刻着密码。联盟邮政的徽记压着十二位乱码，像一封没写完的遗书。'],4:['第 4 章 · 伏笔与暗线','已完成','2,518 / 2,600 字','夜枭从案卷里捞出一叠陈年旧单，第十二舰队的编号反复出现。暗线自此有了锚点。'],5:['第 5 章 · 星际快递风波','初稿中','1,240 / 2,600 字','傍晚六点的鸽巢站像一只巨大的铁肺，在暮色里一收一放。萧远行把签收单塞回工牌夹层，抬头看了眼穹顶屏——离最后一班信使号离港还有四十分钟。'],6:['第 6 章 ·（待写）','待写','0 / 2,600 字','大纲已就绪：橘猫抢舱、包裹翻底、第十二舰队旧案的针脚收紧。']};
document.querySelectorAll('.nci').forEach(ci=>ci.addEventListener('click',()=>{
  document.querySelectorAll('.nci').forEach(x=>x.classList.remove('on'));
  ci.classList.add('on');
  const d=nvChs[ci.dataset.ch]||nvChs[5];
  document.getElementById('nvTitle').textContent=d[0];
  const tag=document.querySelector('#v-novel .nbhd .tag');
  tag.textContent=d[1];tag.classList.toggle('ok',d[1]==='初稿中'||d[1]==='已完成');
  document.getElementById('nvWords').textContent=d[2];
  document.getElementById('nvText').value=d[3];
}));

/* ── 章节对话：模型切换（cmodel2） ── */
const cmBtn2=document.getElementById('cmBtn2'),cmMenu2=document.getElementById('cmMenu2'),cmCur2=document.getElementById('cmCur2');
if(cmBtn2){
  cmBtn2.onclick=e=>{
    e.stopPropagation();
    const open=cmMenu2.style.display==='block';
    if(open){cmMenu2.style.display='none';return;}
    const r=cmBtn2.getBoundingClientRect();
    const estH=214;
    cmMenu2.style.left=Math.max(8,Math.min(r.left,window.innerWidth-200))+'px';
    if(r.top-estH-8>=8){cmMenu2.style.top=(r.top-estH-8)+'px';}
    else{cmMenu2.style.top=(r.bottom+8)+'px';}
    cmMenu2.style.display='block';
  };
  document.querySelectorAll('#cmMenu2 .cmi').forEach(mi=>mi.onclick=e=>{
    e.stopPropagation();
    document.querySelectorAll('#cmMenu2 .cmi').forEach(x=>x.classList.remove('on'));
    mi.classList.add('on');
    cmCur2.textContent=mi.dataset.cm2;
    cmMenu2.style.display='none';
    toast('本章对话模型已切换：'+mi.dataset.cm2);
  });
  document.addEventListener('click',e=>{
    if(!cmMenu2.contains(e.target)&&e.target!==cmBtn2)cmMenu2.style.display='none';
  });
}

/* ── 项目操作菜单（重命名 / 归档 / 删除） ── */"""
assert old_js_anchor in s
s = s.replace(old_js_anchor, new_js, 1)

io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('part2 done')
