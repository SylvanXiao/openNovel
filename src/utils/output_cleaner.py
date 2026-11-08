# -*- coding: utf-8 -*-
"""
模型输出清洗工具

剥离模型输出中的推理自述（思考链）、英文残留与元数据块，
只保留可供落盘 / 发布的干净正文。

背景：部分模型通道（如 nemotron）在生成正文 / 审核报告时会先把
"角色扮演场景/提示。我将其视为创意写作提示。…"等思考过程连同正文
一起输出，若不剥离，落盘章节与审核报告将包含大量脏文本。
"""
import json
import re
from typing import Optional

# 正文不会以这些内容开行 / 开段（思考自述特征）
REASONING_START_PATTERNS = (
    r"角色扮演场景",
    r"^提示。",
    r"开始撰写正文",
    r"开始撰写",
    r"等等[，,]",
    r"最终检查",
    r"让我(们)?(先|再|来|现在)?(检查|确认|看看|重新|优化|确定|生成)",
    r"我会(把|将|输出|确保|产生|构造|使用|按照)",
    r"我将(输出|确保|使用|构造|检查|产生|严格按照)",
    r"我需要(再)?(检查|确认|扩充|确保|保持)",
    r"^现在[，,]",
    r"^实际上",
    r"^用户(说|提供|给出|想要|希望|的提示|上传)",
    r"查看用户",
    r"重新撰写",
    r"将其视为",
    r"我的任务是",
    r"重新[写生]",
    r"请严格按照",
    r"我将严格按照",
    r"翻译成",
    r"我把它",
    r"我会把它",
    r"我刚刚",
    r"输出规范",
    r"### 章节内容输出",
    r"### 输出规范",
    r"让我确认",
    r"我会确保",
)

# 结尾元数据块 / 统计块标记（出现即截断）
META_BLOCK_MARKERS = (
    "**（字数统计",
    "**（本章完）**",
    "**（待续）**",
    "（未完待续）",
    "（本章完）",
    "**元数据：**",
    "**元数据:**",
    "**笔记：**",
    "**笔记:**",
    "字数统计：",
    "**元数据**",
)

# 常见英文残留单词（中英混杂时孤立出现，非正文内容）
ENGLISH_LEFTOVER = (
    r"nod", r"finally", r"Straßen", r"Straße", r"well", r"however",
    r"meanwhile", r"indeed", r"actually", r"basically",
)

# 中文字符 / 中文标点（作为英文残留的前缀与后随锚点）
_ZH = r"\u4e00-\u9fff"
_ZH_PUNCT = r"，。！？；：、·…—–「」『』“”‘’（）《》"

# 中文行内英文短语簇（首词小写）：前为中文/中文标点，后为中文/中文标点或行尾
_CLUSTER_PATTERN = re.compile(
    r"([%s%s])[ \t]*(?:[“”‘’\"'])?[ \t]*(?:[.,!?;:—–…][ \t]*)?"
    r"([a-z]+[.,!?;]?(?:(?:[ \t]+|[.,!?;:'\"“”‘’()\[\]—–…][ \t]*)[“”‘’\"']?[ \t]*(?:[a-z]+|[A-Z][a-z]*)[.,!?;]?)*)"
    r"[ \t]*(?:[.,!?;:'\"“”‘’()\[\]—–…]+[ \t]*)?"
    r"(?=[ \t]*(?:[%s%s]|\n|$))"
    % (_ZH, _ZH_PUNCT, _ZH_PUNCT, _ZH),
    re.UNICODE,
)

# 中文行内单个英文词（首字母大写，如 "布袍的 Hem 因晨露" / "火焰 Already 在指尖"）：
# 前为中文/中文标点，后为中文/中文标点或行尾 → 视为残留删除。
# 仅作用于紧贴中文的上下文，JSON 键值 / OpenNovel 等独立专名（前无中文）不受影响。
_UPPER_WORD_PATTERN = re.compile(
    r"([%s%s])[ \t]*(?:[“”‘’\"'])?[ \t]*"
    r"([A-Z][a-z]*)[.,!?;]?"
    r"[ \t]*(?:[“”‘’\"'])?(?=[ \t]*(?:[%s%s]|\n|$))"
    % (_ZH, _ZH_PUNCT, _ZH_PUNCT, _ZH),
    re.UNICODE,
)

