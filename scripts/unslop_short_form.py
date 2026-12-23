#!/usr/bin/env python3
"""
unslop_short_form.py — Cảnh báo cho người đọc lại trước khi đăng. KHÔNG cộng điểm, KHÔNG làm trượt cổng nào.

- Lộ danh tính (mọi thể loại, mọi độ dài): số điện thoại, địa chỉ nhà, họ tên đủ đi kèm chuyện nợ / bệnh / khiếu nại.
- Loại bài ngắn (tối đa SHORT_MAX_WORDS chữ): câu báo bài học, khẩu hiệu ba nhịp "<động từ> cho <tính từ>".
- Threads: mốc 80–100 chữ, trần loại ngắn, giới hạn 500 ký tự của nền tảng, và báo số ký tự.
- Lời người đứng tên tự gõ (`raw_words`): nhắc khi bản viết không giữ được cụm nào. Đây mới là giả thuyết.
- Gợi ý một câu nên GIỮ, một câu nên GỌT, trích đúng câu trong bài.
"""

from __future__ import annotations

import re
import unicodedata
from typing import Any

SHORT_MAX_WORDS = 180
THREADS_WORDS = (80, 100)
# Meta: "Text posts are limited to 500 characters" (trang "Threads API overview" trên Meta for Developers, đọc 23/12/2026).
# Trang đó không nói emoji và link được đếm thế nào; ở đây đếm theo ký tự Unicode (NFC).
THREADS_MAX_CHARS = 500

_WORD_RE = re.compile(r"[^\W_]+(?:['’-][^\W_]+)*")
_SENT_RE = re.compile(r"[^.!?…\n]+[.!?…]*[”\"’)\]]*")

_PHONE_RE = re.compile(
    r"(?<![\w.,/])(?:"
    r"(?:\+?84[ .-]?|\(?0)[235789]\)?(?:[ .-]?\d){8,9}"  # Việt Nam, di động và cố định
    r"|(?:\+1[ .-]?)?(?:\(\d{3}\)[ .-]?|\d{3}[ .-])\d{3}[ .-]\d{4}"  # Bắc Mỹ
    r")(?![\w/]|[.,]\d)"
)
_HOUSE = r"\d+[a-zA-Z]?(?:/\d+[a-zA-Z]?)*"
_ADDRESS_RE = re.compile(
    rf"\bsố(?:\s+nhà)?\s+{_HOUSE},?\s+(?:ngõ|ngách|hẻm|kiệt|đường|phố|ấp|thôn|xóm|tổ)\b"
    rf"|\bnhà\s+(?:số\s+)?{_HOUSE},?\s+(?:ngõ|ngách|hẻm|kiệt|đường|phố)\b"
    r"|\b(?:ngõ|ngách|hẻm|kiệt)\s+\d+(?:/\d+)*,?\s+(?:đường|phố)\b"
    r"|(?<![\w/])\d+(?:/\d+)+\s+(?:đường|phố)\s+(?-i:[A-ZĐ0-9])"  # "1/2 đường, 1/2 sữa" không phải địa chỉ
    r"|\b(?:căn hộ|căn|phòng)\s+(?:số\s+)?[A-Z]{0,3}[.-]?\d{3,5}[A-Z]?,?\s+(?:chung cư|tòa|toà)\b"
    r"|\b\d{1,5}\s+(?-i:[A-Z][a-z]+\s+){1,3}(?-i:Street|Avenue|Road|Lane|Drive|St\.|Ave\.?)(?!\w)",
    re.IGNORECASE,
)
_SURNAMES = (
    "Nguyễn|Trần|Lê|Phạm|Hoàng|Huỳnh|Phan|Vũ|Võ|Đặng|Bùi|Đỗ|Hồ|Ngô|Dương|Lý|Đinh|Đoàn|Trịnh|Mai|Đào|Lâm|Phùng|"
    "Tạ|Tăng|Lương|Trương|Cao|Châu|Quách|Tôn|Thái|Triệu|Kiều|Từ|Hà|Vương"
)
# Họ + ít nhất 2 chữ nữa; chữ nào viết hoa thì xét bằng isupper() (dải "À-Ỵ" trong regex gồm cả chữ thường).
# Đường, trường, bệnh viện mang tên người thì bỏ qua (xét ở _full_names).
_NAME_RE = re.compile(rf"(?<!\w)(?:{_SURNAMES})(?:[ \t]+\w+){{2,4}}")
_PLACE_BEFORE_RE = re.compile(
    r"(?:đường|phố|trường|bệnh viện|quận|huyện|phường|xã|chợ|cầu|công viên|thư viện|nhà sách|giải|THPT|THCS)\s+$",
    re.IGNORECASE,
)
_SENSITIVE_RE = re.compile(
    r"\b(?:nợ|thiếu tiền|quỵt|bệnh(?! viện)|ung thư|tiểu đường|huyết áp|trầm cảm|nhập viện|phẫu thuật|mổ|uống thuốc|"
    r"khiếu nại|phàn nàn|tố cáo|bóc phốt|đòi hoàn tiền|đòi trả lại tiền|đòi bồi thường|bắt đền|khởi kiện|thưa kiện|đi kiện|đòi kiện|bị kiện|kiện ra t(?:òa|oà))\b",
    re.IGNORECASE,
)
_CONSENT_RE = re.compile(r"^\s*(?:có|rồi|đã đồng ý|đồng ý|được phép|yes|y)\b(?!\s*(?:chưa|không))", re.IGNORECASE)

