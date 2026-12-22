#!/usr/bin/env python3
"""
unslop_ai_likeness.py — Chấm cả bài: cách mở, cách kết, nhịp, dấu câu có giống bài AI hơn bài người thật không.

Luật từng câu (rules/rules.json, rules/human_voice.json) chỉ thấy câu nào phạm khuôn. Bài AI đời mới né hết từ sáo
mà vẫn đọc ra AI, vì cái lộ nằm ở cả bài: câu mở dài, mốc giờ đặt ngay đầu, đoạn nào cũng 2-4 câu, không ngoặc đơn,
không viết tắt, dòng cuối dài và chấm hết đàng hoàng. Mô-đun này đếm các thói quen đó rồi cộng điểm theo trọng số
trong rules/ai_likeness.json (hồi quy logistic, chỉ chứa số tổng hợp, không chứa câu chữ của bài nào).

Chỉ chấm tiếng Việt, từ `min_words` chữ trở lên. Tiếng Anh chưa có bài AI để học nên không chấm.
Huấn luyện lại: evals/train_ai_likeness.py.
"""

from __future__ import annotations

import json
import math
import pathlib
import re
import statistics
import unicodedata
from functools import lru_cache
from typing import Any

MODEL_PATH = pathlib.Path(__file__).resolve().parent.parent / "rules" / "ai_likeness.json"

_WORD_RE = re.compile(r"[^\W_]+")
_SENT_RE = re.compile(r"(?<=[.!?…])[\"”’)\]]*\s+|\n+")
_PARA_RE = re.compile(r"\n\s*\n")
_ENDED_RE = re.compile(r"[.!?…][\"”’)]*$")
_URL_RE = re.compile(r"https?://\S+|www\.\S+")


def _phrases(alternatives: str, flags: int = re.IGNORECASE) -> re.Pattern[str]:
    return re.compile(rf"(?<![^\W_])(?:{alternatives})(?![^\W_])", flags)


_TIME_RE = _phrases(
    r"hôm (?:nay|qua|kia|trước|rồi|nọ|bữa)|(?:sáng|trưa|chiều|tối|đêm|khuya) (?:nay|qua|kia|hôm|thứ)"
    r"|(?<!\d )(?:tuần|tháng|năm) (?:trước|này|rồi|ngoái|vừa)|thứ (?:hai|ba|tư|năm|sáu|bảy)|mấy (?:hôm|bữa|ngày) (?:nay|trước|rồi)"
    r"|bữa (?:nay|trước|kia)|hồi (?:trước|xưa|đó|đầu|mới|còn|đi|học|năm|tháng|nãy|sáng|chiều|tối|lớp)"
)
_ME_RE = _phrases(r"mình|tôi|tui|em")
# "ba" là cha, "năm" là năm tháng thì không phải con số
_NUM_WORD_RE = _phrases(
    r"(?:hai|ba(?! (?:mẹ|má|rọi|tui|tôi|mình|em|nó|chỉ|ơi)\b)"
    r"|(?<!\d )(?<!mỗi )(?<!một )(?<!nhiều )(?<!hai )(?<!ba )(?<!vài )(?<!mấy )(?<!mười )năm"
    r"(?! (?:nay|ngoái|rồi|trước|này|sau|tới|nào|kia|mới|cũ|học|đầu|cuối)\b)"
    r"|bốn|sáu|bảy|tám|chín|mười|vài|mấy)(?= [^\W\d_])"
)
_ABBR_RE = _phrases(r"ko|k|đc|dc|ae|mn|mng|ng|vs|cx|j|z|ntn|r|a|e|b|bn|trc|nc|lm|sp|dn|cty|ok|oke", 0)
_PLAIN_RE = _phrases(
    r"thực sự|cực kỳ|đặc biệt|tuy nhiên|thậm chí|bởi vì|hoàn toàn|ngày càng|đồng thời|đối với|sử dụng|khả năng"
    r"|trở nên|không thể|như thế|tại sao|cần phải|cuối cùng|sau đó|rất nhiều|tất cả|bởi|càng|tức"
)
_CONFIDING_RE = _phrases(
    r"nếu bạn|bạn đang|mình (?:rất )?muốn|mình nhận|mình thấy|mình tưởng|mình biết|mình (?:tự )?hỏi|(?:mình|tôi) từng"
    r"|thật sự|không ai|trả lời|câu hỏi|điều (?:mình|tôi)|đúng một|một câu|một điều|muốn (?:nói|chia sẻ)|rút ra|học được"
    r"|nhận ra|phần bình luận|bình luận nhé|hãy thử|có vài|mỗi (?:tuần|ngày|lần)|đều đặn|tin nhắn|con số|loay hoay"
    r"|cân nhắc|buồn cười"
)
_BULLET_RE = re.compile(r"(?:[-•*+👉✅🔹–]|\d+[.)/])\s")
_LAUGH_RE = re.compile(r"[:=]\)+|:D|:v|\^\^|(?i:haha|hihi|kk+)")