# 整行纯英文 / 符号（无汉字）
_FULL_ENG_LINE = re.compile(r"^[A-Za-z0-9\s.,!?;:'\"()\[\]{}<>$%&*+=_\-–—/@#~`]+$")

# 结尾 Markdown 分隔线
_MD_SEP = re.compile(r"\n?[ \t]*---[ \t]*(\n|$)")

# 多余空白
_MULTI_SPACE = re.compile(r"[ \t]{2,}")

# 多余空行
_MULTI_BLANK = re.compile(r"\n{3,}")


def _strip_inline_clusters(text: str) -> str:
    """4.5) 剥离中文行内嵌的英文短语簇（首词小写）。"""
    return _CLUSTER_PATTERN.sub(r"\1", text)


def clean_model_output(text: str) -> str:
    """
    剥离模型输出中的思考链 / 自述 / 元数据，返回干净的正文或报告。

    处理顺序：
    0. 若输出是 {"title": ..., "content": ...} 结构信封，先提取 content；
    1. 若存在 "开始撰写正文：/正文如下" 等明确标记，取其之后；
    2. 逐行剥离开头的思考自述段；
    3. 截断结尾的元数据块；
    4. 清理孤立英文残留；
    4.5 剥离中文行内嵌的英文短语簇（首词小写）；
    4.8 剥离中文行内单个大写开头英文词（如 Already/Hem），随后对剩余
        小写簇再兜底一轮（大写首词簇删首词后由 4.5 清理）；
    4.6 剥离正文中间的整行英文残留；
    4.7 剥离结尾 Markdown 分隔线（---）；
    5. 归一化空行与首尾。
    """
    if not text:
        return ""
    # 0) JSON 信封（模型按 {"title","content",...} 输出）：先取 content 再清洗
    envelope = parse_json_envelope(text)
    if envelope is not None:
        text = envelope.get("content", "") or ""
    out = text

    # 1) 明确正文标记之后的内容
    for marker in ("**开始撰写正文：**", "**开始撰写正文:**", "开始撰写正文：", "以下是正文", "正文如下"):
        idx = out.find(marker)
        if idx >= 0:
            out = out[idx + len(marker):]
            break

    # 2) 逐行剥离开头的思考自述
    lines = out.split("\n")
    cleaned_lines = []
    started = False
    for line in lines:
        s = line.strip()
        if not s:
            cleaned_lines.append(line)
            continue
        if not started:
            if re.match("|".join(f"(?:{p})" for p in REASONING_START_PATTERNS), s):
                continue  # 思考自述行，跳过
            # 英文占优的长行（思考链常见，如 "Let's decide on some points:"）
            en_count = len(re.findall(r"[a-zA-Z]", s))
            zh_count = len(re.findall(r"[\u4e00-\u9fff]", s))
            if en_count > 0 and en_count > zh_count * 2 and len(s) > 15:
                continue
            started = True
        cleaned_lines.append(line)
    out = "\n".join(cleaned_lines)

    # 3) 截断结尾元数据块
    for marker in META_BLOCK_MARKERS:
        idx = out.find(marker)
        if idx >= 0:
            out = out[:idx]
            break

    # 4) 清理孤立英文残留（前后为空白/标点的独立单词）
    out = re.sub(
        r"(?<![A-Za-z\u4e00-\u9fff])(?:%s)(?![A-Za-z\u4e00-\u9fff])" % "|".join(ENGLISH_LEFTOVER),
        "",
        out,
        flags=re.IGNORECASE,
    )

    # 4.5) 中文行内英文短语簇（首词小写）剥离
    out = _strip_inline_clusters(out)

    # 4.8) 中文行内大写开头单词剥离（如 Already / Hem）
    out = _UPPER_WORD_PATTERN.sub(r"\1", out)
    # 大写首词簇删除首词后，剩余小写簇由 4.5 兜底再清一轮
    out = _strip_inline_clusters(out)

    # 4.6) 剥离正文中间的整行英文残留（模型把对话/旁白整行写成英文）
    out_lines = []
    for ln in out.split("\n"):
        s = ln.strip()
        if len(s) > 3 and _FULL_ENG_LINE.match(s):
            continue  # 纯英文/符号行（无汉字）→ 删除
        out_lines.append(ln)
    out = "\n".join(out_lines)

    # 4.7) 剥离结尾残留的 Markdown 分隔线（---）与空行
    out = _MD_SEP.sub("\n", out)

    out = _MULTI_SPACE.sub(" ", out)

    # 5) 归一化空行与首尾
    out = _MULTI_BLANK.sub("\n\n", out).strip()
    return out


