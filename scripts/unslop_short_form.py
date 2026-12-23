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
_SENT_RE = re.compile(r"(?:(?<!\w)(?:[PpQq]|TP|Tp|tp|Đ|đ)\.|[^.!?…\n])+[.!?…]*[”\"’)\]]*")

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
# Địa chỉ: đi từ từng con số, nhìn chữ ngay trước và ngay sau. Từ khóa nhận cả bản có dấu lẫn không dấu
# (không tự bỏ dấu cả câu, để "quán" không thành "quận", "ngô" không thành "ngõ").
_NUM_RE = re.compile(r"(?<![\w/.,%-])\d{1,5}[a-hA-H]?(?:[/-]\d{1,5}[a-hA-H]?){0,4}(?![\w%/-])")
_ROADW = r"(?:(?:đường|duong|phố|pho)(?!\w)|đ\.)"
_ALLEY = r"(?:ngõ|ngo|ngách|ngach|hẻm|hem|kiệt|kiet)"
_WARD = (
    r"(?:(?:phường|quận|huyện|thị trấn|xã|thôn)(?!\w)|"
    r"(?:phuong|quan|huyen|thi tran)(?![ ]+(?:trọng|trong|sát|hệ|điểm|tâm)(?!\w))(?=[ ]*(?:\d|(?-i:[A-Z])))|"  # không dấu: "quan trọng" không phải quận
    r"[pq]\.?[ ]?\d{1,2}(?!\w)|[pq]\.(?=[ ]?\w)|tp\.?(?!\w))"
)
_CUE_RE = re.compile(
    r"(?<!\w)(?:nhà|nha|ở|o|tại|tai|đ/c|d/c|đc|dc|địa chỉ(?:[ ]\w+){0,3}|dia chi|"
    r"(?:giao|ship|gửi|gui)(?:[ ](?:hàng|hang))?(?:[ ](?:tới|toi|đến|den|qua|về|ve))?)(?:[ ](?:em|mình|minh|chị|chi|anh|tui|tôi))?[ ]?:?[ ]+(?:(?:số|so)[ ]+)?$",
    re.IGNORECASE,
)
_SO_RE = re.compile(r"(?<!áo )(?<!metro )(?<!tuyến )(?<!\w)(?:số|so)[ ]+$", re.IGNORECASE)
_HOUSE_NO_RE = re.compile(r"(?<!\w)(?:số|so)[ ]+(?:nhà|nha)[ ]+$", re.IGNORECASE)
_ALLEY_BEFORE_RE = re.compile(rf"(?<!\w){_ALLEY}[ ]+$", re.IGNORECASE)
# Ngày, giờ: "Sáng 12/3 đường Lê Lợi cấm xe", "7 giờ 30 đường Nguyễn Huệ"
_DATE_BEFORE_RE = re.compile(
    r"(?<!\w)(?:năm|tháng|ngày|giờ|lúc|sáng|chiều|tối|trưa|hôm|mùng|h|cấp|lớp|bước|top)[ ]+$|\d[ ]?h[ ]?$", re.IGNORECASE
)
_ALLEY_AFTER_RE = re.compile(rf"[ ]*,?[ ]*{_ALLEY}[ ]+\d", re.IGNORECASE)
_ROAD_AFTER_RE = re.compile(rf"[ ]*,?[ ]*{_ROADW}[ ]*(?=\w)", re.IGNORECASE)
_WARD_AFTER_RE = re.compile(rf"[ ]*[,.\-]?[ ]*{_WARD}", re.IGNORECASE)
_WORD_AFTER_RE = re.compile(r"[ ]*([^\W\d_]+)")
# Chữ đứng sau con số mà không bao giờ mở đầu hay nằm trong tên đường: đơn vị đếm, thời gian, tiền, chữ nối
_NOT_NAME = frozenset("""
ổ cái cai ly phần phan suất suat hộp hop kg ký người nguoi khách khach bạn ngày ngay tuần tuan tháng thang năm nam
giờ gio phút phut h k nghìn nghin ngàn ngan triệu trieu tỷ ty đ đồng dong bài bai tầng tang phòng phong đứa con chiếc
chiec đôi doi bộ lần lan buổi buoi tiếng tieng món mon thợ tho bàn đơn don quán quan shop tiệm tiem chi cửa cua hộ
trường truong mét km cm tuổi tuoi mươi đêm dem mặt mat ở o tại tai của cua và va là la thì thi mà ma cho rồi roi nữa
nua thôi thoi nha nhé nhe ạ để de khi nào nao này nay đó do kia ấy với voi có co không khong được duoc đang dang đã
da sẽ se vẫn van cũng cung trong trên tren dưới duoi từ tu đến den tới toi hết het xong đóng phường phuong quận huyện
huyen xã thôn nhánh giúp mình giùm quá rất hơi khá hàng hang thành phố ae đừng
""".split())
# Đoạn tiếng Anh quanh con số ("Ship 30 helped me…"): chỉ tin phường, quận, đường, hẻm
_ENGLISH_RE = re.compile(r"\b(?:the|and|of|to|is|in|we|you|this|for|with|my|me|i|a)\b", re.IGNORECASE)
# Hai chữ viết hoa sau số mà không phải tên đường
_NOT_STREET = frozenset({"việt nam", "đông nam", "thế giới", "sài gòn", "đà nẵng", "đà lạt", "hà nội", "bến thành",
                         "cristiano ronaldo"})
