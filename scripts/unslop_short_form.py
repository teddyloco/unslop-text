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
_SENT_RE = re.compile(r"(?:(?<!\w)(?:P|Q|TP)\.|[^.!?…\n])+[.!?…]*[”\"’)\]]*")

_SEP = r"[ .\-–\u00a0]"
_PHONE_RE = re.compile(
    r"(?<!\d)(?<!\d[ .,])(?:"  # "02 03 2026 1200": không bắt đầu giữa một dãy số
    rf"(?:\(\+?84\){_SEP}?|\+?84{_SEP}?(?:\(0\){_SEP}?)?|\(?0)"  # Việt Nam: di động 10 số, cố định 02x 11 số
    rf"(?:[35789](?:\)?{_SEP}?\d){{8}}|2(?:\)?{_SEP}?\d){{9}})"
    r"|(?:\+1[ .-]?)?(?:\(\d{3}\)[ .-]?\d{3}[ .-]\d{4}|\d{3}[.-]\d{3}[.-]\d{4})"  # Bắc Mỹ
    r")(?!\d)"
)
_URL_RE = re.compile(r"https?://\S+|www\.\S+")
# Mọi chữ cái viết hoa (dải "À-Ỵ" trong regex gồm cả chữ thường nên phải liệt kê)
_UP = "".join(c for c in map(chr, range(0x41, 0x1EFA)) if c.isupper())
_CAP_WORD = rf"(?-i:[{_UP}])\w*"
# Địa chỉ xét theo cấu trúc: số nhà + tên đường, kèm ít nhất một dấu chỉ (chữ dẫn, chữ "đường/hẻm", hoặc phường quận đi sau)
_HOUSE = r"\d+[a-zA-Z]?(?:[/-]\d+[a-zA-Z]?)*"
# Hai chữ viết hoa sau số mà không phải tên đường
_NOT_STREET = r"(?!(?i:việt nam|đông nam|thế giới|sài gòn|đà nẵng|hà nội|bến thành|cửa hàng|chi nhánh|tầng|phòng ngủ|thành viên|khách hàng)\b)"
_NAMED = rf"{_NOT_STREET}{_CAP_WORD}[ \t]+{_CAP_WORD}"  # "Lê Lợi", "Láng Hạ"
_ROAD = rf"(?:đường|phố)[ \t]+(?=(?-i:[{_UP}0-9])|số\s+\d)"  # "đường Lê Lợi", "đường số 7"; "1/2 đường, 1/2 sữa" không khớp
_ALLEY = r"(?:ngõ|ngách|hẻm|kiệt|ấp|thôn|xóm|tổ)\b"
_WARD = r"(?:phường|quận|huyện|xã|[PQ]\.?[ ]?\d{1,2}\b|[PQ]\.)"
_DATE_BEFORE = r"(?<!năm )(?<!tháng )(?<!ngày )"  # "Tháng 12 đường Lê Lợi ngập"
_CUE = r"(?:\b(?:ở|tại|nhà|đ/c|(?:giao|ship) (?:tới|đến|qua)|địa chỉ(?:[ \t]+\w+){0,3})(?:[ \t]*:)?\s+(?:số\s+)?|\(\s*(?=\d\d|\d+/))"
_ADDRESS_RE = re.compile(
    rf"\bsố\s+nhà\s+{_HOUSE}\b"
    # có chữ "số", "nhà" đứng trước thì tên đường gõ thường cũng nhận; "Quán số 1 phố này" thì không
    rf"|\b(?:số|nhà)\s+{_HOUSE},?\s+(?:{_ALLEY}|(?:đường|phố)[ \t]+(?!(?:này|đó|kia|ấy)\b)\w)"
    rf"|(?<![\w/.,-]){_DATE_BEFORE}{_HOUSE}\s+(?:{_ALLEY}\s+\d+|{_ROAD})"  # "123 đường Lê Lợi"
    rf"|{_CUE}(?!0\b){_HOUSE},?\s+{_NAMED}"  # "ở 123 Nguyễn Trãi", "đ/c 45/2 Lê Lợi", "(45 Lê Lợi)"
    # "số 12 Lê Lợi"; "số 1 …", "áo số 10 …" hay là thứ hạng, số áo
    rf"|(?<!áo )(?<!metro )(?<!tuyến )\bsố\s+(?![01]\b){_HOUSE},?\s+{_NAMED}"
    rf"|(?<![\w/.,-]){_DATE_BEFORE}{_HOUSE},?\s+{_CAP_WORD}(?:[ \t]+{_CAP_WORD}){{1,3}},?\s+{_WARD}"  # "45 Lê Lợi, Q1"
    rf"|\b(?:ngõ|ngách|hẻm|kiệt)\s+\d+(?:/\d+)*,?\s+(?:(?:đường|phố)\b|{_NAMED})"
    r"|\b(?:căn hộ|căn|phòng)\s+(?:số\s+)?[A-Z]{0,3}[.-]?\d{3,5}[A-Z]?,?\s+(?:chung cư|tòa|toà)\b"
    r"|\b\d{1,5}\s+(?-i:[A-Z][a-z]+\s+){1,3}(?-i:Street|Avenue|Road|Lane|Drive|St\.|Ave\.?)(?!\w)",
    re.IGNORECASE,
)
# Rộng hơn _ADDRESS_RE, chỉ để GIỮ né: số đứng trước tên riêng hoặc chữ "đường, phố, hẻm…" thì không khen câu đó,
# để luật cảnh báo có sót một kiểu địa chỉ thì công cụ cũng không tự khen câu lộ địa chỉ
_HOUSEISH_RE = re.compile(rf"(?<!\w){_HOUSE}\)?,?[ \t]+(?:(?:đường|phố|ngõ|ngách|hẻm|kiệt)\b|(?-i:[{_UP}])\w*)", re.IGNORECASE)
_SURNAMES = (
    "Nguyễn|Trần|Lê|Phạm|Hoàng|Huỳnh|Phan|Vũ|Võ|Đặng|Bùi|Đỗ|Hồ|Ngô|Dương|Lý|Đinh|Đoàn|Trịnh|Mai|Đào|Lâm|Phùng|"
    "Tạ|Tăng|Lương|Trương|Cao|Châu|Quách|Tôn|Thái|Triệu|Kiều|Từ|Hà|Vương|Chu|Mạc|Đàm|Doãn|Khổng|Nghiêm|Diệp|Lưu|Giang"
)
# Họ này hiếm khi là chữ thường ngày, nên "Họ + Tên" hai chữ cũng tính
_SHORT_OK = {"nguyễn", "trần", "phạm", "huỳnh", "phan", "đặng", "bùi", "ngô", "trịnh", "đinh"}
# Lookahead để khớp chồng lấn: "Mai Nguyễn Văn …" không được nuốt mất tên thật
_NAME_RE = re.compile(
    rf"(?<!\w)(?=((?:{_SURNAMES}|{_SURNAMES.upper()})(?:[ \t]+[{_UP}]\w*){{1,4}}))"
)
_PLACE_BEFORE_RE = re.compile(
    r"(?:đường|phố|trường|bệnh viện|quận|huyện|phường|xã|chợ|cầu|công viên|thư viện|nhà sách|giải|THPT|THCS|TP\.?|thành phố|tỉnh|sông)\s+$",
    re.IGNORECASE,
)
# Viết hoa mà không phải tên người: tiêu đề và địa danh
_NOT_NAMES = {"phan thiết", "bùi viện", "trần nhà", "cao đẳng", "từ khóa", "lưu ý", "lý do", "đào tạo", "cao cấp", "cao bằng", "hà nội", "hà giang", "hà tĩnh", "hồ chí", "thái độ", "thái nguyên", "thái bình", "châu á", "châu âu"}
_SENSITIVE_RE = re.compile(
    r"\b(?:nợ|thiếu tiền|chưa trả|quỵt|vay (?:tiền|nóng|\d+)|bệnh(?! viện)|nằm viện|nhập viện|ung thư|viêm \w+|HIV|tiểu đường|"
    r"huyết áp|trầm cảm|phẫu thuật|mổ|uống thuốc|khiếu nại|phàn nàn|tố cáo|bóc phốt|đòi hoàn tiền|đòi trả lại tiền|"
    r"đòi bồi thường|bắt đền|khởi kiện|thưa kiện|đi kiện|đòi kiện|bị kiện|kiện (?:tiệm|quán|shop|công ty|cửa hàng|chủ|ra t(?:òa|oà)))\b",
    re.IGNORECASE,
)
_CONSENT_RE = re.compile(r"^\s*(?:có|rồi|đã đồng ý|đồng ý|được phép|yes)\b", re.IGNORECASE)
_NO_CONSENT_RE = re.compile(r"\b(?:chưa|không|từ chối|no|not)\b", re.IGNORECASE)

