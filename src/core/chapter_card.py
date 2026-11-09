# -*- coding: utf-8 -*-
"""章节卡：把「本章该写什么 / 不许写什么」固化为项目内结构化文件。

存在的理由：`/auto-chapter` 此前只吃调用方临时传入的 outline 字符串，项目里没有
持久化的章纲与禁写项。实测第 27 章两次整章生成：第一次把第 16-26 章早已结束的
三试（验火/验丹/验心）整段重演，第二次加了口头硬约束后凭空造出「苏长青长老」、
把主角写成"被苏家除名"。两次评分 85 / 82，评分器只报文风节奏，对主线冲突零感知。

所以禁写项与已发生剧情必须落成文件，并在生成后做**硬校验**：命中即判废稿，
不写章节文件（否则一次覆盖就把作者定稿毁掉）。

数据落在 `projects/<id>/章节卡/卷N/第NNN章.json`，与 `章节/` 同级，不进版本库。
"""
import json
import os
import re
from typing import Any, Dict, List, Optional

CARD_ROOT = "章节卡"

# 称谓前可用于区分「泛称」与「具名」：泛称不前缀人名，不参与未登记名检测
GENERIC_TITLES = {
    "供奉", "执法", "内门", "外门", "客卿", "执事", "堂主", "宗主",
    "长老", "真人", "公子", "前辈", "道人", "大长老", "二长老", "三长老",
    "那位", "一位", "这位", "诸", "众", "本", "贵", "老", "小",
}

# 只抓「姓 + 名(1-2字) + 称谓」这种具名结构。
# 早先写成「任意 2-4 汉字 + 称谓」，实测把"他不看执事""便派来了供奉""供奉房的执事"
# 全当成人名，合法正文被判废稿——边界 + 姓表两道约束缺一不可。
SURNAMES = (
    "赵钱孙李周吴郑王冯陈褚卫蒋沈韩杨朱秦尤许何吕施张孔曹严华金魏陶姜"
    "戚谢邹喻柏水窦章云苏潘葛奚范彭郎鲁韦昌马苗凤花方俞任袁柳鲍史唐"
    "费廉岑薛雷贺倪汤滕殷罗毕郝邬安常乐于时傅皮卞齐康伍余元卜顾孟平"
    "黄和穆萧尹姚邵湛汪祁毛禹狄米贝明臧计伏成戴谈宋茅庞熊纪舒屈项祝"
    "董梁杜阮蓝闵席季麻强贾路娄危江童颜郭梅盛林刁钟徐邱骆高夏蔡田樊"
    "胡凌霍虞万支柯昝管卢莫经房裘缪干解应宗丁宣贲邓郁单杭洪包诸左石"
    "崔吉钮龚程嵇邢滑裴陆荣翁荀羊於惠甄曲封芮羿储靳汲邴糜松井段富巫"
    "乌焦巴弓牧隗山谷车侯宓蓬全郗班仰秋仲伊宫宁仇栾暴甘钭厉戎祖武符"
    "刘景詹束龙叶幸司韶郜黎蓟薄印宿白怀蒲邰从鄂索咸籍赖卓蔺屠蒙池乔"
    "阴胥能苍双闻莘党翟谭贡劳逄姬申扶堵冉宰郦雍却璩桑桂濮牛寿通边扈"
    "燕冀郏浦尚农温别庄晏柴瞿阎充慕连茹习宦艾鱼容向古易慎戈廖庾终暨"
    "居衡步都耿满弘匡国文寇广禄阙东欧殳沃利蔚越夔隆师巩厍聂晁勾敖融"
    "冷訾辛阚简饶空曾毋沙乜养鞠须丰巢关蒯相查后荆红游竺权逯盖益桓公"
)

# 名字里出现这些字基本不是人名，是动词/虚词被正则吞进来了
_BAD_NAME_CHARS = set(
    "的了是在这那个些要会能把被给让从向对和与也都就才又很更最不没有之"
    "其他她它您你我咱啥嘛呢吧啊吗着过来去上下里外前后中间"
    # 比较/量词：`成色比供奉房往年的还要好上三分` 会被正则吞成「成色比供奉」
    "比较"
)
_BAD_NAME_SUFFIX = set("家氏府门堂殿房院阁山城村镇宗派峰谷")

# 称谓后面紧跟这些字，说明它是机构/场地的修饰语（供奉房、执事堂），不是称呼某人
_TITLE_FOLLOW_NOUNS = set("房院堂殿阁楼司处局库坊祠仓棚场门内")

