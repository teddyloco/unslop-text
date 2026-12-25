#!/usr/bin/env python3
"""
unslop_voice.py — Voice Pack v2 (User-DNA Deep Learner), Edit-Diff Contrastive Learning,
Multi-Source Ingest, Exemplar-Grounded Write Prompt & Voice Fidelity Engine
cho unslop-text v7.2.1 (AgentSea · Apache-2.0 · stdlib-only).

Học trọn vẹn dấu vân tay thật từ chính bài viết & chỉnh sửa của người dùng tại `$UNSLOP_HOME/voices/<label>/pack.json`:
  - exemplars: bài thật đã khử PII/secret, chia 4 nhóm (micro, short, long, sales), lọc đa dạng MMR (3-gram Jaccard, lambda=0.7).
  - moves + moves_by_format: thói quen mở bài, xưng hô, trợ từ, code-mix, emoji, nhịp câu/đoạn & mẫu CTA theo toàn kho và từng định dạng.
  - spacing_dna: kiểu xuống dòng (\n vs \n\n), tỷ lệ dòng trống, phân vị độ dài khối & bSD nội bài, kích thước hook, bullet style, khuôn nhịp tổng thể.
  - typography_dna: mật độ 11 dấu câu /100 từ (peeling order chống nhiễu), viết hoa/thường, số/viết tắt/cười chữ, nhịp câu (p25/p50/p75/CV) & chỉ dẫn khóa 0 cá nhân.
  - signature_phrases & protect_candidates: cụm cửa miệng, chuyển ý, mở/hạ câu đặc trưng của chính tác giả (khử chủ đề & lọc slop) để tự bảo vệ giọng.
  - learned_bans: cụm 1–3 từ AI dùng vượt trội (Monroe et al. 2008 weighted log-odds đầy đủ phương sai, hoặc fallback rules.json).
  - edit_memory: học trực tiếp từ cặp chỉnh sửa (AI Draft -> User Final): edit_bans, edit_replacements, spacing_deltas, punctuation_deltas, pronoun_shifts, contrastive_pairs.
  - score_voice_fidelity: chấm 0–100 (5 sub-axes, liên tục 0 cliff, short-text shrinkage + 8-gram copy guard), tương thích ngược 100% với Voice Pack v1.
"""
from __future__ import annotations

import csv
import difflib
import hashlib
import io
import json
import math
import os
import pathlib
import re
import secrets
import shutil
import stat
import statistics
import sys
import unicodedata
from collections import Counter
from typing import Any, Iterable

_THIS_DIR = pathlib.Path(__file__).resolve().parent
if str(_THIS_DIR) not in sys.path:
    sys.path.insert(0, str(_THIS_DIR))

import unslop_core as core  # noqa: E402
import unslop_corpus as corpus  # noqa: E402
import unslop_human_voice as human_voice  # noqa: E402
import unslop_persona as persona_mod  # noqa: E402

VOICE_PACK_SCHEMA = "unslop.voice_pack.v2"
SUPPORTED_VOICE_PACK_SCHEMAS: frozenset[str] = frozenset({"unslop.voice_pack.v1", "unslop.voice_pack.v2"})
FORMAT_BUCKETS: tuple[str, ...] = ("micro", "short", "long", "sales")
PROMPT_MODES: tuple[str, ...] = ("full", "lean")
MMR_LAMBDA = 0.7
MAX_LEARNED_BANS = 40
LOG_ODDS_MIN_Z = 2.5
LOG_ODDS_MIN_COUNT = 3
MICRO_MAX_WORDS = 40
SHORT_MAX_WORDS = 150
MAX_EDIT_CHARS = 60_000
MAX_CONTRASTIVE_PAIRS = 24
MAX_SOURCE_FILE_BYTES = 25 * 1024 * 1024
MAX_TOTAL_SOURCE_BYTES = 100 * 1024 * 1024
MAX_SOURCE_FILES = 5_000
MAX_DOCS_PER_CORPUS = 20_000
SKIP_SOURCE_DIRS: frozenset[str] = frozenset({
    ".git", ".hg", ".svn", "node_modules", "__pycache__", ".venv", "venv", ".pytest_cache", "dist", "build",
})
SUPPORTED_SOURCE_EXTS: frozenset[str] = frozenset({".jsonl", ".json", ".csv", ".md", ".markdown", ".txt"})

OPENER_TYPES: tuple[str, ...] = ("question", "number_first", "first_person_story", "quote", "bold_claim")
OPENER_LABELS: dict[str, str] = {
    "question": "câu hỏi",
    "number_first": "mở bằng con số/mốc cụ thể",
    "first_person_story": "kể chuyện ngôi thứ nhất (mình/tôi/em/anh/tui + động từ)",
    "quote": "trích lời thoại/ngoặc kép",
    "bold_claim": "nhận định thẳng/vào trực diện",
}

PRONOUN_KEYS: tuple[str, ...] = (
    "mình", "tôi", "tui", "tớ", "em", "anh", "chị", "thầy", "cô", "ta",
    "tụi mình", "tụi tui", "bọn mình", "chúng mình", "chúng ta",
    "bạn", "cậu", "các bạn", "mấy bạn", "các em", "mấy đứa",
    "anh chị", "anh em", "anh chị em", "các bác", "bà con",
    "mọi người", "cả nhà", "bạn ơi", "các bạn ơi", "người anh em",
)
SELF_PRONOUNS: frozenset[str] = frozenset({
    "mình", "tôi", "tui", "tớ", "em", "anh", "chị", "thầy", "cô", "ta",
    "tụi mình", "tụi tui", "bọn mình", "chúng mình", "chúng ta",
})
AUDIENCE_PRONOUNS: frozenset[str] = frozenset({
    "bạn", "cậu", "các bạn", "mấy bạn", "các em", "mấy đứa",
    "anh chị", "anh em", "anh chị em", "các bác", "bà con",
    "mọi người", "cả nhà", "bạn ơi", "các bạn ơi", "người anh em",
})

EN_PRONOUN_KEYS: tuple[str, ...] = ("I", "we", "you")
EN_SELF_PRONOUNS: frozenset[str] = frozenset({"I", "we"})
EN_AUDIENCE_PRONOUNS: frozenset[str] = frozenset({"you"})
_EN_SELF_I_RE = re.compile(r"(?<![A-Za-z0-9_])I(?:(?=['\u2019](?:m|ve|d|ll)\b)|(?![A-Za-z0-9_]))")
_EN_ROMAN_PREFIX_RE = re.compile(
    r"(?:\b(?:Part|Chapter|Section|Act|Phase|Volume|Vol\.?|Book|Tier|Type|Stage|Level|Class|Grade|Schedule|War|Annex|Appendix|Rule|Article|Title)\s+)$",
    re.IGNORECASE,
)
_EN_LINE_START_RE = re.compile(r"(?:^|\n)[ \t]*$")
_EN_SELF_WE_RE = re.compile(r"(?<![A-Za-z0-9_])(?:we|we['\u2019](?:re|ve|d|ll))(?![A-Za-z0-9_])", re.IGNORECASE)
_EN_AUD_YOU_RE = re.compile(r"(?<![A-Za-z0-9_])(?:you|you['\u2019](?:re|ve|d|ll))(?![A-Za-z0-9_])", re.IGNORECASE)


def _count_en_self_i(masked: str) -> int:
    count = 0
    for m in _EN_SELF_I_RE.finditer(masked):
        s, e = m.start(), m.end()
        # Bỏ qua nháy đơn nằm giữa từ (vd foo'I), giữ nguyên nháy đơn mở trích dẫn ('I built...)
        if s >= 2 and masked[s - 1] in ("'", "\u2019") and masked[s - 2].isalpha():
            continue
        # Bỏ qua chữ số La Mã sau danh từ phân mục ("Part I", "Chapter I", "World War I"...)
        if _EN_ROMAN_PREFIX_RE.search(masked[max(0, s - 24):s]):
            continue
        # Bỏ qua đề mục La Mã đầu dòng ("I. First principle")
        if e < len(masked) and masked[e] == "." and _EN_LINE_START_RE.search(masked[max(0, s - 16):s]):
            continue
        count += 1
    return count


def _count_en_token(rx: re.Pattern[str], masked: str) -> int:
    count = 0
    for m in rx.finditer(masked):
        s = m.start()
        if s >= 2 and masked[s - 1] in ("'", "\u2019") and masked[s - 2].isalpha():
            continue
        count += 1
    return count


# Chỉ giữ ký tự ĐỘC QUYỀN tiếng Việt (không trùng nguyên âm đơn dấu tiếng Pháp/TBN/BĐN như â, ê, ô, é, è, à, ã, õ)
_VI_EXCLUSIVE_RE = re.compile(
    r"[ăđơưĂĐƠƯảẻỉỏủỷẢẺỈỎỦỶạẹịọụỵẠẸỊỌỤỴ"
    r"ắằẳẵặẮẰẲẴẶấầẩẫậẤẦẨẪẬếềểễệẾỀỂỄỆốồổỗộỐỒỔỖỘớờởỡợỚỜỞỠỢứừửữựỨỪỬỮỰ]"
)
_VI_FUNCTION_WORDS_RE = re.compile(
    r"(?<![^\W_])(?:không|mình|của|và|là|nhé|nha|này|ngày|cũng|đã|sẽ|với|cho|vào|nào|có|lúc|bài|hàng|sáng|chiều|tối|tuần|tháng|năm|xem|chốt|kho|lô|anh|chị|em|bạn|tui)(?![^\W_])",
    re.IGNORECASE | re.UNICODE,
)
_VI_UNACCENTED_CUES_RE = re.compile(
    r"(?<![^\W_])(?:tui|nha|nhen|nghen|anh\s+em|mọi\s+người|moi\s+nguoi|don\s+hang|chot\s+don|khong\s+co)(?![^\W_])",
    re.IGNORECASE | re.UNICODE,
)
_EN_FUNCTION_WORDS_RE = re.compile(
    r"\b(?:the|and|with|this|that|from|have|your|because|about|which|their|would|should)\b",
    re.IGNORECASE,
)


def _is_vi_text(text: str) -> bool:
    norm = _nfc(text)
    if not norm:
        return False
    if _VI_EXCLUSIVE_RE.search(norm):
        return True
    vi_hits = len(core.VI_CHAR_RE.findall(norm))
    if vi_hits >= 1 and len(_VI_FUNCTION_WORDS_RE.findall(norm)) >= 2:
        return True
    if vi_hits == 0 and len(_VI_UNACCENTED_CUES_RE.findall(norm)) >= 2 and not _EN_FUNCTION_WORDS_RE.search(norm):
        return True
    return False

# Ưu tiên khớp cụm dài trước; chặn danh từ ghép không phải đại từ xưng hô ("bạn bè", "bạn hàng", "một mình", "Tiếng Anh", "anh trai", "người ta", "cô gái", "cậu bé"...)
_PRONOUN_RE = re.compile(
    r"(?<![^\W_])(?:"
    r"các\s+bạn\s+ơi|người\s+anh\s+em|anh\s+chị\s+em"
    r"|các\s+bạn|mấy\s+bạn|các\s+em|mấy\s+đứa|anh\s+chị|anh\s+em|các\s+bác|bà\s+con"
    r"|mọi\s+người|cả\s+nhà|bạn\s+ơi|tụi\s+mình|tụi\s+tui|bọn\s+mình|chúng\s+mình|chúng\s+ta"
    r"|(?<!một\s)(?<!hết\s)(?<!giật\s)(?<!chuyển\s)(?<!của\s)mình(?!\s+(?:mẩy|hạc))"
    r"|tôi|tui|tớ"
    r"|(?<!người\s)(?<!anh\s)(?<!chị\s)(?<!cô\s)(?<!ông\s)(?<!hắn\s)(?<!chúng\s)ta(?!\s+(?:ấy|đó))"
    r"|(?<!ông\s)(?<!bà\s)thầy(?!\s+(?:bói|cúng|mo|đồ|giáo|thuốc|lang|tu|cô))"
    r"|(?<!cái\s)cô(?!\s+(?:gái|ấy|ta|đơn|lập|chủ|bé|dâu|nàng|giáo|thư|nhân|y|dược))"
    r"|cậu(?!\s+(?:bé|ấy|ta|ấm|mợ))"
    r"|(?<!trẻ\s)(?<!trai\s)em(?!\s+(?:bé|út|trai|gái))"
    r"|(?<!tiếng\s)(?<!nước\s)(?<!người\s)(?<!chữ\s)anh(?!\s+(?:trai|hùng|ấy|ta|shipper|khách|tài|nhân))"
    r"|chị(?!\s+(?:gái|ấy|ta|khách|nhân))"
    r"|(?<!thằng\s)(?<!con\s)(?<!đứa\s)(?<!mấy\s)(?<!kết\s)bạn(?!\s+(?:bè|hàng|thân|học|cũ|đời|gái|trai|tui|tôi|mình|của))"
    r")(?![^\W_])",
    re.IGNORECASE | re.UNICODE,
)

PARTICLE_KEYS: tuple[str, ...] = (
    "nha", "nhé", "á", "nè", "đó", "thôi", "luôn", "ha", "hen",
    "ạ", "đấy", "nhỉ", "chứ", "chớ", "nghen", "nhen", "hén", "hỉ",
)
_PARTICLE_SET = frozenset(PARTICLE_KEYS)
_DEMONSTRATIVE_DO_PREV = frozenset({"sau", "lúc", "từ", "ở", "trong", "ngoài", "về", "do", "bước", "cách", "chỗ", "người", "thứ", "cái", "điều", "việc", "hôm", "ngày", "năm", "tháng", "tuần", "khi"})

SALES_PRICE_RE = re.compile(
    r"(?:\$\s*\d+(?:[.,]\d+)*"
    r"|\b\d+(?:[.,]\d+)*\s*(?:k|đ|đồng|vnd|vnđ|usd)(?![^\W_])"
    r"|\b\d+(?:[.,]\d+)*\s*(?:tr|triệu)\s*(?:\d+|/\s*(?:tháng|năm|gói|bộ|cái|sp|khóa|người|buổi))(?![^\W_])"
    r"|\bgiá\s+(?:chỉ\s+)?(?:từ\s+)?\d+(?:[.,]\d+)*)",
    re.IGNORECASE | re.UNICODE,
)
SALES_CTA_RE = re.compile(
    r"(?<![^\W_])(?:inbox|ib|đăng ký|đăng kí|mua ngay|mua hàng|đặt mua|đặt hàng|chốt đơn|báo giá|giảm giá|ưu đãi|combo|freeship|đặt lịch|order)(?![^\W_])",
    re.IGNORECASE | re.UNICODE,
)

_QUOTE_OPEN_RE = re.compile(
    r'^\s*(?:["“‘]|(?:anh|chị|em|bạn|khách|sếp|thầy|cô|bà|ông|tui|mình)\s+(?:nói|hỏi|nhắn|kêu|bảo)\s*:)',
    re.IGNORECASE | re.UNICODE,
)
_NUMBER_FIRST_RE = re.compile(
    r"^\s*(?:(?:hơn|gần|khoảng|đúng|chỉ|từ|sau|trước|trong)\s+)?\d",
    re.IGNORECASE | re.UNICODE,
)
_STORY_VERBS = (
    "đã|đang|vừa|mới|từng|hay|thường|có|đi|làm|ngồi|đứng|chạy|mở|đóng|gói|xem|coi|đọc|viết|gõ|"
    "nói|hỏi|nhắn|gặp|gọi|thấy|nghĩ|nhận|mua|bán|thử|dọn|tính|sửa|học|nghe|kể|chọn|bỏ|giữ|lấy|gửi|"
    "đến|tới|về|ra|vào|vô|dậy|ngủ|ăn|uống|pha|nấu|lái|chụp|quay|bắt|dừng|quyết|phát|tìm|kiểm|lọc|"
    "đo|cắt|đổi|tăng|giảm|ghé|trả|cầm|đặt|nhớ|quên|biết|hiểu|muốn|cần|phải|nên|không|ko|chưa|chẳng|"
    "cũng|lại|vẫn|định|sẽ|chốt|lên|xuống|đăng|ship|giao|test|check|lưu|tạo|xây|dùng|xài|nhập|xuất|"
    "bị|được|lỡ|đành|rút|thêm|kéo|đẩy|ôm|chờ|đợi|theo|tự|cứ|đáp|cười|khóc|than|chơi|nghỉ|thuê|tuyển|"
    "dạy|mời|tặng|soạn|rà|xếp|gom|nhặt"
)
_FIRST_PERSON_STORY_RE = re.compile(
    r"^\s*(?:[^\W_]+[,\s]+){0,4}"
    r"(?<!\bcủa\s)(?<![^\W_])"
    r"(?:mình|tôi|tui|(?<!\banh\s)(?<!\bchị\s)em|anh(?!\s+(?:em|chị)\b))"
    rf"\s+(?:{_STORY_VERBS})(?![^\W_])",
    re.IGNORECASE | re.UNICODE,
)

# Âm tiết tiếng Việt không dấu (chữ cái ASCII thuần) để tách từ tiếng Anh code-mix không cần từ điển ngoài.
_VI_ASCII_SYLLABLE_RE = re.compile(
    r"^(?:ngh|ch|gh|gi|kh|ng|nh|ph|qu|th|tr|[bcdghklmnpqrstvx])?"
    r"(?:[aeiouy]{1,3})"
    r"(?:ch|ng|nh|[cmnpt])?$"
)
_NON_VI_DIGRAPH_RE = re.compile(r"ea|ee|oo|ae|ei|ou|ey|oy|ck|sh|wh|wr|kn|gh[a-z]")
_NON_VI_ONSET_RE = re.compile(r"^(?:k[aou]|c[eiy]|g[ei])")
_VI_OO_EXCEPTIONS = frozenset({"xoong", "boong"})
_VN_ASCII_IGNORE = (
    corpus.CASUAL_SPELLINGS
    | frozenset({
        "vn", "vnd", "tphcm", "hcm", "hn", "ubnd", "sdt", "stk", "cmnd", "cccd", "bhxh",
        "thpt", "thcs", "kcn", "tnhh", "ctcp", "cty", "sp", "kh", "nv", "sl", "gd", "ck",
        "cod", "tp", "clb", "nxb", "hs", "sv", "gv", "bs", "ks", "ts", "ths", "pgs", "gs",
        "kg", "km", "cm", "mm", "ml", "gb", "mb", "hz", "ms", "usd", "vat", "ib", "cmt",
        "stt", "avt", "acc", "tk", "mk", "kq", "tl", "bt", "bth", "zalo", "fb", "ig", "dm",
        "pm", "ai", "uh", "um", "hm", "hmm", "ah", "oh", "ha", "hi", "he", "hu", "cn",
        "ae", "tr", "dt", "trc", "bh", "vk", "ck", "lm", "nc", "dzo", "dzui", "mn", "mng",
        "dc", "ko", "nhg", "r", "vs", "ntn", "lsao", "vietnam", "saigon", "hanoi", "danang",
    })
)
_EN_SHORT_LOANWORDS = frozenset({
    "ads", "app", "bot", "bug", "cap", "ceo", "chat", "chip", "crm", "cta", "dev", "doc",
    "erp", "fit", "hub", "kit", "kpi", "lag", "log", "mic", "mix", "net", "ops", "pic",
    "ping", "pro", "rep", "roi", "saas", "seo", "sub", "sync", "tag", "tech", "tip", "top",
    "vip", "web", "key", "pay", "buy", "day", "run", "map", "tap", "hot", "cut", "set", "get",
    "coach", "rich", "brief", "hook", "lead", "sale", "sales", "team", "tool", "scale", "pitch",
})
_LAUGH_EXT_RE = re.compile(r"^(?:(?:ha|hi|he|hu|ka|ke){2,}|k{2,}|hix+|huhu+|haha+|hihi+)$", re.IGNORECASE)
_STRETCHED_VI_RE = re.compile(r"^([a-z]+?)([aeiouy])\2{2,}$", re.IGNORECASE)

# Tách hư từ ngữ pháp thuần vs tiểu từ/khẩu khí (giữ tiểu từ khẩu khí khi rút signature_phrases)
PURE_GRAMMAR_STOPWORDS: frozenset[str] = frozenset({
    "và", "là", "của", "các", "những", "một", "được", "đã", "đang", "sẽ", "với", "cho",
    "từ", "đến", "về", "tại", "ở", "trong", "ngoài", "khi", "này", "kia", "có", "để", "hay",
    "hoặc", "như", "bằng", "theo", "trên", "dưới", "giữa", "sau", "trước", "vào", "ra", "lên",
    "xuống", "qua", "lại", "nên", "vì", "do", "bởi", "nếu", "mà", "nhưng", "còn", "cũng",
    "vẫn", "đều", "rất", "quá", "hơn", "nhất", "phải", "cần", "không", "chưa", "chẳng",
    "the", "and", "of", "to", "in", "for", "with", "is", "are", "was", "that", "this", "it",
})
VOICE_DISCOURSE_MARKERS: frozenset[str] = frozenset({
    "nha", "nhé", "á", "ạ", "nè", "hen", "hén", "nghen", "nhen", "đấy", "nhỉ", "chứ", "chớ",
    "thiệt", "thật", "luôn", "thôi", "vậy", "hông", "hổng", "chả", "rứa", "răng", "dạ",
    "gọn", "tính", "nói", "kể", "bữa", "hồi", "xong", "ngộ", "khổ", "coi", "xài", "mấy",
})
STOPWORDS: frozenset[str] = frozenset(corpus.FUNCTION_WORDS) | persona_mod._STOPWORDS_DIFF

FORMAT_LABELS: dict[str, str] = {
    "micro": "micro (<40 từ)",
    "short": "short (40–150 từ)",
    "long": "long (>150 từ)",
    "sales": "sales (có giá/CTA bán hàng)",
}

# Regex spacing & typography
_LIST_MARKER_RE = re.compile(r"^([-•*+–—👉→✓✔▪▸]|(?:\d{1,2}[.)/]))\s+(?=\S)")
_BULLET_PRIORITY = ("-", "•", "1.", "1)", "1/", "→", "👉", "*", "+", "–", "✓", "✔", "▪", "▸", "—")
_EMOTICON_RE = re.compile(r"(?::\)+|=\)+|:\(+|=\(+|;\)+|:[vV](?![0-9A-Za-zÀ-ỹ])|=[vV](?![0-9A-Za-zÀ-ỹ])|:D\b|:P\b|:3\b|<3|\^\^)")
_HASHTAG_RE = re.compile(r"(?<!\w)#(?![0-9]+\b)[^\W_]\w*", re.UNICODE)
_TIME_TOKEN_RE = re.compile(r"\b\d{1,2}:\d{2}(?::\d{2})?\b")
_DATE_TOKEN_RE = re.compile(r"\b\d{1,2}[/.]\d{1,2}(?:[/.]\d{2,4})?\b")
_NUM_SEP_RE = re.compile(r"\b\d+(?:[.,]\d+)+\b")
_ABBR_DOT_RE = re.compile(r"\b(?:TP|Tp|TS|ThS|PGS|GS|BS|KS|Mr|Ms|Dr|Q|P)\.(?=\s*[A-ZÀ-Ỹ0-9])|v\.v\.")
_ELLIPSIS_RE = re.compile(r"\.{2,}|…")
_PARENS_PAIR_RE = re.compile(r"\([^()\n]{1,240}\)")
_QUOTE_PAIR_RE = re.compile(r'(?:"[^"\n]{1,280}"|“[^”\n]{1,280}”)')
_DIGIT_TOKEN_RE = re.compile(r"\b\d+(?:[.,:/]\d+)*(?:k|tr|đ|%|h)?\b", re.IGNORECASE)
_TECH_ACRONYMS = frozenset({
    "AI", "SME", "CEO", "CTO", "CFO", "KPI", "ROAS", "ROI", "CRM", "ERP", "SEO", "AEO", "GEO",
    "COD", "SKU", "VND", "VNĐ", "USD", "TPHCM", "HCM", "HN", "FB", "OA", "API", "SQL", "RAM",
    "CPU", "GPU", "VPS", "MCP", "CLI", "SDK", "UI", "UX", "QA", "QC", "B2B", "B2C", "P&L", "OKR",
    "HTML", "CSS", "JSON", "CSV", "PDF", "DOCX", "URL", "HTTP", "HTTPS", "RSS", "NFC", "NFD",
})
_CASUAL_ABBR_SET = frozenset({
    "ko", "k", "kh", "dc", "đc", "mn", "mng", "ae", "nhg", "trc", "vs", "ntn", "bt", "bth",
    "ib", "cmt", "stt", "sp", "kh", "nv", "sl", "cty", "ngta", "r", "cx", "đg", "lm", "nc",
})
_RHYTHM_LABELS: dict[str, str] = {
    "micro_single_punch": "1 khối nén gọn (<40 từ, không tách đoạn)",
    "couplet_breath": "nhịp cặp dòng (2 dòng liền \\n, cách cụm bằng dòng trống \\n\\n)",
    "staircase_1_list_1": "bậc thang 1–List–1 (mở 1 khối gọn → thân liệt kê → chốt 1 khối ngắn)",
    "prose_anchor_asymmetric": "văn xuôi bất đối xứng (đoạn phân tích đầy đặn xen câu neo ngắn ≤10 từ)",
    "airy_staccato": "nhịp thoáng ngắn (nhiều khối 1 dòng ≤18 từ tách dòng trống)",
    "compact_cards": "khối gọn đều tay (các thẻ ngắn ≤35 từ, không tường chữ)",
    "balanced_blocks": "khối cân bằng vừa mắt (18–35 từ/khối)",
}


