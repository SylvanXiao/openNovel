# -*- coding: utf-8 -*-
import io
p = r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\console\index.html"
s = io.open(p, encoding='utf-8').read()

# ═══ 5. 市场 JS：作品数据 + 详情 + 章节阅读翻页 ═══
old_anchor = '/* ── 我的项目：⋯ 更多操作菜单（导入 / 新建 / 回收站） ── */'
new_js = """/* ── 小说市场：作品数据 / 详情 / 章节阅读 ── */
const MKT={
 xiao:{title:'萧远行传奇',cover:'萧',grad:'linear-gradient(135deg,#176C6B,#0F4C4B)',author:'肖辉 · 作者',tags:['科幻','轻松幽默','星际快递'],status:'连载中',stats:'连载中 · 4 章 · 追更 3.2k · 热度 86万',desc:'鸽巢站的信使萧远行，在星际快递与旧案谜团之间奔走。空白签收单、密级印、第十二舰队旧案——每单快递都把他拖向更深的漩涡。',chs:[
   ['第 1 章 · 初入鸽巢站','信使执照考完的第三天，萧远行拿到了鸽巢站的工牌。铁皮柜台后头一次有他的格子，编号 117，比上一个持牌人少了半截漆。\\n\\n“信使号离港前四十分钟收单，超时不收。”柜台后的仿生职员抬眼看他，声音平稳得像报站广播，“编号 117，你前任的保险还没结清，第一单的押金要自己垫。”\\n\\n萧远行点点头，把最后一个信用点推进读卡器。鸽巢站的穹顶屏滚动着今日班次，他抬头看了一眼——第十二舰队的失联公告，又挂上了头条。'],
   ['第 2 章 · 第一单生意','第一单生意是送一枚婚戒去白狐座。收件人隔着门缝接走包裹，多给了五块钱小费，说这是他的幸运单。\\n\\n萧远行没有多想。直到返回信使号，他才发现签收单背面多了一行字：\\n“别查第十二舰队的事。有人在看着。”\\n\\n字迹很轻，像是用指甲划的。'],
   ['第 3 章 · 头盔密码','那头盔是萧远行在废件箱里翻出来的，侧面的铭牌刻着密码。联盟邮政的徽记压着十二位乱码，像一封没写完的遗书。\\n\\n他把头盔戴上的那一刻，通讯频道里响起一段被截断的录音：\\n“……编号 117，接应者已就位。如果这封信到了你手里，说明我回不来了。那枚密级印……”\\n\\n录音到这里断了，只剩下电流的沙沙声。'],
   ['第 4 章 · 伏笔与暗线','夜枭从案卷里捞出一叠陈年旧单，第十二舰队的编号反复出现。暗线自此有了锚点。\\n\\n“四年前的同一周，第十二舰队最后一次例行补给，签收人写的都是同一只手。”夜枭把单子铺开，“现在这批单子，又在你手里转。”\\n\\n萧远行沉默了一会儿：“所以这枚密级印，是让我去把它寄完？”']],
 },
 xinghai:{title:'星海拾荒人',cover:'星',grad:'linear-gradient(135deg,#3A4A63,#1E2A3A)',author:'洛长风 · 作者',tags:['科幻','拾荒','AI'],status:'连载中',stats:'连载中 · 128 章 · 追更 12.8k · 热度 320万',desc:'碎星带里讨生活的拾荒人，靠一艘锈铁船和过期的星图活着。直到他在一颗死星的核心捞起一枚沉睡的活体AI。',chs:[
   ['第 1 章 · 锈铁船','碎星带没有黎明。维克把最后一罐氧气怼进过滤嘴，看着扫描屏上那片死寂的灰。\\n\\n“就它了。”他拍下坐标，锈铁船「拾荒者号」喷出一道蓝色尾焰，钻进碎石雨里。'],
   ['第 2 章 · 死星核心','那颗死星比记录上小了一圈——有人提前掏空了它。维克骂了一句，顺着塌陷的矿道往里钻，在核心舱里摸到一枚拳头大的晶核。\\n\\n晶核里有什么东西，在回应他的心跳。'],
 ]},
 changan:{title:'长安夜雨录',cover:'长',grad:'linear-gradient(135deg,#8A6FA0,#5B3A6E)',author:'顾清欢 · 作者',tags:['古言','悬疑','婚约'],status:'连载中',stats:'连载中 · 56 章 · 追更 8.6k · 热度 145万',desc:'雨夜长安，更鼓声里藏着旧年冤案与一场错位的婚约。深宅大院，步步惊心。',chs:[
   ['第 1 章 · 更鼓','亥时三刻，长安落雨。谢家次女谢云岫立在回廊下，看更夫提着灯笼从雨里走过，敲出三声闷响。\\n\\n“今日的鼓声，”她身边的丫鬟低声道，“比昨日沉。”\\n\\n谢云岫没有答话。她认得那个更夫——本该在五年前就死透了的人。'],
   ['第 2 章 · 旧年案','卷宗是父亲书房里翻出来的，墨迹洇了大半。谢云岫把那张发黄的纸按在灯下，一个字一个字地认：\\n“天授三年，御史谢某，以通敌论罪。秋后问斩。”\\n\\n御史谢某。她父亲，谢云岫的先考，天授三年就已经被处斩。可她现在，正活在天授九年的长安城里。'],
 ]},
 lifadian:{title:'深巷理发店',cover:'深',grad:'linear-gradient(135deg,#2F2B26,#4A4238)',author:'白夜行 · 作者',tags:['都市','灵异','完结'],status:'已完结',stats:'已完结 · 88 章 · 追更 15.4k · 热度 268万',desc:'老城深巷有家理发店，每把剪刀都剪掉一段执念。88 章全本完结，放心追。',chs:[
   ['第 1 章 · 剪刀','理发店开在深巷第三棵槐树下，门脸旧得掉漆，招牌上只写一个「剪」字。\\n\\n老陈头给客人围上围布，手里的剪刀咔哒一响：“说吧，想剪掉什么？”\\n\\n客人愣了愣：“剪短点就行。”\\n\\n“剪短点，那是理发店。”老陈头抬眼，“我这儿，是裁缝铺的活——只做减法。”'],
   ['第 2 章 · 执念','那个女客人来了第七次，每次都只剪掉一根白发。\\n\\n“这缕头发，”她捻着那根银丝，“是我儿子第一次喊妈妈那天长的。”\\n\\n老陈头剪完，把发丝收进玻璃罐：“存好了。等哪天你不来了，它自己会断。”'],
 ]},
 huangyuan:{title:'荒原电台',cover:'荒',grad:'linear-gradient(135deg,#5B4BD1,#2E2A6E)',author:'苏木 · 作者',tags:['废土','末世','电台'],status:'连载中',stats:'连载中 · 34 章 · 追更 5.2k · 热度 92万',desc:'末世第七年，最后一座电台每晚播报「今日无人来信」。直到某天深夜，信号里混进了一个不属于这个世界的声音。',chs:[
   ['第 1 章 · 无人来信','“这里是荒原电台，频率 91.7。今天是末世第七年四月十二日，晴，风沙两级。”\\n\\n林檎把播报词念完，按下静音键，摘下耳机揉了揉耳朵。\\n\\n“今日无人来信。”她照例补了一句，然后开始擦她那把改装的步枪。'],
   ['第 2 章 · 信号','凌晨两点，信号灯突然亮了。\\n\\n林檎弹起来扑到操作台——这不是地面中继的信号，频率干净得像是出厂校准。\\n\\n耳机里传来一个年轻男人的声音：“……喂？有人在吗？这里是‘鸽子’号，我在绕地球第三圈，燃料还剩……”\\n\\n她看了眼日历。末世第七年，天上已经没有活人了。'],
 ]},
 dangpu:{title:'异界当铺',cover:'异',grad:'linear-gradient(135deg,#B77A16,#8A5A0E)',author:'沉舟 · 作者',tags:['玄幻','当铺','气运'],status:'连载中',stats:'连载中 · 210 章 · 追更 22.1k · 热度 540万',desc:'当铺不收金玉，只收记忆、气运与来世。三界唯一分号，掌柜是个活了千年的凡人。',chs:[
   ['第 1 章 · 三界分号','当铺开在灵街尽头，匾额上三个字：来世当。\\n\\n“当什么？”掌柜的没抬头，毛笔在账本上悬着。\\n\\n“当一段记忆。”客人坐下，把一截旧香放在案上，“三十年前，我欠她一句道歉。如今她忘了，我也快忘了。我想把这句道歉当了，换她这辈子平安。”'],
   ['第 2 章 · 气运','第二位客人当的是气运——他赌了一辈子，想看看不赌的自己会是什么样。\\n\\n掌柜收了气运，在账本上记：气运一斗，折现世富贵十年。\\n\\n三个月后，那客人死在赌场门口，手里攥着一把赢来的筹码。'],
 ]},
 wuye:{title:'午夜图书馆',cover:'午',grad:'linear-gradient(135deg,#4B4561,#26223A)',author:'林晚 · 作者',tags:['悬疑','图书馆','噩梦'],status:'已完结',stats:'已完结 · 42 章 · 追更 9.8k · 热度 176万',desc:'凌晨的图书馆不借书，只借「还没发生的噩梦」。管理员的工作，是把它们一本本归位。',chs:[
   ['第 1 章 · 凌晨借阅','午夜十二点，图书馆的灯准时熄灭，再亮起来的时候，多了一盏台灯。\\n\\n“借书吗？”台灯后坐着一个穿制服的管理员，指甲修剪得整整齐齐，“还是来还梦的？”'],
   ['第 2 章 · 归位','那本《溺水》的书脊上夹着借书卡，写着：已借出 47 次，39 人归还，8 人未还。\\n\\n未还的名字里，有她父亲。管理员把书推回去：“你父亲那页，去年有人替你补上了。”'],
 ]},
 wudu:{title:'雾都来信',cover:'雾',grad:'linear-gradient(135deg,#C4633F,#7A3A22)',author:'肖辉 · 作者',tags:['悬疑','冷硬','都市'],status:'审核中',stats:'审核中 · 尚未发布章节',desc:'冷硬的雾都里，每封信都指向一桩未结的案。大纲阶段，审核通过后上架。',chs:[]}
};
const mktHome=document.querySelector('.mkt-home'),mktBook=document.getElementById('mktBook');
function mktOpen(bid){const b=MKT[bid];if(!b)return;
  mktHome.style.display='none';mktBook.style.display='flex';
  document.getElementById('mkCover').textContent=b.cover;document.getElementById('mkCover').style.background=b.grad;
  document.getElementById('mkTitle').textContent=b.title;
  document.getElementById('mkTags').innerHTML=b.tags.map(t=>'<span class="tag neu">'+t+'</span>').join('');
  document.getElementById('mkDesc').textContent=b.desc;
  document.getElementById('mkAuthor').textContent=b.author;
  document.getElementById('mkStats').textContent=b.stats;
  const toc=document.getElementById('mkToc');
  toc.innerHTML=b.chs.length?b.chs.map((c,i)=>'<div class="nci'+(i===0?' on':'')+'" data-ci="'+i+'"><b>'+c[0]+'</b></div>').join(''):'<div class="nci dim" style="cursor:default"><span>暂无已发布章节 · 审核通过后上架</span></div>';
  document.getElementById('mkTocCnt').textContent=b.chs.length+' 章';
  toc.querySelectorAll('.nci[data-ci]').forEach(ci=>ci.addEventListener('click',()=>mkCh(bid,+ci.dataset.ci)));
  if(b.chs.length){mkCh(bid,0);}else{document.getElementById('mkBody').textContent='该作品仍在审核 / 大纲阶段，暂无章节正文。';document.getElementById('mkChTitle').textContent=b.title;}
}
function mkCh(bid,ci){const b=MKT[bid];if(!b.chs[ci])return;
  document.querySelectorAll('#mkToc .nci').forEach(x=>x.classList.remove('on'));
  const t=document.querySelector('#mkToc .nci[data-ci="'+ci+'"]');if(t)t.classList.add('on');
  document.getElementById('mkChTitle').textContent=b.chs[ci][0];
  document.getElementById('mkBody').textContent=b.chs[ci][1];
  document.getElementById('mkPrev').disabled=ci===0;
  document.getElementById('mkNext').disabled=ci===b.chs.length-1;
  document.getElementById('mkPrev').onclick=()=>mkCh(bid,Math.max(0,ci-1));
  document.getElementById('mkNext').onclick=()=>mkCh(bid,Math.min(b.chs.length-1,ci+1));
}
document.querySelectorAll('.mkcard').forEach(c=>c.addEventListener('click',()=>mktOpen(c.dataset.bk)));
document.getElementById('mktBack').addEventListener('click',()=>{mktBook.style.display='none';mktHome.style.display='flex';});

/* ── 我的项目：⋯ 更多操作菜单（导入 / 新建 / 回收站） ── */"""
assert old_anchor in s
s = s.replace(old_anchor, new_js, 1)

io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('market js added')