def voice_features(text: str) -> dict[str, float]:
    """Đếm thói quen viết của cả bài. Không số nào phụ thuộc chủ đề.

    Bài chỉ có một khối chữ (dán qua lại hay mất xuống dòng) thì không biết người viết chia đoạn ra sao: các thói quen
    về dòng và đoạn trả về NaN và không được tính điểm.
    """
    t = _URL_RE.sub("link", unicodedata.normalize("NFC", text).replace("\r\n", "\n").replace("\r", "\n")).strip()
    words = _WORD_RE.findall(t)
    per100 = 100.0 / max(1, len(words))
    # Thứ hiếm gặp: bài dưới 100 chữ mà có 1 lần thì đừng coi là dày đặc
    per100_rare = 100.0 / max(100, len(words))
    lines = [ln.strip() for ln in t.split("\n") if ln.strip()]
    paras = [p for p in _PARA_RE.split(t) if p.strip()]
    if len(paras) < 2:
        paras = lines
    sents = [s for s in _SENT_RE.split(t) if s and _WORD_RE.search(s)]
    sent_len = [len(_WORD_RE.findall(s)) for s in sents] or [0]
    para_len = [len(_WORD_RE.findall(p)) for p in paras] or [0]
    para_sents = [sum(1 for s in _SENT_RE.split(p) if s and _WORD_RE.search(s)) for p in paras] or [0]
    first, first_line, last_line = (sents or [""])[0], (lines or [""])[0], (lines or [""])[-1]
    sent_mean, para_mean = statistics.fmean(sent_len), statistics.fmean(para_len)
    last_words = len(_WORD_RE.findall(last_line))

    def rate(n: int, cap: float) -> float:
        return min(cap, n * per100)

    def rare(n: int, cap: float) -> float:
        return min(cap, n * per100_rare)

    def layout(value: float) -> float:
        return value if len(lines) > 1 else math.nan

    def count(rx: re.Pattern[str]) -> int:
        return len(rx.findall(t))

    return {
        "open_len": float(min(60, sent_len[0])),
        "open_line": layout(float(min(80, len(_WORD_RE.findall(first_line))))),
        "open_time": float(bool(_TIME_RE.search(first))),
        "open_me": float(bool(_ME_RE.search(first))),
        "close_len": layout(float(min(60, last_words))),
        "close_short": layout(float(last_words <= 8)),
        "close_unended": float(not _ENDED_RE.search(last_line)),
        "close_question": float(last_line.endswith("?")),
        "sent_mean": min(40.0, sent_mean),
        "sent_cv": statistics.pstdev(sent_len) / sent_mean if sent_mean else 0.0,
        "sent_tiny": sum(n <= 3 for n in sent_len) / len(sent_len),
        "sent_long": sum(n >= 30 for n in sent_len) / len(sent_len),
        "para_cv": layout(statistics.pstdev(para_len) / para_mean if para_mean else 0.0),
        "para_short": layout(sum(n <= 12 for n in para_len) / len(para_len)),
        "para_2_4": layout(sum(2 <= n <= 4 for n in para_sents) / len(para_sents)),
        "para_mean": layout(min(150.0, para_mean)),
        "comma": rate(t.count(","), 12),
        "period": rate(len(re.findall(r"(?<!\.)\.(?!\.|\d)", t)), 12),
        "colon": rare(t.count(":"), 6),
        "paren": rare(t.count("("), 3),
        "ellipsis": rare(t.count("...") + t.count("…"), 3),
        "quote": rare(len(re.findall('["“”]', t)), 5),
        "exclaim": rare(t.count("!"), 3),
        "question": rare(t.count("?"), 3),
        "dash": rare(len(re.findall(r"[–—]| - ", t)), 4),
        "slash": rare(len(re.findall(r"\w/\w", t)), 3),
        "caps": rare(sum(w.isupper() and len(w) > 1 for w in words), 5),
        "abbr": rare(count(_ABBR_RE), 4),
        "digits": rate(len(re.findall(r"\d+", t)), 8),
        "num_words": rare(count(_NUM_WORD_RE), 6),
        "time_marks": rare(count(_TIME_RE), 3),
        "me": rate(count(_ME_RE), 8),
        "plain_words": rare(count(_PLAIN_RE), 1),
        "confiding": rare(count(_CONFIDING_RE), 6),
        "bold": float("**" in t),
        "laugh": float(bool(_LAUGH_RE.search(t))),
        "bullets": sum(bool(_BULLET_RE.match(ln)) for ln in lines) / max(1, len(lines)),
    }


@lru_cache(maxsize=1)
def load_model() -> dict[str, Any]:
    return json.loads(MODEL_PATH.read_text(encoding="utf-8"))