def get_unslop_home() -> pathlib.Path:
    return persona_mod.get_unslop_home()


def _voice_pack_dir(label: str) -> pathlib.Path:
    root = get_unslop_home() / "voices"
    if root.is_symlink():
        raise ValueError("Thư mục voices không hợp lệ (không chấp nhận symlink).")
    safe = corpus.validate_label(label)
    vdir = root / safe
    if vdir.is_symlink():
        raise ValueError(f"Thư mục voice pack '{safe}' không hợp lệ (không chấp nhận symlink).")
    resolved_root = root.resolve()
    resolved_vdir = vdir.resolve()
    if resolved_vdir == resolved_root or not resolved_vdir.is_relative_to(resolved_root):
        raise ValueError("Đường dẫn voice pack nằm ngoài thư mục hợp lệ.")
    return vdir


def voice_pack_path(label: str) -> pathlib.Path:
    vdir = _voice_pack_dir(label)
    pack_file = vdir / "pack.json"
    if pack_file.is_symlink():
        raise ValueError(f"Tệp voice pack '{label}' không hợp lệ (không chấp nhận symlink).")
    resolved_vdir = vdir.resolve()
    resolved_pack = pack_file.resolve()
    if not resolved_pack.is_relative_to(resolved_vdir):
        raise ValueError("Đường dẫn tệp voice pack nằm ngoài thư mục hợp lệ.")
    return pack_file


def _nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text)


def _safe_div(num: float, den: float, default: float = 0.0) -> float:
    return (num / den) if den > 0 else default


def _q(vals: list[float], q: float) -> float:
    return float(corpus._quantile(sorted(vals), q)) if vals else 0.0


def _clamp(val: float, lo: float = 0.0, hi: float = 100.0) -> float:
    return max(lo, min(hi, val))


def _fmt_num(x: float) -> str:
    return f"{x:.1f}".rstrip("0").rstrip(".")


def _safe_float(val: Any, default: float = 0.0) -> float:
    if val is None or isinstance(val, bool):
        return default
    try:
        x = float(val)
    except (TypeError, ValueError):
        return default
    return x if math.isfinite(x) else default


def _word_count(text: str) -> int:
    return len(core.WORD_RE.findall(_nfc(text)))


def is_sales_post(text: str) -> bool:
    norm = _nfc(text)
    return bool(SALES_PRICE_RE.search(norm) or SALES_CTA_RE.search(norm))


def classify_format(text: str, word_count: int | None = None) -> str:
    """Phân loại 1 bài vào đúng 1 trong 4 nhóm: sales, micro, short, long."""
    norm = _nfc(text)
    if is_sales_post(norm):
        return "sales"
    wc = _word_count(norm) if word_count is None else word_count
    if wc < MICRO_MAX_WORDS:
        return "micro"
    if wc <= SHORT_MAX_WORDS:
        return "short"
    return "long"


def _clean_layout_text(text: str) -> str:
    norm = _nfc(text).replace("\r\n", "\n").replace("\r", "\n")
    norm = re.sub(r"[ \t]+\n", "\n", norm)
    norm = re.sub(r"\n[ \t]+", "\n", norm)
    norm = re.sub(r"\n{3,}", "\n\n", norm)
    return norm.strip()


def _word_trigrams(tokens: list[str]) -> frozenset[tuple[str, ...]]:
    if not tokens:
        return frozenset()
    n = min(3, len(tokens))
    return frozenset(tuple(tokens[i:i + n]) for i in range(len(tokens) - n + 1))


def _jaccard(a: frozenset[Any], b: frozenset[Any]) -> float:
    if not a and not b:
        return 0.0
    union = len(a | b)
    return (len(a & b) / union) if union else 0.0


def _select_mmr(candidates: list[dict[str, Any]], k: int, *, lam: float = MMR_LAMBDA) -> list[dict[str, Any]]:
    """Xếp theo tương tác (nếu có), sau đó chọn k bài đa dạng bằng MMR trên 3-gram Jaccard."""
    if not candidates or k <= 0:
        return []
    ordered = sorted(candidates, key=lambda d: (-d["engagement"], d["_key"]))
    max_eng = ordered[0]["engagement"]
    if max_eng > 0.0:
        max_log = math.log1p(max_eng)
        rel = [math.log1p(d["engagement"]) / max_log for d in ordered]
    else:
        rel = [1.0] * len(ordered)

    remaining = list(range(len(ordered)))
    selected: list[dict[str, Any]] = []
    selected_grams: list[frozenset[tuple[str, ...]]] = []
    while remaining and len(selected) < k:
        if not selected:
            best_pos = 0
        else:
            best_pos = 0
            best_score = -math.inf
            for pos, idx in enumerate(remaining):
                grams = ordered[idx]["_grams"]
                max_sim = max(_jaccard(grams, sg) for sg in selected_grams)
                score = lam * rel[idx] - (1.0 - lam) * max_sim
                if score > best_score + 1e-12:
                    best_score = score
                    best_pos = pos
        chosen = ordered[remaining.pop(best_pos)]
        selected.append(chosen)
        selected_grams.append(chosen["_grams"])

    return [
        {"text": d["text"], "word_count": d["word_count"], "engagement": d["engagement"]}
        for d in selected
    ]


def _classify_opener(text: str, sents: list[dict[str, Any]]) -> str:
    norm = _nfc(text)
    lines = [ln.strip() for ln in norm.split("\n") if ln.strip()]
    first_line = lines[0] if lines else ""
    first_sent = sents[0]["text"].strip() if sents else first_line
    if first_line.endswith("?") or first_sent.endswith("?"):
        return "question"
    if _QUOTE_OPEN_RE.match(first_line):
        return "quote"
    if _NUMBER_FIRST_RE.match(first_line):
        return "number_first"
    if _FIRST_PERSON_STORY_RE.match(first_line) or _FIRST_PERSON_STORY_RE.match(first_sent):
        return "first_person_story"
    return "bold_claim"


def _is_english_atom(atom: str, *, has_vi_diacritics: bool) -> bool:
    if len(atom) < 2 or not atom.isascii() or not atom.isalpha():
        return False
    if atom in _VN_ASCII_IGNORE or corpus.LAUGH_RE.fullmatch(atom) or _LAUGH_EXT_RE.fullmatch(atom):
        return False
    # Chữ kéo dài cảm thán tiếng Việt (nhaaaa, neeee, uiiii)
    m_st = _STRETCHED_VI_RE.match(atom)
    if m_st and _VI_ASCII_SYLLABLE_RE.fullmatch(m_st.group(1) + m_st.group(2)):
        return False
    if atom in _EN_SHORT_LOANWORDS:
        return True
    if _NON_VI_ONSET_RE.match(atom):
        return True
    if atom not in _VI_OO_EXCEPTIONS and _NON_VI_DIGRAPH_RE.search(atom):
        return True
    # Trong văn bản tiếng Việt có dấu, âm tiết tiếng Việt kết thúc bằng phụ âm tắc (-p/-t/-c/-ch)
    # BẮT BUỘC phải có dấu sắc hoặc dấu nặng (không tồn tại ở dạng ASCII ngang)
    if has_vi_diacritics and re.search(r"(?:ch|[ptc])$", atom):
        return True
    return not _VI_ASCII_SYLLABLE_RE.fullmatch(atom)


def _is_english_token(tok: str, *, has_vi_diacritics: bool = True) -> bool:
    low = _nfc(tok).lower().strip()
    if len(low) < 2 or not low.isascii():
        return False
    if low.isalpha():
        return _is_english_atom(low, has_vi_diacritics=has_vi_diacritics)
    # Hỗ trợ từ ghép gạch nối / lược âm tiếng Anh: start-up, check-in, e-commerce, don't, it's
    if "-" in low or "'" in low or "’" in low:
        parts = [p for p in re.split(r"[-'’]+", low) if p]
        if len(parts) >= 2 and all(p.isalpha() for p in parts):
            return any(_is_english_atom(p, has_vi_diacritics=has_vi_diacritics) for p in parts if len(p) >= 2)
    return False


def _extract_sentence_end_particle(words: list[str]) -> str | None:
    if not words:
        return None
    # Bỏ qua chuỗi cười chữ hoặc hashtag ở tận cuối câu (vd "đỡ cực hẳn nha kkk")
    end_idx = len(words) - 1
    while end_idx >= 0:
        w_low = words[end_idx].lower()
        if corpus.LAUGH_RE.fullmatch(w_low) or _LAUGH_EXT_RE.fullmatch(w_low):
            end_idx -= 1
            continue
        break
    if end_idx < 0:
        return None
    last_w = words[end_idx].lower()
    if last_w not in _PARTICLE_SET:
        return None
    prev_w = words[end_idx - 1].lower() if end_idx >= 1 else ""
    if last_w == "đó" and prev_w in _DEMONSTRATIVE_DO_PREV:
        return None
    if last_w == "ha" and prev_w.isdigit():
        return None
    return last_w


def _format_moves_bullets(moves: dict[str, Any]) -> list[str]:
    """Biến số đo corpus thành 6–10 gạch đầu dòng tiếng Việt ngắn gọn, LLM làm theo được ngay."""
    bullets: list[str] = []

    opener_dist: dict[str, float] = moves["opener_types"]
    ranked_openers = sorted(opener_dist.items(), key=lambda kv: (-kv[1], kv[0]))
    top_openers = [(k, v) for k, v in ranked_openers if v > 0][:2]
    if top_openers:
        parts = [f"{OPENER_LABELS[k]} ({v:.0%})" for k, v in top_openers]
        bullets.append(f"Mở bài: ưu tiên {', xen '.join(parts)}.")
    else:
        bullets.append("Mở bài: vào thẳng chi tiết hoặc nhận định cụ thể, không rào đón.")

    lang = str(moves.get("language") or "vi")
    pron_shares: dict[str, float] = moves.get("en_pronoun_shares") or {} if lang == "en" else moves["pronoun_shares"]
    ranked_prons = sorted(((k, v) for k, v in pron_shares.items() if v > 0), key=lambda kv: (-kv[1], kv[0]))
    pair_info = moves.get("pronoun_pair") if isinstance(moves.get("pronoun_pair"), dict) else None
    if ranked_prons:
        top_prons = ranked_prons[:3]
        p_str = ", ".join(f"'{k}' ({v:.0%})" for k, v in top_prons)
        if pair_info and pair_info.get("pair_label"):
            bullets.append(
                f"Xưng hô (khóa cứng cặp '{pair_info['pair_label']}'): dùng chính {p_str}; giữ nhất quán suốt bài, không trượt ngôi giữa chừng."
            )
        else:
            bullets.append(f"Xưng hô: dùng chính {p_str}; giữ nhất quán suốt bài.")
    else:
        bullets.append("Xưng hô: hạn chế xưng ngôi thứ nhất/hai, kể thẳng sự việc.")

    if lang != "en":
        particles: dict[str, float] = moves["particles_per_100_sentences"]
        top_part = sorted(((k, v) for k, v in particles.items() if v > 0), key=lambda kv: (-kv[1], kv[0]))[:4]
        if top_part:
            pt_str = ", ".join(f"'{k}' (~{_fmt_num(v)}/100 câu)" for k, v in top_part)
            bullets.append(f"Trợ từ cuối câu: thỉnh thoảng chốt câu bằng {pt_str}; không rải đều mọi câu.")
        else:
            bullets.append("Trợ từ cuối câu: không rải trợ từ cuối câu (nha/nhé/á/nè/đấy/nhỉ/ạ/hen).")

    med_s = moves["median_sentence_words"]
    bullets.append(f"Độ dài câu: trung vị khoảng {_fmt_num(med_s)} từ/câu; xen câu ngắn gãy gọn với câu kể dài hơn.")

    med_p = moves["median_paragraph_sentences"]
    if med_p >= 2.5:
        p_note = "giữ mạch lập luận liền khối nhiều câu như bài mẫu, không chặt vụn từng câu"
    else:
        p_note = "tách ý thoáng mắt theo nhịp của bài mẫu"
    bullets.append(f"Độ dài đoạn: trung vị khoảng {_fmt_num(med_p)} câu/đoạn; {p_note}.")

    one_share = moves["one_sentence_paragraph_share"]
    if one_share < 0.15:
        bullets.append(f"Đoạn 1 câu: dùng ít (~{one_share:.0%} số đoạn), ưu tiên đoạn liền mạch nhiều câu.")
    else:
        bullets.append(f"Đoạn 1 câu: khoảng {one_share:.0%} số đoạn chỉ dài 1 câu để ngắt nhịp hoặc nhấn ý.")

    cm_rate = moves["english_code_mix_rate"]
    if lang == "en":
        bullets.append("Ngôn ngữ bài mẫu: tiếng Anh — giữ nhịp/cấu trúc đặc trưng khi viết tiếng Anh hoặc bản địa hóa tự nhiên khi chuyển ngữ sang tiếng Việt.")
    elif cm_rate < 0.02:
        cm_note = "giữ thuần Việt, chỉ dùng từ tiếng Anh khi là thuật ngữ bắt buộc"
        bullets.append(f"Pha tiếng Anh (code-mix): ~{cm_rate:.1%} số từ — {cm_note}.")
    elif cm_rate <= 0.12:
        cm_note = "chêm tự nhiên đúng mức như bài mẫu, không dịch gượng"
        bullets.append(f"Pha tiếng Anh (code-mix): ~{cm_rate:.1%} số từ — {cm_note}.")
    else:
        cm_note = "pha tiếng Anh khá thoáng theo ngữ cảnh chuyên môn"
        bullets.append(f"Pha tiếng Anh (code-mix): ~{cm_rate:.1%} số từ — {cm_note}.")

    emoji_p100 = moves["emoji_per_100_words"]
    if emoji_p100 == 0.0:
        bullets.append("Emoji: 0/100 từ — không dùng emoji.")
    elif emoji_p100 < 1.5:
        bullets.append(f"Emoji: ~{_fmt_num(emoji_p100)}/100 từ — dùng rất tiết chế, chỉ 1–2 biểu tượng nếu cần.")
    else:
        bullets.append(f"Emoji: ~{_fmt_num(emoji_p100)}/100 từ — rải vừa tay theo nhịp bài mẫu.")

    ctas: list[str] = moves["cta_style_examples"]
    if ctas:
        sample_str = "; ".join(f'"{c}"' for c in ctas[:3])
        bullets.append(f"Kiểu câu kết / CTA: tham khảo nhịp của {sample_str} (học cách kết, không chép nguyên câu).")

    return bullets