# ==================== JSON 信封解析 ====================

_ENVELOPE_HINT = re.compile(r'"content"\s*:\s*"', re.S)

_UNESCAPE_MAP = (
    ("\\\\", "\x00"),  # 占位，最后还原为单个反斜杠
    ("\\r\\n", "\n"),
    ("\\n", "\n"),
    ("\\r", "\n"),
    ("\\t", "\t"),
    ("\\\"", "\""),
    ("\\/", "/"),
)


def _unescape_json_string(raw: str) -> str:
    """对正则截出的 JSON 字符串做最小反转义（避免 unicode_escape 破坏中文）。"""
    out = raw
    for src, dst in _UNESCAPE_MAP:
        out = out.replace(src, dst)
    return out.replace("\x00", "\\")


def _balanced_object(text: str) -> str:
    """从首个 '{' 起截取括号平衡的 JSON 对象（字符串内的括号不计数）。"""
    start = text.find("{")
    if start < 0:
        return ""
    depth = 0
    in_str = False
    quote = ""
    esc = False
    for i in range(start, len(text)):
        ch = text[i]
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == quote:
                in_str = False
            continue
        if ch == '"' or ch == "'":
            in_str, quote = True, ch
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return text[start:i + 1]
    return ""


def parse_json_envelope(text: str) -> Optional[dict]:
    """
    识别并解析模型输出的 JSON 信封。

    返回 dict（含 title/content/foreshadows 等）或 None。
    容错：控制字符（未转义换行）、尾部多余数据、单引号键、字符串内的括号。
    """
    if not text:
        return None
    s = text.strip()
    obj_text = _balanced_object(s)
    if not obj_text or not _ENVELOPE_HINT.search(obj_text):
        return None

    # 1) 宽容解析（strict=False 允许字符串内控制字符）
    try:
        obj, _ = json.JSONDecoder(strict=False).raw_decode(obj_text)
        if isinstance(obj, dict) and isinstance(obj.get("content"), str):
            return obj
    except Exception:
        pass

    # 2) 正则兜底：直接抓 content 字段
    m = re.search(r'"content"\s*:\s*"((?:[^"\\]|\\.)*)"', obj_text, re.S)
    if m:
        content = _unescape_json_string(m.group(1))
        if content.strip():
            title_m = re.search(r'"title"\s*:\s*"((?:[^"\\]|\\.)*)"', obj_text, re.S)
            return {
                "title": _unescape_json_string(title_m.group(1)) if title_m else "",
                "content": content,
            }
    return None


def extract_json_envelope(text: str) -> Optional[str]:
    """若文本是 JSON 信封，返回其中的 content；否则返回 None。"""
    obj = parse_json_envelope(text)
    if obj is None:
        return None
    content = obj.get("content")
    return content if isinstance(content, str) else None


def extract_json_objects(text: str) -> list:
    """按出现顺序提取文本中所有可解析的平衡 JSON 对象。

    跳过前导说明、``` 围栏与对象之间的噪声；未闭合的尾部对象直接丢弃。
    """
    if not text:
        return []
    objs, i = [], 0
    while i < len(text):
        start = text.find("{", i)
        if start < 0:
            break
        seg = _balanced_object(text[start:])
        if not seg:
            break
        try:
            obj = json.loads(seg, strict=False)
        except Exception:
            obj = None
        if isinstance(obj, dict):
            objs.append(obj)
        i = start + len(seg)
    return objs


def extract_last_json_object(text: str) -> Optional[dict]:
    """返回文本中最后一个可解析的 JSON 对象（模型常在末尾给出最终答案）。"""
    objs = extract_json_objects(text)
    return objs[-1] if objs else None


# ==================== 结构质量检查（F11） ====================

_CJK_RE = re.compile(r"[\u4e00-\u9fff]")
_CN_PUNCT_RE = re.compile(r"[，。！？；：、·…—–「」『』“”‘’（）《》〈〉【】]")
_WORD_TOKEN_RE = re.compile(r"[A-Za-z]+|[0-9]+")