_TITLE_WORDS = (
    "大长老|二长老|三长老|长老|真人|公子|前辈|道人|供奉|执事|堂主|宗主"
    "|家主|管事|师父|师兄|师姐|师弟|师妹|掌柜"
)
_BOUNDARY = r"(?:^|[，。！？；：、“”‘’\"'（）()《》〈〉\s…—]|　)"
NAMED_TITLE_RE = re.compile(
    rf"{_BOUNDARY}([{SURNAMES}])([\u4e00-\u9fa5]{{1,2}})({_TITLE_WORDS})"
)


def card_path(project_dir: str, volume: int, chapter: int) -> str:
    return os.path.join(project_dir, CARD_ROOT, f"卷{volume}", f"第{chapter:03d}章.json")


def _empty_card(volume: int, chapter: int) -> Dict[str, Any]:
    return {
        "volume": volume,
        "chapter": chapter,
        "title": "",
        "opening_state": "",
        "goal": "",
        "beats": [],
        "must_include": [],
        "forbidden": {
            "already_happened": [],
            "words": [],
            "new_characters": True,
        },
        "ending_at": "",
        "continuity_refs": [],
        "target_words": 0,          # 0 = 未指定，由请求或默认 1200 决定
    }


def normalize_card(data: Any, volume: int, chapter: int) -> Dict[str, Any]:
    """补默认值；不做静默纠正，类型不对时保留原值交给 validate_card 报错。"""
    card = _empty_card(volume, chapter)
    if not isinstance(data, dict):
        return card
    for key in ("title", "opening_state", "goal", "ending_at"):
        if isinstance(data.get(key), str):
            card[key] = data[key].strip()
    if isinstance(data.get("beats"), list):
        beats = []
        for i, b in enumerate(data["beats"], 1):
            if not isinstance(b, dict):
                continue
            beats.append({
                "no": int(b.get("no") or i),
                "scene": str(b.get("scene") or "").strip(),
                "who": [str(x).strip() for x in (b.get("who") or []) if str(x).strip()],
                "event": str(b.get("event") or "").strip(),
                "purpose": str(b.get("purpose") or "").strip(),
            })
        card["beats"] = beats
    if isinstance(data.get("must_include"), list):
        card["must_include"] = [str(x).strip() for x in data["must_include"] if str(x).strip()]
    if isinstance(data.get("continuity_refs"), list):
        refs = []
        for x in data["continuity_refs"]:
            try:
                refs.append(int(x))
            except (TypeError, ValueError):
                continue
        card["continuity_refs"] = refs
    forbidden = data.get("forbidden")
    if isinstance(forbidden, dict):
        for key in ("already_happened", "words"):
            if isinstance(forbidden.get(key), list):
                card["forbidden"][key] = [
                    str(x).strip() for x in forbidden[key] if str(x).strip()
                ]
        if isinstance(forbidden.get("new_characters"), bool):
            card["forbidden"]["new_characters"] = forbidden["new_characters"]
    if "target_words" in data:
        try:
            card["target_words"] = int(data["target_words"] or 0)
        except (TypeError, ValueError):
            card["target_words"] = data["target_words"]
    return card


def validate_card(card: Dict[str, Any]) -> List[str]:
    """返回结构错误；空列表表示可保存。"""
    errors: List[str] = []
    if not card.get("goal"):
        errors.append("goal 不能为空：本章要达成的剧情目标必须写清楚")
    if not card.get("beats"):
        errors.append("beats 不能为空：至少给出一个场景节拍，否则等于没有章纲")
    for i, b in enumerate(card.get("beats") or [], 1):
        if not b.get("event"):
            errors.append(f"beats[{i}].event 为空：每个节拍要写清发生了什么")
    if not isinstance(card.get("forbidden"), dict):
        errors.append("forbidden 必须是对象")
    tw = card.get("target_words")
    if tw not in (0, None) and (not isinstance(tw, int) or tw < 200):
        errors.append(f"target_words 必须是 >=200 的整数（0 表示不指定），当前为 {tw!r}")
    return errors


def load_card(project_dir: str, volume: int, chapter: int) -> Optional[Dict[str, Any]]:
    """没有卡片返回 None；有但解析失败抛 ValueError，由调用方决定是否降级。"""
    path = card_path(project_dir, volume, chapter)
    if not os.path.exists(path):
        return None
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    return normalize_card(data, volume, chapter)


def save_card(project_dir: str, volume: int, chapter: int,
              data: Any) -> Dict[str, Any]:
    card = normalize_card(data, volume, chapter)
    errors = validate_card(card)
    if errors:
        raise ValueError("；".join(errors))
    path = card_path(project_dir, volume, chapter)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(card, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)
    return card