_LESSON_RE = re.compile(
    r"\bbài học(?: rút ra)?(?: (?:ở đây|của (?:mình|tui|tôi|em|chuyện này)|là))+\b"
    r"|\bbài học rút ra\b"
    r"|\bđiều (?:này|đó) (?:cho (?:thấy|ta thấy|chúng ta thấy)|chứng tỏ)\b"
    r"|\b(?:qua|từ) (?:đó|đây|chuyện này) (?:mới )?(?:thấy rằng|thấy được|rút ra)\b"
    r"|\bthe lesson (?:here )?is\b|\bthis (?:just )?(?:shows|goes to show) that\b",
    re.IGNORECASE,
)

# Chỉ nhận tính từ, để "Gửi cho anh. Đưa cho chị." không bị bắt.
_ADJ = (
    "đúng|nhanh|thật|kỹ|kĩ|đủ|đều|sạch|đẹp|chuẩn|gọn|chắc|rõ|sâu|tốt|hay|khéo|tròn|trọn|vui|ngon|chất|xịn|bền|"
    "đúng hẹn|đúng giá|tử tế|đàng hoàng|cẩn thận|tới nơi|đến nơi|hết mình"
)
_SLOGAN_RE = re.compile(rf"^\w+(?: \w+)? cho (?:{_ADJ})$", re.IGNORECASE)


def word_count(text: str) -> int:
    return len(_WORD_RE.findall(text))


def _sentences(text: str) -> list[tuple[int, str]]:
    out = []
    for m in _SENT_RE.finditer(text):
        raw = m.group(0)
        s = raw.strip()
        if s:
            out.append((m.start() + len(raw) - len(raw.lstrip()), s))
    return out


def _line(text: str, start: int) -> int:
    return text.count("\n", 0, start) + 1


def _item(rule_id: str, text: str, start: int, snippet: str, label: str, suggestion: str) -> dict[str, Any]:
    return {
        "rule_id": rule_id,
        "line": _line(text, start),
        "snippet": " ".join(snippet.split())[:120],
        "label": label,
        "suggestion": suggestion,
    }


def _mask_digits(snippet: str) -> str:
    """Giữ 2 số đầu và 2 số cuối, để cảnh báo không tự nhân bản số điện thoại sang log."""
    total, seen, out = sum(c.isdigit() for c in snippet), 0, []
    for c in snippet:
        if c.isdigit():
            seen += 1
            out.append(c if seen <= 2 or seen > total - 2 else "•")
        else:
            out.append(c)
    return "".join(out)