_DOUBLE_PUNCT = re.compile(r"[，。！？；：]{2,}")
_DUP_WORD = re.compile(r"([\u4e00-\u9fff]{2,4})\1")
_MD_HEADING = re.compile(r"^#{1,6}\s")
_CHAPTER_HEAD_RE = re.compile(r"^\s*#{1,6}\s*第[0-9零一二三四五六七八九十百千]+[章回]")
_REASONING_LINE = re.compile(
    r"^(Let me|Let's|We need|I'll|I will|Okay|First,|Now,|Sure,|Here is|Here's)", re.I
)


def count_effective_chars(text: str) -> int:
    """
    有效字数口径：汉字 + 中文标点 + 英文单词/数字串（各计 1）。
    排除 Markdown 标记、空白、半角标点与换行。
    """
    if not text:
        return 0
    body = re.sub(r"^[#>\-\*\+]+\s*", "", text, flags=re.M)
    body = body.replace("```", "")
    return (
        len(_CJK_RE.findall(body))
        + len(_CN_PUNCT_RE.findall(body))
        + len(_WORD_TOKEN_RE.findall(body))
    )


def check_structural_issues(text: str) -> list:
    """
    结构层质量检查（确定性、零成本）。返回问题列表：
    [{"type": ..., "detail": ..., "context": ...}]
    """
    issues = []
    s = text or ""
    if not s.strip():
        return [{"type": "empty", "detail": "正文为空", "context": ""}]

    # 1) JSON 信封残留
    m = re.search(r'"(?:content|title|foreshadows(?:_planted|_resolved)?|next_chapter_hook)"\s*:', s)
    if m:
        issues.append({
            "type": "json_residue",
            "detail": f"检测到 JSON 字段 {m.group(0)[:40]}",
            "context": s[max(0, m.start() - 30):m.start() + 60],
        })
    if re.match(r"^\s*\{\s*\"", s):
        issues.append({"type": "json_braces", "detail": "正文以 JSON 对象开头", "context": s[:80]})

    # 2) 整行英文
    for i, line in enumerate(s.splitlines()):
        en = len(re.findall(r"[A-Za-z]", line))
        zh = len(_CJK_RE.findall(line))
        if en >= 6 and zh == 0:
            issues.append({
                "type": "english_line",
                "detail": f"第 {i + 1} 行整行为英文",
                "context": line.strip()[:80],
            })
            break

    # 3) 思考链行
    for i, line in enumerate(s.splitlines()):
        if _REASONING_LINE.match(line.strip()):
            issues.append({
                "type": "reasoning_line",
                "detail": f"第 {i + 1} 行疑似思考链",
                "context": line.strip()[:80],
            })
            break

    # 4) 双标点
    m = _DOUBLE_PUNCT.search(s)
    if m:
        issues.append({
            "type": "double_punct",
            "detail": f"连续标点 {m.group(0)}",
            "context": s[max(0, m.start() - 20):m.start() + 30],
        })

    # 5) 连续重复词
    m = _DUP_WORD.search(s)
    if m:
        issues.append({
            "type": "duplicate_word",
            "detail": f"重复词 {m.group(0)}",
            "context": s[max(0, m.start() - 20):m.start() + 30],
        })

    # 6) Markdown 结构残留（首行的标准章节标题视为合法）
    for i, line in enumerate(s.splitlines()):
        if i == 0 and _CHAPTER_HEAD_RE.match(line):
            continue
        if _MD_HEADING.match(line) or line.strip().startswith("```"):
            issues.append({
                "type": "markdown_residue",
                "detail": f"第 {i + 1} 行含 Markdown 标记",
                "context": line.strip()[:80],
            })
            break

    # 7) 结尾占位语
    if "（未完待续）" in s or "（本章完）" in s:
        issues.append({"type": "placeholder_end", "detail": "结尾含占位语", "context": s[-60:]})

    # 8) 谓语被吞：主语与「了一下」之间夹空格（实测 dry_run 多稿出现「林渊 了一下」「苏雨柔 了一下」，
    #    正常写法「他愣了一下」不会带空格）。只标记，不阻断：模型可能仍按正常句式输出。
    m = re.search(r"[\u4e00-\u9fa5]{1,6}[ \t]+了一下", s)
    if m:
        issues.append({
            "type": "missing_predicate",
            "detail": f"疑似谓语缺失：{m.group(0)}",
            "context": s[max(0, m.start() - 25):m.start() + 25],
        })

    return issues