_LESSON_RE = re.compile(
    r"\bbài học(?: (?:lớn nhất|rút ra(?: được)?|(?:mình|tui|tôi|em) rút ra(?: được)?))?(?: (?:ở đây|của (?:mình|tui|tôi|em|chuyện này)))?(?: là\b|[ \t]*:)"
    r"|\bbài học rút ra\b|\bđây là bài học\b"
    r"|\bđiều (?:này|đó) (?:cho (?:thấy|ta thấy|chúng ta thấy)|chứng tỏ)\b"
    r"|\b(?:qua|từ) (?:đó|đây|chuyện này) (?:mới )?(?:thấy rằng|thấy được|rút ra)\b"
    r"|\bthe lesson (?:here )?is\b|\bthis (?:just )?(?:shows|goes to show) that\b",
    re.IGNORECASE,
)

# Chỉ nhận tính từ, để "Gửi cho anh. Đưa cho chị." không bị bắt.
_ADJ = (
    "đúng|nhanh|thật|kỹ|kĩ|đủ|đều|sạch|đẹp|chuẩn|gọn|chắc|rõ|sâu|tốt|hay|khéo|tròn|trọn|vui|ngon|chất|xịn|bền|"
    "đúng hẹn|đúng giá|tử tế|đàng hoàng|cẩn thận|tới nơi|đến nơi|hết mình|khỏe|khoẻ|sớm|lành|lẹ|đã|sướng|no|ấm|êm|nhiệt|"
    "mạnh|giỏi|xinh|chu đáo|chỉnh chu|tận tâm|tận tình|mượt|tươi|nóng|giòn|thơm|rẻ|xong|hết"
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


def _full_name(paragraph: str) -> tuple[int, str] | None:
    """Họ tên đủ đầu tiên trong đoạn. Chỉ nhìn 30 ký tự ngay trước tên để đoạn dài không bị quét lại."""
    for m in _NAME_RE.finditer(paragraph):
        words = m.group(1).split()
        if len(words) < (2 if words[0].lower() in _SHORT_OK else 3):
            continue
        if " ".join(words[:2]).lower() in _NOT_NAMES or _PLACE_BEFORE_RE.search(paragraph[max(0, m.start() - 30): m.start()]):
            continue
        return m.start(), " ".join(words)
    return None


def privacy(text: str, brief: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    consent = str((brief or {}).get("consent") or "")
    agreed = bool(_CONSENT_RE.match(consent)) and not _NO_CONSENT_RE.search(consent)
    ask = "" if agreed else " Người trong chuyện đã đồng ý lên bài chưa?"
    out: list[dict[str, Any]] = []
    # Che URL bằng khoảng trắng (giữ nguyên vị trí) để số trong link không bị tính
    plain = _URL_RE.sub(lambda m: " " * len(m.group(0)), text)
    seen: set[str] = set()
    for phone in _PHONE_RE.finditer(plain):
        digits = re.sub(r"\D", "", phone.group(0))
        if digits in seen:
            continue
        seen.add(digits)
        out.append(_item("PII_PHONE", text, phone.start(), _mask_digits(phone.group(0)), "Bài có số điện thoại",
                         "Số của tiệm thì giữ. Số của khách hay người khác thì bỏ." + ask))
        if len(seen) == 3:
            break
    address = _ADDRESS_RE.search(text)
    if address:
        out.append(_item("PII_ADDRESS", text, address.start(), _mask_digits(address.group(0)), "Bài có số nhà, địa chỉ",
                         "Địa chỉ tiệm thì giữ. Địa chỉ nhà của khách thì bỏ." + ask))
    paragraphs = [(m.start(), m.group(0)) for m in re.finditer(r"(?:[^\n]|\n(?![ \t]*\n))+", text)]
    for i, (start, para) in enumerate(paragraphs):
        # Tên ở đoạn này, chuyện nợ / bệnh ở đoạn ngay trước hoặc sau cũng là nói về người đó
        topic = _SENSITIVE_RE.search("\n".join(p for _, p in paragraphs[max(0, i - 1): i + 2]))
        found = _full_name(para) if topic else None
        if found:
            out.append(_item("PII_NAME_SENSITIVE", text, start + found[0], found[1],
                             f"Họ tên đủ đi kèm chuyện “{topic.group(0).lower()}”",
                             "Đổi thành cách gọi không nhận ra người (“một chị khách quen”) và bỏ số tiền, số nhà." + ask))
            break
    return out


def _bare(sentence: str) -> str:
    """Bỏ gạch đầu dòng, đánh số, in đậm, emoji, ngoặc kép ở hai đầu để so khuôn."""
    s = re.sub(r"[*_~`]", "", sentence)
    s = re.sub(r"^[^\w]*(?:\d{1,2}[.)]\s+)?[^\w]*", "", s)
    end = len(s)
    while end and not (s[end - 1].isalnum() or s[end - 1] == "_"):  # regex "[^\w]+$" chạy rất lâu trên dãy dấu cách dài
        end -= 1
    return s[:end]


def slogan(text: str) -> list[dict[str, Any]]:
    # Câu không có chữ cái nào (số thứ tự "1.", emoji đứng riêng) không cắt đứt chuỗi ba câu
    sentences = [(i, s) for i, s in _sentences(text) if any(c.isalpha() for c in s)]
    hit = [bool(_SLOGAN_RE.match(_bare(s))) and 2 <= word_count(_bare(s)) <= 5 for _, s in sentences]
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


def _identifies(sentence: str) -> bool:
    return bool(_PHONE_RE.search(_URL_RE.sub(" ", sentence)) or _ADDRESS_RE.search(sentence) or _full_name(sentence))


def keep_cut(text: str, findings: list[dict[str, Any]]) -> dict[str, str | None]:
    """Một câu nên giữ và một câu nên gọt, trích đúng chữ trong bài. Không thấy thì để None, không đoán.

    Câu có thể lộ danh tính không bao giờ được khen giữ; nếu nó là câu nên gọt thì số bị che.
    """
    sentences = _sentences(text)
    weights = [0.0] * len(sentences)
    by_line: dict[int, list[tuple[int, str]]] = {}
    line, last = 1, 0
    for i, (start, s) in enumerate(sentences):
        line, last = line + text.count("\n", last, start), start
        by_line.setdefault(line, []).append((i, " ".join(s.split())))
        if _LESSON_RE.search(s):
            weights[i] += 100
    for f in findings:
        snippet = " ".join(str(f.get("snippet") or "").split())[:20]
        if not snippet:
            continue
        for i, flat in by_line.get(f.get("line"), []):
            if snippet in flat:
                weights[i] += float(f.get("weight") or 1)
                break
    cut = max(range(len(sentences)), key=weights.__getitem__, default=None)
    if cut is not None and not weights[cut]:
        cut = None

    def concrete(s: str) -> int:
        return 3 * bool(re.search(r"[“\"][^“”\"]{6,}[”\"]", s)) + 2 * bool(re.search(r"\d", s)) + (6 <= word_count(s) <= 30)

    clean = sorted((i for i in range(len(sentences)) if not weights[i] and concrete(sentences[i][1]) >= 2),
                   key=lambda i: -concrete(sentences[i][1]))
    # Câu kể nợ, bệnh, khiếu nại cũng không khen: luật bắt tên, địa chỉ không thể đủ mọi kiểu viết
    keep = next((i for i in clean if not _identifies(sentences[i][1])
                 and not _SENSITIVE_RE.search(sentences[i][1]) and not _HOUSEISH_RE.search(sentences[i][1])), None)
    cut_text = None if cut is None else sentences[cut][1]
    if cut_text is not None and (_PHONE_RE.search(cut_text) or _ADDRESS_RE.search(cut_text)):
        cut_text = _mask_digits(cut_text)
    return {"keep": None if keep is None else sentences[keep][1], "cut": cut_text}


def format_advisories(items: list[dict[str, Any]]) -> list[str]:
    return [f"CẢNH BÁO dòng {a['line']} [{a['rule_id']}]: {a['label']}: {a['snippet']!r}\n  - {a['suggestion']}" for a in items]