def _full_names(paragraph: str) -> list[tuple[int, str]]:
    out = []
    for m in _NAME_RE.finditer(paragraph):
        words = m.group(0).split()
        size = next((i for i, w in enumerate(words) if not w[0].isupper()), len(words))
        # "Lý Do Cốt Lõi", "Đào Tạo Doanh Nhân" là tiêu đề viết hoa, không phải tên người
        if size >= 3 and " ".join(words[:2]) not in {"Lý Do", "Đào Tạo", "Cao Cấp", "Hà Nội", "Thái Độ", "Châu Á", "Châu Âu"} and not _PLACE_BEFORE_RE.search(paragraph[: m.start()]):
            out.append((m.start(), " ".join(words[:size])))
    return out


def privacy(text: str, brief: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    consent = str((brief or {}).get("consent") or "")
    ask = "" if _CONSENT_RE.match(consent) else " Người trong chuyện đã đồng ý lên bài chưa?"
    out: list[dict[str, Any]] = []
    phone = _PHONE_RE.search(text)
    if phone:
        out.append(_item("PII_PHONE", text, phone.start(), _mask_digits(phone.group(0)), "Bài có số điện thoại",
                         "Số của tiệm thì giữ. Số của khách hay người khác thì bỏ." + ask))
    address = _ADDRESS_RE.search(text)
    if address:
        out.append(_item("PII_ADDRESS", text, address.start(), _mask_digits(address.group(0)), "Bài có số nhà, địa chỉ",
                         "Địa chỉ tiệm thì giữ. Địa chỉ nhà của khách thì bỏ." + ask))
    paragraphs = [(m.start(), m.group(0)) for m in re.finditer(r"(?:[^\n]|\n(?![ \t]*\n))+", text)]
    for i, (start, para) in enumerate(paragraphs):
        names = _full_names(para)
        if not names:
            continue
        # Tên ở đoạn này, chuyện nợ / bệnh ở đoạn ngay trước hoặc sau cũng là nói về người đó
        near = "\n".join(p for _, p in paragraphs[max(0, i - 1): i + 2])
        topic = _SENSITIVE_RE.search(near)
        if topic:
            offset, name = names[0]
            out.append(_item("PII_NAME_SENSITIVE", text, start + offset, name,
                             f"Họ tên đủ đi kèm chuyện “{topic.group(0).lower()}”",
                             "Đổi thành cách gọi không nhận ra người (“một chị khách quen”) và bỏ số tiền, số nhà." + ask))
            break
    return out


def slogan(text: str) -> list[dict[str, Any]]:
    sentences = _sentences(text)
    hit = [bool(_SLOGAN_RE.match(s.strip(".!?… “”\"").strip())) and 2 <= word_count(s) <= 5 for _, s in sentences]
    for i in range(len(sentences) - 2):
        if all(hit[i: i + 3]):
            start = sentences[i][0]
            return [_item("SLOGAN_TRIPLE", text, start, " ".join(s for _, s in sentences[i: i + 3]),
                          "Ba câu cụt cùng khuôn “… cho …” nghe như khẩu hiệu treo tường",
                          "Kể một lần mình làm đúng điều đó: hôm nào, với ai, ra sao.")]
    return []


def lesson(text: str) -> list[dict[str, Any]]:
    return [_item("LESSON_ANNOUNCE", text, m.start(), m.group(0), "Câu báo trước bài học",
                  "Bỏ cụm báo trước, kể thẳng điều đã xảy ra. Người đọc tự rút ra.")
            for m in list(_LESSON_RE.finditer(text))[:3]]


def _raw_phrases(brief: dict[str, Any] | None) -> list[str]:
    raw = (brief or {}).get("raw_words")
    items = [raw] if isinstance(raw, str) else raw if isinstance(raw, (list, tuple)) else []
    return [unicodedata.normalize("NFC", x).strip() for x in items if isinstance(x, str) and x.strip()]


def raw_words(text: str, brief: dict[str, Any] | None) -> list[dict[str, Any]]:
    """Giữ được ít nhất một cụm 3 chữ liền (hoặc trọn câu nếu người ta gõ ngắn hơn) thì thôi."""
    phrases = _raw_phrases(brief)
    if not phrases:
        return []
    draft = " " + " ".join(_WORD_RE.findall(text.lower())) + " "
    for phrase in phrases:
        for clause in re.split(r"[.,;:!?…\n]+", phrase.lower()):
            words = _WORD_RE.findall(clause)
            size = min(3, len(words))
            if size and any(f" {' '.join(words[i:i + size])} " in draft for i in range(len(words) - size + 1)):
                return []
    return [_item("RAW_WORDS_LOST", text, 0, phrases[0], "Bản viết không giữ cụm nào người đứng tên tự gõ",
                  "Đưa lại nguyên một cụm họ đã gõ vào bài.")]


def threads(text: str) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    words, chars = word_count(text), len(text.strip())
    low, high = THREADS_WORDS
    if chars > THREADS_MAX_CHARS:
        out.append(_item("THREADS_OVER_CHARS", text, 0, f"{chars} ký tự", f"Quá {THREADS_MAX_CHARS} ký tự của Threads",
                         "Cắt bớt hoặc tách thành chuỗi bài."))
    if words > SHORT_MAX_WORDS:
        out.append(_item("SHORT_OVER_WORDS", text, 0, f"{words} chữ", f"Quá trần {SHORT_MAX_WORDS} chữ của loại bài ngắn",
                         f"Gọt về {low}–{high} chữ, hoặc đăng theo loại bài dài."))
    elif not low <= words <= high:
        out.append(_item("THREADS_WORD_RANGE", text, 0, f"{words} chữ", f"Ngoài mốc {low}–{high} chữ cho Threads",
                         "Chỉ là mốc gợi ý. Chuyện đã trọn thì giữ."))
    return out


def advisories(text: str, *, channel: str | None = None, brief: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    """Mọi cảnh báo của một bài. `text` phải là NFC."""
    channel = (channel or str((brief or {}).get("channel") or "")).strip().lower()
    out = privacy(text, brief)
    if word_count(text) <= SHORT_MAX_WORDS:
        out += lesson(text) + slogan(text)
    out += raw_words(text, brief)
    if channel == "threads":
        out += threads(text)
    return out


def keep_cut(text: str, findings: list[dict[str, Any]]) -> dict[str, str | None]:
    """Một câu nên giữ và một câu nên gọt, trích đúng chữ trong bài. Không thấy thì để None, không đoán."""
    sentences = _sentences(text)
    weights = [0.0] * len(sentences)
    for i, (_, s) in enumerate(sentences):
        if _LESSON_RE.search(s):
            weights[i] += 100
    for f in findings:
        snippet = " ".join(str(f.get("snippet") or "").split())[:40]
        if not snippet:
            continue
        for i, (start, s) in enumerate(sentences):
            if _line(text, start) == f.get("line") and (snippet[:20] in " ".join(s.split())):
                weights[i] += float(f.get("weight") or 1)
                break
    cut = max(range(len(sentences)), key=weights.__getitem__, default=None)
    if cut is not None and not weights[cut]:
        cut = None

    def concrete(s: str) -> int:
        return 3 * bool(re.search(r"[“\"][^”\"]{6,}[”\"]", s)) + 2 * bool(re.search(r"\d", s)) + (6 <= word_count(s) <= 30)

    clean = [i for i in range(len(sentences)) if not weights[i] and concrete(sentences[i][1]) >= 2]
    keep = max(clean, key=lambda i: concrete(sentences[i][1]), default=None)
    return {
        "keep": None if keep is None else sentences[keep][1],
        "cut": None if cut is None else sentences[cut][1],
    }


def format_advisories(items: list[dict[str, Any]]) -> list[str]:
    return [f"CẢNH BÁO dòng {a['line']} [{a['rule_id']}]: {a['label']}: {a['snippet']!r}\n  - {a['suggestion']}" for a in items]