_EXTRA_ADDRESS_RE = re.compile(
    r"\b(?:căn hộ|căn|phòng)\s+(?:số\s+)?[A-Z]{0,3}[.-]?\d{3,5}[A-Z]?,?\s+(?:chung cư|tòa|toà)\b"
    r"|\b\d{1,5}\s+(?-i:[A-Z][a-z]+\s+){1,3}(?-i:Street|Avenue|Road|Lane|Drive|St\.|Ave\.?)(?!\w)",
    re.IGNORECASE,
)


def _name_after(text: str, pos: int) -> tuple[list[str], int]:
    """Tối đa 4 chữ có thể là tên đường ngay sau `pos`, cùng vị trí kết thúc."""
    words: list[str] = []
    while len(words) < 4:
        if _WARD_AFTER_RE.match(text, pos):
            break
        m = _WORD_AFTER_RE.match(text, pos)
        if not m or m.group(1).lower() in _NOT_NAME:
            break
        words.append(m.group(1))
        pos = m.end()
        if words[-1] == "Đ" and text[pos: pos + 1] == ".":  # "Đ. Lê Lợi"
            pos += 1
    return words, pos


def _find_address(text: str) -> tuple[int, int] | None:
    """(đầu, cuối) của chỗ đầu tiên trông như địa chỉ nhà."""
    for m in _NUM_RE.finditer(text):
        start, end = m.span()
        before = text[max(0, start - 40): start]
        if _HOUSE_NO_RE.search(before):
            return start, end
        if _DATE_BEFORE_RE.search(before):
            continue
        if _ALLEY_AFTER_RE.match(text, end):
            return start, end
        number = m.group(0)
        n = int(re.match(r"\d+", number).group(0))
        slash = "/" in number
        big = n >= 10 or slash
        cue = bool(_CUE_RE.search(before))
        so = bool(_SO_RE.search(before))
        paren = before.rstrip().endswith("(")
        if n == 0:
            continue
        road = _ROAD_AFTER_RE.match(text, end)
        if road:
            if re.match(r"(?:số|so)[ ]+\d", text[road.end(): road.end() + 8], re.IGNORECASE):
                return start, road.end()
            words, stop = _name_after(text, road.end())
            # "123 đường Lê Lợi"; chữ thường thì cần số lớn hoặc chữ dẫn, để "2 đường cát trắng" không dính
            if words and (words[0][0].isupper() or big or cue or so):
                return start, stop
        words, stop = _name_after(text, end)
        if _ALLEY_BEFORE_RE.search(before) and (words or road or _WARD_AFTER_RE.match(text, end)):
            return start, stop
        if len(words) < 2 or " ".join(words[:2]).lower() in _NOT_STREET:
            continue
        capital = words[0][0].isupper() and words[1][0].isupper()
        # "45 lê lợi, quận 1"; số nhỏ viết thường ("cấp 3 bắt xe lên Quận 5") thì không
        if _WARD_AFTER_RE.match(text, stop) and (capital or big or cue):
            return start, stop
        if _ENGLISH_RE.search(text[max(0, start - 40): end + 60]):
            continue
        if capital and (cue or (so and n >= 2) or (paren and big)):
            return start, stop
        # Viết thường hết: cần chữ dẫn, số lớn; tên dài 4 chữ thì phải hết ý ngay sau đó
        if not capital and big and cue and (len(words) < 4 or re.match(r"[ ]*(?:[,.;!?)\n]|$)", text[stop:])):
            return start, stop
    extra = _EXTRA_ADDRESS_RE.search(text)
    return extra.span() if extra else None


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
    address = _find_address(text)
    if address:
        out.append(_item("PII_ADDRESS", text, address[0], _mask_digits(text[address[0]: address[1]]), "Bài có số nhà, địa chỉ",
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
    return bool(_PHONE_RE.search(_URL_RE.sub(" ", sentence)) or _find_address(sentence) or _full_name(sentence))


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
        return 3 * bool(re.search(r"[“\"][^“”\"]{6,}[”\"]", s)) + (6 <= word_count(s) <= 30)

    clean = sorted((i for i in range(len(sentences)) if not weights[i] and concrete(sentences[i][1]) >= 2),
                   key=lambda i: -concrete(sentences[i][1]))
    # Không khen câu có con số (số nhà, số nợ, số điện thoại), câu kể nợ, bệnh, khiếu nại, câu có tên đủ:
    # luật nhận địa chỉ không thể đủ mọi kiểu viết, nên GIỮ không dựa vào nó
    keep = next((i for i in clean if not re.search(r"\d", sentences[i][1]) and not _SENSITIVE_RE.search(sentences[i][1])
                 and not _identifies(sentences[i][1])), None)
    cut_text = None if cut is None else sentences[cut][1]
    if cut_text is not None and (_PHONE_RE.search(cut_text) or _find_address(cut_text)):
        cut_text = _mask_digits(cut_text)
    return {"keep": None if keep is None else sentences[keep][1], "cut": cut_text}


def format_advisories(items: list[dict[str, Any]]) -> list[str]:
    return [f"CẢNH BÁO dòng {a['line']} [{a['rule_id']}]: {a['label']}: {a['snippet']!r}\n  - {a['suggestion']}" for a in items]