def _score(model: dict[str, Any], names: list[str], feats: dict[str, float]) -> tuple[float, list[tuple[float, str]]]:
    parts = [
        (0.0 if math.isnan(feats[n]) else w * (feats[n] - m) / s, n)
        for n, m, s, w in zip(names, model["mean"], model["scale"], model["weight"])
    ]
    return model["bias"] + sum(p for p, _ in parts), sorted(parts, reverse=True)


def _reasons(data: dict[str, Any], kind: str, feats: dict[str, float], parts: list[tuple[float, str]], limit: int = 4) -> list[str]:
    """Nói bằng lời những thói quen kéo điểm về phía AI, kèm mức thường gặp ở bài người thật."""
    out = []
    for push, name in parts:
        say = data["say"].get(name)
        typical = data["typical"][name]
        if len(out) >= limit or push < 0.15:
            break
        if say and (feats[name] - typical["human"]) * (typical[kind] - typical["human"]) > 0:
            out.append(say.format(v=feats[name], human=typical["human"], pct=100 * typical["human"]))
    return out


def ai_likeness(text: str, *, lang: str = "vi") -> dict[str, Any]:
    """Kết luận cả bài: 'ai' (giống bài AI), 'human' (rõ giọng người), 'unclear', hoặc 'skipped'."""
    data = load_model()
    n = len(_WORD_RE.findall(text))
    if lang != data["lang"] or n < data["min_words"]:
        why = "chỉ chấm tiếng Việt" if lang != data["lang"] else f"bài dưới {data['min_words']} chữ, không đủ để kết luận"
        return {"verdict": "skipped", "percent": None, "reasons": [], "note": why}
    feats = voice_features(text)
    best: dict[str, Any] = {}
    human = True
    for kind, model in data["models"].items():
        score, parts = _score(model, data["features"], feats)
        human = human and score <= model["human_at"]
        margin = score - model["ai_at"]
        if not best or margin > best["margin"]:
            best = {"margin": margin, "score": score, "kind": kind, "parts": parts}
    verdict = "ai" if best["margin"] > 0 else "human" if human else "unclear"
    return {
        "verdict": verdict,
        "percent": round(100 / (1 + math.exp(-max(-30.0, min(30.0, best["margin"])))), 1),
        "reasons": _reasons(data, best["kind"], feats, best["parts"]) if verdict != "human" else [],
        "note": "50 là mốc bắt đầu bị coi là giống bài AI",
    }


def apply(
    text: str, findings: list[dict[str, Any]], *, genre: str, lang: str, disabled: set[str] | None = None
) -> dict[str, Any]:
    """Điểm nối với `unslop_core.analyze_text`: thêm hoặc hạ finding tại chỗ, trả về kết luận cả bài.

    Bài đủ dài, rõ giọng người và gần như không có từ sáo: cảnh báo về nhịp, lặp từ, trình bày hạ xuống mức tham khảo.
    Đo trên bài người thật thì nhóm luật đó báo ở người nhiều ngang hoặc hơn ở AI, nên một mình chúng không đủ để đánh
    trượt. Lỗi cứng, từ sáo và câu nghe AI vẫn giữ nguyên.
    """
    data = load_model()
    rule = data["finding"]
    if genre not in data["genres"] or {rule["rule_id"], rule["code"]} & set(disabled or ()):
        return {"verdict": "skipped", "percent": None, "reasons": [], "note": "thể loại này chưa có bài mẫu để so"}
    result = ai_likeness(text, lang=lang)
    if result["verdict"] == "ai":
        findings.append({
            "rule_id": rule["rule_id"], "code": rule["code"], "dimension": "cadence", "severity": "warn",
            "weight": rule["weight"], "label": rule["label"].format(percent=result["percent"]),
            "snippet": "; ".join(result["reasons"][:2]) or "nhịp và cách trình bày của cả bài", "line": 1, "col": 1,
            "suggestion": rule["suggestion"].format(reasons="; ".join(result["reasons"]) or "nhịp câu, câu mở, câu kết"),
            "blocks_publish": True,
        })
    elif result["verdict"] == "human":
        relax = data["relax"]
        cosmetic = [f for f in findings if f["severity"] == "warn" and f["dimension"] in relax["dimensions"] and not f.get("blocks_publish")]
        others = sum(f["severity"] != "info" for f in findings) - len(cosmetic)
        # Văn AI đời cũ câu dài, nhiều từ nối nên nhịp trông như người; bài còn từ sáo thì không được tha
        if others <= relax["max_other_warnings"] and len(_WORD_RE.findall(text)) >= relax["min_words"]:
            for f in cosmetic:
                f.update(severity="info", weight=0, relaxed=True)
        elif others > relax["max_other_warnings"]:
            result["verdict"] = "unclear"
    return result