def _measure_moves(docs: list[dict[str, Any]]) -> dict[str, Any]:
    n_docs = len(docs)
    opener_counts: Counter[str] = Counter()
    pron_counts: Counter[str] = Counter()
    en_pron_counts: Counter[str] = Counter()
    particle_counts: Counter[str] = Counter()
    vi_docs = 0
    all_sent_lens: list[int] = []
    all_para_sents: list[int] = []
    total_words = 0
    total_alpha_words = 0
    english_words = 0
    total_emojis = 0
    ending_candidates: list[tuple[bool, float, str, str]] = []

    for d in docs:
        text = _nfc(d["text"])
        has_vi = _is_vi_text(text)
        if has_vi:
            vi_docs += 1
        toks = d.get("_tokens") or corpus._tokens(text)
        total_words += int(d.get("word_count") or _word_count(text))
        total_emojis += len(core.EMOJI_RE.findall(text))
        for tok in toks:
            if any(ch.isalpha() for ch in tok):
                total_alpha_words += 1
                if _is_english_token(tok, has_vi_diacritics=has_vi):
                    english_words += 1

        masked = core._mask_quoted_text(text)
        if has_vi:
            for m in _PRONOUN_RE.finditer(masked):
                raw_m = m.group(0)
                # Tránh bắt danh từ riêng "Anh" viết hoa giữa câu (vd "nước Anh", "tiếng Anh")
                if raw_m == "Anh" and m.start() > 0 and masked[m.start() - 1] not in "\n.!?…(":
                    continue
                key = re.sub(r"\s+", " ", raw_m.lower()).strip()
                if key in PRONOUN_KEYS:
                    pron_counts[key] += 1
        else:
            en_pron_counts["I"] += _count_en_self_i(masked)
            en_pron_counts["we"] += _count_en_token(_EN_SELF_WE_RE, masked)
            en_pron_counts["you"] += _count_en_token(_EN_AUD_YOU_RE, masked)

        sents = core.split_sentences(text)
        opener_counts[_classify_opener(text, sents)] += 1
        for s in sents:
            all_sent_lens.append(int(s["word_count"]))
            if has_vi:
                part = _extract_sentence_end_particle(s["words"])
                if part:
                    particle_counts[part] += 1

        norm_layout = _clean_layout_text(text)
        paras = [blk.strip() for blk in norm_layout.split("\n\n") if blk.strip()] if norm_layout else []
        for p in paras:
            if core.SEP_LINE_RE.match(p):
                continue
            p_sents = core.split_sentences(p)
            if p_sents:
                all_para_sents.append(len(p_sents))

        if sents:
            last_sent = re.sub(r"\s+", " ", sents[-1]["text"]).strip()
            if last_sent:
                low_last = last_sent.lower()
                is_cta = bool(last_sent.endswith("?") or corpus.CTA_RE.search(low_last) or SALES_CTA_RE.search(low_last))
                clipped = (last_sent[:157].rstrip() + "...") if len(last_sent) > 160 else last_sent
                ending_candidates.append((not is_cta, -float(d.get("engagement") or 0.0), str(d.get("_key") or ""), clipped))

    opener_types = {k: round(_safe_div(opener_counts[k], n_docs), 4) for k in OPENER_TYPES}
    is_en_corpus = (n_docs > 0) and (vi_docs < max(1, n_docs // 3))
    lang_code = "en" if is_en_corpus else "vi"
    total_prons = sum(pron_counts.values())
    pronoun_shares = {k: round(_safe_div(pron_counts[k], total_prons), 4) for k in PRONOUN_KEYS}
    total_en_prons = sum(en_pron_counts.values())
    en_pronoun_shares = {k: round(_safe_div(en_pron_counts[k], total_en_prons), 4) for k in EN_PRONOUN_KEYS}
    if is_en_corpus:
        best_self = max(((k, en_pron_counts[k]) for k in EN_SELF_PRONOUNS if en_pron_counts[k] > 0), key=lambda kv: (kv[1], kv[0]), default=None)
        best_aud = max(((k, en_pron_counts[k]) for k in EN_AUDIENCE_PRONOUNS if en_pron_counts[k] > 0), key=lambda kv: (kv[1], kv[0]), default=None)
    else:
        best_self = max(((k, pron_counts[k]) for k in SELF_PRONOUNS if pron_counts[k] > 0), key=lambda kv: (kv[1], kv[0]), default=None)
        best_aud = max(((k, pron_counts[k]) for k in AUDIENCE_PRONOUNS if pron_counts[k] > 0), key=lambda kv: (kv[1], kv[0]), default=None)
    pronoun_pair: dict[str, str | None] = {
        "self": best_self[0] if best_self else None,
        "audience": best_aud[0] if best_aud else None,
        "pair_label": (f"{best_self[0]} – {best_aud[0]}" if (best_self and best_aud) else (best_self[0] if best_self else (best_aud[0] if best_aud else None))),
    }

    n_sents = len(all_sent_lens)
    raw_particles = [
        (k, round(_safe_div(particle_counts[k] * 100.0, n_sents), 2))
        for k in PARTICLE_KEYS
    ]
    raw_particles.sort(key=lambda kv: (-kv[1], kv[0]))
    particles_per_100 = dict(raw_particles)

    ending_candidates.sort(key=lambda row: (row[0], row[1], row[2]))
    cta_examples: list[str] = []
    seen_cta: set[str] = set()
    for _, _, _, snippet in ending_candidates:
        sig = snippet.lower()
        if sig in seen_cta:
            continue
        seen_cta.add(sig)
        cta_examples.append(snippet)
        if len(cta_examples) >= 5:
            break

    n_paras = len(all_para_sents)
    moves: dict[str, Any] = {
        "language": lang_code,
        "opener_types": opener_types,
        "pronoun_shares": pronoun_shares,
        "en_pronoun_shares": en_pronoun_shares,
        "pronoun_pair": pronoun_pair,
        "particles_per_100_sentences": particles_per_100,
        "english_code_mix_rate": round(_safe_div(english_words, total_alpha_words), 4),
        "emoji_per_100_words": round(_safe_div(total_emojis * 100.0, total_words), 2),
        "median_sentence_words": round(float(statistics.median(all_sent_lens)), 2) if all_sent_lens else 0.0,
        "median_paragraph_sentences": round(float(statistics.median(all_para_sents)), 2) if all_para_sents else 0.0,
        "one_sentence_paragraph_share": round(_safe_div(sum(1 for c in all_para_sents if c == 1), n_paras), 4),
        "cta_style_examples": cta_examples,
    }
    moves["bullets"] = _format_moves_bullets(moves)
    return moves


# ---------------------------------------------------------------------------
# User-DNA Layer 1: Spacing & Visual Layout DNA
# ---------------------------------------------------------------------------

def _normalize_bullet_marker(raw_marker: str) -> str:
    if re.match(r"^\d{1,2}\.$", raw_marker):
        return "1."
    if re.match(r"^\d{1,2}\)$", raw_marker):
        return "1)"
    if re.match(r"^\d{1,2}/$", raw_marker):
        return "1/"
    return raw_marker


def _classify_doc_rhythm(
    words_total: int,
    block_words: list[int],
    block_lines: list[int],
    n_sgl: int,
    n_dbl: int,
    has_list: bool,
) -> str:
    n_blk = len(block_words)
    if n_blk <= 1 and words_total < MICRO_MAX_WORDS:
        return "micro_single_punch"
    med_lpb = float(statistics.median(block_lines)) if block_lines else 1.0
    if n_sgl > 0 and n_dbl > 0 and (1.6 <= med_lpb <= 2.5) and not has_list:
        return "couplet_breath"
    if has_list and n_blk >= 3 and block_words[0] <= 18 and block_words[-1] <= 22:
        return "staircase_1_list_1"
    bsd = statistics.pstdev(block_words) if n_blk >= 2 else 0.0
    if block_words and max(block_words) >= 35 and bsd >= 11.0 and any(w <= 10 for w in block_words):
        return "prose_anchor_asymmetric"
    med_bw = float(statistics.median(block_words)) if block_words else 0.0
    if n_blk >= 4 and med_bw <= 18.0 and all(lb == 1 for lb in block_lines):
        return "airy_staccato"
    if n_blk >= 3 and block_words and max(block_words) <= 35 and bsd < 9.0:
        return "compact_cards"
    return "balanced_blocks"


def _format_spacing_bullets(sd: dict[str, Any]) -> list[str]:
    bullets: list[str] = []
    ns = sd["newline_style"]
    bp25, bp50, bp75 = sd["blocks_per_post_p25"], sd["blocks_per_post_p50"], sd["blocks_per_post_p75"]
    wp25, wp50, wp75 = sd["block_words_p25"], sd["block_words_p50"], sd["block_words_p75"]
    if ns == "single_block":
        bullets.append(f"Ngắt dòng: viết gọn trong 1 khối liền ({_fmt_num(wp25)}–{_fmt_num(wp75)} từ), không tách đoạn, không chèn dòng trống.")
    elif ns == "double":
        bullets.append(
            f"Ngắt dòng & số khối: chia ~{_fmt_num(bp25)}–{_fmt_num(bp75)} khối (trung vị {_fmt_num(bp50)} khối), "
            f"cách giữa các khối bằng đúng 1 dòng trống (\\n\\n), tỷ lệ dòng trống ~{sd['blank_line_ratio']:.0%}."
        )
    elif ns == "mixed" and sd["lines_per_block_p50"] >= 1.8:
        bullets.append(
            f"Nhịp cụm dòng: gom ~{_fmt_num(sd['lines_per_block_p50'])} dòng đi liền bằng xuống dòng đơn (\\n), "
            f"rồi cách 1 dòng trống (\\n\\n) sang cụm kế tiếp (~{_fmt_num(bp50)} cụm/bài)."
        )
    elif ns == "single":
        bullets.append("Ngắt dòng: tách ý bằng xuống dòng đơn (\\n), không chèn dòng trống (\\n\\n) giữa mọi câu.")
    else:
        bullets.append(
            f"Ngắt dòng: pha giữa xuống dòng đơn và dòng trống (~{_fmt_num(bp50)} khối/bài, tỷ lệ dòng trống ~{sd['blank_line_ratio']:.0%})."
        )

    hw, hc = sd["hook_line_words_p50"], sd["hook_line_chars_p50"]
    if sd["standalone_hook_rate"] >= 0.5:
        extra = ""
        if sd["opening_short_run_p50"] >= 2.0:
            extra = f"; mở đà bằng {int(round(sd['opening_short_run_p50']))} khối ngắn liên tiếp (≤15 từ) rồi mới vào thân dài"
        bullets.append(
            f"Dòng mở bài (Hook): đứng độc lập thành khối 1 khoảng {_fmt_num(hw)} từ (~{int(round(hc))} ký tự), cách phần sau 1 dòng trống{extra}."
        )
    else:
        bullets.append(f"Dòng mở bài (Hook): đi liền ngay trong đoạn đầu (~{_fmt_num(hw)} từ, ~{int(round(hc))} ký tự), không tách dòng tiêu đề rời.")

    bsd = sd["block_words_sd"]
    punch = sd["punchline_block_rate"]
    wall = sd["wall_block_rate"]
    if bsd >= 10.0 and punch >= 0.12:
        bullets.append(
            f"Độ dài khối & độ lệch (bSD={_fmt_num(bsd)}): khung {_fmt_num(wp25)}–{_fmt_num(wp75)} từ (trung vị {_fmt_num(wp50)}), "
            f"tạo tương phản rõ bằng cách xen đoạn đầy đặn ({_fmt_num(wp75)}+ từ) với ~{punch:.0%} câu neo ngắn ≤10 từ đứng riêng dòng."
        )
    elif wall <= 0.05 and wp75 < 40.0:
        cap = max(35, int(round(wp75 * 1.25)))
        bullets.append(
            f"Độ dài khối (bSD={_fmt_num(bsd)}): giữ trong dải {_fmt_num(wp25)}–{_fmt_num(wp75)} từ (trung vị {_fmt_num(wp50)}), "
            f"không để khối nào vượt quá {cap} từ."
        )
    else:
        bullets.append(f"Độ dài khối (bSD={_fmt_num(bsd)}): giữ trong dải {_fmt_num(wp25)}–{_fmt_num(wp75)} từ (trung vị {_fmt_num(wp50)} từ/khối).")

    b_rate = sd["bullet_post_rate"]
    marker = sd["preferred_bullet_marker"]
    if b_rate >= 0.25 and marker:
        bullets.append(f"Danh sách / Bullet: ~{b_rate:.0%} bài mẫu có liệt kê; dùng đúng ký hiệu `{marker}` ở đầu dòng.")
    elif b_rate < 0.10:
        bullets.append("Danh sách / Bullet: không dùng gạch đầu dòng hay đánh số — viết văn xuôi thuần như bài mẫu.")
    else:
        m_hint = f" (ưu tiên `{marker}`)" if marker else ""
        bullets.append(f"Danh sách / Bullet: dùng rất tiết chế (~{b_rate:.0%} bài mẫu{m_hint}).")

    div_rate = _safe_float(sd.get("section_divider_rate"), 0.0)
    div_mark = sd.get("preferred_section_divider")
    div_note = f"; ngắt hồi bằng `{div_mark}` đứng riêng 1 dòng (~{div_rate:.0%} bài mẫu)" if (div_rate >= 0.15 and div_mark) else ""
    pat = sd["rhythm_archetype_pattern"]
    bullets.append(
        f"Khuôn nhịp tổng thể: {_RHYTHM_LABELS.get(pat, pat)}{div_note}; khối kết bài dài khoảng {_fmt_num(sd['closing_block_words_p50'])} từ."
    )
    return bullets


def _measure_spacing_dna(docs: list[dict[str, Any]]) -> dict[str, Any]:
    sum_dbl = 0
    sum_sgl = 0
    blank_ratios: list[float] = []
    blocks_per_post: list[float] = []
    all_bw: list[float] = []
    all_lpb: list[float] = []
    intra_sds: list[float] = []
    hook_words: list[float] = []
    hook_chars: list[float] = []
    closing_words: list[float] = []
    opening_runs: list[float] = []
    elig_standalone = 0
    standalone_hits = 0
    list_posts = 0
    bullet_markers: Counter[str] = Counter()
    divider_posts = 0
    divider_markers: Counter[str] = Counter()
    rhythm_counts: Counter[str] = Counter()

    for d in docs:
        norm = _clean_layout_text(str(d.get("text") or ""))
        if not norm:
            continue
        n_dbl = len(re.findall(r"\n\n", norm))
        n_sgl = len(re.findall(r"(?<!\n)\n(?!\n)", norm))
        sum_dbl += n_dbl
        sum_sgl += n_sgl

        raw_lines = norm.split("\n")
        blank_ratios.append(_safe_div(sum(1 for ln in raw_lines if not ln), len(raw_lines)))
        nonempty = [ln for ln in raw_lines if ln]
        if nonempty:
            hook_words.append(float(len(core.WORD_RE.findall(nonempty[0]))))
            hook_chars.append(float(len(nonempty[0])))

        doc_dividers = [ln.strip() for ln in nonempty if core.SEP_LINE_RE.match(ln.strip())]
        if doc_dividers:
            divider_posts += 1
            divider_markers.update(doc_dividers)

        blocks = [b for b in norm.split("\n\n") if b and not core.SEP_LINE_RE.match(b)]
        d_bw: list[int] = []
        d_lpb: list[int] = []
        doc_markers: list[str] = []
        for b in blocks:
            blines = [ln for ln in b.split("\n") if ln]
            bw = len(core.WORD_RE.findall(b))
            if bw > 0:
                d_bw.append(bw)
                d_lpb.append(len(blines))
            for ln in blines:
                m_lst = _LIST_MARKER_RE.match(ln)
                if m_lst:
                    doc_markers.append(_normalize_bullet_marker(m_lst.group(1)))

        has_list = len(doc_markers) >= 2
        if has_list:
            list_posts += 1
            bullet_markers.update(doc_markers)

        if d_bw:
            blocks_per_post.append(float(len(d_bw)))
            all_bw.extend(float(w) for w in d_bw)
            all_lpb.extend(float(lb) for lb in d_lpb)
            closing_words.append(float(d_bw[-1]))
            if len(d_bw) >= 2:
                intra_sds.append(float(statistics.pstdev(d_bw)))
            if len(nonempty) >= 2:
                elig_standalone += 1
                if len(d_bw) >= 2 and d_lpb[0] == 1:
                    standalone_hits += 1
            run = 0
            for idx_b, (bw, lb) in enumerate(zip(d_bw, d_lpb)):
                first_ln_blk = blocks[idx_b].split("\n")[0] if idx_b < len(blocks) else ""
                if bw <= 15 and lb == 1 and not _LIST_MARKER_RE.match(first_ln_blk):
                    run += 1
                else:
                    break
            opening_runs.append(float(run))
            rhythm_counts[_classify_doc_rhythm(sum(d_bw), d_bw, d_lpb, n_sgl, n_dbl, has_list)] += 1

    tot_nl = sum_dbl + sum_sgl
    dbl_share = _safe_div(sum_dbl, tot_nl)
    sgl_share = _safe_div(sum_sgl, tot_nl)
    if tot_nl == 0:
        newline_style = "single_block"
    elif dbl_share >= 0.75:
        newline_style = "double"
    elif sgl_share >= 0.75:
        newline_style = "single"
    else:
        newline_style = "mixed"

    pref_marker: str | None = None
    if bullet_markers:
        def _marker_rank(kv: tuple[str, int]) -> tuple[int, int, str]:
            m_str, cnt = kv
            prio = _BULLET_PRIORITY.index(m_str) if m_str in _BULLET_PRIORITY else len(_BULLET_PRIORITY)
            return (-cnt, prio, m_str)
        pref_marker = sorted(bullet_markers.items(), key=_marker_rank)[0][0]

    rhythm_pattern = "balanced_blocks"
    if rhythm_counts:
        rhythm_pattern = sorted(rhythm_counts.items(), key=lambda kv: (-kv[1], kv[0]))[0][0]

    pref_divider = sorted(divider_markers.items(), key=lambda kv: (-kv[1], kv[0]))[0][0] if divider_markers else None
    n_docs = len(docs)
    spacing_dna: dict[str, Any] = {
        "newline_style": newline_style,
        "double_break_share": round(dbl_share, 4),
        "single_break_share": round(sgl_share, 4),
        "blank_line_ratio": round(_q(blank_ratios, 0.50), 4),
        "blocks_per_post_p25": round(_q(blocks_per_post, 0.25), 1),
        "blocks_per_post_p50": round(_q(blocks_per_post, 0.50), 1),
        "blocks_per_post_p75": round(_q(blocks_per_post, 0.75), 1),
        "block_words_p25": round(_q(all_bw, 0.25), 1),
        "block_words_p50": round(_q(all_bw, 0.50), 1),
        "block_words_p75": round(_q(all_bw, 0.75), 1),
        "block_words_sd": round(_q(intra_sds, 0.50), 2),
        "lines_per_block_p50": round(_q(all_lpb, 0.50), 1),
        "hook_line_words_p50": round(_q(hook_words, 0.50), 1),
        "hook_line_chars_p50": round(_q(hook_chars, 0.50), 1),
        "standalone_hook_rate": round(_safe_div(standalone_hits, elig_standalone), 4),
        "bullet_post_rate": round(_safe_div(list_posts, n_docs), 4),
        "preferred_bullet_marker": pref_marker,
        "section_divider_rate": round(_safe_div(divider_posts, n_docs), 4),
        "preferred_section_divider": pref_divider,
        "punchline_block_rate": round(_safe_div(sum(1 for w in all_bw if 1 <= w <= 10), len(all_bw)), 4),
        "wall_block_rate": round(_safe_div(sum(1 for w in all_bw if w >= 45), len(all_bw)), 4),
        "opening_short_run_p50": round(_q(opening_runs, 0.50), 1),
        "closing_block_words_p50": round(_q(closing_words, 0.50), 1),
        "rhythm_archetype_pattern": rhythm_pattern,
    }
    spacing_dna["spacing_bullets"] = _format_spacing_bullets(spacing_dna)
    return spacing_dna


# ---------------------------------------------------------------------------
# User-DNA Layer 2: Punctuation, Casing & Micro-Typography DNA
# ---------------------------------------------------------------------------

def _peel_for_punctuation(text: str) -> tuple[str, int, int, int]:
    """Bóc lớp emoticon, hashtag, mốc giờ/ngày/số thập phân/viết tắt có chấm để đếm dấu câu chính xác 100%."""
    norm = _nfc(text)
    emoticons = len(_EMOTICON_RE.findall(norm))
    s = _EMOTICON_RE.sub(" ", norm)
    hashtags = len(_HASHTAG_RE.findall(s))
    s = _HASHTAG_RE.sub(" ", s)
    s = s.replace("./.", " ")
    s = _TIME_TOKEN_RE.sub(" ", s)
    s = _DATE_TOKEN_RE.sub(" ", s)
    s = _NUM_SEP_RE.sub(" ", s)
    s = _ABBR_DOT_RE.sub(" ", s)
    ellipsis_n = len(_ELLIPSIS_RE.findall(s))
    s = _ELLIPSIS_RE.sub(" ", s)
    return s, emoticons, hashtags, ellipsis_n


def _compile_typography_directives(typo: dict[str, Any], doc_count: int, total_words: int) -> list[str]:
    p = typo["punctuation_per_100_words"]
    h = typo["habits"]
    c = typo["cadence"]
    directives: list[str] = []

    active_marks: list[str] = []
    if p["(...)"] >= 0.4:
        active_marks.append(f"mở ngoặc đơn (...) (~{_fmt_num(p['(...)'])}/100 từ) để chêm lời bình ngắn")
    if p["..."] >= 0.4:
        active_marks.append(f"bỏ lửng bằng ... (~{_fmt_num(p['...'])}/100 từ)")
    if p['"..."'] >= 0.3:
        q_val = _fmt_num(p['"..."'])
        active_marks.append(f'trích thoại/nhấn trong "..." (~{q_val}/100 từ)')
    if p[":"] >= 0.5:
        active_marks.append(f"dùng dấu : (~{_fmt_num(p[':'])}/100 từ)")
    if p["/"] >= 0.35:
        active_marks.append(f"dùng dấu / (~{_fmt_num(p['/'])}/100 từ)")
    if p["—/–"] >= 0.5:
        active_marks.append(f"dùng gạch ngang —/– (~{_fmt_num(p['—/–'])}/100 từ)")
    if p["!"] >= 0.5:
        active_marks.append(f"dùng dấu ! vừa tay (~{_fmt_num(p['!'])}/100 từ)")

    zero_locks: list[str] = []
    if doc_count >= 3 or total_words >= 200:
        for mark, label in (
            ("!", "chấm than !"),
            ("—/–", "gạch ngang dài —/–"),
            (";", "chấm phẩy ;"),
        ):
            if p[mark] < 0.05:
                zero_locks.append(f"0 dùng {label}")
        if h["hashtag_per_post"] < 0.05:
            zero_locks.append("0 hashtag")
        if h["url_in_body_rate"] < 0.05:
            zero_locks.append("không dán link trần trong thân bài")

    if active_marks and zero_locks:
        directives.append(f"Dấu câu đặc trưng: hay {'; '.join(active_marks[:3])}; khóa cá nhân: {', '.join(zero_locks)}.")
    elif active_marks:
        directives.append(f"Dấu câu đặc trưng: hay {'; '.join(active_marks[:3])}.")
    elif zero_locks:
        directives.append(f"Dấu câu khóa cá nhân: {', '.join(zero_locks)}.")

    habit_parts: list[str] = []
    if h["lowercase_line_start_rate"] >= 0.35:
        habit_parts.append(f"viết thường đầu dòng tự nhiên (~{h['lowercase_line_start_rate']:.0%} số dòng)")
    elif h["lowercase_line_start_rate"] <= 0.05:
        habit_parts.append("viết hoa đầu câu/đầu dòng chỉnh tề")
    if h["allcaps_emphasis_word_rate"] < 0.005:
        habit_parts.append("không VIẾT HOA nhấn chữ")
    if h["casual_abbr_rate"] == 0.0:
        habit_parts.append("chính tả đầy đủ, 0 viết tắt kiểu chat")
    elif h["casual_abbr_rate"] >= 0.015:
        habit_parts.append(f"viết tắt đời thường vừa phải (~{h['casual_abbr_rate']:.1%})")
    if h["laugh_rate"] >= 0.15:
        habit_parts.append(f"~{h['laugh_rate']:.0%} bài có chêm cười nhẹ (kkk/haha/:))")
    if habit_parts:
        directives.append("Viết hoa & ký hiệu: " + "; ".join(habit_parts) + ".")

    directives.append(
        f"Nhịp câu (cadence): trung vị {_fmt_num(c['sentence_words_p50'])} từ/câu "
        f"(khung p25–p75: {_fmt_num(c['sentence_words_p25'])}–{_fmt_num(c['sentence_words_p75'])} từ, "
        f"CV={c['sentence_cv']:.2f}); trộn ~{c['short_sentence_share']:.0%} câu ngắn ≤8 từ với "
        f"~{c['long_sentence_share']:.0%} câu dài ≥25 từ."
    )
    return directives


def _measure_typography_dna(docs: list[dict[str, Any]]) -> dict[str, Any]:
    total_words = 0
    total_emojis = 0
    punct_counts: Counter[str] = Counter()
    alpha_lines = 0
    lower_alpha_lines = 0
    allcaps_words = 0
    allcaps_emph_words = 0
    digit_tokens = 0
    casual_abbr_words = 0
    docs_with_laugh = 0
    total_hashtags = 0
    docs_with_url = 0
    all_sent_lens: list[float] = []
    doc_cvs: list[float] = []

    for d in docs:
        text = _nfc(str(d.get("text") or ""))
        if not text:
            continue
        if d.get("_had_raw_url"):
            docs_with_url += 1
        words = core.WORD_RE.findall(text)
        wc = len(words)
        total_words += wc
        total_emojis += len(core.EMOJI_RE.findall(text))

        peeled, emoticons, hashtags, ellipsis_n = _peel_for_punctuation(text)
        total_hashtags += hashtags
        punct_counts["..."] += ellipsis_n
        punct_counts["(...)"] += len(_PARENS_PAIR_RE.findall(peeled))
        punct_counts['"..."'] += len(_QUOTE_PAIR_RE.findall(peeled))
        punct_counts[","] += peeled.count(",")
        punct_counts["."] += peeled.count(".")
        punct_counts["?"] += len(re.findall(r"\?+", peeled))
        punct_counts["!"] += len(re.findall(r"!+", peeled))
        punct_counts[":"] += peeled.count(":")
        punct_counts[";"] += peeled.count(";")
        punct_counts["—/–"] += len(re.findall(r"[—–]", peeled))
        punct_counts["/"] += peeled.count("/")

        for ln in text.split("\n"):
            st = ln.strip()
            if not st or core.SEP_LINE_RE.match(st) or _HASHTAG_RE.fullmatch(st):
                continue
            # Bỏ bullet dẫn đầu rồi lấy chữ cái đầu tiên
            st_body = _LIST_MARKER_RE.sub("", st).lstrip(" \"'“‘([")
            first_alpha = next((ch for ch in st_body if ch.isalpha()), None)
            if first_alpha is not None:
                alpha_lines += 1
                if first_alpha.islower():
                    lower_alpha_lines += 1

        has_laugh = emoticons > 0
        for idx_w, w in enumerate(words):
            if len(w) >= 2 and w.isupper() and any(ch.isalpha() for ch in w):
                allcaps_words += 1
                if w not in _TECH_ACRONYMS:
                    allcaps_emph_words += 1
            wl = w.lower()
            if _LAUGH_EXT_RE.fullmatch(wl) or corpus.LAUGH_RE.fullmatch(wl):
                has_laugh = True
            if wl in _CASUAL_ABBR_SET:
                if wl == "k":
                    prev_w = words[idx_w - 1].lower() if idx_w > 0 else ""
                    if prev_w.isdigit() or prev_w == "vitamin":
                        continue
                casual_abbr_words += 1
        if has_laugh:
            docs_with_laugh += 1

        digit_tokens += len(_DIGIT_TOKEN_RE.findall(text))

        sents = core.split_sentences(text)
        slens = [int(s["word_count"]) for s in sents if int(s["word_count"]) > 0]
        all_sent_lens.extend(float(x) for x in slens)
        if len(slens) >= 3:
            m = statistics.fmean(slens)
            if m > 0:
                doc_cvs.append(statistics.pstdev(slens) / m)

    n_docs = len(docs)
    n_sents = len(all_sent_lens)
    if doc_cvs:
        sent_cv = _q(doc_cvs, 0.50)
    elif len(all_sent_lens) >= 2:
        m_all = statistics.fmean(all_sent_lens)
        sent_cv = (statistics.pstdev(all_sent_lens) / m_all) if m_all > 0 else 0.0
    else:
        sent_cv = 0.0

    punct_keys = (",", ".", "?", "!", ":", ";", "...", "(...)", '"..."', "—/–", "/")
    punct_p100 = {k: round(_safe_div(punct_counts[k] * 100.0, total_words), 2) for k in punct_keys}
    emoji_per_doc = _safe_div(total_emojis, n_docs)

    typo: dict[str, Any] = {
        "punctuation_per_100_words": punct_p100,
        "habits": {
            "lowercase_line_start_rate": round(_safe_div(lower_alpha_lines, alpha_lines), 4),
            "allcaps_word_rate": round(_safe_div(allcaps_words, total_words), 4),
            "allcaps_emphasis_word_rate": round(_safe_div(allcaps_emph_words, total_words), 4),
            "digit_number_rate": round(_safe_div(digit_tokens, total_words), 4),
            "casual_abbr_rate": round(_safe_div(casual_abbr_words, total_words), 4),
            "laugh_rate": round(_safe_div(docs_with_laugh, n_docs), 4),
            "hashtag_per_post": round(_safe_div(total_hashtags, n_docs), 2),
            "url_in_body_rate": round(_safe_div(docs_with_url, n_docs), 4),
        },
        "cadence": {
            "sentence_words_p25": round(_q(all_sent_lens, 0.25), 1),
            "sentence_words_p50": round(_q(all_sent_lens, 0.50), 1),
            "sentence_words_p75": round(_q(all_sent_lens, 0.75), 1),
            "sentence_cv": round(sent_cv, 3),
            "short_sentence_share": round(_safe_div(sum(1 for L in all_sent_lens if 1 <= L <= 8), n_sents), 4),
            "long_sentence_share": round(_safe_div(sum(1 for L in all_sent_lens if L >= 25), n_sents), 4),
        },
        "linter_overrides": {
            "uses_em_dash": punct_p100["—/–"] >= 0.8,
            "max_emoji_total": 0 if total_emojis == 0 else max(1, min(8, int(math.ceil(emoji_per_doc * 1.5)))),
            "min_cv_cadence": round(max(0.18, min(0.35, sent_cv * 0.75)), 3) if sent_cv > 0 else 0.25,
        },
    }
    typo["directives"] = _compile_typography_directives(typo, n_docs, total_words)
    return typo


# ---------------------------------------------------------------------------
# User-DNA Layer 3: Positive Signature Phrases & Auto-Protect Candidates
# ---------------------------------------------------------------------------

def _is_ai_slop_phrase(phrase: str, banned_set: set[str]) -> bool:
    pl = phrase.lower().strip()
    if not pl or pl in banned_set:
        return True
    if corpus.AI_CONNECTORS and any(c == pl for c in corpus.AI_CONNECTORS):
        return True
    if core._BLOAT_PHRASES_RE.search(pl):
        return True
    rep = core.analyze_text(pl, genre="social", include_custom_tells=False)
    for f in rep.get("findings", []):
        rid = str(f.get("rule_id") or "")
        if f.get("severity") == "error" or rid.startswith(("A4_", "A7_", "A8_", "C1_", "C2_", "C3_", "C4_", "C5_", "C6_", "C9_", "C10_", "G3_", "G4_", "H", "RED")):
            return True
    return False


def _extract_signature_phrases(
    docs: list[dict[str, Any]],
    *,
    ai_texts: list[str] | None = None,
    learned_bans: list[dict[str, Any]] | None = None,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Trích 4 rổ cụm cửa miệng / chuyển ý / mở / hạ câu đặc trưng của chính user (khử chủ đề & chặn slop)."""
    n_docs = len(docs)
    empty_sig = {"source": "standalone", "catchphrases": [], "transitions": [], "openers": [], "closers": []}
    if n_docs < 2:
        return empty_sig, []

    min_df = max(2, min(5, int(math.ceil(0.06 * n_docs))))
    banned_set = {
        str(b["phrase"]).lower().strip()
        for b in (learned_bans or [])
        if isinstance(b, dict) and b.get("phrase")
    }

    # Tập từ nội dung mỗi bài để tính Cross-Doc Context Diversity (khử danh từ chủ đề hẹp)
    doc_content_sets: list[frozenset[str]] = []
    role_df: dict[str, dict[str, set[int]]] = {
        "transitions": {}, "openers": {}, "closers": {}, "catchphrases": {},
    }
    role_tf: dict[str, Counter[str]] = {
        "transitions": Counter(), "openers": Counter(), "closers": Counter(), "catchphrases": Counter(),
    }
    user_ngram_tf: Counter[str] = Counter()

    def _valid_sig_gram(gram: tuple[str, ...]) -> bool:
        if any(any(ch.isdigit() for ch in t) for t in gram):
            return False
        if all(t in PURE_GRAMMAR_STOPWORDS for t in gram):
            return False
        # Cho phép cụm chứa VOICE_DISCOURSE_MARKERS; chặn cụm bị kẹp cả 2 đầu bởi pure stopword trừ khi toàn discourse
        if len(gram) >= 2 and gram[0] in PURE_GRAMMAR_STOPWORDS and gram[-1] in PURE_GRAMMAR_STOPWORDS:
            if not any(t in VOICE_DISCOURSE_MARKERS for t in gram):
                return False
        if len(gram) == 1 and len(gram[0]) < 4:
            return False
        return True

    def _record_role(role: str, phrase: str, doc_idx: int) -> None:
        role_tf[role][phrase] += 1
        role_df[role].setdefault(phrase, set()).add(doc_idx)

    for doc_idx, d in enumerate(docs):
        text = _nfc(str(d.get("text") or ""))
        toks_all = [w.lower() for w in core.WORD_RE.findall(text)]
        doc_content_sets.append(frozenset(t for t in toks_all if len(t) >= 3 and t not in STOPWORDS and not t.isdigit()))

        sents = core.split_sentences(text)
        for s_idx, s in enumerate(sents):
            ws = [w.lower() for w in s["words"]]
            m = len(ws)
            for n in (2, 3):
                for i in range(0, max(0, m - n + 1)):
                    g = tuple(ws[i:i + n])
                    if _valid_sig_gram(g):
                        ph = " ".join(g)
                        user_ngram_tf[ph] += 1
                        _record_role("catchphrases", ph, doc_idx)
            # Openers (câu đầu đoạn / bài)
            if s_idx == 0:
                for n in (2, 3):
                    if m >= n:
                        g = tuple(ws[:n])
                        if _valid_sig_gram(g):
                            _record_role("openers", " ".join(g), doc_idx)
            # Transitions (đầu câu từ câu 2 trở đi)
            elif m >= 2:
                for n in (2, 3):
                    if m >= n:
                        g = tuple(ws[:n])
                        if _valid_sig_gram(g) and (any(t in VOICE_DISCOURSE_MARKERS for t in g) or "," in s["text"][:32]):
                            _record_role("transitions", " ".join(g), doc_idx)
            # Closers (cuối câu)
            if m >= 2 and (s_idx == len(sents) - 1 or any(t in VOICE_DISCOURSE_MARKERS for t in ws[-2:])):
                for n in (2, 3):
                    if m >= n:
                        g = tuple(ws[-n:])
                        if _valid_sig_gram(g) and any(t in VOICE_DISCOURSE_MARKERS for t in g):
                            _record_role("closers", " ".join(g), doc_idx)

    # Nếu có ai_texts: tính thêm positive log-odds chiều User vs AI
    ai_tf: Counter[str] = Counter()
    total_ai_ng = 0
    if ai_texts:
        ai_by_n = _count_ngrams_by_order(ai_texts)
        for n in (2, 3):
            for g, cnt in ai_by_n[n].items():
                ai_tf[" ".join(g)] += cnt
        total_ai_ng = sum(ai_tf.values())
    total_user_ng = sum(user_ngram_tf.values())
    use_log_odds = bool(ai_texts and total_ai_ng > 0 and total_user_ng > 0)

    def _context_similarity(doc_ids: set[int], phrase: str) -> float:
        ids = sorted(doc_ids)[:12]
        if len(ids) < 2:
            return 0.0
        p_toks = set(phrase.split())
        sets = [doc_content_sets[i] - p_toks for i in ids]
        sims: list[float] = []
        for i in range(len(sets)):
            for j in range(i + 1, len(sets)):
                sims.append(_jaccard(sets[i], sets[j]))
        return statistics.fmean(sims) if sims else 0.0

    def _positive_z(phrase: str, y_u: int) -> float | None:
        if not use_log_odds:
            return None
        y_r = ai_tf.get(phrase, 0)
        alpha_0 = float(total_user_ng + total_ai_ng)
        alpha_w = float(y_u + y_r)
        if alpha_w <= 0:
            return None
        num_u = y_u + alpha_w
        num_r = y_r + alpha_w
        den_u = total_user_ng + alpha_0 - num_u
        den_r = total_ai_ng + alpha_0 - num_r
        if den_u <= 0 or den_r <= 0:
            return None
        delta = math.log(num_u / den_u) - math.log(num_r / den_r)
        var = (1.0 / num_u) + (1.0 / den_u) + (1.0 / num_r) + (1.0 / den_r)
        return delta / math.sqrt(var)

    result_buckets: dict[str, list[dict[str, Any]]] = {}
    used_phrases: set[str] = set()
    for role, limit in (("transitions", 8), ("closers", 8), ("openers", 6), ("catchphrases", 10)):
        scored: list[tuple[float, int, str, float | None]] = []
        for ph, doc_ids in role_df[role].items():
            df = len(doc_ids)
            if df < min_df or ph in used_phrases:
                continue
            toks_ph = ph.split()
            has_discourse = any(t in VOICE_DISCOURSE_MARKERS for t in toks_ph)
            ctx_sim = _context_similarity(doc_ids, ph)
            # Khử cụm danh từ chủ đề hẹp lặp trong cùng 1 nhóm bài
            if role == "catchphrases" and (not has_discourse) and ctx_sim > 0.38:
                continue
            tf = role_tf[role][ph]
            z_val = _positive_z(ph, user_ngram_tf.get(ph, tf))
            if use_log_odds and z_val is not None and z_val < 1.2 and (not has_discourse):
                continue
            if _is_ai_slop_phrase(ph, banned_set):
                continue
            role_boost = 1.35 if role in {"transitions", "closers"} else (1.15 if has_discourse else 1.0)
            base_score = (df / float(n_docs)) * math.log1p(tf) * max(0.25, 1.0 - 0.7 * ctx_sim) * role_boost
            if z_val is not None and z_val > 0:
                base_score *= (1.0 + min(2.0, z_val / 3.0))
            scored.append((base_score, df, ph, z_val))

        scored.sort(key=lambda row: (-row[0], -row[1], row[2]))
        kept: list[dict[str, Any]] = []
        for _, df, ph, z_val in scored:
            # Loại chuỗi con trùng lấn với cụm dài hơn đã chọn trong cùng bucket
            if any((ph in ex["phrase"] or ex["phrase"] in ph) for ex in kept):
                continue
            item: dict[str, Any] = {
                "phrase": ph,
                "df": df,
                "df_share": round(df / float(n_docs), 4),
            }
            if z_val is not None:
                item["z"] = round(z_val, 3)
            kept.append(item)
            used_phrases.add(ph)
            if len(kept) >= limit:
                break
        result_buckets[role] = kept

    # Auto-protect candidates (an toàn: >= 2 từ hoặc >= 4 ký tự, 0 chạm luật error/RED)
    protect_min_df = max(2, int(math.ceil(0.10 * n_docs)))
    protect_candidates: list[dict[str, Any]] = []
    seen_prot: set[str] = set()
    for role in ("transitions", "closers", "catchphrases", "openers"):
        for item in result_buckets[role]:
            ph = item["phrase"]
            if ph in seen_prot or item["df"] < protect_min_df:
                continue
            if len(ph.split()) < 2 and len(ph) < 4:
                continue
            rep = core.analyze_text(ph, genre="social", include_custom_tells=False)
            if rep.get("hard_errors", 0) > 0:
                continue
            shields = sorted({str(f["rule_id"]) for f in rep.get("findings", []) if f.get("severity") != "error"})
            seen_prot.add(ph)
            protect_candidates.append({
                "phrase": ph,
                "df": item["df"],
                "df_share": item["df_share"],
                "auto_protect": True,
                "shields_rules": shields,
            })
            if len(protect_candidates) >= 16:
                break
        if len(protect_candidates) >= 16:
            break

    signature_phrases = {
        "source": "positive_log_odds" if use_log_odds else "standalone",
        "catchphrases": result_buckets["catchphrases"],
        "transitions": result_buckets["transitions"],
        "openers": result_buckets["openers"],
        "closers": result_buckets["closers"],
    }
    return signature_phrases, protect_candidates


# ---------------------------------------------------------------------------
# Negative Log-Odds Bans (Monroe et al. 2008 đầy đủ phương sai eq. 16-22)
# ---------------------------------------------------------------------------

def _count_ngrams_by_order(texts: list[str]) -> dict[int, Counter[tuple[str, ...]]]:
    """Đếm word 1..3-gram trong phạm vi từng câu để tránh nối từ qua ranh giới câu."""
    counts: dict[int, Counter[tuple[str, ...]]] = {1: Counter(), 2: Counter(), 3: Counter()}
    for text in texts:
        for sent in core.split_sentences(_nfc(text)):
            toks = [w.lower() for w in sent["words"]]
            m = len(toks)
            for n in (1, 2, 3):
                if m < n:
                    continue
                counts[n].update(tuple(toks[i:i + n]) for i in range(m - n + 1))
    return counts


def compute_log_odds_bans(
    ai_texts: list[str],
    human_texts: list[str],
    *,
    min_z: float = LOG_ODDS_MIN_Z,
    min_count: int = LOG_ODDS_MIN_COUNT,
    top_k: int = MAX_LEARNED_BANS,
) -> list[dict[str, Any]]:
    """Weighted log-odds ratio với informative Dirichlet prior (Monroe et al. 2008, eq. 16–22).

    Dùng tập gộp (AI + human) làm informative prior theo từng bậc n-gram (1–3).
    Trả top `top_k` cụm AI dùng vượt trội (z > min_z, ai_count >= min_count, bỏ cụm toàn stopword).
    """
    ai_by_n = _count_ngrams_by_order(ai_texts)
    hu_by_n = _count_ngrams_by_order(human_texts)
    scored: list[tuple[float, int, int, str]] = []

    for n in (1, 2, 3):
        c_ai = ai_by_n[n]
        c_hu = hu_by_n[n]
        n_ai = sum(c_ai.values())
        n_hu = sum(c_hu.values())
        if n_ai == 0 or n_hu == 0:
            continue
        alpha_0 = float(n_ai + n_hu)
        for gram, y_ai in c_ai.items():
            if y_ai < min_count:
                continue
            if all(tok in STOPWORDS or tok.isdigit() for tok in gram):
                continue
            y_hu = c_hu.get(gram, 0)
            alpha_w = float(y_ai + y_hu)
            num_ai = y_ai + alpha_w
            num_hu = y_hu + alpha_w
            den_ai = n_ai + alpha_0 - num_ai
            den_hu = n_hu + alpha_0 - num_hu
            if den_ai <= 0.0 or den_hu <= 0.0:
                continue
            delta = math.log(num_ai / den_ai) - math.log(num_hu / den_hu)
            var = (1.0 / num_ai) + (1.0 / den_ai) + (1.0 / num_hu) + (1.0 / den_hu)
            z = delta / math.sqrt(var)
            if z > min_z:
                scored.append((z, y_ai, y_hu, " ".join(gram)))

    scored.sort(key=lambda row: (-row[0], -row[1], row[3]))
    return [
        {
            "phrase": phrase,
            "z": round(z, 4),
            "ai_count": y_ai,
            "human_count": y_hu,
            "source": "log_odds",
        }
        for z, y_ai, y_hu, phrase in scored[:top_k]
    ]


def _split_top_level_alt(pattern: str) -> list[str]:
    parts: list[str] = []
    buf: list[str] = []
    depth = 0
    bracket = 0
    i = 0
    while i < len(pattern):
        ch = pattern[i]
        if ch == "\\" and i + 1 < len(pattern):
            buf.append(pattern[i:i + 2])
            i += 2
            continue
        if ch == "[":
            bracket += 1
        elif ch == "]":
            bracket = max(0, bracket - 1)
        elif not bracket:
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth = max(0, depth - 1)
            elif ch == "|" and depth == 0:
                parts.append("".join(buf))
                buf = []
                i += 1
                continue
        buf.append(ch)
        i += 1
    parts.append("".join(buf))
    return parts


def _simplify_regex_branch(branch: str) -> str:
    s = re.sub(r"^\(\?:[\^\\n\|\s\.\!\?\,\;]+\)\\s\*", "", branch.strip())
    s = s.replace("\\b", "").replace("\\s+", " ").replace("\\s*", " ").replace("\\.", ".")
    prev = None
    while prev != s:
        prev = s
        s = re.sub(r"\(\?(?:!|=|<!|<=)[^()]*\)", "", s)
        s = re.sub(r"\(\?[a-zA-Z-]+:([^()]*)\)", r"\1", s)
        s = re.sub(r"\(\?:[^()]*\)\?", "", s)
        s = re.sub(r"\(\?:([^()]*)\)", lambda m: m.group(1).split("|")[0], s)
    s = re.sub(r"\s+", " ", s).strip(" ,.;:!?^$")
    if re.search(r"[\\\[\]\{\}\(\)\*\+\?\^\$]", s):
        return ""
    if len(s.split()) < 2 or len(s) > 52:
        return ""
    return s.lower()


def _unwrap_outer_noncap(pattern: str) -> str:
    if not (pattern.startswith("(?:") and pattern.endswith(")")):
        return pattern
    depth = 0
    bracket = 0
    i = 0
    while i < len(pattern):
        ch = pattern[i]
        if ch == "\\" and i + 1 < len(pattern):
            i += 2
            continue
        if ch == "[":
            bracket += 1
        elif ch == "]":
            bracket = max(0, bracket - 1)
        elif not bracket:
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth == 0:
                    return pattern[3:-1] if i == len(pattern) - 1 else pattern
        i += 1
    return pattern


def _fallback_lexical_bans(limit: int = MAX_LEARNED_BANS, *, lang: str = "vi") -> list[dict[str, Any]]:
    """Rút danh sách cụm lexical cấm trực tiếp từ rules/rules.json khi không có tệp mẫu AI."""
    rules_data = core.load_rules()
    target_lang = "en" if lang == "en" else "vi"
    candidates = [
        r for r in rules_data.get("rules", [])
        if r.get("dimension") == "lexical"
        and r.get("lang") == target_lang
        and (
            not r.get("genres_only")
            or ("english" if target_lang == "en" else "social") in r.get("genres_only", [])
            or "general" in r.get("genres_only", [])
        )
    ]
    candidates.sort(key=lambda r: (-int(r.get("weight", 5)), str(r.get("id", ""))))
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for rule in candidates:
        pat = _unwrap_outer_noncap(str(rule.get("pattern") or "").strip())
        for branch in _split_top_level_alt(pat):
            phrase = _simplify_regex_branch(branch)
            if not phrase or phrase in seen:
                continue
            seen.add(phrase)
            out.append({
                "phrase": phrase,
                "z": None,
                "source": "rules_fallback",
                "rule_id": str(rule.get("id", "")),
            })
            break
        if len(out) >= limit:
            break
    return out


def _empty_edit_memory() -> dict[str, Any]:
    return {
        "edit_count": 0,
        "pii_redacted_in_edits": 0,
        "edit_bans": [],
        "edit_replacements": [],
        "spacing_deltas": {
            "samples": 0,
            "blank_line_ratio_delta_ema": 0.0,
            "avg_para_words_delta_ema": 0.0,
            "one_line_para_ratio_delta_ema": 0.0,
            "opener_words_delta_ema": 0.0,
            "opener_target_words_ema": 0.0,
            "para_tendency": "keep",
            "blank_line_tendency": "keep",
            "bullet_action": "keep",
            "preferred_bullet_char": "",
            "shorten_opener": False,
        },
        "punctuation_deltas": {
            "samples": 0,
            "per_100w_delta_ema": {
                "em_dash": 0.0, "exclaim": 0.0, "colon": 0.0, "emoji": 0.0,
                "ellipsis": 0.0, "parens": 0.0, "quotes": 0.0, "question": 0.0, "emoticon": 0.0,
            },
            "zeroed_counts": {},
            "suppressed": [],
            "preferred": [],
        },
        "pronoun_shifts": [],
        "contrastive_pairs": [],
    }


def _select_reference_subset(docs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Ưu tiên nhóm top 20% engagement khi đủ >= 5 bài có tương tác > 0; ngược lại dùng toàn tập."""
    with_eng = [d for d in docs if float(d.get("engagement") or 0.0) > 0.0]
    top_n = max(1, int(math.ceil(len(docs) * 0.20)))
    if len(with_eng) >= 5 and top_n >= 5:
        ordered = sorted(docs, key=lambda d: (-float(d.get("engagement") or 0.0), str(d.get("_key") or "")))
        return ordered[:top_n]
    return docs


def _write_pack_atomic(label: str, pack: dict[str, Any]) -> pathlib.Path:
    vdir = _voice_pack_dir(label)
    pack_file = voice_pack_path(label)
    vdir.parent.mkdir(parents=True, exist_ok=True)
    if vdir.parent.is_symlink() or vdir.is_symlink() or pack_file.is_symlink():
        raise ValueError(f"Đường dẫn voice pack '{label}' không hợp lệ (không chấp nhận symlink).")
    vdir.mkdir(mode=0o700, parents=True, exist_ok=True)
    if vdir.is_symlink():
        raise ValueError(f"Thư mục voice pack '{label}' không hợp lệ (không chấp nhận symlink).")
    os.chmod(vdir, 0o700)
    payload = (json.dumps(pack, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode("utf-8")
    corpus._atomic_write(pack_file, payload)
    return pack_file


def _build_pack_from_prepared_docs(
    label: str,
    docs: list[dict[str, Any]],
    *,
    pii_redacted: int,
    ai_texts: list[str] | None = None,
    per_format: int = 4,
    slop_hygiene: dict[str, Any] | None = None,
    existing_edit_memory: dict[str, Any] | None = None,
    write: bool = True,
) -> dict[str, Any]:
    buckets: dict[str, list[dict[str, Any]]] = {b: [] for b in FORMAT_BUCKETS}
    for d in docs:
        buckets[classify_format(d["text"], d["word_count"])].append(d)

    exemplars = {
        b: _select_mmr(buckets[b], per_format, lam=MMR_LAMBDA)
        for b in FORMAT_BUCKETS
    }
    ref_docs = _select_reference_subset(docs)
    moves = _measure_moves(docs)
    spacing_dna = _measure_spacing_dna(ref_docs)
    typography_dna = _measure_typography_dna(ref_docs)

    moves_by_format: dict[str, Any] = {}
    for b in FORMAT_BUCKETS:
        b_docs = buckets[b]
        if b_docs:
            b_ref = _select_reference_subset(b_docs)
            moves_by_format[b] = {
                "doc_count": len(b_docs),
                "fallback_to_global": len(b_docs) < 3,
                "moves": _measure_moves(b_docs),
                "spacing_dna": _measure_spacing_dna(b_ref),
                "typography_dna": _measure_typography_dna(b_ref),
            }
        else:
            moves_by_format[b] = {
                "doc_count": 0,
                "fallback_to_global": True,
                "moves": None,
                "spacing_dna": None,
                "typography_dna": None,
            }

    if ai_texts is not None:
        learned_bans = compute_log_odds_bans(ai_texts, [d["text"] for d in docs])
        bans_source = "log_odds"
    else:
        learned_bans = _fallback_lexical_bans(limit=MAX_LEARNED_BANS, lang=str(moves.get("language") or "vi"))
        bans_source = "rules_fallback"

    signature_phrases, protect_candidates = _extract_signature_phrases(
        docs, ai_texts=ai_texts, learned_bans=learned_bans
    )

    edit_mem = existing_edit_memory if isinstance(existing_edit_memory, dict) else _empty_edit_memory()

    pack: dict[str, Any] = {
        "schema": VOICE_PACK_SCHEMA,
        "schema_version": core.VERSION,
        "label": label,
        "doc_count": len(docs),
        "pii_redacted": pii_redacted,
        "per_format": per_format,
        "mmr_lambda": MMR_LAMBDA,
        "format_counts": {b: len(buckets[b]) for b in FORMAT_BUCKETS},
        "exemplars": exemplars,
        "moves": moves,
        "spacing_dna": spacing_dna,
        "typography_dna": typography_dna,
        "signature_phrases": signature_phrases,
        "protect_candidates": protect_candidates,
        "moves_by_format": moves_by_format,
        "learned_bans_source": bans_source,
        "learned_bans": learned_bans,
        "edit_memory": edit_mem,
    }
    if slop_hygiene is not None:
        pack["slop_hygiene"] = slop_hygiene
    if write:
        _write_pack_atomic(label, pack)
    return pack


def _prepare_docs_for_pack(raw_docs: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], int]:
    pii_redacted = 0
    dedup_by_key: dict[str, dict[str, Any]] = {}
    for row in raw_docs:
        raw_text = _nfc(str(row.get("text") or ""))
        had_raw_url = bool(core.PII_URL_RE.search(raw_text))
        cleaned, red = core.sanitize_for_learning(raw_text)
        pii_redacted += int(red)
        if not cleaned or not core.WORD_RE.search(cleaned):
            continue
        eng = corpus._engagement(row)
        key = corpus._text_key(cleaned)
        existing = dedup_by_key.get(key)
        if existing is not None:
            if eng > existing["engagement"]:
                existing["engagement"] = eng
            existing["_had_raw_url"] = bool(existing["_had_raw_url"] or had_raw_url)
            continue
        toks = corpus._tokens(cleaned)
        dedup_by_key[key] = {
            "text": cleaned,
            "word_count": _word_count(cleaned),
            "engagement": eng,
            "_tokens": toks,
            "_grams": _word_trigrams(toks),
            "_key": key,
            "_had_raw_url": had_raw_url,
        }
    docs = [dedup_by_key[k] for k in sorted(dedup_by_key)]
    return docs, pii_redacted


def _read_ai_samples_file(ai_samples_path: str | os.PathLike[str]) -> list[str]:
    p = pathlib.Path(ai_samples_path)
    try:
        st = os.lstat(p)
    except OSError as exc:
        raise FileNotFoundError(f"Không tìm thấy tệp mẫu AI: {p.name}") from exc
    if stat.S_ISLNK(st.st_mode):
        raise ValueError(f"Từ chối đọc symlink làm tệp mẫu AI: {p.name}")
    if not stat.S_ISREG(st.st_mode):
        raise ValueError(f"Tệp mẫu AI không phải tệp thường hợp lệ (từ chối FIFO/thư mục/device): {p.name}")
    if st.st_size > MAX_SOURCE_FILE_BYTES:
        raise ValueError(f"Tệp mẫu AI quá lớn (> {MAX_SOURCE_FILE_BYTES // (1024 * 1024)} MB): {p.name}")
    content = _read_text_utf8_no_binary(p)
    ai_texts: list[str] = []
    for lineno, raw_ln in enumerate(content.splitlines(), 1):
        ln = raw_ln.strip()
        if not ln:
            continue
        try:
            obj = json.loads(ln)
        except json.JSONDecodeError as exc:
            raise ValueError(f"JSONL mẫu AI hỏng tại {p.name}:{lineno}: {exc.msg}") from exc
        if isinstance(obj, str):
            raw_ai = obj.strip()
        elif isinstance(obj, dict):
            raw_ai = corpus._record_text(obj, "text")
        else:
            raise ValueError(f"Dòng không phải JSON object/chuỗi trong mẫu AI tại {p.name}:{lineno}")
        if not raw_ai:
            continue
        cleaned_ai, _ = core.sanitize_for_learning(raw_ai)
        if cleaned_ai and core.WORD_RE.search(cleaned_ai):
            ai_texts.append(cleaned_ai)
    if not ai_texts:
        raise ValueError(f"Không có bài hợp lệ (trường 'text') trong tệp mẫu AI: {p.name}")
    return ai_texts


def build_voice_pack(
    label: str,
    *,
    ai_samples_path: str | os.PathLike[str] | None = None,
    per_format: int = 4,
    preserve_edits: bool = True,
) -> dict[str, Any]:
    """Dựng Voice Pack v2 từ corpus `label` đã ingest và lưu nguyên tử vào `<unslop_home>/voices/<label>/pack.json`."""
    label = corpus.validate_label(label)
    per_format = int(per_format)
    if per_format < 1:
        raise ValueError("per_format phải >= 1.")

    raw_docs = corpus._load_docs(label)
    if not raw_docs:
        raise ValueError(f"Corpus '{label}' rỗng; hãy chạy: unslop corpus ingest {label} <tệp.jsonl>")

    ai_texts = _read_ai_samples_file(ai_samples_path) if ai_samples_path is not None else None
    docs, pii_redacted = _prepare_docs_for_pack(raw_docs)
    if not docs:
        raise ValueError(f"Corpus '{label}' không còn bài hợp lệ sau khi khử PII.")

    existing_edit_mem: dict[str, Any] | None = None
    if preserve_edits:
        try:
            old_pack = load_voice_pack(label)
            old_em = old_pack.get("edit_memory")
            if isinstance(old_em, dict) and int(old_em.get("edit_count") or 0) > 0:
                existing_edit_mem = old_em
        except FileNotFoundError:
            existing_edit_mem = None
        except ValueError as exc:
            raise ValueError(
                f"Voice pack hiện có của '{label}' hỏng hoặc không tương thích ({exc}); "
                "dừng ghi đè để không làm mất lịch sử sửa tay (edit_memory). Dùng --reset-edits nếu muốn dựng mới hoàn toàn."
            ) from exc

    return _build_pack_from_prepared_docs(
        label,
        docs,
        pii_redacted=pii_redacted,
        ai_texts=ai_texts,
        per_format=per_format,
        existing_edit_memory=existing_edit_mem,
    )


def load_voice_pack(label: str) -> dict[str, Any]:
    """Đọc Voice Pack v1/v2 đã lưu cho `label`; không lộ đường dẫn máy trong thông báo lỗi."""
    label = corpus.validate_label(label)
    path = voice_pack_path(label)
    if not path.is_file():
        raise FileNotFoundError(f"Chưa có voice pack '{label}'. Chạy: unslop voice-pack build {label}")
    try:
        pack = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"Voice pack '{label}' không phải JSON hợp lệ; hãy chạy lại: unslop voice-pack build {label}") from exc
    if not isinstance(pack, dict) or not isinstance(pack.get("exemplars"), dict) or not isinstance(pack.get("moves"), dict):
        raise ValueError(f"Voice pack '{label}' sai cấu trúc; hãy chạy lại: unslop voice-pack build {label}")
    schema = pack.get("schema")
    if schema is not None and schema not in SUPPORTED_VOICE_PACK_SCHEMAS:
        raise ValueError(f"Voice pack '{label}' dùng schema không hỗ trợ ({schema!r}); hãy dựng lại.")
    # Tương thích ngược v1: tự đảm bảo có khung `edit_memory` tối thiểu khi v1 thiếu
    if not isinstance(pack.get("edit_memory"), dict):
        pack["edit_memory"] = _empty_edit_memory()
    return pack


# ---------------------------------------------------------------------------
# User-DNA Layer 4: 1-Command Multi-Source Ingest (jsonl/json/csv/md/txt/dir)
# ---------------------------------------------------------------------------

def _iter_safe_source_files(sources: Iterable[str | os.PathLike[str]]) -> list[pathlib.Path]:
    files: list[pathlib.Path] = []
    total_bytes = 0
    for raw in sources:
        p = pathlib.Path(raw)
        try:
            st = os.lstat(p)
        except OSError as exc:
            raise FileNotFoundError(f"Không tìm thấy nguồn dữ liệu: {p.name}") from exc
        if stat.S_ISLNK(st.st_mode):
            raise ValueError(f"Từ chối đọc symlink làm nguồn dữ liệu: {p.name}")
        if stat.S_ISREG(st.st_mode):
            if p.suffix.lower() not in SUPPORTED_SOURCE_EXTS:
                raise ValueError(f"Định dạng không hỗ trợ ({p.suffix or 'không đuôi'}): {p.name}. Hỗ trợ: {', '.join(sorted(SUPPORTED_SOURCE_EXTS))}.")
            if st.st_size > MAX_SOURCE_FILE_BYTES:
                raise ValueError(f"Tệp quá lớn (> {MAX_SOURCE_FILE_BYTES // (1024 * 1024)} MB): {p.name}")
            total_bytes += st.st_size
            if total_bytes > MAX_TOTAL_SOURCE_BYTES:
                raise ValueError(f"Tổng dung lượng nguồn vượt trần {MAX_TOTAL_SOURCE_BYTES // (1024 * 1024)} MB.")
            files.append(p.resolve())
        elif stat.S_ISDIR(st.st_mode):
            root_res = p.resolve()
            for dirpath, dirnames, filenames in os.walk(root_res, followlinks=False):
                dirnames[:] = sorted(
                    d for d in dirnames
                    if d not in SKIP_SOURCE_DIRS and not d.startswith(".") and not (pathlib.Path(dirpath) / d).is_symlink()
                )
                for fn in sorted(filenames):
                    if fn.startswith("."):
                        continue
                    fp = pathlib.Path(dirpath) / fn
                    try:
                        fst = os.lstat(fp)
                    except OSError:
                        continue
                    if stat.S_ISLNK(fst.st_mode):
                        raise ValueError(f"Phát hiện symlink trong thư mục nguồn (bị chặn để bảo vệ biên thư mục): {fn}")
                    if not stat.S_ISREG(fst.st_mode):
                        continue
                    if fp.suffix.lower() not in SUPPORTED_SOURCE_EXTS:
                        continue
                    res_fp = fp.resolve()
                    if not res_fp.is_relative_to(root_res):
                        raise ValueError(f"Tệp nằm ngoài thư mục gốc cho phép: {fn}")
                    if fst.st_size > MAX_SOURCE_FILE_BYTES:
                        raise ValueError(f"Tệp quá lớn (> {MAX_SOURCE_FILE_BYTES // (1024 * 1024)} MB): {fn}")
                    total_bytes += fst.st_size
                    if total_bytes > MAX_TOTAL_SOURCE_BYTES:
                        raise ValueError(f"Tổng dung lượng nguồn vượt trần {MAX_TOTAL_SOURCE_BYTES // (1024 * 1024)} MB.")
                    files.append(res_fp)
                    if len(files) > MAX_SOURCE_FILES:
                        raise ValueError(f"Số lượng tệp nguồn vượt trần {MAX_SOURCE_FILES}.")
        else:
            raise ValueError(f"Nguồn không phải tệp thường hoặc thư mục hợp lệ (từ chối FIFO/socket/device): {p.name}")
    if not files:
        raise ValueError("Không tìm thấy tệp bài viết hợp lệ nào trong các nguồn đã chỉ định.")
    return files


def _read_text_utf8_no_binary(path: pathlib.Path) -> str:
    raw = path.read_bytes()
    if b"\x00" in raw:
        raise ValueError(f"Tệp nhị phân không hợp lệ (chứa byte NUL): {path.name}")
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError(f"Tệp không phải UTF-8 hợp lệ: {path.name}") from exc


def _split_markdown_posts(raw_text: str, *, split_hr: bool = True) -> list[dict[str, Any]]:
    """Tách bài trong tệp .md/.txt: bóc YAML frontmatter, không cắt nhầm fenced code block / Setext H2 / bảng."""
    norm = _nfc(raw_text).replace("\r\n", "\n").replace("\r", "\n")
    front_eng = 0.0
    # Bóc YAML frontmatter ở đầu tệp (--- \n key: val \n ---)
    lines = norm.split("\n")
    body_start = 0
    if len(lines) >= 3 and lines[0].strip() == "---":
        for i in range(1, min(len(lines), 40)):
            if lines[i].strip() in {"---", "..."}:
                fm_lines = lines[1:i]
                if any(re.match(r"^[A-Za-z0-9_-]+\s*:", fl.strip()) for fl in fm_lines):
                    fm_meta: dict[str, Any] = {}
                    for fl in fm_lines:
                        m_kv = re.match(r"^([A-Za-z0-9_-]+)\s*:\s*(.+)$", fl.strip())
                        if m_kv:
                            fm_meta[m_kv.group(1).lower()] = m_kv.group(2).strip().strip("\"'")
                    front_eng = _safe_float(corpus._engagement(fm_meta), 0.0)
                    body_start = i + 1
                break

    body_lines = lines[body_start:]
    if not split_hr:
        joined = "\n".join(body_lines).strip()
        return [{"text": joined, "engagement": front_eng}] if joined else []

    chunks: list[list[str]] = []
    cur: list[str] = []
    in_fence = False
    fence_char = ""
    prev_blank = True

    for ln in body_lines:
        stripped = ln.strip()
        m_fence = re.match(r"^(`{3,}|~{3,})", stripped)
        if m_fence:
            ch = m_fence.group(1)[0]
            if not in_fence:
                in_fence = True
                fence_char = ch
            elif ch == fence_char:
                in_fence = False
                fence_char = ""
            cur.append(ln)
            prev_blank = False
            continue

        # Chỉ coi `---` là ranh giới giữa 2 bài khi ở ngoài code fence và có dòng trống phía trước (không cắt Setext H2!)
        if (not in_fence) and prev_blank and re.fullmatch(r"-{3,}", stripped):
            if any(x.strip() for x in cur):
                chunks.append(cur)
            cur = []
            prev_blank = True
            continue

        cur.append(ln)
        prev_blank = (stripped == "")

    if any(x.strip() for x in cur):
        chunks.append(cur)

    posts: list[dict[str, Any]] = []
    for idx, ch_lines in enumerate(chunks):
        txt = "\n".join(ch_lines).strip()
        if txt:
            posts.append({"text": txt, "engagement": front_eng if idx == 0 else 0.0})
    return posts


def _extract_records_from_file(path: pathlib.Path, *, text_field: str = "text", split_markdown_hr: bool = True) -> list[dict[str, Any]]:
    ext = path.suffix.lower()
    content = _read_text_utf8_no_binary(path)
    out: list[dict[str, Any]] = []

    if ext == ".jsonl":
        for lineno, raw_ln in enumerate(content.splitlines(), 1):
            ln = raw_ln.strip()
            if not ln:
                continue
            try:
                obj = json.loads(ln)
            except json.JSONDecodeError as exc:
                raise ValueError(f"JSONL hỏng tại {path.name}:{lineno}: {exc.msg}") from exc
            if isinstance(obj, str):
                out.append({"text": obj, "engagement": 0.0})
            elif isinstance(obj, dict):
                txt = corpus._record_text(obj, text_field)
                if txt:
                    out.append({"text": txt, "engagement": corpus._engagement(obj)})
            else:
                raise ValueError(f"Dòng không phải JSON object/chuỗi tại {path.name}:{lineno}")
        return out

    if ext == ".json":
        try:
            data = json.loads(content)
        except json.JSONDecodeError as exc:
            raise ValueError(f"JSON hỏng tại {path.name}: {exc.msg}") from exc
        items: list[Any]
        if isinstance(data, list):
            items = data
        elif isinstance(data, dict):
            found = None
            for k in ("posts", "items", "records", "data", "messages"):
                if isinstance(data.get(k), list):
                    found = data[k]
                    break
            items = found if found is not None else [data]
        else:
            raise ValueError(f"JSON không hợp lệ tại {path.name}")
        for obj in items:
            if isinstance(obj, str) and obj.strip():
                out.append({"text": obj, "engagement": 0.0})
            elif isinstance(obj, dict):
                txt = corpus._record_text(obj, text_field)
                if txt:
                    out.append({"text": txt, "engagement": corpus._engagement(obj)})
        return out

    if ext == ".csv":
        old_limit = csv.field_size_limit()
        try:
            csv.field_size_limit(max(old_limit, 512_000))
            reader = csv.DictReader(io.StringIO(content, newline=""))
            for row_idx, row in enumerate(reader, 2):
                if not isinstance(row, dict):
                    continue
                txt = corpus._record_text(row, text_field)
                if txt:
                    out.append({"text": txt, "engagement": corpus._engagement(row)})
        except csv.Error as exc:
            raise ValueError(f"CSV không hợp lệ tại {path.name}: {exc}") from exc
        finally:
            csv.field_size_limit(old_limit)
        return out

    # .md / .markdown / .txt
    return _split_markdown_posts(content, split_hr=split_markdown_hr)


def learn_voice_pack_from_sources(
    label: str,
    sources: Iterable[str | os.PathLike[str]],
    *,
    text_field: str = "text",
    ai_samples_path: str | os.PathLike[str] | None = None,
    per_format: int = 4,
    split_markdown_hr: bool = True,
    filter_slop: bool = False,
    max_sample_slop: int = 45,
    strict_hygiene: bool = False,
    preserve_edits: bool = True,
) -> dict[str, Any]:
    """1-lệnh học trọn gói từ .jsonl / .json / .csv / .md / .txt hoặc thư mục:
    khử PII/secret sớm -> kiểm slop hygiene -> nạp corpus nguyên tử -> dựng Voice Pack v2.
    """
    label = corpus.validate_label(label)
    per_format = int(per_format)
    if per_format < 1:
        raise ValueError("per_format phải >= 1.")
    # Validate ai_samples_path TRƯỚC KHI chạm vào đĩa
    ai_texts = _read_ai_samples_file(ai_samples_path) if ai_samples_path is not None else None
    src_files = _iter_safe_source_files(sources)

    raw_records: list[dict[str, Any]] = []
    for fp in src_files:
        raw_records.extend(_extract_records_from_file(fp, text_field=text_field, split_markdown_hr=split_markdown_hr))
        if len(raw_records) > MAX_DOCS_PER_CORPUS:
            raise ValueError(f"Số bài viết nguồn vượt trần {MAX_DOCS_PER_CORPUS:,}.")
    if not raw_records:
        raise ValueError(f"Không có bài viết hợp lệ (trường '{text_field}') trong các nguồn đã chỉ định.")

    docs, pii_redacted = _prepare_docs_for_pack(raw_records)
    if not docs:
        raise ValueError("Không còn bài viết hợp lệ nào sau khi khử PII.")

    filtered_out = 0
    if filter_slop:
        kept_docs: list[dict[str, Any]] = []
        for d in docs:
            rep = core.analyze_text(d["text"][:core.MAX_TEXT_CHARS], genre="social", include_custom_tells=False)
            if rep["slop_score"] <= max_sample_slop and rep["hard_errors"] == 0:
                kept_docs.append(d)
            else:
                filtered_out += 1
        if not kept_docs:
            raise ValueError(f"Toàn bộ {len(docs)} bài mẫu đều vượt ngưỡng slop ({max_sample_slop}) khi bật filter_slop.")
        docs = kept_docs

    clean_corpus_docs = [{"text": d["text"], "engagement": d["engagement"]} for d in docs]
    slop_hygiene = corpus.compute_slop_hygiene(clean_corpus_docs)
    if strict_hygiene and slop_hygiene.get("compound_risk") == "high":
        raise ValueError(
            f"Từ chối nạp vì {slop_hygiene['slop_ratio']:.0%} bài mẫu dính AI slop "
            f"(strict_hygiene=True). Hãy lọc bài AI hoặc dùng --filter-slop."
        )

    existing_edit_mem: dict[str, Any] | None = None
    if preserve_edits:
        try:
            old_pack = load_voice_pack(label)
            old_em = old_pack.get("edit_memory")
            if isinstance(old_em, dict) and int(old_em.get("edit_count") or 0) > 0:
                existing_edit_mem = old_em
        except FileNotFoundError:
            existing_edit_mem = None
        except ValueError as exc:
            raise ValueError(
                f"Voice pack hiện có của '{label}' hỏng hoặc không tương thích ({exc}); "
                "dừng ghi đè để không làm mất lịch sử sửa tay (edit_memory). Dùng --reset-edits nếu muốn dựng mới hoàn toàn."
            ) from exc

    duplicates = max(0, len(raw_records) - len(docs) - filtered_out)
    # Dựng pack trong bộ nhớ trước; nếu ghi pack lỗi thì hoàn tác corpus về bản sao lưu để không lệch phiên bản
    pack = _build_pack_from_prepared_docs(
        label,
        docs,
        pii_redacted=pii_redacted,
        ai_texts=ai_texts,
        per_format=per_format,
        slop_hygiene=slop_hygiene,
        existing_edit_memory=existing_edit_mem,
        write=False,
    )
    cdir = corpus._corpus_dir(label)
    corpus_backup: pathlib.Path | None = None
    if cdir.exists() and not cdir.is_symlink():
        corpus_backup = cdir.parent / f".vp-bak-{label}-{os.getpid()}-{secrets.token_hex(6)}"
        shutil.copytree(cdir, corpus_backup, symlinks=False)
    try:
        ingest_res = corpus._ingest_prepared_docs(
            label,
            clean_corpus_docs,
            skipped=filtered_out,
            duplicates=duplicates,
            slop_hygiene=slop_hygiene,
        )
        _write_pack_atomic(label, pack)
    except BaseException:
        if corpus_backup is not None and corpus_backup.exists():
            if cdir.exists():
                shutil.rmtree(cdir, ignore_errors=True)
            try:
                os.replace(corpus_backup, cdir)
            except OSError:
                pass
        elif cdir.exists() and not cdir.is_symlink():
            shutil.rmtree(cdir, ignore_errors=True)
        raise
    finally:
        if corpus_backup is not None and corpus_backup.exists():
            shutil.rmtree(corpus_backup, ignore_errors=True)
    pack["ingest_summary"] = {
        "files_read": len(src_files),
        "raw_records": len(raw_records),
        "doc_count": ingest_res["doc_count"],
        "duplicates": duplicates,
        "filtered_slop": filtered_out,
        "pii_redacted": pii_redacted,
    }
    return pack


# ---------------------------------------------------------------------------
# User-DNA Layer 5: Edit-Diff / Contrastive Learning vào Voice Pack v2
# ---------------------------------------------------------------------------

def _measure_single_spacing(text: str) -> dict[str, Any]:
    norm = _clean_layout_text(text)
    raw_lines = norm.split("\n") if norm else []
    blank_ratio = _safe_div(sum(1 for ln in raw_lines if not ln), len(raw_lines))
    blocks = [b for b in norm.split("\n\n") if b and not core.SEP_LINE_RE.match(b)] if norm else []
    bw = [len(core.WORD_RE.findall(b)) for b in blocks if core.WORD_RE.search(b)]
    avg_pw = statistics.fmean(bw) if bw else 0.0
    one_line_ratio = _safe_div(sum(1 for b in blocks if "\n" not in b and len(core.split_sentences(b)) <= 1), len(blocks))
    nonempty = [ln for ln in raw_lines if ln]
    opener_w = len(core.WORD_RE.findall(nonempty[0])) if nonempty else 0
    markers: list[str] = []
    for ln in nonempty:
        m = _LIST_MARKER_RE.match(ln)
        if m:
            markers.append(_normalize_bullet_marker(m.group(1)))
    pref_marker = Counter(markers).most_common(1)[0][0] if markers else ""
    return {
        "blank_line_ratio": blank_ratio,
        "avg_para_words": avg_pw,
        "one_line_para_ratio": one_line_ratio,
        "opener_words": float(opener_w),
        "bullet_count": len(markers),
        "bullet_char": pref_marker,
    }


def _measure_single_punct(text: str) -> dict[str, float]:
    norm = _nfc(text)
    wc = max(1, len(core.WORD_RE.findall(norm)))
    # Lột prefix bullet đầu dòng để không đếm nhầm "- " đầu dòng thành gạch ngang câu!
    stripped_bullets = "\n".join(_LIST_MARKER_RE.sub("", ln) for ln in norm.split("\n"))
    peeled, emoticons, _, ellipsis_n = _peel_for_punctuation(stripped_bullets)
    em_dashes = len(re.findall(r"[—–]|(?<=\s)-(?=\s)", peeled))
    return {
        "em_dash": em_dashes * 100.0 / wc,
        "exclaim": len(re.findall(r"!+", peeled)) * 100.0 / wc,
        "colon": peeled.count(":") * 100.0 / wc,
        "emoji": len(core.EMOJI_RE.findall(norm)) * 100.0 / wc,
        "ellipsis": ellipsis_n * 100.0 / wc,
        "parens": len(_PARENS_PAIR_RE.findall(peeled)) * 100.0 / wc,
        "quotes": len(_QUOTE_PAIR_RE.findall(peeled)) * 100.0 / wc,
        "question": len(re.findall(r"\?+", peeled)) * 100.0 / wc,
        "emoticon": emoticons * 100.0 / wc,
    }


def _has_digits_or_mid_proper(phrase: str, original_sent: str) -> bool:
    if any(ch.isdigit() for ch in phrase):
        return True
    # Tránh học tên riêng viết hoa giữa câu làm ban/replacement
    toks = phrase.split()
    for t in toks:
        if len(t) >= 2 and re.search(rf"(?<!^)(?<![.!?\n]\s)\b{re.escape(t.capitalize())}\b", original_sent):
            # Chấp nhận nếu từ viết hoa đó thực chất là từ thông thường viết hoa đầu dòng; chỉ loại nếu xuất hiện viết hoa giữa câu
            if re.search(rf"[a-zà-ỹ],?\s+{re.escape(t.capitalize())}\b", original_sent):
                return True
    return False


def _is_high_conf_slop_cue(phrase: str) -> bool:
    pl = phrase.lower()
    if core._BLOAT_PHRASES_RE.search(pl):
        return True
    if any(c in pl for c in ("trong bối cảnh", "không chỉ", "mà còn", "tối ưu hóa", "đột phá", "hành trình", "chìa khóa", "bên cạnh đó", "tóm lại", "nhìn chung")):
        return True
    if corpus.MORAL_RE.search(pl) or corpus.CTA_RE.search(pl) or corpus.VAGUE_OPEN_RE.search(pl):
        return True
    return False


def _extract_contrastive_window(ai_clean: str, uf_clean: str, *, max_chars: int = 700) -> tuple[str, str]:
    if len(ai_clean) <= max_chars and len(uf_clean) <= max_chars:
        return ai_clean, uf_clean
    ai_paras = [p.strip() for p in _clean_layout_text(ai_clean).split("\n\n") if p.strip()]
    uf_paras = [p.strip() for p in _clean_layout_text(uf_clean).split("\n\n") if p.strip()]
    best_a = "\n\n".join(ai_paras[:2])[:max_chars].strip()
    best_u = "\n\n".join(uf_paras[:2])[:max_chars].strip()
    return best_a or ai_clean[:max_chars], best_u or uf_clean[:max_chars]


def learn_edit_into_voice_pack(
    label: str,
    ai_draft: str,
    user_final: str,
    *,
    max_pairs: int = MAX_CONTRASTIVE_PAIRS,
) -> dict[str, Any]:
    """Học trực tiếp từ cặp chỉnh sửa (AI Draft -> User Final) vào Voice Pack v2 (khử PII trước khi diff)."""
    label = corpus.validate_label(label)
    if len(ai_draft) > MAX_EDIT_CHARS or len(user_final) > MAX_EDIT_CHARS:
        raise ValueError(f"Văn bản chỉnh sửa vượt giới hạn {MAX_EDIT_CHARS:,} ký tự.")

    ai_clean, red_a = core.sanitize_for_learning(ai_draft)
    uf_clean, red_u = core.sanitize_for_learning(user_final)
    pii_redacted = int(red_a) + int(red_u)
    if not ai_clean or not core.WORD_RE.search(ai_clean) or not uf_clean or not core.WORD_RE.search(uf_clean):
        raise ValueError("Cần cả bản trước và bản sau không rỗng (có ít nhất 1 từ) sau khi khử PII.")

    # Nạp pack có sẵn hoặc cold-start an toàn
    try:
        pack = load_voice_pack(label)
    except FileNotFoundError:
        try:
            pack = build_voice_pack(label)
        except (FileNotFoundError, ValueError):
            docs_init, pii_init = _prepare_docs_for_pack([{"text": uf_clean, "engagement": 0.0}])
            pack = _build_pack_from_prepared_docs(label, docs_init, pii_redacted=pii_init, per_format=4)

    if _clean_layout_text(ai_clean) == _clean_layout_text(uf_clean):
        em = pack.get("edit_memory") or _empty_edit_memory()
        return {
            "schema_version": core.VERSION,
            "label": label,
            "changed": False,
            "noop": True,
            "similarity_ratio": 1.0,
            "edit_count": int(em.get("edit_count") or 0),
            "pii_redacted": pii_redacted,
            "learned": {"added_bans": [], "added_replacements": [], "pronoun_shifts": [], "key_changes": []},
        }

    em = dict(pack.get("edit_memory") or _empty_edit_memory())
    # Khử trùng trước mọi cập nhật trạng thái để không tăng giả edit_count / confidence khi nộp lặp cùng bản sửa
    win_ai_pre, win_uf_pre = _extract_contrastive_window(ai_clean, uf_clean)
    full_edit_sha = hashlib.sha256((_clean_layout_text(ai_clean) + "\0" + _clean_layout_text(uf_clean)).encode("utf-8")).hexdigest()
    pair_sha_pre = hashlib.sha256((win_ai_pre + "\0" + win_uf_pre).encode("utf-8")).hexdigest()
    seen_hashes = [str(h) for h in (em.get("seen_edit_hashes") or []) if isinstance(h, str)]
    existing_pair_shas = {
        str(p.get("sha256") or "")
        for p in (em.get("contrastive_pairs") or [])
        if isinstance(p, dict)
    }
    if full_edit_sha in seen_hashes or pair_sha_pre in existing_pair_shas:
        ai_w_dup = [w.lower() for w in core.WORD_RE.findall(ai_clean)]
        uf_w_dup = [w.lower() for w in core.WORD_RE.findall(uf_clean)]
        sim_dup = difflib.SequenceMatcher(None, ai_w_dup, uf_w_dup, autojunk=False).ratio()
        return {
            "schema_version": core.VERSION,
            "label": label,
            "changed": False,
            "noop": True,
            "reason": "duplicate_edit",
            "similarity_ratio": round(sim_dup, 4),
            "edit_count": int(em.get("edit_count") or 0),
            "pii_redacted": pii_redacted,
            "learned": {"added_bans": [], "added_replacements": [], "pronoun_shifts": [], "key_changes": []},
        }

    edit_count = int(em.get("edit_count") or 0) + 1
    em["edit_count"] = edit_count
    em["pii_redacted_in_edits"] = int(em.get("pii_redacted_in_edits") or 0) + pii_redacted
    seen_hashes.append(full_edit_sha)
    em["seen_edit_hashes"] = seen_hashes[-200:]

    # 1. Căn hàng 2 tầng: Câu -> Span (autojunk=False)
    ai_sents = core.split_sentences(ai_clean)
    uf_sents = core.split_sentences(uf_clean)
    ai_words_all = [w.lower() for w in core.WORD_RE.findall(ai_clean)]
    uf_words_all = [w.lower() for w in core.WORD_RE.findall(uf_clean)]
    full_sim = difflib.SequenceMatcher(None, ai_words_all, uf_words_all, autojunk=False).ratio()

    matched_pairs: list[tuple[dict[str, Any], dict[str, Any]]] = []
    used_uf: set[int] = set()
    deleted_sents: list[dict[str, Any]] = []
    for sa in ai_sents:
        ta = {w.lower() for w in sa["words"] if w.lower() not in PURE_GRAMMAR_STOPWORDS}
        best_j = -1
        best_r = 0.0
        for j, su in enumerate(uf_sents):
            if j in used_uf:
                continue
            tu = {w.lower() for w in su["words"] if w.lower() not in PURE_GRAMMAR_STOPWORDS}
            jacc = _jaccard(frozenset(ta), frozenset(tu))
            seq_r = difflib.SequenceMatcher(
                None, [w.lower() for w in sa["words"]], [w.lower() for w in su["words"]], autojunk=False
            ).ratio()
            score = max(jacc, seq_r)
            if score > best_r:
                best_r = score
                best_j = j
        if best_j >= 0 and best_r >= 0.35:
            used_uf.add(best_j)
            if best_r < 0.999:
                matched_pairs.append((sa, uf_sents[best_j]))
        else:
            deleted_sents.append(sa)

    # 2. Pronoun shifts (cả span replace trực tiếp lẫn dịch chuyển toàn bài)
    shifts_map: dict[tuple[str, str], dict[str, Any]] = {
        (str(s["from"]), str(s["to"])): dict(s)
        for s in (em.get("pronoun_shifts") or [])
        if isinstance(s, dict) and s.get("from") and s.get("to")
    }
    new_shifts: list[dict[str, Any]] = []

    def _pronoun_role(p: str) -> str | None:
        if p in SELF_PRONOUNS or p in EN_SELF_PRONOUNS:
            return "self"
        if p in AUDIENCE_PRONOUNS or p in EN_AUDIENCE_PRONOUNS:
            return "audience"
        return None

    edit_is_vi = _is_vi_text(ai_clean) or _is_vi_text(uf_clean)

    def _count_prons(txt: str) -> Counter[str]:
        c: Counter[str] = Counter()
        masked = core._mask_quoted_text(txt)
        if edit_is_vi:
            for m in _PRONOUN_RE.finditer(masked):
                raw_m = m.group(0)
                if raw_m == "Anh" and m.start() > 0 and masked[m.start() - 1] not in "\n.!?…(":
                    continue
                k = re.sub(r"\s+", " ", raw_m.lower()).strip()
                if k in PRONOUN_KEYS:
                    c[k] += 1
        else:
            c["I"] = _count_en_self_i(masked)
            c["we"] = _count_en_token(_EN_SELF_WE_RE, masked)
            c["you"] = _count_en_token(_EN_AUD_YOU_RE, masked)
        return c

    ai_prons = _count_prons(ai_clean)
    uf_prons = _count_prons(uf_clean)
    role_pairs = ((SELF_PRONOUNS, "self"), (AUDIENCE_PRONOUNS, "audience")) if edit_is_vi else ((EN_SELF_PRONOUNS, "self"), (EN_AUDIENCE_PRONOUNS, "audience"))
    for role_set, role_name in role_pairs:
        dropped_p = [p for p in role_set if ai_prons[p] >= 1 and uf_prons[p] == 0]
        gained_p = [p for p in role_set if uf_prons[p] >= 1 and ai_prons[p] == 0]
        if len(dropped_p) == 1 and len(gained_p) == 1:
            p_old, p_new = dropped_p[0], gained_p[0]
            rec = shifts_map.get((p_old, p_new)) or {"from": p_old, "to": p_new, "role": role_name, "count": 0}
            rec["count"] = int(rec["count"]) + 1
            shifts_map[(p_old, p_new)] = rec
            new_shifts.append({"from": p_old, "to": p_new, "role": role_name})

    # 3. Rút edit_bans và edit_replacements từ cặp câu khớp + câu bị xóa trọn
    bans_map: dict[str, dict[str, Any]] = {
        str(b["phrase"]).lower(): dict(b)
        for b in (em.get("edit_bans") or [])
        if isinstance(b, dict) and b.get("phrase")
    }
    repl_map: dict[tuple[str, str], dict[str, Any]] = {
        (str(r["before"]).lower(), str(r["after"]).lower()): dict(r)
        for r in (em.get("edit_replacements") or [])
        if isinstance(r, dict) and r.get("before") and r.get("after")
    }
    added_bans: list[str] = []
    added_replacements: list[dict[str, str]] = []
    uf_low = uf_clean.lower()

    def _add_ban(phrase: str, orig_sent: str) -> None:
        toks = phrase.split()
        if not (2 <= len(toks) <= 6):
            return
        if all(t in STOPWORDS for t in toks) or (toks[0] in PURE_GRAMMAR_STOPWORDS and toks[-1] in PURE_GRAMMAR_STOPWORDS):
            return
        if _has_digits_or_mid_proper(phrase, orig_sent):
            return
        if re.search(rf"(?<!\w){re.escape(phrase)}(?!\w)", uf_low):
            return
        rec = bans_map.get(phrase) or {"phrase": phrase, "count": 0, "confidence": "low"}
        rec["count"] = int(rec["count"]) + 1
        if rec["count"] >= 2 or _is_high_conf_slop_cue(phrase):
            rec["confidence"] = "high"
        bans_map[phrase] = rec
        if phrase not in added_bans:
            added_bans.append(phrase)

    for sa, su in matched_pairs:
        wa = [w.lower() for w in sa["words"]]
        wu = [w.lower() for w in su["words"]]
        sm = difflib.SequenceMatcher(None, wa, wu, autojunk=False)
        for tag, i1, i2, j1, j2 in sm.get_opcodes():
            if tag == "delete":
                span = wa[i1:min(i2, i1 + 6)]
                if len(span) >= 2:
                    _add_ban(" ".join(span), sa["text"])
            elif tag == "replace":
                b_toks = wa[i1:i2]
                a_toks = wu[j1:j2]
                b_ph = " ".join(b_toks)
                a_ph = " ".join(a_toks)
                # Kiểm tra đổi đại từ trực tiếp
                r_b = _pronoun_role(b_ph)
                r_a = _pronoun_role(a_ph)
                if r_b and r_a and r_b == r_a and b_ph != a_ph:
                    if not any(ns["from"] == b_ph and ns["to"] == a_ph for ns in new_shifts):
                        rec = shifts_map.get((b_ph, a_ph)) or {"from": b_ph, "to": a_ph, "role": r_b, "count": 0}
                        rec["count"] = int(rec["count"]) + 1
                        shifts_map[(b_ph, a_ph)] = rec
                        new_shifts.append({"from": b_ph, "to": a_ph, "role": r_b})
                    continue
                if 2 <= len(b_toks) <= 10 and 1 <= len(a_toks) <= 10 and b_ph != a_ph:
                    if _has_digits_or_mid_proper(b_ph, sa["text"]) or _has_digits_or_mid_proper(a_ph, su["text"]):
                        continue
                    if all(t in PURE_GRAMMAR_STOPWORDS for t in b_toks) and all(t in PURE_GRAMMAR_STOPWORDS for t in a_toks):
                        continue
                    r_rec = repl_map.get((b_ph, a_ph)) or {"before": b_ph, "after": a_ph, "count": 0, "kind": "phrase"}
                    r_rec["count"] = int(r_rec["count"]) + 1
                    repl_map[(b_ph, a_ph)] = r_rec
                    added_replacements.append({"before": b_ph, "after": a_ph})
                    if len(b_toks) <= 6 and _is_high_conf_slop_cue(b_ph):
                        _add_ban(b_ph, sa["text"])

    # Câu bị xóa trọn: rút cụm đầu/cuối nếu là câu rào đón / kết bài slop
    for sd_sent in deleted_sents:
        ws = [w.lower() for w in sd_sent["words"]]
        if 2 <= len(ws) <= 6:
            _add_ban(" ".join(ws), sd_sent["text"])
        elif len(ws) > 6:
            head = " ".join(ws[:4])
            if _is_high_conf_slop_cue(head):
                _add_ban(head, sd_sent["text"])

    # 4. Spacing & Punctuation deltas (trung bình thích ứng 1/n cho 3 mẫu đầu, sau đó EMA alpha=0.35)
    sp_ai = _measure_single_spacing(ai_clean)
    sp_uf = _measure_single_spacing(uf_clean)
    s_del = dict(em.get("spacing_deltas") or _empty_edit_memory()["spacing_deltas"])
    n_sp = int(s_del.get("samples") or 0) + 1
    alpha = (1.0 / n_sp) if n_sp <= 3 else 0.35

    def _ema(prev: float, cur: float) -> float:
        return round(prev * (1.0 - alpha) + cur * alpha, 4)

    s_del["samples"] = n_sp
    s_del["blank_line_ratio_delta_ema"] = _ema(_safe_float(s_del.get("blank_line_ratio_delta_ema")), sp_uf["blank_line_ratio"] - sp_ai["blank_line_ratio"])
    s_del["avg_para_words_delta_ema"] = _ema(_safe_float(s_del.get("avg_para_words_delta_ema")), sp_uf["avg_para_words"] - sp_ai["avg_para_words"])
    s_del["one_line_para_ratio_delta_ema"] = _ema(_safe_float(s_del.get("one_line_para_ratio_delta_ema")), sp_uf["one_line_para_ratio"] - sp_ai["one_line_para_ratio"])
    s_del["opener_words_delta_ema"] = _ema(_safe_float(s_del.get("opener_words_delta_ema")), sp_uf["opener_words"] - sp_ai["opener_words"])
    s_del["opener_target_words_ema"] = _ema(_safe_float(s_del.get("opener_target_words_ema")), sp_uf["opener_words"])

    if s_del["avg_para_words_delta_ema"] <= -6.0 or s_del["one_line_para_ratio_delta_ema"] >= 0.15:
        s_del["para_tendency"] = "split_shorter"
    elif s_del["avg_para_words_delta_ema"] >= 8.0:
        s_del["para_tendency"] = "merge_prose"
    else:
        s_del["para_tendency"] = "keep"

    if s_del["blank_line_ratio_delta_ema"] >= 0.08:
        s_del["blank_line_tendency"] = "more_air"
    elif s_del["blank_line_ratio_delta_ema"] <= -0.08:
        s_del["blank_line_tendency"] = "tighter"
    else:
        s_del["blank_line_tendency"] = "keep"

    if sp_ai["bullet_count"] >= 2 and sp_uf["bullet_count"] == 0:
        s_del["bullet_action"] = "strip_bullets"
        s_del["preferred_bullet_char"] = ""
    elif sp_ai["bullet_count"] == 0 and sp_uf["bullet_count"] >= 2:
        s_del["bullet_action"] = "add_bullets"
        s_del["preferred_bullet_char"] = sp_uf["bullet_char"]
    elif sp_ai["bullet_count"] >= 2 and sp_uf["bullet_count"] >= 2 and sp_ai["bullet_char"] != sp_uf["bullet_char"]:
        s_del["bullet_action"] = "change_bullet_char"
        s_del["preferred_bullet_char"] = sp_uf["bullet_char"]

    s_del["shorten_opener"] = bool(s_del["opener_words_delta_ema"] <= -4.0)

    # Punctuation deltas
    pt_ai = _measure_single_punct(ai_clean)
    pt_uf = _measure_single_punct(uf_clean)
    p_del = dict(em.get("punctuation_deltas") or _empty_edit_memory()["punctuation_deltas"])
    p_ema = dict(p_del.get("per_100w_delta_ema") or _empty_edit_memory()["punctuation_deltas"]["per_100w_delta_ema"])
    z_cnts = dict(p_del.get("zeroed_counts") or {})
    p_del["samples"] = n_sp
    for k in p_ema:
        p_ema[k] = _ema(_safe_float(p_ema.get(k)), pt_uf[k] - pt_ai[k])
        if pt_ai[k] > 0.0 and pt_uf[k] == 0.0:
            z_cnts[k] = int(z_cnts.get(k) or 0) + 1
    suppressed = sorted(
        k for k in ("em_dash", "emoji", "exclaim", "colon", "question")
        if int(z_cnts.get(k) or 0) >= max(1, n_sp // 2) or p_ema[k] <= -0.5
    )
    preferred = sorted(
        k for k in ("ellipsis", "parens", "emoticon", "quotes")
        if p_ema[k] >= 0.4 and k not in suppressed
    )
    p_del["per_100w_delta_ema"] = p_ema
    p_del["zeroed_counts"] = z_cnts
    p_del["suppressed"] = suppressed
    p_del["preferred"] = preferred

    # 5. Tổng hợp key_changes & lưu contrastive_pairs (dedup SHA-256 + MMR eviction)
    key_changes: list[str] = []
    if sp_uf["opener_words"] <= sp_ai["opener_words"] - 4:
        key_changes.append(f"Rút câu mở từ {int(sp_ai['opener_words'])} xuống {int(sp_uf['opener_words'])} từ")
    if new_shifts:
        sh_str = ", ".join(f"'{s['from']}'→'{s['to']}'" for s in new_shifts[:2])
        key_changes.append(f"Đổi xưng hô {sh_str}")
    if sp_ai["bullet_count"] >= 2 and sp_uf["bullet_count"] == 0:
        key_changes.append(f"Xóa {sp_ai['bullet_count']} dòng bullet, chuyển thành văn xuôi liền")
    elif sp_uf["avg_para_words"] <= sp_ai["avg_para_words"] - 6:
        key_changes.append("Chẻ đoạn ngắn thoáng mắt hơn")
    elif sp_uf["avg_para_words"] >= sp_ai["avg_para_words"] + 8:
        key_changes.append("Gộp đoạn liền mạch hơn")
    zeroed_now = [k for k in ("em_dash", "emoji", "exclaim") if pt_ai[k] > 0 and pt_uf[k] == 0]
    if zeroed_now:
        key_changes.append("Xóa sạch " + ", ".join(zeroed_now))
    if added_replacements:
        r0 = added_replacements[0]
        key_changes.append(f"Đổi '{r0['before']}' → '{r0['after']}'")
    if not key_changes:
        key_changes.append("Gọt lại nhịp câu và diễn đạt sát giọng thật hơn")

    win_ai, win_uf = _extract_contrastive_window(ai_clean, uf_clean)
    pair_sha = hashlib.sha256((win_ai + "\0" + win_uf).encode("utf-8")).hexdigest()
    target_sha = hashlib.sha256(win_uf.encode("utf-8")).hexdigest()
    pair_fmt = classify_format(uf_clean)
    new_pair = {
        "sha256": pair_sha,
        "target_sha256": target_sha,
        "format": pair_fmt,
        "ai_before": win_ai,
        "user_after": win_uf,
        "key_changes": key_changes[:4],
        "words_before": _word_count(ai_clean),
        "words_after": _word_count(uf_clean),
    }

    pairs: list[dict[str, Any]] = [
        p for p in (em.get("contrastive_pairs") or [])
        if isinstance(p, dict) and p.get("sha256") != pair_sha and p.get("target_sha256") != target_sha
    ]
    pairs.append(new_pair)
    if len(pairs) > max_pairs:
        # Cắt cặp trùng lặp nhất trong bucket đông nhất, giữ >= 2 cặp/bucket đã có
        while len(pairs) > max_pairs:
            by_b = Counter(str(p.get("format") or "short") for p in pairs)
            largest_b = by_b.most_common(1)[0][0]
            b_idxs = [i for i, p in enumerate(pairs) if str(p.get("format") or "short") == largest_b]
            if len(b_idxs) <= 2:
                pairs.pop(0)
                continue
            grams = {i: _word_trigrams(corpus._tokens(str(pairs[i].get("user_after") or ""))) for i in b_idxs}
            worst_idx = b_idxs[0]
            worst_sim = -1.0
            for i in b_idxs[:-1]:  # giữ cặp mới thêm ở cuối
                sim = max((_jaccard(grams[i], grams[j]) for j in b_idxs if j != i), default=0.0)
                if sim > worst_sim:
                    worst_sim = sim
                    worst_idx = i
            pairs.pop(worst_idx)

    em["edit_bans"] = sorted(bans_map.values(), key=lambda x: (-int(x["count"]), str(x["phrase"])))[:40]
    em["edit_replacements"] = sorted(repl_map.values(), key=lambda x: (-int(x["count"]), str(x["before"])))[:30]
    em["spacing_deltas"] = s_del
    em["punctuation_deltas"] = p_del
    em["pronoun_shifts"] = sorted(shifts_map.values(), key=lambda x: (-int(x["count"]), str(x["from"]), str(x["to"])))[:12]
    em["contrastive_pairs"] = pairs

    pack["schema"] = VOICE_PACK_SCHEMA
    pack["schema_version"] = core.VERSION
    pack["edit_memory"] = em
    _write_pack_atomic(label, pack)

    return {
        "schema_version": core.VERSION,
        "label": label,
        "changed": True,
        "noop": False,
        "similarity_ratio": round(full_sim, 3),
        "edit_count": edit_count,
        "pii_redacted": pii_redacted,
        "learned": {
            "added_bans": added_bans[:10],
            "added_replacements": added_replacements[:10],
            "pronoun_shifts": new_shifts,
            "spacing_deltas": {
                "para_tendency": s_del["para_tendency"],
                "blank_line_tendency": s_del["blank_line_tendency"],
                "bullet_action": s_del["bullet_action"],
                "shorten_opener": s_del["shorten_opener"],
            },
            "punctuation_deltas": {
                "suppressed": suppressed,
                "preferred": preferred,
            },
            "key_changes": key_changes[:4],
        },
    }


# ---------------------------------------------------------------------------
# Write Prompt & Linter Profile Extraction & Public-Safe Sanitizer
# ---------------------------------------------------------------------------

def _pick_pack_exemplars(
    pack: dict[str, Any],
    label: str,
    fmt: str,
    query: str,
    k: int,
    target_words: int | None,
) -> list[tuple[str, dict[str, Any]]]:
    """Lấy k bài mẫu gần nhất qua `retrieve_exemplars` (BM25) giới hạn trong pack; thiếu thì mượn nhóm khác."""
    exemplars_by_fmt: dict[str, list[dict[str, Any]]] = pack.get("exemplars") or {}
    picked: list[tuple[str, dict[str, Any]]] = []
    seen_texts: set[str] = set()

    def _take_from_pool(pool: list[tuple[str, dict[str, Any]]], need: int) -> None:
        if need <= 0 or not pool:
            return
        indexed_docs = [
            {
                "id": i,
                "text": str(item.get("text", "")),
                "engagement": _safe_float(item.get("engagement"), 0.0),
            }
            for i, (_, item) in enumerate(pool)
        ]
        max_len = max((len(d["text"]) for d in indexed_docs), default=1500)
        bm25_res = corpus.retrieve_exemplars(
            query,
            label,
            k=need,
            max_chars=max(1500, max_len),
            target_words=target_words,
            docs=indexed_docs,
        )
        used_idx: set[int] = set()
        for ex in bm25_res.get("exemplars", []):
            idx = int(ex["id"])
            if idx in used_idx or not (0 <= idx < len(pool)):
                continue
            b_name, item = pool[idx]
            txt = str(item.get("text", ""))
            if txt in seen_texts:
                continue
            used_idx.add(idx)
            seen_texts.add(txt)
            picked.append((b_name, item))
            if len(picked) >= k:
                return
        for idx, (b_name, item) in enumerate(pool):
            if idx in used_idx:
                continue
            txt = str(item.get("text", ""))
            if txt in seen_texts:
                continue
            seen_texts.add(txt)
            picked.append((b_name, item))
            if len(picked) >= k:
                return

    primary_pool = [(fmt, item) for item in (exemplars_by_fmt.get(fmt) or []) if isinstance(item, dict) and item.get("text")]
    _take_from_pool(primary_pool, k)

    if len(picked) < k:
        fallback_pool: list[tuple[str, dict[str, Any]]] = []
        for other_fmt in FORMAT_BUCKETS:
            if other_fmt == fmt:
                continue
            for item in (exemplars_by_fmt.get(other_fmt) or []):
                if isinstance(item, dict) and item.get("text"):
                    fallback_pool.append((other_fmt, item))
        fallback_pool.sort(key=lambda row: (-_safe_float(row[1].get("engagement"), 0.0), corpus._text_key(str(row[1]["text"]))))
        _take_from_pool(fallback_pool, k - len(picked))

    return picked


def _resolve_format_context(pack: dict[str, Any], fmt_norm: str) -> tuple[dict[str, Any], dict[str, Any] | None, dict[str, Any] | None]:
    """Trả (moves, spacing_dna, typography_dna) ưu tiên theo format cụ thể khi đủ mẫu, fallback toàn kho."""
    mbf = (pack.get("moves_by_format") or {}).get(fmt_norm)
    use_fmt = (
        isinstance(mbf, dict)
        and isinstance(mbf.get("moves"), dict)
        and (not mbf.get("fallback_to_global", True) or (int(pack.get("doc_count") or 0) < 6 and int(mbf.get("doc_count") or 0) >= 1))
    )
    if use_fmt:
        return (
            mbf["moves"],
            mbf.get("spacing_dna") or pack.get("spacing_dna"),
            mbf.get("typography_dna") or pack.get("typography_dna"),
        )
    return (
        pack.get("moves") or {},
        pack.get("spacing_dna"),
        pack.get("typography_dna"),
    )


# Số từ ước lượng khi phiếu không ghi độ dài
_FORMAT_TYPICAL_WORDS = {"micro": 30, "short": 100, "long": 300, "sales": 150}


def _voice_ceiling_lines(moves: dict[str, Any], words: int) -> list[str]:
    """Đổi mật độ đo trên bài thật thành số đếm tối đa cho đúng bài này.

    So mù cho thấy model đọc bài mẫu rồi nhái dày gấp đôi giọng thật (tiếng đệm, emoji), người đọc nhận ra ngay.
    """
    particles = moves.get("particles_per_100_sentences")
    if not isinstance(particles, dict):
        return []
    sentences = words / max(5.0, _safe_float(moves.get("median_sentence_words"), 11.0))
    caps = {
        "tiếng đệm cuối câu (nhen, đó, nha, hén…)": sum(_safe_float(v, 0.0) for v in particles.values()) * sentences / 100,
        "emoji": _safe_float(moves.get("emoji_per_100_words"), 0.0) * words / 100,
        "chữ tiếng Anh ngoài tên riêng": _safe_float(moves.get("english_code_mix_rate"), 0.0) * words,
    }
    lines = ["", f"## TRẦN CHO BÀI NÀY (~{words} từ, tính từ bài thật của giọng này)"]
    lines.extend(f"- {name}: tối đa {int(value + 0.5)}" for name, value in caps.items())
    lines.append("- Giọng nằm ở chuyện người đó chọn kể và chỗ họ bỏ qua, không nằm ở mấy chữ đuôi câu. Thà thiếu còn hơn nhái lố.")
    return lines


def extract_voice_profile_for_linter(pack: dict[str, Any], fmt: str | None = None) -> dict[str, Any]:
    """Chuyển Voice Pack v1/v2 thành `voice_profile` an toàn cho `core.analyze_text()` để không phạt oan cá tính thật."""
    fmt_norm = fmt if fmt in FORMAT_BUCKETS else "short"
    moves, spacing, typo = _resolve_format_context(pack, fmt_norm)
    vp: dict[str, Any] = {}
    if isinstance(moves, dict) and "one_sentence_paragraph_share" in moves:
        vp["one_sentence_paragraph_share"] = _safe_float(moves.get("one_sentence_paragraph_share"), 0.0)
    if isinstance(spacing, dict):
        p75 = _safe_float(spacing.get("block_words_p75"), 0.0)
        if p75 > 45.0:
            vp["max_para_words"] = min(120, int(math.ceil(p75 * 1.15)))
    if isinstance(typo, dict):
        lo = typo.get("linter_overrides") or {}
        if "max_emoji_total" in lo:
            vp["max_emoji_total"] = int(lo["max_emoji_total"])
        if "min_cv_cadence" in lo:
            vp["min_cv_cadence"] = float(lo["min_cv_cadence"])
    prot = [
        str(c["phrase"]).strip()
        for c in (pack.get("protect_candidates") or [])
        if isinstance(c, dict) and c.get("auto_protect") and c.get("phrase")
    ]
    if prot:
        vp["allowlist"] = prot
    return vp


def sanitize_pack_for_public_prompt(pack: dict[str, Any], *, allow_exemplars: bool = False) -> dict[str, Any]:
    """Dựng bản sao Voice Pack công khai theo allowlist cho `--public-safe`:
    khi `allow_exemplars=False`, loại hoàn toàn bài mẫu nguyên văn, CTA nguyên văn, cụm chữ ký riêng
    và toàn bộ dữ liệu văn bản sửa tay (`contrastive_pairs`, `edit_replacements`, `edit_bans`).
    """
    if allow_exemplars:
        return pack

    def _clean_moves_obj(raw_m: Any) -> dict[str, Any]:
        m_c = dict(raw_m) if isinstance(raw_m, dict) else {}
        m_c["cta_style_examples"] = []
        m_c["cta_samples"] = []
        m_c["bullets"] = [
            b for b in (m_c.get("bullets") or [])
            if not str(b).startswith("Kiểu câu kết / CTA:")
        ]
        return m_c

    clean: dict[str, Any] = {
        "schema": pack.get("schema", VOICE_PACK_SCHEMA),
        "schema_version": pack.get("schema_version", core.VERSION),
        "label": pack.get("label", ""),
        "doc_count": int(pack.get("doc_count") or 0),
        "per_format": int(pack.get("per_format") or 4),
        "mmr_lambda": pack.get("mmr_lambda", MMR_LAMBDA),
        "format_counts": dict(pack.get("format_counts") or {}),
        "exemplars": {},
        "moves": _clean_moves_obj(pack.get("moves")),
        "signature_phrases": {},
        "protect_candidates": [],
        "learned_bans_source": pack.get("learned_bans_source", "rules_fallback"),
        "learned_bans": list(pack.get("learned_bans") or []),
    }
    if isinstance(pack.get("spacing_dna"), dict):
        clean["spacing_dna"] = dict(pack["spacing_dna"])
    if isinstance(pack.get("typography_dna"), dict):
        clean["typography_dna"] = dict(pack["typography_dna"])
    if isinstance(pack.get("moves_by_format"), dict):
        mbf_clean: dict[str, Any] = {}
        for k_fmt, entry in pack["moves_by_format"].items():
            if isinstance(entry, dict):
                e_c = dict(entry)
                if isinstance(e_c.get("moves"), dict):
                    e_c["moves"] = _clean_moves_obj(e_c["moves"])
                mbf_clean[k_fmt] = e_c
        clean["moves_by_format"] = mbf_clean
    if isinstance(pack.get("edit_memory"), dict):
        em_orig = pack["edit_memory"]
        em_c = _empty_edit_memory()
        em_c["edit_count"] = int(em_orig.get("edit_count") or 0)
        if isinstance(em_orig.get("spacing_deltas"), dict):
            em_c["spacing_deltas"] = dict(em_orig["spacing_deltas"])
        if isinstance(em_orig.get("punctuation_deltas"), dict):
            em_c["punctuation_deltas"] = dict(em_orig["punctuation_deltas"])
        if isinstance(em_orig.get("pronoun_shifts"), list):
            em_c["pronoun_shifts"] = [dict(x) for x in em_orig["pronoun_shifts"] if isinstance(x, dict)]
        clean["edit_memory"] = em_c
    return clean


def build_write_prompt(
    brief: dict[str, Any],
    label: str | None = None,
    fmt: str | None = None,
    *,
    k: int = 3,
    k_contrastive: int = 2,
    khen: str | None = None,
    che: str | None = None,
    mode: str = "full",
) -> str:
    """Dựng prompt viết bài tiếng Việt từ phiếu trước khi viết, bám bài mẫu thật nếu có Voice Pack.

    Phiếu thiếu chi tiết thật, người đọc, góc nhìn hoặc insight thì từ chối và trả về câu hỏi cần hỏi lại:
    không có nguyên liệu mà vẫn viết là chỗ chữ nghe AI sinh ra. `label=None` khi chưa có kho giọng;
    `fmt=None` thì lấy theo kênh (`brief["channel"]`). `mode="lean"` cắt các bảng thống kê cơ học để bài
    mẫu thật tự dẫn giọng và giảm cảm giác gồng checklist.
    """
    mode_norm = str(mode or "full").strip().lower()
    if mode_norm not in PROMPT_MODES:
        raise ValueError(f"mode phải là một trong: {', '.join(PROMPT_MODES)}.")
    lean = mode_norm == "lean"
    if not isinstance(brief, dict):
        raise ValueError("brief phải là một đối tượng JSON (dict).")
    raw_topic = brief.get("topic")
    if raw_topic is None or not isinstance(raw_topic, str) or not raw_topic.strip():
        raise ValueError("brief thiếu trường bắt buộc 'topic' (phải là chuỗi không rỗng).")
    topic = raw_topic.strip()
    raw_facts = brief.get("facts")
    if raw_facts is not None:
        if not isinstance(raw_facts, (list, tuple)) or not all(isinstance(f, str) for f in raw_facts):
            raise ValueError("brief['facts'] phải là danh sách chuỗi.")
    facts = [f.strip() for f in (raw_facts or []) if f.strip()]
    raw_words = brief.get("raw_words")
    if raw_words is not None and not isinstance(raw_words, str) and not (
        isinstance(raw_words, (list, tuple)) and all(isinstance(w, str) for w in raw_words)
    ):
        raise ValueError("brief['raw_words'] phải là chuỗi hoặc danh sách chuỗi.")
    for opt_field in ("audience", "goal", "cta", "parent_post", "reader_mind", "own_view", "insight", "doubt", "consent", "knowledge", "vision"):
        opt_val = brief.get(opt_field)
        if opt_val is not None and not isinstance(opt_val, str):
            raise ValueError(f"brief['{opt_field}'] phải là chuỗi.")
    audience = (brief.get("audience") or "").strip()
    goal = (brief.get("goal") or "").strip()
    cta = (brief.get("cta") or "").strip()
    length_words_raw = brief.get("length_words")
    target_words: int | None = None
    if length_words_raw is not None and (not isinstance(length_words_raw, str) or length_words_raw.strip() != ""):
        if isinstance(length_words_raw, bool) or isinstance(length_words_raw, float):
            raise ValueError("brief['length_words'] phải là số nguyên dương.")
        if isinstance(length_words_raw, int):
            target_words = length_words_raw
        elif isinstance(length_words_raw, str) and length_words_raw.strip().isdigit():
            target_words = int(length_words_raw.strip())
        else:
            raise ValueError("brief['length_words'] phải là số nguyên dương.")
        if target_words <= 0:
            raise ValueError("brief['length_words'] phải là số nguyên dương.")

    channel = human_voice.channels()[human_voice.resolve_channel(brief)]
    if label is not None:
        label = corpus.validate_label(label)
    requested_format = str(fmt or human_voice.default_format(brief)).strip().lower()
    lessons = requested_format == "bai-hoc"
    fmt_norm = "long" if lessons else requested_format
    if fmt_norm not in FORMAT_BUCKETS:
        raise ValueError(f"Định dạng không hợp lệ: {fmt!r}. Chọn một trong: {', '.join((*FORMAT_BUCKETS, 'bai-hoc'))}.")
    k = int(k)
    if k < 1:
        raise ValueError("k phải >= 1.")
    problems = human_voice.prewrite_problems(brief)
    if problems:
        raise ValueError(human_voice.format_prewrite_problems(problems))

    pack = load_voice_pack(label) if label is not None else {"learned_bans": _fallback_lexical_bans()}
    query = " ".join([topic, *facts[:3], audience, goal]).strip()
    chosen_exemplars = _pick_pack_exemplars(pack, label, fmt_norm, query, k, target_words) if label is not None else []
    moves, spacing_dna, typo_dna = _resolve_format_context(pack, fmt_norm)

    bullets = [str(b).strip() for b in (moves.get("bullets") or []) if str(b).strip()][:10]
    edit_mem = pack.get("edit_memory") if isinstance(pack.get("edit_memory"), dict) else _empty_edit_memory()

    # Gộp edit_bans (confidence == high) lên đầu danh sách không dùng
    ban_phrases: list[str] = []
    for eb in (edit_mem.get("edit_bans") or []):
        if isinstance(eb, dict) and eb.get("phrase") and (eb.get("confidence") == "high" or int(eb.get("count") or 0) >= 2):
            ph = str(eb["phrase"]).strip()
            if ph and ph not in ban_phrases:
                ban_phrases.append(ph)
    for item in (pack.get("learned_bans") or []):
        ph = str(item["phrase"]).strip() if isinstance(item, dict) and item.get("phrase") else (str(item).strip() if isinstance(item, str) else "")
        if ph and ph not in ban_phrases:
            ban_phrases.append(ph)

    lines: list[str] = [
        f"Hãy viết 1 bài tiếng Việt theo đúng giọng của voice pack `{label}`."
        if label is not None
        else "Hãy viết 1 bài tiếng Việt. Chưa có kho giọng của người đứng tên: giữ cách nói trong phiếu, đừng tự chế giọng.",
        "",
        "## BRIEF",
        f"- Chủ đề: {topic}",
        f"- Kênh: {channel['label']}",
        f"- Định dạng: {'Danh sách bài học' if lessons else FORMAT_LABELS[fmt_norm]}",
    ]
    if audience:
        lines.append(f"- Người đọc: {audience}")
    if goal:
        lines.append(f"- Mục tiêu: {goal}")
    if target_words is not None:
        lines.append(f"- Độ dài mục tiêu: ~{target_words} từ")
    if cta:
        lines.append(f"- CTA: {cta}")

    lines.extend([
        "",
        "## DỮ KIỆN THẬT — chỉ dùng những gì có ở đây",
        "Dữ kiện nào dùng thì giữ đúng; tuyệt đối không bịa thêm số liệu/tên/giá. Chi tiết phụ không hợp mạch thì để ngoài, đừng nhét cho đủ.",
    ])
    lines.extend(f"- {fact}" for fact in facts)
    lines.extend(human_voice.prewrite_prompt_lines(brief, lean=lean))

    if chosen_exemplars:
        lines.extend(["", "## BÀI THẬT MẪU — học giọng, nhịp, cách mở, KHÔNG chép câu"])
        for idx, (b_name, item) in enumerate(chosen_exemplars, 1):
            wc = item.get("word_count") or _word_count(str(item["text"]))
            note = b_name if b_name == fmt_norm else f"{b_name}, mượn từ nhóm khác"
            lines.append(f"### Mẫu {idx} ({note} · {wc} từ)")
            lines.append(str(item["text"]).strip())
            lines.append("")
        if lines[-1] == "":
            lines.pop()

    for heading, sample in (("MẪU KHEN — học nhịp", khen), ("MẪU CHÊ — phải tránh", che)):
        if sample is not None:
            if not isinstance(sample, str) or not sample.strip():
                raise ValueError("Mẫu khen/che phải là văn bản không rỗng.")
            if len(sample) > core.MAX_TEXT_CHARS:
                raise ValueError("Mẫu khen/che quá dài.")
            lines.extend(["", f"## {heading}", "Chỉ học nhịp hoặc nhận ra cách viết cần tránh. Cấm mượn ý, hình ảnh, câu chữ, tên và dữ kiện của mẫu; mẫu không phải phiếu sự thật.", sample])

    if lessons:
        lines.extend([
            "", "## KHUÔN DANH SÁCH BÀI HỌC (ưu tiên hơn thói quen từ mẫu)",
            "- Đánh số từng mục. Mỗi mục 2–4 câu: câu đầu là nhận định cụ thể, đứng riêng vẫn đáng đọc; tiếp theo là chuyện thật có số từ phiếu; rồi một cảnh nhìn thấy được HOẶC hệ quả có căn cứ.",
            "- Chỉ dùng chuyện, số và cảnh đã có trong phiếu sự thật. Thiếu chuyện thật hoặc số thật thì bớt mục; không bịa, không đổi chủ thể của số, không ép đủ số mục.",
            "- Kết toàn bài bằng đúng một câu hỏi cụ thể gắn với chuyện đã kể. Không đặt câu hỏi ở mục khác; không thêm lời kết sau câu hỏi.",
        ])

    if lean:
        pair_info = moves.get("pronoun_pair") if isinstance(moves.get("pronoun_pair"), dict) else None
        if pair_info and pair_info.get("pair_label"):
            lines.extend(["", f"- Xưng hô theo giọng này: giữ nhất quán cặp '{pair_info['pair_label']}', không trượt ngôi giữa chừng."])
    else:
        if bullets:
            lines.extend(["", "## THÓI QUEN VIẾT CẦN BÁM (6–10 điểm)"])
            lines.extend(f"- {bullet}" for bullet in bullets)

        if isinstance(spacing_dna, dict) and spacing_dna.get("spacing_bullets"):
            lines.extend(["", "## BỐ CỤC THỊ GIÁC & NHỊP SPACING (KHÓA THEO MẪU THẬT)"])
            for sb in spacing_dna["spacing_bullets"][:5]:
                lines.append(f"- {sb}")

        if isinstance(typo_dna, dict) and typo_dna.get("directives"):
            lines.extend(["", "## DẤU CÂU, VIẾT HOA & NHỊP CÂU"])
            for td in typo_dna["directives"][:4]:
                lines.append(f"- {td}")

        sig = pack.get("signature_phrases")
        if isinstance(sig, dict):
            catch_p = [str(x["phrase"]) for x in (sig.get("catchphrases") or [])[:5] if isinstance(x, dict) and x.get("phrase")]
            trans_p = [str(x["phrase"]) for x in (sig.get("transitions") or [])[:5] if isinstance(x, dict) and x.get("phrase")]
            close_p = [str(x["phrase"]) for x in (sig.get("closers") or [])[:5] if isinstance(x, dict) and x.get("phrase")]
            if catch_p or trans_p or close_p:
                lines.extend(["", "## DẤU VÂN TAY TỪ VỰNG RIÊNG (chỉ điểm xuyết tự nhiên 1–2 cụm đúng ngữ cảnh, KHÔNG nhồi đủ danh sách)"])
                if catch_p:
                    lines.append("- Cụm cửa miệng: " + " · ".join(f'"{c}"' for c in catch_p))
                if trans_p:
                    lines.append("- Cách chuyển ý: " + " · ".join(f'"{c}"' for c in trans_p))
                if close_p:
                    lines.append("- Cách hạ câu: " + " · ".join(f'"{c}"' for c in close_p))

    shown_bans = ban_phrases[:12] if lean else ban_phrases
    lines.extend([
        "",
        "## DANH SÁCH KHÔNG DÙNG",
        "Tuyệt đối không dùng các từ/cụm từ sau:",
    ])
    if shown_bans:
        for i in range(0, len(shown_bans), 6):
            lines.append("- " + " · ".join(shown_bans[i:i + 6]))
    else:
        lines.append("- (Không có cụm riêng vượt ngưỡng; vẫn giữ luật nền bên dưới.)")

    if int(edit_mem.get("edit_count") or 0) > 0:
        lines.extend(["", "## HIỆU CHỈNH TỪ BẢN SỬA TAY CỦA TÁC GIẢ"])
        p_shifts = edit_mem.get("pronoun_shifts") or []
        if p_shifts:
            sh = ", ".join(f"'{s['from']}' → '{s['to']}'" for s in p_shifts[:4] if isinstance(s, dict))
            if sh:
                lines.append(f"- Đổi xưng hô theo thói quen sửa tay: {sh}.")
        s_del = edit_mem.get("spacing_deltas") or {}
        if s_del.get("para_tendency") == "split_shorter":
            lines.append("- Tác giả thường chẻ đoạn ngắn thoáng mắt hơn so với bản nháp mặc định.")
        elif s_del.get("para_tendency") == "merge_prose":
            lines.append("- Tác giả thường gộp câu thành đoạn văn xuôi liền mạch hơn, không cắt vụn.")
        if s_del.get("bullet_action") == "strip_bullets":
            lines.append("- Tác giả thường xóa gạch đầu dòng và viết thành văn xuôi liền.")
        elif s_del.get("bullet_action") in {"add_bullets", "change_bullet_char"} and s_del.get("preferred_bullet_char"):
            lines.append(f"- Khi liệt kê, dùng ký hiệu `{s_del['preferred_bullet_char']}` đúng thói quen tác giả.")
        if s_del.get("shorten_opener"):
            lines.append(f"- Rút gọn câu mở bài ngắn gọn (~{int(round(_safe_float(s_del.get('opener_target_words_ema'), 10)))} từ).")
        p_del = edit_mem.get("punctuation_deltas") or {}
        if p_del.get("suppressed"):
            lines.append("- Dấu câu tác giả hay xóa bỏ: " + ", ".join(p_del["suppressed"]) + ".")
        if p_del.get("preferred"):
            lines.append("- Dấu câu tác giả hay thêm vào cho tự nhiên: " + ", ".join(p_del["preferred"]) + ".")
        repls = [r for r in (edit_mem.get("edit_replacements") or []) if isinstance(r, dict) and r.get("before") and r.get("after")][:5]
        for r in repls:
            lines.append(f"- Tránh `{r['before']}` → viết kiểu `{r['after']}`.")

        pairs_all = [p for p in (edit_mem.get("contrastive_pairs") or []) if isinstance(p, dict) and p.get("ai_before") and p.get("user_after")]
        if pairs_all and k_contrastive > 0:
            same_fmt = [p for p in pairs_all if p.get("format") == fmt_norm]
            pool_p = same_fmt if len(same_fmt) >= k_contrastive else (same_fmt + [p for p in pairs_all if p.get("format") != fmt_norm])
            p_docs = [{"id": i, "text": f"{p['ai_before']}\n{p['user_after']}", "engagement": 1.0} for i, p in enumerate(pool_p)]
            bm = corpus.retrieve_exemplars(query, label, k=k_contrastive, max_chars=1600, docs=p_docs)
            sel_idxs = [int(ex["id"]) for ex in bm.get("exemplars", []) if 0 <= int(ex["id"]) < len(pool_p)]
            for idx_fallback in range(len(pool_p) - 1, -1, -1):
                if len(sel_idxs) >= min(k_contrastive, len(pool_p)):
                    break
                if idx_fallback not in sel_idxs:
                    sel_idxs.append(idx_fallback)
            lines.append("- Đối chiếu cách tác giả tự sửa (CHỈ học cách gọt giọng & cấu trúc, KHÔNG chép dữ kiện sang bài mới):")
            for c_i, pidx in enumerate(sel_idxs[:k_contrastive], 1):
                cp = pool_p[pidx]
                lines.append(f"  - Cặp {c_i} — Nháp AI cần tránh: {cp['ai_before']}")
                lines.append(f"  - Cặp {c_i} — Bản tác giả đã sửa: {cp['user_after']}")
                if cp.get("key_changes"):
                    lines.append(f"  - Điểm sửa chính: {'; '.join(cp['key_changes'][:3])}")

    is_single_micro = (fmt_norm == "micro") or (isinstance(spacing_dna, dict) and spacing_dna.get("newline_style") == "single_block")
    if lessons:
        rules_3_to_5 = [
            "3. Giữ khuôn bài học đánh số; chỉ học nhịp từ mẫu, không mượn ý hay hình ảnh.",
            "4. Giữ mỗi mục 2–4 câu liền mạch, ngăn cách rõ các mục đánh số.",
            "5. Kết bằng đúng một câu hỏi cụ thể; giữ câu hỏi này khi đọc lại.",
        ]
    elif chosen_exemplars:
        rules_3_to_5 = [
            "3. Viết đúng cách tác giả các bài mẫu nói chuyện ngoài đời, không dựng bố cục bài văn/essay gọn gàng kiểu sách giáo khoa.",
            "4. Giữ trọn bài trong 1 nhịp nén gọn đúng bài mẫu, không bẻ vụn nhiều đoạn."
            if is_single_micro
            else "4. Thay đổi độ dài đoạn linh hoạt giống các bài mẫu (xen đoạn ngắn và đoạn dài tự nhiên).",
            "5. Kết bài theo đúng kiểu các bài mẫu kết (không thêm đoạn răn dạy hay tóm tắt thừa).",
        ]
    else:
        rules_3_to_5 = [
            "3. Viết như đang kể cho một người quen, không dựng bố cục bài văn gọn gàng kiểu sách giáo khoa.",
            "4. Giữ trọn bài trong 1 nhịp, không bẻ vụn nhiều đoạn." if is_single_micro else "4. Đoạn ngắn đoạn dài lệch nhau, đừng chia đều.",
            "5. Hết chuyện là dừng (không thêm đoạn răn dạy hay tóm tắt thừa).",
        ]
    final_checks = human_voice.final_check_lines()
    if lessons:
        final_checks[2] = "- Giữ câu hỏi kết cụ thể; chỉ bỏ lời kết thừa phía sau (nếu có)."
    if lean:
        lines.extend([
            *(_voice_ceiling_lines(moves, target_words or _FORMAT_TYPICAL_WORDS[fmt_norm]) if label is not None else []),
            *human_voice.not_a_report_lines(),
            "",
            "## ĐẦU RA",
            "Chỉ trả về bài viết hoàn chỉnh cuối cùng. Không giải thích, không tiêu đề thừa, không ghi chú trước hoặc sau bài.",
        ])
    else:
        lines.extend([
            "",
            "## 5 LUẬT CỨNG",
            "1. Mở bằng nhận định cụ thể của bài học đầu tiên, đứng riêng vẫn đáng đọc." if lessons else "1. Câu đầu vào thẳng một việc, một người hoặc một lời nói cụ thể trong phiếu — không mở bằng nhận định chung chung, không dựng mốc giờ cho có cảnh.",
            '2. Không dùng câu bản lề "có một điều/chuyện ... hơn ...:", không dùng "không phải X mà là Y", không liệt kê bộ ba (A, B và C), không mở bài bằng "Với [ngành]...".',
            *rules_3_to_5,
            *(_voice_ceiling_lines(moves, target_words or _FORMAT_TYPICAL_WORDS[fmt_norm]) if label is not None else []),
            *human_voice.not_a_report_lines(),
            *final_checks,
            "",
            "## ĐẦU RA",
            "Chỉ trả về bài viết hoàn chỉnh cuối cùng. Không giải thích, không tiêu đề thừa, không ghi chú trước hoặc sau bài.",
        ])
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# User-DNA Layer 6: Voice & Spacing Fidelity Scoring Engine (0 Cliff · 5 Sub-Axes)
# ---------------------------------------------------------------------------

def _band_dist(val: float, p25: float, p50: float, p75: float, *, abs_floor: float = 1.0) -> float:
    if p25 <= val <= p75:
        return 0.0
    spread = max(p75 - p25, max(0.15 * abs(p50), abs_floor))
    if val < p25:
        return min(3.0, (p25 - val) / spread)
    return min(3.0, (val - p75) / spread)


def _scalar_dist(val: float, target: float, *, rel_tol: float = 0.25, abs_tol: float = 1.0) -> float:
    tau = max(rel_tol * abs(target), abs_tol)
    return _band_dist(val, target - tau, target, target + tau, abs_floor=abs_tol)


def _compute_exemplar_copy_guard(text: str, voice_pack: dict[str, Any]) -> dict[str, Any]:
    """Đo rủi ro chép nguyên văn từ `exemplars` trong RAM bằng 8-gram shingle (0 phụ thuộc đĩa)."""
    draft_toks = corpus._tokens(_nfc(text))
    ex_texts: list[str] = []
    raw_ex = voice_pack.get("exemplars")
    if isinstance(raw_ex, dict):
        for items in raw_ex.values():
            for it in (items or []):
                if isinstance(it, dict) and it.get("text"):
                    ex_texts.append(str(it["text"]))
    elif isinstance(raw_ex, list):
        for it in raw_ex:
            if isinstance(it, dict) and it.get("text"):
                ex_texts.append(str(it["text"]))
            elif isinstance(it, str) and it.strip():
                ex_texts.append(it)

    if not ex_texts or len(draft_toks) < 6:
        return {"flagged": False, "copy_share": 0.0, "longest_copied_words": 0}

    ref_shingles: set[int] = set()
    ref_tok_lists: list[list[str]] = []
    for et in ex_texts:
        etoks = corpus._tokens(_nfc(et))
        ref_tok_lists.append(etoks)
        ref_shingles.update(corpus._shingle_hashes(etoks))

    draft_shingles = list(corpus._shingle_hashes(draft_toks))
    copy_share = _safe_div(sum(1 for h in draft_shingles if h in ref_shingles), len(draft_shingles)) if draft_shingles else 0.0

    # Đo đoạn khớp từ liên tiếp dài nhất (chống chép nguyên câu trên bài ngắn)
    longest_run = 0
    for etoks in ref_tok_lists:
        if not etoks:
            continue
        sm = difflib.SequenceMatcher(None, draft_toks, etoks, autojunk=False)
        for blk in sm.get_matching_blocks():
            if blk.size > longest_run:
                longest_run = blk.size

    flagged = (copy_share > 0.15) or (longest_run >= 12) or (len(draft_toks) <= 20 and longest_run >= 8)
    return {
        "flagged": bool(flagged),
        "copy_share": round(copy_share, 4),
        "longest_copied_words": int(longest_run),
    }


def score_voice_fidelity(
    text: str,
    voice_pack: dict[str, Any],
    fmt: str | None = None,
    *,
    threshold: float = 75.0,
    redact_private: bool = False,
) -> dict[str, Any]:
    """Chấm độ trung thành giọng & spacing (0–100) của `text` đối chiếu trực tiếp với Voice Pack v1/v2.

    5 sub-axes: spacing_fit (22%), typography_fit (16%), cadence_fit (20%),
    voice_signature_fit (20%), ban_and_edit_compliance (22% + 8-gram copy guard).
    Công thức bản lề liên tục (0 cliff) + short-text shrinkage cho bài ngắn.
    """
    if redact_private:
        voice_pack = sanitize_pack_for_public_prompt(voice_pack, allow_exemplars=False)
    norm = _nfc(text)
    words = core.WORD_RE.findall(norm)
    total_words = len(words)
    detected_fmt = classify_format(norm, total_words)
    resolved_fmt = fmt if (fmt and fmt != "auto" and fmt in FORMAT_BUCKETS) else detected_fmt
    label = str(voice_pack.get("label") or "<voice>")

    if total_words == 0:
        empty_axes = {
            k: {"score": 0.0}
            for k in ("spacing_fit", "typography_fit", "cadence_fit", "voice_signature_fit", "ban_and_edit_compliance")
        }
        return {
            "schema_version": core.VERSION,
            "label": label,
            "format": resolved_fmt,
            "detected_format": detected_fmt,
            "total_words": 0,
            "fidelity_score": 0.0,
            "threshold": float(threshold),
            "passed": False,
            "axes": empty_axes,
            "gaps": ["Văn bản rỗng (0 từ)."],
            "suggestions": ["Cung cấp nội dung văn bản có ít nhất 1 câu để chấm độ khớp giọng."],
            "edit_ban_hits": [],
            "unapplied_replacements": [],
            "learned_ban_hits": [],
            **({} if redact_private else {
                "copy_flagged": False,
                "copy_guard": {"flagged": False, "copy_share": 0.0, "longest_copied_words": 0},
            }),
        }

    moves, spacing_ref, typo_ref = _resolve_format_context(voice_pack, resolved_fmt)
    draft_doc = [{"text": norm, "word_count": total_words, "engagement": 0.0, "_tokens": corpus._tokens(norm), "_key": "draft", "_had_raw_url": bool(core.PII_URL_RE.search(norm))}]
    d_moves = _measure_moves(draft_doc)
    d_space = _measure_spacing_dna(draft_doc)
    d_typo = _measure_typography_dna(draft_doc)

    sents = core.split_sentences(norm)
    n_sents = len(sents)
    alpha_w = min(1.0, total_words / 40.0)
    alpha_s = min(1.0, max(0, n_sents - 1) / 4.0)
    gaps: list[str] = []
    suggestions: list[str] = []

    # 1. spacing_fit (0.22)
    sp_dists: list[tuple[float, float]] = []
    if isinstance(spacing_ref, dict):
        if d_space["newline_style"] != "single_block" or spacing_ref.get("newline_style") != "single_block":
            d_nl = _scalar_dist(d_space["double_break_share"], _safe_float(spacing_ref.get("double_break_share"), 0.8), rel_tol=0.15, abs_tol=0.20)
            sp_dists.append((0.22, d_nl))
            if d_nl > 1.0:
                gaps.append(f"spacing_fit: kiểu xuống dòng lệch mẫu (nháp={d_space['newline_style']} vs mẫu={spacing_ref.get('newline_style')}).")
                suggestions.append(f"Đổi nhịp ngắt dòng về kiểu '{spacing_ref.get('newline_style')}' của bài mẫu.")
        d_bw = _band_dist(
            d_space["block_words_p50"],
            _safe_float(spacing_ref.get("block_words_p25"), 10.0),
            _safe_float(spacing_ref.get("block_words_p50"), 20.0),
            _safe_float(spacing_ref.get("block_words_p75"), 35.0),
            abs_floor=6.0,
        )
        d_bsd = 0.0
        if d_space["blocks_per_post_p50"] >= 3.0:
            d_bsd = _scalar_dist(d_space["block_words_sd"], _safe_float(spacing_ref.get("block_words_sd"), 8.0), rel_tol=0.40, abs_tol=4.5) * alpha_w
        wall_over = max(0.0, d_space["wall_block_rate"] - _safe_float(spacing_ref.get("wall_block_rate"), 0.0) - 0.15)
        d_blk = min(3.0, 0.65 * d_bw + 0.35 * d_bsd + (0.8 if wall_over > 0 else 0.0))
        sp_dists.append((0.28, d_blk))
        if d_blk > 1.0:
            gaps.append(f"spacing_fit: độ dài khối trung vị {d_space['block_words_p50']:.0f} từ lệch dải mẫu ({spacing_ref.get('block_words_p25')}–{spacing_ref.get('block_words_p75')} từ).")
            suggestions.append(f"Chỉnh độ dài khối về khoảng {spacing_ref.get('block_words_p25')}–{spacing_ref.get('block_words_p75')} từ/khối.")

        d_hook = _scalar_dist(d_space["hook_line_words_p50"], _safe_float(spacing_ref.get("hook_line_words_p50"), 12.0), rel_tol=0.45, abs_tol=5.0)
        if _safe_float(spacing_ref.get("hook_line_words_p50"), 20.0) <= 14.0 and d_space["hook_line_chars_p50"] > 125:
            d_hook = min(3.0, d_hook + 0.6)
        sp_dists.append((0.17, d_hook))

        b_ref = _safe_float(spacing_ref.get("bullet_post_rate"), 0.0)
        d_bul = _scalar_dist(d_space["bullet_post_rate"], b_ref, rel_tol=0.30, abs_tol=0.35)
        if b_ref < 0.05 and d_space["bullet_post_rate"] > 0.0:
            d_bul = max(d_bul, 1.3)
            gaps.append("spacing_fit: nháp dùng gạch đầu dòng trong khi bài mẫu tác giả viết văn xuôi thuần.")
            suggestions.append("Gỡ danh sách gạch đầu dòng, gộp lại thành văn xuôi theo thói quen tác giả.")
        elif b_ref >= 0.25 and d_space["bullet_post_rate"] > 0.0 and spacing_ref.get("preferred_bullet_marker") and d_space["preferred_bullet_marker"] != spacing_ref["preferred_bullet_marker"]:
            d_bul = max(d_bul, 0.8)
            suggestions.append(f"Đổi ký hiệu gạch đầu dòng sang `{spacing_ref['preferred_bullet_marker']}` đúng bài mẫu.")
        sp_dists.append((0.15, d_bul))
    else:
        # Fallback cho Voice Pack v1 chưa có spacing_dna
        est_blk = _safe_float(moves.get("median_paragraph_sentences"), 2.0) * max(6.0, _safe_float(moves.get("median_sentence_words"), 14.0))
        sp_dists.append((0.60, _scalar_dist(d_space["block_words_p50"], est_blk, rel_tol=0.40, abs_tol=8.0)))

    d_1s = _scalar_dist(d_moves["one_sentence_paragraph_share"], _safe_float(moves.get("one_sentence_paragraph_share"), 0.5), rel_tol=0.25, abs_tol=0.22) * alpha_w
    sp_dists.append((0.18, d_1s))
    if d_1s > 1.1:
        gaps.append(f"spacing_fit: tỷ lệ đoạn 1 câu ({d_moves['one_sentence_paragraph_share']:.0%}) lệch mẫu ({_safe_float(moves.get('one_sentence_paragraph_share')):.0%}).")
        suggestions.append("Cân lại tỷ lệ đoạn 1 câu cho khớp bài mẫu tác giả.")

    w_sp_sum = sum(w for w, _ in sp_dists) or 1.0
    bar_sp = sum(w * dv for w, dv in sp_dists) / w_sp_sum
    spacing_score = round(_clamp(100.0 - 33.33 * bar_sp), 1)

    # 2. typography_fit (0.16)
    ty_dists: list[float] = []
    p_emoji_pen = 0.0
    p_dash_pen = 0.0
    ref_emoji_p100 = _safe_float(moves.get("emoji_per_100_words"), 0.0)
    draft_emojis = len(core.EMOJI_RE.findall(norm))
    if ref_emoji_p100 == 0.0 and draft_emojis > 0:
        p_emoji_pen = min(45.0, 20.0 + 10.0 * draft_emojis)
        gaps.append(f"typography_fit: dính {draft_emojis} emoji trong khi tác giả dùng 0 emoji.")
        suggestions.append("Xóa toàn bộ emoji cho đúng phong cách bài mẫu.")
    else:
        ty_dists.append(_scalar_dist(d_moves["emoji_per_100_words"], ref_emoji_p100, rel_tol=0.50, abs_tol=1.0))

    if isinstance(typo_ref, dict):
        rp = typo_ref.get("punctuation_per_100_words") or {}
        dp = d_typo["punctuation_per_100_words"]
        draft_em_dashes = len(re.findall(r"[—–]", norm))
        if _safe_float(rp.get("—/–"), 0.0) < 0.05 and draft_em_dashes > 0:
            p_dash_pen = min(35.0, 15.0 * draft_em_dashes)
            gaps.append(f"typography_fit: dính {draft_em_dashes} dấu gạch ngang '—/–' mà tác giả không dùng.")
            suggestions.append("Bỏ dấu '—/–', thay bằng dấu phẩy, ngoặc đơn hoặc tách câu.")
        for mk, abs_t in (("!", 0.8), (":", 0.9), ("...", 1.0), ("(...)", 0.9)):
            ty_dists.append(_scalar_dist(dp[mk], _safe_float(rp.get(mk), 0.0), rel_tol=0.50, abs_tol=abs_t) * alpha_w)
        rh = typo_ref.get("habits") or {}
        dh = d_typo["habits"]
        ty_dists.append(_scalar_dist(dh["lowercase_line_start_rate"], _safe_float(rh.get("lowercase_line_start_rate"), 0.0), rel_tol=0.40, abs_tol=0.25) * alpha_w)
        ty_dists.append(_scalar_dist(dh["allcaps_emphasis_word_rate"], _safe_float(rh.get("allcaps_emphasis_word_rate"), 0.0), rel_tol=0.50, abs_tol=0.02))

    bar_ty = statistics.fmean(ty_dists) if ty_dists else 0.0
    typography_score = round(_clamp(100.0 - 33.33 * bar_ty - p_emoji_pen - p_dash_pen), 1)

    # 3. cadence_fit (0.20)
    if isinstance(typo_ref, dict) and isinstance(typo_ref.get("cadence"), dict):
        rc = typo_ref["cadence"]
        dc = d_typo["cadence"]
        d_med = _band_dist(dc["sentence_words_p50"], _safe_float(rc.get("sentence_words_p25"), 8.0), _safe_float(rc.get("sentence_words_p50"), 14.0), _safe_float(rc.get("sentence_words_p75"), 22.0), abs_floor=3.0)
        ref_cv = _safe_float(rc.get("sentence_cv"), 0.45)
        raw_cv_d = _scalar_dist(dc["sentence_cv"], ref_cv, rel_tol=0.30, abs_tol=0.12) * alpha_s
        # Phạt nặng hơn (1.4x) nếu bài nháp phẳng/đều hơn tác giả
        d_cv = min(3.0, raw_cv_d * (1.4 if dc["sentence_cv"] < ref_cv else 0.8))
        d_tail = 0.5 * (
            _scalar_dist(dc["short_sentence_share"], _safe_float(rc.get("short_sentence_share"), 0.20), rel_tol=0.40, abs_tol=0.18)
            + _scalar_dist(dc["long_sentence_share"], _safe_float(rc.get("long_sentence_share"), 0.12), rel_tol=0.40, abs_tol=0.15)
        ) * alpha_s
        cad_bar = 0.40 * d_med + 0.35 * d_cv + 0.25 * d_tail
    else:
        d_med = _scalar_dist(d_moves["median_sentence_words"], _safe_float(moves.get("median_sentence_words"), 14.0), rel_tol=0.28, abs_tol=3.5)
        d_cv = _scalar_dist(d_typo["cadence"]["sentence_cv"], 0.45, rel_tol=0.35, abs_tol=0.15) * alpha_s
        cad_bar = 0.65 * d_med + 0.35 * d_cv
    cadence_score = round(_clamp(100.0 - 33.33 * cad_bar), 1)
    if cadence_score < 75.0:
        gaps.append(f"cadence_fit: nhịp câu (trung vị {d_moves['median_sentence_words']:.1f} từ, CV={d_typo['cadence']['sentence_cv']:.2f}) lệch nhịp bài mẫu.")
        suggestions.append("Điều chỉnh độ dài câu trung vị và trộn câu ngắn/dài sát hơn với nhịp bài mẫu.")

    # 4. voice_signature_fit (0.20)
    ref_lang = str(moves.get("language") or "vi")
    draft_lang = str(d_moves.get("language") or "vi")
    is_both_en = (ref_lang == "en" and draft_lang == "en")
    cross_lang = (ref_lang != draft_lang)
    ref_prons = (moves.get("en_pronoun_shares") or {}) if is_both_en else (moves.get("pronoun_shares") or {})
    draft_prons = (d_moves.get("en_pronoun_shares") or {}) if is_both_en else d_moves["pronoun_shares"]
    has_ref_prons = sum(_safe_float(v) for v in ref_prons.values()) > 0.0
    has_draft_prons = sum(_safe_float(v) for v in draft_prons.values()) > 0.0
    if has_ref_prons and has_draft_prons and not cross_lang:
        # Duyệt từ draft_prons để bắt được cả đại từ mới chưa có khóa trong pack v1 cũ
        p_zero = {k for k, dv in draft_prons.items() if _safe_float(dv) > 0.0 and _safe_float(ref_prons.get(k), 0.0) < 0.02}
        clash_share = sum(_safe_float(draft_prons.get(k)) for k in p_zero)
        overlap = sum(min(_safe_float(draft_prons.get(k)), _safe_float(ref_prons.get(k))) for k in ref_prons)
        s_pron = _clamp(100.0 - 110.0 * clash_share - 35.0 * max(0.0, 0.5 - overlap))
        if clash_share >= 0.35:
            wrong_p = [k for k in p_zero if _safe_float(draft_prons.get(k)) > 0.15]
            top_ref_p = sorted(((k, _safe_float(v)) for k, v in ref_prons.items() if _safe_float(v) >= 0.15), key=lambda kv: -kv[1])[:2]
            if wrong_p and top_ref_p:
                gaps.append(f"voice_signature_fit: lệch xưng hô (nháp dùng {', '.join(wrong_p)} thay vì {', '.join(k for k, _ in top_ref_p)}).")
                suggestions.append(f"Đổi xưng hô sang '{top_ref_p[0][0]}' nhất quán với bài mẫu.")
    else:
        s_pron = 100.0

    if cross_lang:
        s_part = 100.0
        s_cm = 100.0
    else:
        ref_parts = moves.get("particles_per_100_sentences") or {}
        draft_parts = d_moves["particles_per_100_sentences"]
        ref_part_tot = sum(_safe_float(v) for v in ref_parts.values())
        draft_part_tot = sum(_safe_float(v) for v in draft_parts.values())
        d_part_tot = _scalar_dist(draft_part_tot, ref_part_tot, rel_tol=0.50, abs_tol=12.0) * alpha_s
        alien_parts = [p for p, v in draft_parts.items() if _safe_float(v) > 0 and _safe_float(ref_parts.get(p), 0.0) == 0.0]
        alien_pen = min(40.0, 15.0 * len(alien_parts)) if (ref_part_tot > 0 or int(voice_pack.get("doc_count") or 0) >= 3) else 0.0
        s_part = _clamp(100.0 - 30.0 * d_part_tot - alien_pen)
        if alien_parts and alien_pen > 0:
            gaps.append(f"voice_signature_fit: dùng trợ từ lệch thói quen tác giả ({', '.join(alien_parts[:3])}).")
            suggestions.append("Bỏ trợ từ lạc giọng hoặc đổi sang trợ từ quen của tác giả.")

        d_cm = _scalar_dist(d_moves["english_code_mix_rate"], _safe_float(moves.get("english_code_mix_rate"), 0.0), rel_tol=0.45, abs_tol=0.04)
        s_cm = _clamp(100.0 - 33.33 * d_cm)

    sig_obj = voice_pack.get("signature_phrases")
    sig_pool: list[str] = []
    if isinstance(sig_obj, dict):
        for r in ("catchphrases", "transitions", "closers", "openers"):
            for it in (sig_obj.get(r) or []):
                if isinstance(it, dict) and it.get("phrase"):
                    sig_pool.append(str(it["phrase"]).lower())
    low_norm = norm.lower()
    if sig_pool:
        sig_hits = sum(1 for ph in sig_pool if re.search(rf"(?<![0-9A-Za-zÀ-ỹ]){re.escape(ph)}(?![0-9A-Za-zÀ-ỹ])", low_norm))
        if sig_hits == 0:
            s_sig = 88.0
        else:
            # Trần mềm liên tục theo độ dài bài (2 cụm cho bài <=120 từ, tăng mượt tới 3+ cụm khi bài dài >=200 từ)
            soft_cap = 2.0 + max(0.0, (float(total_words) - 120.0) / 80.0)
            excess = max(0.0, float(sig_hits) - soft_cap)
            s_sig = _clamp(100.0 - 16.0 * excess)
        sig_score = round(0.40 * s_pron + 0.25 * s_part + 0.20 * s_cm + 0.15 * s_sig, 1)
    else:
        sig_score = round((0.40 * s_pron + 0.25 * s_part + 0.20 * s_cm) / 0.85, 1)

    # 5. ban_and_edit_compliance (0.22 + hard guard + 8-gram copy risk)
    prot_set = {
        str(c["phrase"]).lower()
        for c in (voice_pack.get("protect_candidates") or [])
        if isinstance(c, dict) and c.get("phrase")
    } | set(sig_pool)
    edit_mem = voice_pack.get("edit_memory") if isinstance(voice_pack.get("edit_memory"), dict) else _empty_edit_memory()
    ban_score = 100.0
    edit_ban_hits: list[str] = []
    unapplied_replacements: list[dict[str, str]] = []
    learned_ban_hits: list[str] = []
    masked_low = core._mask_quoted_text(norm).lower()

    def _hit_phrase(ph: str, hay: str) -> bool:
        pl = _nfc(ph).lower().strip()
        if not pl or pl in prot_set:
            return False
        return bool(re.search(rf"(?<![0-9A-Za-zÀ-ỹ]){re.escape(pl)}(?![0-9A-Za-zÀ-ỹ])", hay))

    for eb in (edit_mem.get("edit_bans") or []):
        if not isinstance(eb, dict) or not eb.get("phrase"):
            continue
        if eb.get("confidence") != "high" and int(eb.get("count") or 0) < 2:
            continue
        ph = str(eb["phrase"]).strip()
        if _hit_phrase(ph, low_norm):
            edit_ban_hits.append(ph)
            ban_score -= 25.0
            gaps.append(f"ban_and_edit_compliance: dính cụm tác giả từng xóa tay '{ph}'.")
            suggestions.append(f"Xóa ngay cụm '{ph}' (tác giả đã loại bỏ trong lịch sử sửa tay).")

    for rp in (edit_mem.get("edit_replacements") or []):
        if not isinstance(rp, dict) or not rp.get("before") or not rp.get("after"):
            continue
        b_ph, a_ph = str(rp["before"]).strip(), str(rp["after"]).strip()
        if _hit_phrase(b_ph, masked_low):
            unapplied_replacements.append({"before": b_ph, "after": a_ph})
            ban_score -= 20.0
            gaps.append(f"ban_and_edit_compliance: còn dùng '{b_ph}' thay vì '{a_ph}'.")
            suggestions.append(f"Đổi '{b_ph}' → '{a_ph}' theo lịch sử sửa tay của tác giả.")

    for lb in (voice_pack.get("learned_bans") or []):
        if isinstance(lb, dict):
            ph = str(lb.get("phrase") or "").strip()
            z_v = lb.get("z")
            src = str(lb.get("source") or "")
        elif isinstance(lb, str):
            ph, z_v, src = lb.strip(), None, "rules_fallback"
        else:
            continue
        if not ph or ph in edit_ban_hits:
            continue
        if _hit_phrase(ph, low_norm):
            learned_ban_hits.append(ph)
            pen = min(18.0, 8.0 + 2.0 * max(0.0, _safe_float(z_v, 2.5) - 2.5)) if src == "log_odds" else 10.0
            ban_score -= pen
            gaps.append(f"ban_and_edit_compliance: dính cụm cấm học từ Voice Pack '{ph}'.")
            suggestions.append(f"Bỏ cụm '{ph}' khỏi bài viết.")

    # Kiểm tra pronoun_shifts đã học nhưng chưa áp dụng
    for ps in (edit_mem.get("pronoun_shifts") or []):
        if isinstance(ps, dict) and ps.get("from") and ps.get("to") and int(ps.get("count") or 0) >= 1:
            p_from, p_to = str(ps["from"]), str(ps["to"])
            if _safe_float(draft_prons.get(p_from)) >= 0.25 and _safe_float(draft_prons.get(p_to)) == 0.0:
                ban_score -= 12.0
                gaps.append(f"ban_and_edit_compliance: vẫn dùng xưng hô '{p_from}' dù tác giả hay đổi sang '{p_to}'.")
                suggestions.append(f"Đổi xưng hô '{p_from}' → '{p_to}'.")

    copy_guard: dict[str, Any] | None = None
    copy_flagged = False
    if not redact_private:
        copy_guard = _compute_exemplar_copy_guard(norm, voice_pack)
        copy_flagged = bool(copy_guard["flagged"])
        if copy_flagged:
            ban_score -= min(80.0, 35.0 + 150.0 * max(0.0, copy_guard["copy_share"] - 0.15))
            gaps.append(f"ban_and_edit_compliance: trùng cụm từ nguyên văn với bài mẫu ({copy_guard['copy_share']:.0%}, chuỗi dài nhất {copy_guard['longest_copied_words']} từ).")
            suggestions.append("Viết lại câu bị trùng bằng dữ kiện mới; chỉ học nhịp ngắt dòng & giọng, tuyệt đối không chép bài mẫu.")
        elif copy_guard["copy_share"] > 0.0:
            ban_score -= min(18.0, 120.0 * copy_guard["copy_share"])

    ban_score = round(_clamp(ban_score), 1)

    axes = {
        "spacing_fit": {"score": spacing_score},
        "typography_fit": {"score": typography_score},
        "cadence_fit": {"score": cadence_score},
        "voice_signature_fit": {"score": sig_score},
        "ban_and_edit_compliance": {
            "score": ban_score,
            "edit_ban_count": len(edit_ban_hits),
            "learned_ban_count": len(learned_ban_hits),
            "unapplied_replacement_count": len(unapplied_replacements),
        },
    }
    w_score = (
        0.22 * spacing_score
        + 0.16 * typography_score
        + 0.20 * cadence_score
        + 0.20 * sig_score
        + 0.22 * ban_score
    )
    s_min = min(spacing_score, typography_score, cadence_score, sig_score, ban_score)
    fidelity_score = round(_clamp(w_score - 0.30 * max(0.0, 75.0 - s_min)), 1)
    passed = (
        fidelity_score >= float(threshold)
        and ban_score >= 70.0
        and (not copy_flagged)
        and len(edit_ban_hits) == 0
        and len(unapplied_replacements) == 0
    )

    out: dict[str, Any] = {
        "schema_version": core.VERSION,
        "label": label,
        "format": resolved_fmt,
        "detected_format": detected_fmt,
        "total_words": total_words,
        "fidelity_score": fidelity_score,
        "threshold": float(threshold),
        "passed": passed,
        "axes": axes,
        "gaps": list(dict.fromkeys(gaps)),
        "suggestions": list(dict.fromkeys(suggestions)),
        "edit_ban_hits": edit_ban_hits,
        "unapplied_replacements": unapplied_replacements,
        "learned_ban_hits": learned_ban_hits,
    }
    if not redact_private:
        out["copy_flagged"] = copy_flagged
        out["copy_guard"] = copy_guard
    return out


def format_voice_pack_summary(pack: dict[str, Any]) -> str:
    """Tóm tắt gọn tiếng Việt của Voice Pack v1/v2 cho lệnh CLI `unslop voice-pack show`."""
    label = pack["label"]
    counts = pack.get("format_counts") or {}
    ex_counts = {b: len((pack.get("exemplars") or {}).get(b) or []) for b in FORMAT_BUCKETS}
    bucket_str = " · ".join(f"{b}={ex_counts[b]}/{counts.get(b, ex_counts[b])}" for b in FORMAT_BUCKETS)
    bans = pack.get("learned_bans") or []
    src = pack.get("learned_bans_source", "rules_fallback")
    schema = pack.get("schema", VOICE_PACK_SCHEMA)
    lines = [
        f"Voice pack '{label}' [{schema}] ({pack.get('doc_count', 0)} bài · đã khử {pack.get('pii_redacted', 0)} PII · MMR lambda={pack.get('mmr_lambda', MMR_LAMBDA)})",
        f"  Tệp: {voice_pack_path(label)}",
        f"  Bài mẫu (giữ/tổng): {bucket_str}",
        f"  Thói quen viết ({len((pack.get('moves') or {}).get('bullets') or [])} điểm):",
    ]
    for b in (pack.get("moves") or {}).get("bullets") or []:
        lines.append(f"    - {b}")
    sd = pack.get("spacing_dna")
    if isinstance(sd, dict) and sd.get("spacing_bullets"):
        lines.append(f"  Spacing DNA ({sd.get('newline_style')} · bSD={sd.get('block_words_sd')} · {sd.get('rhythm_archetype_pattern')}):")
        for sb in sd["spacing_bullets"][:4]:
            lines.append(f"    - {sb}")
    td = pack.get("typography_dna")
    if isinstance(td, dict) and td.get("directives"):
        lines.append("  Typography DNA:")
        for d_line in td["directives"][:3]:
            lines.append(f"    - {d_line}")
    sig = pack.get("signature_phrases")
    if isinstance(sig, dict):
        top_sigs = [
            str(x["phrase"])
            for r in ("transitions", "catchphrases", "closers")
            for x in (sig.get(r) or [])[:3]
            if isinstance(x, dict) and x.get("phrase")
        ]
        if top_sigs:
            lines.append(f"  Chữ ký từ vựng ({len(top_sigs)} cụm nổi bật): " + ", ".join(top_sigs[:8]))
    em = pack.get("edit_memory")
    if isinstance(em, dict) and int(em.get("edit_count") or 0) > 0:
        lines.append(
            f"  Lịch sử sửa tay: {em['edit_count']} lần · "
            f"{len(em.get('edit_bans') or [])} cụm xóa · "
            f"{len(em.get('edit_replacements') or [])} cặp thay thế · "
            f"{len(em.get('contrastive_pairs') or [])} cặp đối chiếu"
        )
    lines.append(f"  Cụm cấm ({len(bans)} · nguồn: {src}):")
    if bans:
        preview = []
        for item in bans[:12]:
            if isinstance(item, dict):
                ph = str(item.get("phrase") or "")
                z = item.get("z")
                preview.append(f"{ph} (z={z})" if z is not None else ph)
            else:
                preview.append(str(item))
        lines.append("    " + ", ".join(preview) + (" ..." if len(bans) > 12 else ""))
    return "\n".join(lines)