def forbidden_block(card: Dict[str, Any]) -> str:
    """禁写项文本；显式传了 outline 时也要拼到后面，否则禁写项失效。"""
    forbidden = card.get("forbidden") or {}
    words = forbidden.get("words") or []
    already = forbidden.get("already_happened") or []
    if not (words or already or forbidden.get("new_characters") is False):
        return ""
    lines = ["【禁写项，违反即废稿】"]
    if already:
        lines.append("以下剧情已经写过并已完结，本章不得再演一遍、不得回退到该时间点：")
        for x in already:
            lines.append(f"- {x}")
    if words:
        lines.append("以下词句不得出现在正文中：" + "、".join(words))
    if forbidden.get("new_characters") is False:
        lines.append("不得新增未登记的角色名，需要指代时用已有角色或泛称。")
    return "\n".join(lines)


def load_known_names(project_dir: str) -> set:
    """项目已知角色名：current_state.json 的角色键。

    只作为「未登记名」检测的合法清单，不覆盖主角/女主默认名（由调用方补充）。
    """
    path = os.path.join(project_dir, "tracking", "current_state.json")
    if not os.path.exists(path):
        return set()
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        return set()
    chars = data.get("characters") or {}
    if isinstance(chars, dict):
        return {str(k) for k in chars.keys() if str(k)}
    return set()


def compose_outline(card: Dict[str, Any], min_words: int = 1200) -> str:
    """把卡片渲染成给「笔墨」的章纲文本：节拍在上，禁写项单独成段且用否定句式。"""
    lines: List[str] = []
    if card.get("goal"):
        lines.append(f"本章目标：{card['goal']}")
    if card.get("opening_state"):
        lines.append(f"承接上章：{card['opening_state']}")
    if card.get("must_include"):
        lines.append("必须出现：" + "、".join(card["must_include"]))
    if card.get("beats"):
        lines.append("\n场景节拍（按顺序，不得跳过，不得自行添加节拍）：")
        for b in card["beats"]:
            who = ("｜" + "、".join(b["who"])) if b.get("who") else ""
            purpose = f"（目的：{b['purpose']}）" if b.get("purpose") else ""
            lines.append(f"{b['no']}. {b['scene']}{who}：{b['event']}{purpose}")
    block = forbidden_block(card)
    if block:
        lines.append("\n" + block)
    lines.append(f"\n篇幅：约 {min_words}-{int(min_words * 1.6)} 字。")
    return "\n".join(lines).strip()


def check_forbidden_words(text: str, card: Dict[str, Any]) -> List[Dict[str, str]]:
    """禁写词命中；每条只报第一次出现位置。"""
    issues: List[Dict[str, str]] = []
    words = ((card.get("forbidden") or {}).get("words") or [])
    for w in words:
        pos = text.find(w)
        if pos < 0:
            continue
        issues.append({
            "type": "forbidden_word",
            "detail": f"正文出现禁写项「{w}」",
            "context": text[max(0, pos - 30):pos + len(w) + 30].strip(),
        })
    return issues


def check_unknown_named_titles(text: str, legal_names, allowed_extra=None) -> List[Dict[str, str]]:
    """抓「具名 + 称谓」结构中未登记的姓名。

    只认 `苏长青长老` 这类结构，泛称（`供奉长老`、`那位长老`）不参与；
    目的是抓"凭空造角色"，不是做全量人名识别。
    """
    legal = {str(n) for n in (legal_names or []) if str(n)}
    allowed = {str(n) for n in (allowed_extra or []) if str(n)}
    issues: List[Dict[str, str]] = []
    seen = set()
    for m in NAMED_TITLE_RE.finditer(text or ""):
        surname, given, title = m.group(1), m.group(2), m.group(3)
        name = surname + given
        if name in legal or name in allowed or name in GENERIC_TITLES:
            continue
        if any(ch in _BAD_NAME_CHARS for ch in given):
            continue
        if given in _BAD_NAME_SUFFIX:
            continue
        # 「苏大长老」「苏二长老」里的"大/二"是序数，不是名字（实测 028 第 6 稿被误报）
        if given in set("大二三四五六七八九十老小"):
            continue
        if name.startswith(("那", "这", "一", "两", "几", "众", "各", "每", "所有")):
            continue
        nxt = (text or "")[m.end():m.end() + 1]
        if nxt and nxt in _TITLE_FOLLOW_NOUNS:
            continue
        label = name + title
        if label in seen:
            continue
        seen.add(label)
        issues.append({
            "type": "unknown_character",
            "detail": f"正文出现未登记的角色「{label}」，角色名册里没有这个人",
            "context": text[max(0, m.start() - 30):m.end() + 20].strip(),
        })
    return issues
