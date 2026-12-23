#!/usr/bin/env python3
"""
unslop_core.py — Lõi phân tích, chấm điểm 7 chiều, 10 hồ sơ thể loại (gồm micro_social,
script, visual_text), Living Persona + Protect-List Seam, bộ phương ngữ 3 miền VN,
Living Slop Tells, cổng xuất bản 5 bước, dọn rác kỹ thuật an toàn, học corpus định lượng,
đối chiếu trước/sau bảo toàn dữ kiện, Market Viral Research & ContentBundle v1
cho unslop-text v7.2.1 (AgentSea · Apache-2.0).

Chạy 100% bằng thư viện chuẩn Python 3.10+ (zero external dependencies).
"""
from __future__ import annotations

import csv
import functools
import html as html_lib
import json
import math
import os
import pathlib
import re
import stat
import statistics
import sys
import unicodedata
import xml.etree.ElementTree as ET
import zipfile
import zlib
from collections import Counter
from typing import Any

_THIS_DIR = pathlib.Path(__file__).resolve().parent
if str(_THIS_DIR) not in sys.path:
    sys.path.insert(0, str(_THIS_DIR))

import unslop_ai_likeness as ai_likeness_mod  # noqa: E402
import unslop_human_voice as human_voice_mod  # noqa: E402
import unslop_short_form as short_form_mod  # noqa: E402
import unslop_persona as persona_mod  # noqa: E402
import unslop_research as research_mod  # noqa: E402

VERSION = "7.2.1"
BRAND_NAME = "AgentSea"
REPO_SLUG = "teddyloco/unslop-text"
REPO_URL = "https://github.com/teddyloco/unslop-text"
ROOT = pathlib.Path(__file__).resolve().parent.parent
MAX_TEXT_CHARS = 120_000

_JSON_FILE_CACHE: dict[tuple[str, int], dict[str, Any]] = {}
_PARTICLE_RX_CACHE: dict[tuple[str, ...], re.Pattern[str]] = {}
_RULE_PLAN_CACHE: dict[tuple[int, str, str], dict[str, Any]] = {}

FLAGS_IU = re.IGNORECASE | re.UNICODE
FLAGS_U = re.UNICODE
PARA_SPLIT_RE = re.compile(r"\n+")
SEP_LINE_RE = re.compile(r"^(?:[-=*_+]{2,}|\.{3,}|…)$")
DEC_PROTECT_RE = re.compile(r"(\d)\.(\d)")
SENT_SPLIT_RE = re.compile(r"(?<=[.!?…])(?:[\"'”’)\]]+)?\s+")
SENT_LEAD_STRIP_RE = re.compile(r"^[\s\-–—•*>\d.)]+")
STRUCTURAL_LABEL_PREFIX_RE = re.compile(
    r"^(?:thẻ|slide|card|bước|phần|mục|điểm|cảnh|khung|chương|điều|khoản|ngày|tuần|tháng|step|part|rule|item|tip|day)\s+\d+\s*[:.)\-–—]\s*",
    re.IGNORECASE,
)
PROSE_COLON_RE = re.compile(r"^[^\n:#]{12,140}:[ \t]+[^\n]{8,}$", re.MULTILINE)
# "bạn" là ngôi 2 chung chung, trừ khi là danh từ ("thằng bạn", "bạn hàng", "bạn bè", "bạn tôi"…)
GENERIC_SECOND_PERSON_RE = re.compile(
    r"(?<!thằng )(?<!con )(?<!đứa )(?<!mấy )\bbạn\b(?!\s+(?:bè|hàng|thân|học|cũ|đời|gái|trai|tui|tôi|mình|của))|\bmọi người\b|\bai cũng\b",
    re.IGNORECASE,
)
OPENING_SENT_END_RE = re.compile(r"[.!?…]+(?=\s|$)|\n")
G3_ANCHOR_EXEMPT_RULES = frozenset({"G3_FAKE_NOSTALGIA_OPENER", "G3_PHANTOM_CROWD_OPENER", "G3_VAGUE_PLURAL_OPENER"})
ROUND_PCT_FROM_TO_RE = re.compile(r"\btừ\s+([^.\n]{1,40}?)\s+(?:xuống|còn)\s+([^.\n]{1,30})", re.IGNORECASE)
EMOJI_LINE_START_RE = re.compile(r"^\s*[\U0001F300-\U0001FAFF\u2600-\u27BF]")
ZALO_COLOR_TAG_RE = re.compile(r"\[/?(?:cam|do|xanh)\]", re.IGNORECASE)
BENTO_QUOTE_LINE_RE = re.compile(r"^\s*>\s*[•\-*]", re.MULTILINE)
PREFILTER_SPACE_RE = re.compile(r"\s+")
TRICKY_UNICODE_CASEFOLD_CHARS = frozenset("\u0130\u0131\u017f\u212a\u212b\u00df")

# Tiền lọc chuỗi con thuần C trên văn bản đã chuẩn hóa khoảng trắng (\s+ -> ' ')
RULE_PREFILTERS: dict[str, tuple[str, ...]] = {
    "H1_PLACEHOLDER": ("[", "xx/xx/20"),
    "H3_TOOL_CITATION": ("【", "contentreference", "citeturn", "oaicite:"),
    "H4_ASSISTANT_OPENING": ("chắc chắn rồi", "câu hỏi rất hay", "tuyệt vời!", "dưới đây là", "sure!", "certainly!", "great question!", "here is "),
    "H4_ASSISTANT_CLOSING": ("hy vọng", "nếu", "bạn có muốn", "đừng ngần ngại", "i hope this helps", "let me know if you", "feel free to ask"),
    "H5_AI_SELF_REF": ("mô hình ngôn ngữ", "với tư cách là", "thời gian thực", "as an ai", "as of my"),
    "H6_THINK_TAG": ("<think", "</think"),
    "H7_OUTDATED_DISTRICT": ("huyện",),
    "H7_OUTDATED_36HD": ("36-hd/vptw",),
    "A7_DIGITAL_ERA": ("kỷ nguyên",),
    "A7_ERA_40": ("thời đại",),
    "A7_TODAY_WORLD": ("ngày nay", "hiện nay", "hiện tại"),
    "A7_MOST_PEOPLE": ("hầu hết mọi người", "chúng ta ai cũng"),
    "A4_UNDENIABLE": ("không thể phủ nhận",),
    "A4_AS_WE_KNOW": ("như chúng ta",),
    "A4_NOTEWORTHY": ("lưu ý rằng", "điều đáng"),
    "A4_DELVE_INTO": ("cùng", "chờ lâu", "dưới đây là"),
    "E3_THIS_ARTICLE": ("bài viết",),
    "C4_BIG_PICTURE": ("bức tranh toàn cảnh",),
    "C4_BRIDGE": ("chiếc cầu nối",),
    "C4_GOLDEN_KEY": ("chìa khóa",),
    "C4_BEACON": ("ngọn hải đăng",),
    "C6_ELEVATE": ("nâng tầm",),
    "C6_OPTIMIZE_ALL": ("tối ưu hóa", "giải pháp"),
    "C6_REVOLUTIONARY": ("bước nhảy vọt", "cách mạng"),
    "C9_SEAMLESS": ("trải nghiệm liền mạch",),
    "C9_UNLOCK_HARNESS": ("mở khóa tiềm năng", "khai phóng sức mạnh", "giải phóng tiềm năng"),
    "C6_TESTAMENT": ("minh chứng",),
    "C6_TURNING_POINT": ("bước ngoặt", "kỷ nguyên mới", "dấu ấn đậm nét", "chuyển mình mạnh mẽ", "như vũ bão", "hòa mình vào"),
    "C9_BREAKTHROUGH_ELITE": ("đột phá vượt trội", "sự vượt trội", "đẳng cấp", "khẳng định", "tiên phong dẫn đầu", "hành trình chinh phục", "không thể bỏ qua", "trải nghiệm tuyệt vời"),
    "C5_CANNED_VALUE": ("giá trị nhân văn", "bài học quý giá", "ấn tượng khó phai", "thông điệp"),
    "C1_PIVOTAL_ROLE": ("đóng vai trò",),
    "C10_VAGUE_AUTHORITY": ("chuyên gia", "nghiên cứu", "nhà phê bình"),
    "C3_MOT_CACH": ("một cách",),
    "C2_AMPLIFIER_STACK": ("vô cùng", "hết sức", "cực kỳ", "đặc biệt", "thực sự là một"),
    "A8_CLICHE_ENDING": ("bắt đầu hành trình", "vươn tới thành công", "thành công rực rỡ", "rộng mở phía trước", "đừng bỏ lỡ cơ hội"),
    "A8_ENGAGEMENT_BAIT": ("bạn nghĩ sao", "bình luận", "chia sẻ", "còn bạn thì sao", "bạn có đồng ý"),
    "A8_INBOX_URGENCY": ("inbox ngay", "số lượng có hạn", "nhanh tay đăng ký"),
    "SYN_NEG_PARALLEL_VI": ("không chỉ", "không đơn thuần"),
    "SYN_NOT_X_BUT_Y_VI": ("không phải",),
    "SYN_CONTRASTIVE_REFRAME_2026": ("không nằm ở", "không đến từ", "không bắt đầu bằng", "không dừng ở", "không giúp", "trước khi hỏi", "câu hỏi", "thay vì chỉ"),
    "SYN_LEGAL_DISCLAIMER_AI": ("ví dụ minh họa", "lời bảo đảm", "chứng minh rằng mọi", "không đồng nghĩa hệ thống"),
    "LEX_IMAGINE_OPENER": ("tưởng tượng", "hình dung"),
    "A7_RHETORICAL_TITLE_HOOK": ("sẽ làm gì?", "sẵn sàng", "thay thế"),
    "FMT_RAW_URL_IN_SOCIAL_BODY": ("http://", "https://"),
    "SYN_RULE_OF_THREE_VI": ("nhanh chóng,", "dễ dàng,", "thông minh,", "tiện lợi,", "sâu sắc,", "an toàn,", "sinh động,"),
    "SYN_COPULA_AVOID_VI": ("đóng vai trò", "xem như là", "mang trong mình", "sở hữu"),
    "SYN_FALSE_AGENCY_VI": ("này khám phá", "này nỗ lực", "này hứa hẹn", "này kể câu chuyện"),
    "SYN_EMPTY_AGREE_A9": ("đúng", "chính xác", "chuẩn luôn", "điểm này"),
    "SYN_PSEUDO_PROFOUND_A3": ("suy cho cùng", "xét đến cùng", "câu hỏi thật sự", "điều thực sự quan trọng", "đó mới là điều quan trọng"),
    "SYN_STRAWMAN_A5": ("không có nghĩa là", "không nói rằng", "nhiều người sẽ nghĩ"),
    "SYN_DASH_CHAIN": (" - ",),
    "SYN_PARTICIPLE_TAIL_C8": ("góp phần",),
    "SYN_MORE_THAN_EVER": ("hơn bao giờ hết", "yếu tố quan trọng nhất"),
    "SYN_CORRECTIVE_FRAME_2026": ("thay vì", "rather than"),
    "SYN_MT_VI_N9": ("là quan trọng", "là cần thiết", "là hữu ích", "bởi"),
    "EN_SIGNPOST_ANNOUNCE": ("here's", "here is", "break it down", "break this down", "in this section"),
    "EN_REASSURANCE_KICKER": ("okay", "got this", "not alone", "all the difference"),
    "EN_FALSE_RANGE": ("from",),
    "EN_CLAUDISMS_2026": (
        "where it gets interesting",
        "surprised me most",
        "load-bearing",
        "rather than simply",
        "one big thing going for it",
        "test first",
        "one thing i",
        "is more than a ",
        "matters",
    ),
    "IMG_SLASH_FRAME": ("/",),
    "IMG_MORAL_SLOGAN": ("mà hãy",),
    "SCR_OPEN_CLICHE": ("chào", "trong video", "bao giờ"),
    "SCR_WRITTEN_CONNECTORS": ("bên cạnh đó", "mặt khác", "hơn nữa", "ngoài ra", "tuy nhiên", "do đó", "nhìn chung", "tóm lại", "qua đó"),
    "SCR_OUTRO_CLICHE": ("đừng quên", "chuông", "cảm ơn"),
    "LEX_GENERIC_TRANSITION_BRIDGE": ("thông tin", "sự thật", "bức tranh này", "dữ kiện"),
    "LEX_BORROWED_AUTHORITY_2026": ("chuyên gia hàng đầu", "thực tế đã chứng minh", "phủ nhận tầm quan trọng"),
    "LEX_ENGAGEMENT_HOLLOW_PROMPT": ("thuộc nhóm nào", "số 1 nếu bạn", "tag ngay"),
    "RED1_UNVERIFIED_MONEY_CLAIM": ("cam kết", "đảm bảo"),
    "RED3_SECRET_LEAK": ("sk-", "ghp_", "gho_", "ghu_", "ghs_", "ghr_", "github_pat_", "akia", "aiza", "xoxb-", "xoxa-", "xoxp-", "xoxr-", "xoxs-"),
    "G3_VAGUE_PLURAL_OPENER": ("có những",),
    "G3_IMAGINE_SCENE_CUE": ("hình dung", "tưởng tượng"),
    "G3_EXPLAINER_SIMILE_PAIR": ("giống như", "giống hệt như", "chẳng khác gì"),
    "G3_SYMMETRIC_MORAL_CLOSE": ("hãy để", "hãy cho", "hãy nhường", "cứ để", "cứ cho", "cứ nhường", "xin để", "xin cho", "xin nhường"),
    "G3_FAKE_SELF_CORRECTION": ("lúc đầu", "ban đầu", "thoạt đầu", "mới đầu"),
    "G3_IMAGE_NOTE_LEAK": ("gợi ý ảnh", "gợi ý hình", "ý tưởng ảnh", "ý tưởng hình", "prompt ảnh", "prompt hình", "mô tả ảnh", "mô tả hình", "ảnh gợi ý", "hình gợi ý"),
    "G3_SAFE_DIARY_OPENER": ("mở lại", "ngồi lại", "lục lại", "nhìn lại", "dọn lại", "lật lại", "đọc lại", "ngẫm lại"),
    "G3_VAGUE_PEOPLE_ANAPHORA": ("có người", "người thì", "có chị", "có anh", "có khách"),
    "G4_FICTIONAL_THIRD_PERSON_SHOP": ("chủ ", "nhân viên"),
    "G4_SENTIMENTAL_PROP_CLOSURE": ("giấy", "cuốn sổ", "điện thoại", "màn hình"),
    "G4_BALANCED_TWO_CLAUSE_MORAL": ("còn ",),
    "G4_TEXTBOOK_COACHING_FILLER": ("bắt đầu", "trước khi", "khó chịu", "từ đó"),
    "G4_TWO_SIDED_SAFETY_HEDGING": ("phản đối", "vẫn cần thiết", "vẫn quan trọng", "đồng nghĩa", "có thể", "một thước"),
    "G4_BLOAT_NOMINALIZATION": ("bằng việc", "cơ hội", "trò chuyện"),
    "G3_SAFE_TIDY_WRAPUP": ("gọn gàng", "rõ ràng", "tử tế", "tươm tất", "chỉn chu", "đủ đầy", "đôi khi chỉ cần"),
    "G4_REVEAL": ("có một ", "điều đáng sợ", "điều quan trọng", "điều thú vị", "sự thật là", "bí mật nằm ở"),
    "G4_TROPE_CROWNING_LINE": (
        "last part is where",
        "actually matters",
        "real difference",
        "phần cuối đó mới là",
        "thực sự quan trọng",
        "khác biệt thực sự",
    ),
    "G4_TROPE_STAPLED_AFTERTHOUGHT": (
        "beyond the basics",
        "really think about it",
        "vượt xa mức cơ bản",
        "nghĩ kỹ lại",
    ),
    "G4_TROPE_ECHO_AND_SWAP_COMMENT": (
        "write-up,",
        "post,",
        "breakdown,",
        "like yours,",
        "bài viết rất ",
        "như của bạn,",
    ),
    "A7_CLICKBAIT_EMPTY_HOOK": ("%", "đọc xong", "ít ai dám nói", "không ai nói", "chấn động", "đừng bỏ qua"),
    "A8_COMMENT_KEYWORD_BAIT_VN": ("comment", "bình luận", "nhắn", "chấm", "tag ngay", "ai đồng ý"),
    "G4_SOFT_TRANSITION_FILLER_VN": ("quan trọng hơn cả", "dừng lại ở đó", "đằng sau mỗi", "có vẻ đơn giản", "ít người để ý"),
    "G3_FRAMED_CLOSING_CLICHE": ("nằm ở", "thắng ở chỗ", "còn nóng"),
    "G4_STAGED_SELF_QA_PIVOT_2026": ("và kết quả?", "và kết quả là gì?", "kết quả thì sao?", "và đoán xem?", "câu trả lời", "đơn giản vậy thôi"),
    "G4_META_THESIS_COLON_2026": ("điểm mấu chốt", "vấn đề cốt lõi", "điểm khác biệt", "bài toán thực sự", "bài toán cốt lõi"),
    "A8_SAVE_BOOKMARK_BAIT_2026": ("lưu ngay bài", "lưu bài này lại", "lưu bài viết này lại", "xương máu"),
}


def _fast_mean(vals: list[int] | list[float]) -> float:
    return (sum(vals) / len(vals)) if vals else 0.0


def _fast_pstdev(vals: list[int] | list[float], *, sample: bool = False) -> float:
    n = len(vals)
    if n < 2:
        return 0.0
    m = sum(vals) / n
    denom = (n - 1) if sample else n
    return math.sqrt(sum((x - m) ** 2 for x in vals) / denom)
RULES_PATH = ROOT / "rules" / "rules.json"
ARCHETYPES_PATH = ROOT / "rules" / "archetypes.json"
TEMPLATES_PATH = ROOT / "rules" / "templates.json"
DIALECTS_PATH = ROOT / "rules" / "dialects_vn.json"
VOICES_INDEX_PATH = ROOT / "references" / "giong-viet.md"

VI_CHAR_RE = re.compile(
    r"[ăâđêôơưàáảãạằắẳẵặầấẩẫậèéẻẽẹềếểễệìíỉĩịòóỏõọồốổỗộờớởỡợùúủũụừứửữựỳýỷỹỵ]",
    re.IGNORECASE,
)
_VI_UPPER = "A-ZĂÂĐÊÔƠƯÀÁẢÃẠẰẮẲẴẶẦẤẨẪẬÈÉẺẼẸỀẾỂỄỆÌÍỈĨỊÒÓỎÕỌỒỐỔỖỘỜỚỞỠỢÙÚỦŨỤỪỨỬỮỰỲÝỶỸỴ"
_VI_LOWER = "a-zăâđêôơưàáảãạằắẳẵặầấẩẫậèéẻẽẹềếểễệìíỉĩịòóỏõọồốổỗộờớởỡợùúủũụừứửữựỳýỷỹỵ"
WORD_RE = re.compile(r"[^\W_]+(?:['’-][^\W_]+)*", re.UNICODE)
_EMOJI_ATOM = r"(?:[\U0001F300-\U0001FAFF\u2600-\u27BF\u2B50\u2B55\u23E9-\u23FA\u25AA-\u25FE])"
EMOJI_RE = re.compile(
    rf"(?:[0-9#*]\ufe0f?\u20e3"
    rf"|[\U0001F1E6-\U0001F1FF]{{2}}"
    rf"|{_EMOJI_ATOM}(?:[\U0001F3FB-\U0001F3FF]|\ufe0f)?(?:\u200d{_EMOJI_ATOM}(?:[\U0001F3FB-\U0001F3FF]|\ufe0f)?)*)"
)
_CODE_BLOCK_OR_INLINE_RE = re.compile(r"```[\s\S]*?```|`[^`\n]{1,120}`|\b[A-Za-z_]\w*\.[A-Za-z_]\w*\([^)\n]{0,60}\)")
_TECH_POLYSEMOUS_EN_SLOP = frozenset({"unlock", "unlocking", "harness", "harnessing", "beacon", "realm", "underscore", "underscores", "underscored", "elevate"})
BOLD_MID_RE = re.compile(r"[^\s*#>\-•]\s+\*\*[^*\n]{2,45}\*\*\s+[^\s*]")
BOLD_BULLET_RE = re.compile(r"^\s*(?:[-*•]|\d+\.)\s+\*\*[^*\n]{2,40}:?\*\*", re.MULTILINE)
TITLE_CASE_HEADING_RE = re.compile(
    rf"^[ \t]*#{{1,4}}[ \t]+([{_VI_UPPER}][{_VI_LOWER}]+(?:[ \t]+[{_VI_UPPER}][{_VI_LOWER}]+){{3,}})[ \t]*$",
    re.MULTILINE,
)
_GROUPED_NUM = r"(?:\d{1,3}(?:[.,]\d{3})+(?:[.,]\d+)?|\d+(?:[.,]\d+)?)"
NUMBER_UNIT_RE = re.compile(
    rf"\b{_GROUPED_NUM}\s*(?:%|(?:triệu|tỷ|nghìn|ngàn|đồng|vnđ|vnd|usd|đ|k|tr|giờ|tiếng|phút|giây|ngày|tuần|tháng|năm|cm|mm|m|km|kg|g|gb|mb|ms|hz|kwh|v|a|h)(?![A-Za-zÀ-ỹ]))",
    re.IGNORECASE,
)
VI_CONCRETE_RE = re.compile(
    r"(?:\b(?:\d+|hai|ba|bốn|năm|sáu|bảy|tám|chín|mười|chục|trăm|nghìn|ngàn|triệu|tỷ|nửa|đôi)\s+"
    r"(?:năm|tháng|tuần|ngày|giờ|tiếng|phút|lần|ca|đơn|đơn hàng|khách|người|nhân sự|nhân viên|phần mềm|công cụ|bước|dòng|chiếc|sàn|kênh|quy định|sự cố|cuộc gọi|cây số|tờ|thẻ|bài|shop|quán|xưởng|triệu|tỷ|ngàn|nghìn|phần trăm)\b"
    r"|\b(?:sạp|số nhà|hẻm|kiot|phòng|tầng|lô)\s*(?:số\s*)?\d+\b"
    r"|\b(?:quận|phường|huyện)\s+\d{1,2}\b"
    r"|(?-i:\b(?:chợ|quận|phường|đường|huyện)\s+(?!Tết\b)[A-ZĐÀÁÂÃÈÉÊÌÍÒÓÔÕÙÚÝĂĨŨƠƯ]\w*\s+[A-ZĐÀÁÂÃÈÉÊÌÍÒÓÔÕÙÚÝĂĨŨƠƯ]\w*)"
    r"|\b(?:tháng|ngày)\s+\d{1,2}(?:/\d{1,2})?(?:/(?:19|20)\d{2})?"
    r"|\b(?:năm|tháng|quý)\s+20\d{2}\b"
    r"|\b(?:tối qua|hôm qua|sáng nay|trưa nay|chiều nay|tuần trước|tuần rồi|tháng rồi|quý vừa rồi|nửa đêm|rạng sáng)\b)",
    re.IGNORECASE,
)
TIME_DATE_RE = re.compile(r"\b(?:\d{1,2}h(?:\d{2})?|\d{1,2}/\d{1,2}(?:/\d{2,4})?|\d{1,2}:\d{2})\b")
QUOTE_RE = re.compile(r'["“][^"”\n]{6,120}["”]')
HOOK_BAD_RE = re.compile(
    r"^\s*(?:chào (?:các bạn|cả nhà|mọi người)|xin chào|hôm nay (?:tôi|mình|em) (?:sẽ |muốn )?(?:chia sẻ|giới thiệu|nói về|trải lòng)|bài viết này (?:sẽ |nhằm )|trong (?:kỷ nguyên|thời đại|bối cảnh|thế giới))",
    re.IGNORECASE,
)


# Mốc cụ thể trong bài tiếng Anh: con số, ngày giờ, tên riêng đứng giữa câu. Tên nền tảng, tên công cụ AI thì bài nào
# cũng nhắc được nên không tính. Số viết bằng chữ chỉ tính khi gắn với chuyện đã xảy ra hoặc người của mình
# ("we waited three hours", "my two kids"), không tính số ước chừng ("ten minutes a day").
_EN_NUM_WORD = r"(?:two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fifteen|twenty|thirty|forty|fifty)"
EN_CONCRETE_RE = re.compile(
    r"\d|\b(?i:(?:my|our|his|her) " + _EN_NUM_WORD + r" (?:kids|boys|girls|sons|daughters|brothers|sisters|cousins|friends|roommates"
    r"|neighbou?rs|dogs|cats|cooks|drivers|employees|staff|partners)"
    r"|(?:i|we|he|she|they) (?:spent|waited|drove|walked|lost|paid|sold|baked|slept|wasted|broke) (?:about |nearly |almost )?"
    + _EN_NUM_WORD + r" [a-z]+|yesterday|tonight|this morning|last (?:night|week|month|year|summer|winter)|(?:days?|weeks?|months?|years?|hours?) ago"
    r"|(?:mon|tues|wednes|thurs|fri|satur|sun)day)\b"
    r"|(?<=[a-z,] )(?!(?:I|AI|API|CEO|SEO|ROI|CTA|SaaS|B2B|DM|PM|ChatGPT|GPT|OpenAI|Claude|Gemini|Copilot|Grok|LLMs?"
    r"|LinkedIn|Facebook|Instagram|TikTok|YouTube|Twitter|Google|Threads|Meta|Internet|English)\b)[A-Z][A-Za-z]+"
)


# Con số đếm một vật thật ("24 ổ", "2 con mèo"); không tính số thứ tự và tiêu đề kiểu "5 cách", "3 sai lầm"
VI_COUNTED_RE = re.compile(
    r"(?<![\d.,/])\d{1,6}[ \t]+(?!(?:cách|bước|điều|lý do|lí do|bí quyết|bí kíp|mẹo|sai lầm|nguyên nhân|nguyên tắc|dấu hiệu|yếu tố"
    r"|xu hướng|giải pháp|chiến lược|công thức|bài học|thói quen|kỹ năng|lợi ích|giá trị|trong|là|và|của|hoặc|hay|x)\b)[a-zà-ỹđ]+",
    re.IGNORECASE,
)


def _has_concrete_anchor(text: str) -> bool:
    return bool(
        NUMBER_UNIT_RE.search(text)
        or TIME_DATE_RE.search(text)
        or QUOTE_RE.search(text)
        or VI_CONCRETE_RE.search(text)
    )


ANCHOR_PRICE_NUM_RE = re.compile(
    rf"(?<!\w)[$€£¥₫]\s*{_GROUPED_NUM}(?:\s*[kKmMbB])?(?!\w)"
    rf"|\b{_GROUPED_NUM}\s*(?:tr\d*|k\d*|triệu|tỷ|nghìn|ngàn|đồng|vnđ|vnd|usd|đ)\b"
    rf"|\b{_GROUPED_NUM}%?(?!\w)",
    FLAGS_IU,
)
ANCHOR_TIME_EXTRA_RE = re.compile(
    r"\b(?:thứ\s+(?:hai|ba|tư|năm|sáu|bảy|[2-7])"
    r"|hôm\s+kia|hôm\s+trước|bữa\s+trước|bữa\s+rồi|năm\s+ngoái|tháng\s+trước"
    r"|hồi\s+(?:sáng|trưa|chiều|tối|nãy)|lúc\s+nãy|sáng\s+mai|chiều\s+mai|tối\s+mai)\b",
    FLAGS_IU,
)
ANCHOR_FIRST_PERSON_PAST_RE = re.compile(
    r"\b(?:tôi|mình|em|anh(?!\s+chị\b)|(?<!anh\s)chị|tui|tụi\s+mình|tụi\s+tui|bọn\s+mình|nhóm\s+mình|đội\s+mình|bên\s+mình)\s+"
    r"(?:đã|vừa|mới(?!\s+là\b)|từng|hôm\s+qua|hôm\s+trước|hôm\s+kia|sáng\s+nay|trưa\s+nay|chiều\s+nay"
    r"|tối\s+qua|đêm\s+qua|tuần\s+trước|tuần\s+rồi|tháng\s+trước|tháng\s+rồi|năm\s+ngoái"
    r"|bữa\s+trước|bữa\s+rồi|hồi\s+(?:sáng|trưa|chiều|tối|nãy)|lúc\s+nãy)\b",
    FLAGS_IU,
)
ANCHOR_PLACE_RE = re.compile(
    rf"\b(?:tỉnh|thành\s+phố|TP\.?|tp\.?|quận|phường|xã|đường|phố|chợ|bến\s+xe|sân\s+bay|bệnh\s+viện|trường|cầu|ngã\s+tư|khu\s+công\s+nghiệp|KCN|kcn|chung\s+cư|tòa\s+nhà|công\s+viên|chùa|hồ|sông|quán|tiệm)\s+"
    rf"(?!Tết\b)[{_VI_UPPER}][{_VI_LOWER}]+(?:\s+[{_VI_UPPER}][{_VI_LOWER}]+)*"
    r"|\b(?:TP\.?\s*HCM|TPHCM|Sài\s+Gòn|Hà\s+Nội|Đà\s+Nẵng|Cần\s+Thơ|Hải\s+Phòng|Nha\s+Trang|Đà\s+Lạt|Vũng\s+Tàu"
    r"|Bình\s+Dương|Đồng\s+Nai|Thủ\s+Đức|Bình\s+Thạnh|Tân\s+Bình|Gò\s+Vấp|Bình\s+Tân|Bình\s+Chánh|Phú\s+Nhuận"
    r"|Cầu\s+Giấy|Đống\s+Đa|Hoàn\s+Kiếm|Hai\s+Bà\s+Trưng|Ba\s+Đình|Thanh\s+Xuân)\b",
    FLAGS_U,
)
_ANCHOR_TOKEN_RE = re.compile(r"[^\W_]+", FLAGS_U)
_ANCHOR_CLAUSE_BREAK_CHARS = frozenset(".!?…:;—–([{\"“'‘/•*\n")
_ANCHOR_GENERIC_ACRONYMS = frozenset({
    "AI", "ML", "DL", "IT", "HR", "PR", "UX", "UI", "BI", "QA", "QC", "AR", "VR", "XR", "EV", "OS", "IO",
})
_ANCHOR_LANG_NAMES = frozenset({"Việt", "Anh", "Pháp", "Đức", "Nga", "Trung", "Nhật", "Hàn"})

G4_SECTOR_OPENER_RE = re.compile(
    r"^\s*với\s+(?:các\s+|những\s+)?(?:tiệm|chủ|doanh\s+nghiệp|shop|người|anh\s+chị)\b"
    r"[^\n]{1,220}?\b(?:rất\s+dễ|thường|hay)\b"
    r"[^\n]{1,120}?\b(?:lẫn|và|cũng\s+như)\b",
    FLAGS_IU,
)
G4_NOT_X_BUT_Y_RE = re.compile(
    r"\b(?:không\s+phải\s+(?:là\s+)?[^\s.!?\n,][^.!?\n]{0,64}?,?\s+mà\s+(?:là\s+)?\w+"
    r"|không\s+chỉ\s+[^\s.!?\n,][^.!?\n]{0,79}?\s+mà\s+còn\b)",
    FLAGS_IU,
)
G4_ABSTRACT_NOUN_RE = re.compile(
    r"\b(?:chuyển\s+đổi|giải\s+pháp|hành\s+trình|giá\s+trị|tối\s+ưu|hiệu\s+quả|trải\s+nghiệm|câu\s+chuyện|bài\s+học|tư\s+duy)\b",
    FLAGS_IU,
)
G4_SCENE_CLICHE_RE = re.compile(
    r"\b(?:cảnh\s+khách|hình\s+ảnh\s+quen\s+thuộc|chắc\s+hẳn\s+ai\s+cũng|bạn\s+có\s+bao\s+giờ)\b",
    FLAGS_IU,
)
_G4_TRIAD_CONJ_LEAD_RE = re.compile(r"^(?:và|hay|hoặc|lẫn|cũng\s+như)\s+", FLAGS_IU)
_G4_TRIAD_TAIL_CONJ_RE = re.compile(r"\s+(?:và|hay|hoặc|lẫn)\s+", FLAGS_IU)
_G4_TRIAD_CONJ_STARTS = frozenset({
    "rồi", "nhưng", "nhưng mà", "nên", "cho nên", "vì", "bởi", "bởi vì", "do", "mà", "thì",
    "nếu", "khi", "còn", "tuy", "dù", "từ", "đến", "tới", "bằng", "nhờ", "để", "nói chung",
    "nhất là", "đặc biệt", "thậm chí", "chứ", "xong", "tức là", "nghĩa là", "vậy", "thế là",
    "sau đó", "trước đó", "cũng", "lại", "hoặc", "hay", "và", "đều",
})
_G4_TRIAD_LEAD_EXCLUDES = frozenset({
    "thứ nhất", "thứ hai", "thứ ba", "đầu tiên", "ngoài ra", "bên cạnh đó", "tuy nhiên",
    "do đó", "vì vậy", "tóm lại", "hôm qua", "hôm nay", "sáng nay", "trưa nay", "chiều nay",
    "tối qua", "tuần trước", "tuần rồi", "tháng trước", "tháng rồi", "thực ra", "thật ra",
    "nói chung", "cụ thể", "ví dụ", "chẳng hạn", "cuối cùng", "sau đó", "trước hết",
    "hơn nữa", "mặt khác", "theo đó", "nhìn chung",
})


_ANCHOR_GENERIC_WEEK_PREFIX_RE = re.compile(r"\b(?:cuối|đầu|giữa|hết|mỗi|cả)\s+$", FLAGS_IU)


def _find_concrete_anchors(text: str) -> list[tuple[int, int, str]]:
    """Trả về danh sách span (start, end, kind) không chồng lấp của các mốc cụ thể trong `text`."""
    raw: list[tuple[int, int, str]] = []
    for rx, kind in (
        (NUMBER_UNIT_RE, "number_unit"),
        (TIME_DATE_RE, "time_date"),
        (VI_CONCRETE_RE, "vi_concrete"),
        (ANCHOR_PRICE_NUM_RE, "number_price"),
        (ANCHOR_TIME_EXTRA_RE, "time_extra"),
        (QUOTE_RE, "quote"),
        (ANCHOR_FIRST_PERSON_PAST_RE, "first_person_past"),
        (ANCHOR_PLACE_RE, "place"),
    ):
        for m in rx.finditer(text):
            if kind == "vi_concrete" and m.group(0).lower() in {"tuần rồi", "tháng rồi"}:
                if _ANCHOR_GENERIC_WEEK_PREFIX_RE.search(text[max(0, m.start() - 10):m.start()]):
                    continue
            raw.append((m.start(), m.end(), kind))

    # Tên riêng: từ viết hoa kiểu Title Case không đứng đầu câu/mệnh đề (bỏ qua dòng tiêu đề/ALL CAPS/Title Case)
    line_offset = 0
    for line in text.splitlines(keepends=True):
        stripped = line.lstrip()
        if stripped and not stripped.startswith("#"):
            tokens = list(_ANCHOR_TOKEN_RE.finditer(line))
            alpha_tokens = [t.group(0) for t in tokens if any(ch.isalpha() for ch in t.group(0))]
            upper_start = sum(1 for w in alpha_tokens if w[0].isupper())
            is_title_or_caps_line = len(alpha_tokens) >= 3 and (upper_start / len(alpha_tokens)) >= 0.7
            if not is_title_or_caps_line:
                run_start = -1
                run_end = -1
                run_words: list[str] = []
                run_prev_tok = ""
                prev_tok = ""
                prev_end = 0

                def _flush_run() -> None:
                    nonlocal run_start, run_end, run_words, run_prev_tok
                    if run_words:
                        is_lang_word = (
                            len(run_words) == 1
                            and run_prev_tok.lower() in {"tiếng", "chữ"}
                            and run_words[0] in _ANCHOR_LANG_NAMES
                        )
                        if not is_lang_word:
                            raw.append((line_offset + run_start, line_offset + run_end, "proper_name"))
                    run_start = -1
                    run_end = -1
                    run_words = []
                    run_prev_tok = ""

                for idx, tm in enumerate(tokens):
                    tok = tm.group(0)
                    sep = line[prev_end:tm.start()]
                    is_decimal_dot = sep == "." and prev_tok.isdigit() and tok.isdigit()
                    at_start = (idx == 0) or (
                        (not is_decimal_dot) and any(ch in _ANCHOR_CLAUSE_BREAK_CHARS for ch in sep)
                    )
                    if at_start and sep in {".", ". "} and prev_tok.upper() == "TP":
                        at_start = False
                    is_title = len(tok) >= 2 and tok[0].isupper() and any(ch.islower() for ch in tok[1:])
                    after_generic_acronym = prev_tok in _ANCHOR_GENERIC_ACRONYMS and tok.isascii()
                    if is_title and not at_start and not after_generic_acronym:
                        can_extend = bool(run_words) and sep.strip() in {"", "-"}
                        if can_extend:
                            run_end = tm.end()
                            run_words.append(tok)
                        else:
                            _flush_run()
                            run_start = tm.start()
                            run_end = tm.end()
                            run_words = [tok]
                            run_prev_tok = prev_tok
                    else:
                        _flush_run()
                    prev_tok = tok
                    prev_end = tm.end()
                _flush_run()
        line_offset += len(line)

    raw.sort(key=lambda x: (x[0], -(x[1] - x[0])))
    kept: list[tuple[int, int, str]] = []
    last_end = -1
    for s, e, kind in raw:
        if s < last_end:
            continue
        kept.append((s, e, kind))
        last_end = e
    return kept


def compute_anchor_density(text: str, total_words: int | None = None) -> dict[str, Any]:
    """Đo số mốc cụ thể và mật độ neo (anchor_density = số mốc trên 100 từ)."""
    norm = unicodedata.normalize("NFC", text)
    words_n = total_words if total_words is not None else len(WORD_RE.findall(norm))
    if words_n <= 0 or not norm.strip():
        return {"anchor_count": 0, "anchor_density": 0.0, "_raw_density": 0.0}
    anchors = _find_concrete_anchors(norm)
    raw_density = (len(anchors) / float(words_n)) * 100.0
    return {
        "anchor_count": len(anchors),
        "anchor_density": round(raw_density, 2),
        "_raw_density": raw_density,
    }


def _opening_window(text: str, start: int) -> str:
    """Hai câu đầu kể từ vị trí `start` (tối đa 400 ký tự) — vùng xét mốc cụ thể cho câu mở bài."""
    pos = start
    while pos < len(text) and text[pos].isspace():
        pos += 1
    end = pos
    for _ in range(2):
        m = OPENING_SENT_END_RE.search(text, end)
        if not m:
            end = len(text)
            break
        end = m.end()
    return text[pos:min(end, pos + 400)]


SUPPORTED_EXTENSIONS = {
    ".txt", ".md", ".markdown", ".html", ".htm", ".jsx", ".tsx", ".vue", ".svelte", ".docx",
}
SKIP_DIRS = {".git", "node_modules", "dist", "build", "__pycache__", ".venv", "venv", ".next"}


def _load_json_cached(path: pathlib.Path) -> dict[str, Any]:
    resolved = str(path.resolve())
    mtime_ns = path.stat().st_mtime_ns
    key = (resolved, mtime_ns)
    cached = _JSON_FILE_CACHE.get(key)
    if cached is not None:
        return cached
    with path.open("r", encoding="utf-8") as fh:
        data = json.load(fh)
    # Giữ cache gọn theo đường dẫn hiện hành
    for old_key in [k for k in _JSON_FILE_CACHE if k[0] == resolved]:
        del _JSON_FILE_CACHE[old_key]
    _JSON_FILE_CACHE[key] = data
    return data


@functools.lru_cache(maxsize=512)
def _compile_cached(pattern: str, flags: int) -> re.Pattern[str]:
    return re.compile(pattern, flags)


def load_rules(rules_path: pathlib.Path | None = None) -> dict[str, Any]:
    path = rules_path or RULES_PATH
    return _load_json_cached(path)


def load_archetypes(path: pathlib.Path | None = None) -> dict[str, Any]:
    p = path or ARCHETYPES_PATH
    return _load_json_cached(p)


def load_templates(path: pathlib.Path | None = None) -> dict[str, Any]:
    p = path or TEMPLATES_PATH
    return _load_json_cached(p)


def load_dialects(path: pathlib.Path | None = None) -> dict[str, Any]:
    p = path or DIALECTS_PATH
    return _load_json_cached(p)


def list_templates(domain: str | None = None) -> list[dict[str, Any]]:
    data = load_templates()
    tpls = data.get("templates", [])
    if domain:
        q = domain.strip().lower()
        tpls = [t for t in tpls if t.get("domain", "").lower() == q or q in t.get("domain", "").lower()]
    return tpls


def compose_multi_angle_brief(
    topic: str,
    *,
    domain: str | None = None,
    template_ids: list[str] | None = None,
    facts: list[str] | None = None,
    icp: str | None = None,
) -> dict[str, Any]:
    """Từ 1 chủ đề + dữ kiện thật, sinh trọn bộ dàn ý đa góc (1 topic -> nhiều bài chuẩn kênh & 5/5 cổng)."""
    all_tpls = load_templates().get("templates", [])
    chosen: list[dict[str, Any]] = []
    if template_ids:
        wanted = {tid.strip().upper() for tid in template_ids if tid.strip()}
        chosen = [t for t in all_tpls if t["id"].upper() in wanted]
        if not chosen:
            raise ValueError(f"Không tìm thấy mã template hợp lệ trong: {', '.join(sorted(wanted))}")
    elif domain:
        chosen = list_templates(domain=domain)
        if not chosen:
            raise ValueError(f"Không tìm thấy mảng template: {domain}")
    else:
        # Bộ mặc định 5 góc đa kênh phủ trọn 1 chiến dịch từ 1 chủ đề
        default_ids = {"TPL-01", "TPL-03", "TPL-06", "TPL-11", "TPL-12"}
        chosen = [t for t in all_tpls if t["id"] in default_ids]

    fact_list = [f.strip() for f in (facts or []) if f and f.strip()]
    angles: list[dict[str, Any]] = []
    for t in chosen:
        lo_w, hi_w = t["target_words"]
        angles.append({
            "template_id": t["id"],
            "name": t["name"],
            "domain": t["domain"],
            "genre": t["genre"],
            "archetype": t["archetype"],
            "voice_code": t["voice_code"],
            "target_words": [lo_w, hi_w],
            "beats": t["beats"],
            "required_facts": t["required_facts"],
            "avoid": t["avoid"],
            "visual_pairing": t["visual_pairing"],
            "verify_command": f"unslop gate <file> --genre {t['genre']} --archetype {t['archetype']}",
        })

    return {
        "version": VERSION,
        "topic": topic.strip(),
        "icp": (icp or "").strip() or "[1 ICP cụ thể — điền trước khi viết]",
        "provided_facts": fact_list,
        "angle_count": len(angles),
        "angles": angles,
        "discipline": "Lượt 1 viết đúng nhịp từng template với dữ kiện thật (thiếu ghi [cần bổ sung: ...]); Lượt 2 kiểm bằng unslop gate + unslop compare (SlopScore <= 20, PASS 5/5, 0 FACT_DRIFT).",
    }


def match_archetype(text: str, target_id: str | None = None, *, include_custom_tells: bool = True) -> dict[str, Any]:
    """Đo spacing, độ dài đoạn, nhịp câu, emoji và kết bài để đối chiếu với 14 Archetype (AR-01..AR-14)."""
    norm_text = unicodedata.normalize("NFC", text)
    data = load_archetypes()
    archetypes = data.get("archetypes", [])
    rep = analyze_text(norm_text, label="archetype-check", genre="social", include_custom_tells=include_custom_tells)
    has_double_nl = bool(re.search(r"\n\s*\n", norm_text))
    if has_double_nl:
        blocks = [b.strip() for b in re.split(r"\n\s*\n", norm_text) if b.strip() and not SEP_LINE_RE.match(b.strip())]
        paras = [p for p in ({"text": b, "word_count": len(WORD_RE.findall(b))} for b in blocks) if p["word_count"] > 0]
    else:
        paras = split_paragraphs(norm_text)
    words = rep["metrics"].get("total_words", 0)
    avg_pw = round(words / max(1, len(paras)), 1)
    block_sd = round(_fast_pstdev([p["word_count"] for p in paras]), 2) if len(paras) >= 2 else 0.0
    avg_sw = rep["metrics"].get("mean_sentence_words", 0.0)
    cv = rep["metrics"].get("cv_sentence_words", 0.0)
    emojis = rep["metrics"].get("emoji_count", 0)
    ends_q = bool(paras and paras[-1]["text"].strip().endswith("?"))

    scored: list[dict[str, Any]] = []
    for ar in archetypes:
        mt = ar["metrics_target"]
        score = 100
        gaps: list[str] = []

        lo_w, hi_w = mt["median_words"]
        if words < lo_w:
            score -= 15
            gaps.append(f"Độ dài bài ({words} từ) ngắn hơn vùng khuyến nghị ({lo_w}–{hi_w} từ).")
        elif words > hi_w:
            score -= 12
            gaps.append(f"Độ dài bài ({words} từ) vượt vùng khuyến nghị ({lo_w}–{hi_w} từ).")

        lo_p, hi_p = mt["avg_para_words"]
        if avg_pw < lo_p or avg_pw > hi_p:
            score -= 20
            gaps.append(f"Độ dài đoạn TB ({avg_pw} từ) lệch nhịp chuẩn {ar['id']} ({lo_p}–{hi_p} từ/đoạn).")

        lo_s, hi_s = mt["avg_sentence_words"]
        if avg_sw and (avg_sw < lo_s or avg_sw > hi_s):
            score -= 15
            gaps.append(f"Độ dài câu TB ({avg_sw} từ) ngoài khung ({lo_s}–{hi_s} từ/câu).")

        if rep["metrics"].get("sentence_count", 0) >= 4 and cv < mt["cv_min"]:
            score -= 15
            gaps.append(f"Biến thiên nhịp câu CV={cv:.2f} thấp hơn mức tối thiểu {mt['cv_min']}.")

        if mt.get("double_newline_spacing") and len(paras) >= 2 and not has_double_nl:
            score -= 15
            gaps.append("Thiếu dòng trống ngăn cách giữa các đoạn (spacing bí mắt trên điện thoại).")

        if emojis > mt["emoji_max"]:
            score -= 10
            gaps.append(f"Số emoji ({emojis}) vượt trần của {ar['id']} (tối đa {mt['emoji_max']}).")

        if (not mt.get("ends_with_question", False)) and ends_q:
            score -= 10
            gaps.append("Bài kết bằng dấu hỏi '?' — nên kết bằng câu chốt tĩnh hoặc bước hành động cụ thể.")

        scored.append({
            "id": ar["id"],
            "name": ar["name"],
            "fit_score": max(0, score),
            "gaps": gaps,
            "spacing_and_layout": ar["spacing_and_layout"],
            "visual_language": ar["visual_language"],
            "hook_pattern": ar["hook_pattern"],
            "psychology_insight": ar["psychology_insight"],
        })

    scored.sort(key=lambda x: -x["fit_score"])
    selected = None
    if target_id:
        for item in scored:
            if item["id"].lower() == target_id.strip().lower():
                selected = item
                break
        if selected is None:
            raise ValueError(f"Không tìm thấy Archetype: {target_id}")
    else:
        selected = scored[0]

    return {
        "measured": {
            "words": words,
            "paragraphs": len(paras),
            "avg_para_words": avg_pw,
            "block_sd": block_sd,
            "avg_sentence_words": avg_sw,
            "cv": cv,
            "double_newline_spacing": has_double_nl,
            "emoji_count": emojis,
            "ends_with_question": ends_q,
            "slop_score": rep["slop_score"],
        },
        "best_match": scored[0],
        "selected": selected,
        "ranking": [{"id": s["id"], "name": s["name"], "fit_score": s["fit_score"]} for s in scored],
    }


def load_user_config(config_path: pathlib.Path | str | None = None) -> dict[str, Any]:
    if not config_path:
        default_rc = pathlib.Path.cwd() / ".unsloprc.json"
        if not default_rc.exists():
            return {}
        config_path = default_rc
    p = pathlib.Path(config_path)
    if not p.exists():
        raise FileNotFoundError(f"Không tìm thấy tệp cấu hình: {p}")
    with p.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def load_voice_profile(voice_path: pathlib.Path | str | None = None) -> dict[str, Any]:
    if not voice_path:
        return {}
    p = pathlib.Path(voice_path)
    if not p.exists():
        raise FileNotFoundError(f"Không tìm thấy hồ sơ giọng: {p}")
    with p.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def extract_plain_text_from_html(raw_html: str) -> str:
    cleaned = re.sub(r"<!--[\s\S]*?-->", "\n", raw_html)
    cleaned = re.sub(r"<(script|style|noscript|svg)\b[^>]*>[\s\S]*?</\1>", "\n", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(
        r"</(?:p|div|section|article|header|footer|main|aside|li|h[1-6]|blockquote|tr|dt|dd)>|<br\s*/?>",
        "\n",
        cleaned,
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(r"<[^>]+>", " ", cleaned)
    cleaned = html_lib.unescape(cleaned)
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in cleaned.splitlines()]
    return "\n\n".join(ln for ln in lines if ln)


def extract_plain_text_from_docx(path: pathlib.Path, max_xml_bytes: int = 25 * 1024 * 1024) -> str:
    with zipfile.ZipFile(path, "r") as zf:
        if "word/document.xml" not in zf.namelist():
            raise ValueError(f"Tệp DOCX không hợp lệ (thiếu word/document.xml): {path}")
        info = zf.getinfo("word/document.xml")
        if info.file_size > max_xml_bytes:
            raise ValueError(f"word/document.xml vượt giới hạn an toàn ({info.file_size:,} B > {max_xml_bytes:,} B)")
        xml_bytes = zf.read("word/document.xml")
    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError as exc:
        raise ValueError(f"Tệp DOCX có cấu trúc XML không hợp lệ hoặc bị hỏng: {path}") from exc
    paragraphs: list[str] = []
    for p_el in root.iter():
        if p_el.tag.endswith("}p"):
            chunks = [t_el.text for t_el in p_el.iter() if t_el.tag.endswith("}t") and t_el.text]
            joined = "".join(chunks).strip()
            if joined:
                paragraphs.append(joined)
    return "\n\n".join(paragraphs)


def read_document(path: pathlib.Path) -> tuple[str, str, bool]:
    """Đọc tệp bất kỳ được hỗ trợ → (plain_text, raw_text, is_html)."""
    ext = path.suffix.lower()
    if ext == ".docx":
        plain = extract_plain_text_from_docx(path)
        return plain, plain, False
    raw = path.read_text(encoding="utf-8", errors="replace")
    is_html = ext in {".html", ".htm", ".jsx", ".tsx", ".vue", ".svelte"}
    if is_html:
        return extract_plain_text_from_html(raw), raw, True
    return raw, raw, False


def collect_target_files(target: pathlib.Path) -> list[pathlib.Path]:
    if target.is_file():
        return [target]
    files: list[pathlib.Path] = []
    for p in sorted(target.rglob("*")):
        if any(part in SKIP_DIRS for part in p.parts):
            continue
        if p.is_file() and p.suffix.lower() in SUPPORTED_EXTENSIONS:
            files.append(p)
    return files


def detect_language(text: str) -> str:
    vi_chars = len(VI_CHAR_RE.findall(text))
    words = WORD_RE.findall(text)
    if not words:
        return "vi"
    ratio = vi_chars / max(1, len(text))
    if ratio >= 0.03:
        return "vi"
    return "en"


def line_col_from_offset(text: str, offset: int) -> tuple[int, int]:
    line = text.count("\n", 0, offset) + 1
    last_nl = text.rfind("\n", 0, offset)
    col = offset + 1 if last_nl == -1 else offset - last_nl
    return line, col


def split_paragraphs(text: str) -> list[dict[str, Any]]:
    norm = unicodedata.normalize("NFC", text)
    paras: list[dict[str, Any]] = []
    idx = 0
    offset = 0
    for block in PARA_SPLIT_RE.split(norm):
        pos = norm.find(block, offset)
        if pos == -1:
            pos = offset
        offset = pos + len(block)
        stripped = block.strip()
        if not stripped:
            continue
        if SEP_LINE_RE.match(stripped):
            continue
        idx += 1
        words = WORD_RE.findall(stripped)
        line, _ = line_col_from_offset(norm, pos)
        paras.append({
            "index": idx,
            "line": line,
            "start": pos,
            "text": stripped,
            "word_count": len(words),
            "is_heading": stripped[0] == "#",
        })
    return paras


def split_sentences(text: str) -> list[dict[str, Any]]:
    # Tách câu theo dấu kết thúc thực sự, tránh tách ./., số thập phân 4.0, ngày 01/7/2025.
    # Giữ nguyên độ dài 1-1 với `norm` gốc và trích nguyên văn từ `norm` để không làm méo "v2.0" thành "v2,0".
    norm = unicodedata.normalize("NFC", text)
    protected = DEC_PROTECT_RE.sub(r"\1,\2", norm.replace("./.", "   "))
    sentences: list[dict[str, Any]] = []
    for para in split_paragraphs(protected):
        if para["is_heading"]:
            continue
        para_text = para["text"]
        para_content_start = protected.find(para_text, para["start"])
        if para_content_start == -1:
            para_content_start = para["start"]
        cursor = 0
        for part in SENT_SPLIT_RE.split(para_text):
            part_rel = para_text.find(part, cursor)
            if part_rel == -1:
                part_rel = cursor
            cursor = part_rel + len(part)
            lead_m = SENT_LEAD_STRIP_RE.match(part)
            lead_len = lead_m.end() if lead_m else 0
            after_lead = part[lead_len:]
            ws_len = len(after_lead) - len(after_lead.lstrip())
            abs_start = para_content_start + part_rel + lead_len + ws_len
            raw_end = para_content_start + part_rel + len(part)
            cleaned = norm[abs_start:raw_end].strip()
            if not cleaned:
                continue
            words = WORD_RE.findall(cleaned)
            if not words:
                continue
            s_line, s_col = line_col_from_offset(norm, abs_start)
            sentences.append({
                "paragraph": para["index"],
                "line": s_line,
                "col": s_col,
                "start": abs_start,
                "text": cleaned,
                "words": words,
                "word_count": len(words),
            })
    return sentences


def _is_exempt_span(text_low: str, start: int, end: int, admin_exempts: list[str]) -> bool:
    window = text_low[max(0, start - 35): min(len(text_low), end + 35)]
    return any(ex in window for ex in admin_exempts)


def _effective_rule_weight(rule: dict[str, Any], genre: str) -> int | None:
    """Trả về trọng số hiệu lực của luật cho `genre`, hoặc None nếu bị tắt bởi genre_overrides."""
    overrides = rule.get("genre_overrides")
    if isinstance(overrides, dict) and genre in overrides:
        ov = overrides[genre]
        w = int(ov["weight"]) if isinstance(ov, dict) else int(ov)
        return w if w > 0 else None
    return int(rule.get("weight", 5))


def _matches_allowlist(matched: str, allowlist: set[str], *, structural: bool = False) -> bool:
    if not allowlist:
        return False
    ml = unicodedata.normalize("NFC", matched).lower()
    if ml in allowlist:
        return True
    for p in allowlist:
        if len(p) < 3:
            continue
        if re.search(rf"(?<!\w){re.escape(p)}(?!\w)", ml):
            if not structural:
                return True
            if len(p) / max(1, len(ml)) >= 0.60:
                return True
    return False


def _mask_code_spans(text: str) -> str:
    """Che khối code Markdown, inline code và lời gọi hàm dạng obj.method() cùng độ dài để giữ nguyên line/col."""
    def _blank(m: re.Match[str]) -> str:
        s = m.group(0)
        return "".join("\n" if ch == "\n" else " " for ch in s)
    return _CODE_BLOCK_OR_INLINE_RE.sub(_blank, text)


def _get_rule_plan(rules_data: dict[str, Any], genre: str, lang: str) -> dict[str, Any]:
    key = (id(rules_data), genre, lang)
    cached = _RULE_PLAN_CACHE.get(key)
    if cached is not None:
        return cached

    indiv: list[tuple[dict[str, Any], re.Pattern[str], tuple[str, ...] | None]] = []
    for rule in rules_data.get("rules", []):
        if rule.get("matcher"):
            continue
        genres_only = rule.get("genres_only")
        if genres_only and genre not in genres_only:
            continue
        if _effective_rule_weight(rule, genre) is None:
            continue
        rlang = rule.get("lang", "any")
        if rlang != "any" and rlang != lang:
            continue
        flags = FLAGS_U if rule.get("case_sensitive") else FLAGS_IU
        try:
            rx = _compile_cached(rule["pattern"], flags)
        except re.error:
            continue
        pref = RULE_PREFILTERS.get(rule["id"])
        indiv.append((rule, rx, pref))

    plan = {
        "indiv": indiv,
        "admin_exempts": [p.lower() for p in rules_data.get("admin_exempt_phrases", [])],
    }
    _RULE_PLAN_CACHE[key] = plan
    return plan


def _reported_cliche(text: str, start: int, end: int) -> bool:
    """Chỉ hạ C4 khi chính câu/vế chứa nó đang thuật lời hoặc bác bỏ lời sáo."""
    left = max((text.rfind(ch, 0, start) for ch in ".!?…\n;"), default=-1) + 1
    right = min((pos for ch in ".!?…\n;" if (pos := text.find(ch, end)) >= 0), default=len(text))
    before = text[max(left, start - 160):start]
    after = text[end:min(right, end + 120)]
    # Thuật lời rồi công khai tán thành vẫn là dùng sáo, không phải khoảng miễn phạt.
    if re.search(r"\b(?:(?:tôi|mình|tui|chúng tôi)\s+(?:(?:hoàn toàn|cũng|vẫn)\s+)?(?:đồng ý|tán thành|tin vậy)|(?:và\s+)?đúng\s+(?:thế|vậy)\s+thật)\b", before + " " + after, FLAGS_IU):
        return False
    return bool(
        re.search(r"\b(?:(?:được|đc|bị)\s+(?:tung hô|quảng cáo|ca tụng)(?:\s+\w+){0,5}\s+(?:như|là)|(?:người ta|họ|thiên hạ|nhiều người)\s+(?:hay\s+|thường\s+|vẫn\s+)?gọi(?:\s+\w+){0,5}|không\s+(?:phải|hề là)|đừng\s+(?:gọi|coi)(?:\s+\w+){0,5})\s+[\"“']?$", before, FLAGS_IU)
        or re.search(r"\b(?:cụm từ|cách gọi|lối ví von|ẩn dụ)\s+[\"“']?$", before, FLAGS_IU)
        and re.search(r"\b(?:sáo|rỗng|cường điệu|phóng đại)\b", after, FLAGS_IU)
    )


def _match_regex_rules(
    text: str,
    rules_data: dict[str, Any],
    genre: str,
    lang: str,
    allowlist: set[str],
    disabled: set[str],
    extra_rules: list[dict[str, Any]],
    skipped_rules: list[dict[str, str]] | None = None,
) -> list[dict[str, Any]]:
    genre_cfg = rules_data["genres"][genre]
    plan = _get_rule_plan(rules_data, genre, lang)
    admin_exempts = plan["admin_exempts"] if genre_cfg.get("exempt_admin_formulas") else []
    # Chuẩn hóa dấu nháy cong ’ (U+2019) -> ' (1-1 cùng độ dài, không lệch line/col) để bắt trọn EN_* & H4_*
    scan_text = text.replace("\u2019", "'")
    code_masked_text: str | None = None
    low = scan_text.lower()
    has_tricky_unicode = any(ch in TRICKY_UNICODE_CASEFOLD_CHARS for ch in scan_text)
    pref_haystack = "" if has_tricky_unicode else PREFILTER_SPACE_RE.sub(" ", low)
    raw_hits: list[dict[str, Any]] = []

    def _record(rule: dict[str, Any], m: re.Match[str]) -> None:
        rid = rule["id"]
        if disabled and (rid in disabled or rule.get("code") in disabled):
            return
        eff_weight = _effective_rule_weight(rule, genre)
        if eff_weight is None:
            return
        matched = m.group(0).strip()
        if not matched:
            return
        if rid == "EN_SLOP_WORDS" and (lang == "vi" or genre == "technical") and matched.lower() in _TECH_POLYSEMOUS_EN_SLOP:
            return
        if allowlist and rule.get("severity", "warn") != "error" and rule.get("dimension") != "artifacts":
            is_struct = rule.get("dimension") in {"syntax", "discourse"} or rid.startswith(("G3_", "G4_"))
            if _matches_allowlist(matched, allowlist, structural=is_struct):
                return
        if admin_exempts and rule["dimension"] in {"lexical", "syntax", "discourse"}:
            if _is_exempt_span(low, m.start(), m.end(), admin_exempts):
                return
        # Câu mở bài đã có mốc cụ thể (số, giờ, địa điểm, lời thoại) trong 2 câu đầu thì không phải mở bài phiếm chỉ rỗng,
        # trừ khi phần còn lại của 2 câu đầu vẫn xưng ngôi 2 chung chung ("bạn", "mọi người", "ai cũng") kiểu thuyết giáo/vỗ về
        if rid in G3_ANCHOR_EXEMPT_RULES:
            win = _opening_window(text, m.start())
            win_start = m.start() + (len(text[m.start():m.end()]) - len(text[m.start():m.end()].lstrip()))
            tail = win[max(0, m.end() - win_start):]
            if _has_concrete_anchor(win) and not GENERIC_SECOND_PERSON_RE.search(tail):
                return
        # Con số % tròn nhưng có phép tính đầu-cuối ("từ 5 tiếng còn 1 tiếng") là số đo thật
        if rid == "G3_EMPTY_ROUND_PCT":
            ctx = text[max(0, m.start() - 80): m.end() + 80]
            for fm in ROUND_PCT_FROM_TO_RE.finditer(ctx):
                if _has_concrete_anchor(fm.group(1)) and _has_concrete_anchor(fm.group(2)):
                    return
        line, col = line_col_from_offset(text, m.start())
        # Miễn phạt lời thoại trích dẫn trực tiếp trong thân bài storytelling cho LEX_IMAGINE_OPENER
        if rid == "LEX_IMAGINE_OPENER" and line > 2:
            ln_start = text.rfind("\n", 0, m.start()) + 1
            ln_end = text.find("\n", m.end())
            if ln_end < 0:
                ln_end = len(text)
            before_on_line = text[ln_start:m.start()]
            after_on_line = text[m.end():ln_end]
            in_curly = ("“" in before_on_line and "”" in after_on_line)
            in_straight = (before_on_line.count('"') % 2 == 1 and '"' in after_on_line)
            if in_curly or in_straight:
                return
        raw_hits.append({
            "rule_id": rid,
            "code": rule.get("code", rid),
            "dimension": rule["dimension"],
            "severity": rule.get("severity", "warn"),
            "weight": eff_weight,
            "label": rule["label"],
            "snippet": matched[:100].replace("\n", " "),
            "line": line,
            "col": col,
            "start": m.start(),
            "end": m.end(),
            "suggestion": rule.get("suggestion", ""),
        })
        if rule.get("code") == "C4" and _reported_cliche(text, m.start(), m.end()):
            raw_hits[-1].update(severity="warn", weight=0, gate_warning_only=True)

    # 1. Quét nhanh với tiền lọc C-level substring trên chuỗi chuẩn hóa khoảng trắng (bỏ qua 90%+ regex không thể khớp)
    for rule, rx, pref in plan["indiv"]:
        if disabled and rule["id"] in disabled:
            continue
        if (not has_tricky_unicode) and (pref is not None):
            if len(pref) == 1:
                if pref[0] not in pref_haystack:
                    continue
            elif not any(tok in pref_haystack for tok in pref):
                continue
        target_str = scan_text
        if rule["id"] == "EN_SLOP_WORDS":
            if code_masked_text is None:
                code_masked_text = _mask_code_spans(scan_text)
            target_str = code_masked_text
        for m in rx.finditer(target_str):
            _record(rule, m)

    # 2. Custom user rules (nếu có trong .unsloprc.json)
    if extra_rules:
        for rule in extra_rules:
            rid = rule["id"]
            if rid in disabled:
                continue
            genres_only = rule.get("genres_only")
            if genres_only and genre not in genres_only:
                continue
            rlang = rule.get("lang", "any")
            if rlang != "any" and rlang != lang:
                continue
            flags = FLAGS_U if rule.get("case_sensitive") else FLAGS_IU
            if persona_mod.has_unbounded_nested_quant(str(rule.get("pattern", ""))):
                if skipped_rules is not None:
                    skipped_rules.append({"rule_id": rid, "reason": "nested_unbounded_quantifier"})
                continue
            try:
                rx = _compile_cached(rule["pattern"], flags)
            except re.error:
                if skipped_rules is not None:
                    skipped_rules.append({"rule_id": rid, "reason": "invalid_regex"})
                continue
            for m in rx.finditer(text):
                _record(rule, m)

    # Lọc trùng span: chỉ loại trùng khi cùng mã code hoặc chồng lấp >= 70% của span ngắn hơn
    raw_hits.sort(key=lambda h: (h["start"], -(h["end"] - h["start"])))
    dedup: list[dict[str, Any]] = []
    kept_spans: list[tuple[int, int, str]] = []
    for hit in raw_hits:
        s, e, code = hit["start"], hit["end"], hit["code"]
        overlap_dup = False
        for ks, ke, kcode in kept_spans:
            inter = max(0, min(e, ke) - max(s, ks))
            if inter <= 0:
                continue
            min_len = max(1, min(e - s, ke - ks))
            if kcode == code or (inter / min_len) >= 0.7 and (abs((e - s) - (ke - ks)) <= 8):
                overlap_dup = True
                break
        if not overlap_dup:
            dedup.append({k: v for k, v in hit.items() if k not in {"start", "end"}})
            kept_spans.append((s, e, code))
    return dedup


def _analyze_cadence(
    text: str,
    paragraphs: list[dict[str, Any]],
    sentences: list[dict[str, Any]],
    genre_cfg: dict[str, Any],
    voice_profile: dict[str, Any],
    lang: str = "vi",
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    lengths = [s["word_count"] for s in sentences]
    mean_len = _fast_mean(lengths)
    sd_len = _fast_pstdev(lengths, sample=True)
    cv = (sd_len / mean_len) if mean_len > 0 else 0.0
    min_len = min(lengths) if lengths else 0
    max_len = max(lengths) if lengths else 0
    ratio = (max_len / max(1, min_len)) if lengths else 0.0
    total_sent_words = sum(lengths)

    # 1. Nhịp câu đều tăm tắp (chỉ bật khi đủ độ dài >= 120 từ hoặc >= 8 câu để tránh phạt oan caption 55-110 từ)
    if (len(lengths) >= 8 or (len(lengths) >= 5 and total_sent_words >= 120)) and not genre_cfg.get("exempt_short_steps"):
        min_cv = float(voice_profile.get("min_cv_cadence", genre_cfg.get("min_cv_cadence", 0.22)))
        min_sd = float(genre_cfg.get("min_sd_cadence", 3.0))
        if cv < min_cv and sd_len < min_sd:
            findings.append({
                "rule_id": "CAD_UNIFORM_RHYTHM",
                "code": "B3",
                "dimension": "cadence",
                "severity": "warn",
                "weight": 8,
                "label": f"Nhịp câu quá đều (CV={cv:.2f}, SD={sd_len:.1f}, trung bình={mean_len:.1f} từ)",
                "snippet": f"{len(lengths)} câu có độ dài từ {min_len} đến {max_len} từ",
                "line": sentences[0]["line"],
                "col": 1,
                "suggestion": "Trộn câu dài 20–30 từ gợi bối cảnh với câu ngắn 4–7 từ chốt ý (hoặc gộp câu ngắn đều bằng quan hệ nhân quả).",
            })

    # 8 tiếng Việt cỡ 5 từ tiếng Anh; dùng chung mốc 8 thì hơn nửa bài người thật tiếng Anh bị báo oan
    short_max = 5 if lang == "en" else 8

    # 2. Bro-poetry / Micro-staccato (3+ câu <= 8 từ đứng liền nhau; miễn khung trích dẫn Telegram Bento ở general/technical)
    is_bento_report = (not genre_cfg.get("check_mobile_paragraphs")) and bool(BENTO_QUOTE_LINE_RE.search(text))
    if not genre_cfg.get("exempt_short_steps") and not is_bento_report:
        run: list[dict[str, Any]] = []
        for s in sentences:
            if 1 <= s["word_count"] <= short_max:
                run.append(s)
            else:
                if len(run) >= 3:
                    findings.append({
                        "rule_id": "CAD_BRO_POETRY",
                        "code": "B3",
                        "dimension": "cadence",
                        "severity": "warn",
                        "weight": 7,
                        "label": f"Chuỗi {len(run)} câu cụt (≤ {short_max} từ) nối tiếp kiểu bro-poetry",
                        "snippet": " ".join(x["text"] for x in run[:4])[:100],
                        "line": run[0]["line"],
                        "col": 1,
                        "suggestion": "Gộp các câu cùng ý bằng liên từ thật (vì, nên, nhưng, khi) và giữ 1 câu ngắn ở điểm chốt.",
                    })
                run = []
        if len(run) >= 3:
            findings.append({
                "rule_id": "CAD_BRO_POETRY",
                "code": "B3",
                "dimension": "cadence",
                "severity": "warn",
                "weight": 7,
                "label": f"Chuỗi {len(run)} câu cụt (≤ {short_max} từ) nối tiếp kiểu bro-poetry",
                "snippet": " ".join(x["text"] for x in run[:4])[:100],
                "line": run[0]["line"],
                "col": 1,
                "suggestion": "Gộp các câu cùng ý bằng liên từ thật (vì, nên, nhưng, khi) và giữ 1 câu ngắn ở điểm chốt.",
            })

    # 3. Anaphora overload: 3+ câu liền nhau mở bằng cùng một từ (bỏ qua nhãn đánh số cấu trúc như Thẻ 1:, Slide 2:, Bước 3:)
    if len(sentences) >= 3:
        opener_pairs: list[tuple[str, dict[str, Any]]] = []
        for s in sentences:
            if not s["words"]:
                continue
            stripped_body = STRUCTURAL_LABEL_PREFIX_RE.sub("", s["text"]).strip()
            body_words = WORD_RE.findall(stripped_body)
            if body_words:
                opener_pairs.append((body_words[0].lower(), s))
        streak = 1
        for i in range(1, len(opener_pairs)):
            if opener_pairs[i][0] == opener_pairs[i - 1][0]:
                streak += 1
                if streak == 3:
                    first_s = opener_pairs[i - 2][1]
                    findings.append({
                        "rule_id": "CAD_ANAPHORA_OVERLOAD",
                        "code": "B2",
                        "dimension": "cadence",
                        "severity": "warn",
                        "weight": 5,
                        "label": f"Lặp cùng từ mở đầu '{opener_pairs[i][0]}' ở 3+ câu liền nhau",
                        "snippet": first_s["text"][:90],
                        "line": first_s["line"],
                        "col": 1,
                        "suggestion": "Đổi cấu trúc mở câu, gộp ý hoặc lược chủ ngữ lặp.",
                    })
            else:
                streak = 1

    # 4. Đoạn đều gạch (Slop thế hệ 2: >= 4 đoạn văn xuôi dài đều tăm tắp — tính cả câu neo ngắn <12 từ để không phạt oan AR-14)
    _bullet_lead_re = re.compile(r"^(?:[-•*+–—]|(?:\d{1,2}[.)/]))\s+\S")
    non_list_paras = [p for p in paragraphs if not p["is_heading"] and not _bullet_lead_re.match(p["text"])]
    long_prose_paras = [p for p in non_list_paras if p["word_count"] >= 12]
    para_sd = _fast_pstdev([p["word_count"] for p in non_list_paras]) if len(long_prose_paras) >= 4 else None
    if para_sd is not None and para_sd < 3.5 and not genre_cfg.get("exempt_short_steps"):
        findings.append({
            "rule_id": "CAD_UNIFORM_PARAGRAPHS",
            "code": "B3",
            "dimension": "cadence",
            "severity": "info",
            "weight": 5,
            "label": f"Độ dài các đoạn văn quá đều (SD đoạn={para_sd:.1f} trên {len(non_list_paras)} đoạn)",
            "snippet": ", ".join(f"{p['word_count']} từ" for p in non_list_paras[:6]),
            "line": non_list_paras[0]["line"],
            "col": 1,
            "suggestion": "Phá khuôn 'đoạn đều gạch': cho có đoạn kể chi tiết dài hơn và đoạn chốt đứng riêng 1–2 câu.",
        })

    # 5. Đoạn quá dài trên mobile (khi genre bật check_mobile_paragraphs)
    # Với bài phân tích dài (long-form 801–1500 từ hoặc essay > 1500 từ), tự nới ngưỡng đoạn để tránh phạt oan bài chuyên sâu.
    total_para_words = sum(p["word_count"] for p in paragraphs)
    max_w = int(genre_cfg.get("max_words_per_paragraph", 90))
    if total_para_words > 1500:
        max_w = max(max_w, int(genre_cfg.get("max_words_per_paragraph_essay", 145)))
    elif total_para_words > 800:
        max_w = max(max_w, int(genre_cfg.get("max_words_per_paragraph_long", 95)))
    long_paras = [p for p in paragraphs if not p["is_heading"] and p["word_count"] > max_w]
    if genre_cfg.get("check_mobile_paragraphs") and long_paras:
        # Một đoạn dài đứng giữa các đoạn ngắn là nhịp kể tự nhiên: nhắc để biết, không trừ điểm.
        lone_long = (
            len(long_paras) == 1
            and long_paras[0]["word_count"] <= 2 * max_w
            and any(not p["is_heading"] and p["word_count"] <= max_w / 2 for p in paragraphs)
        )
        for lp in long_paras[:5]:
            findings.append({
                "rule_id": "CAD_MOBILE_LONG_PARA",
                "code": "MOB1",
                "dimension": "cadence",
                "severity": "info" if lone_long else "warn",
                "weight": 0 if lone_long else 5,
                "label": f"Đoạn {lp['index']} dài {lp['word_count']} từ (> {max_w} từ, khó đọc lướt trên điện thoại)",
                "snippet": lp["text"][:90],
                "line": lp["line"],
                "col": 1,
                "suggestion": f"Tách thành 2 đoạn ngắn ≤ {max_w} từ theo nhịp ngắt ý.",
            })

    # 6. Kiểm tra nhịp thở văn nói cho kịch bản video (check_spoken_flow)
    unbreathable_count = 0
    if genre_cfg.get("check_spoken_flow"):
        max_spoken = int(genre_cfg.get("max_words_per_sentence_spoken", 28))
        long_spoken = [s for s in sentences if s["word_count"] > max_spoken]
        unbreathable_count = len(long_spoken)
        for ls in long_spoken[:4]:
            findings.append({
                "rule_id": "CAD_SPOKEN_UNBREATHABLE",
                "code": "SCR4",
                "dimension": "cadence",
                "severity": "warn",
                "weight": 6,
                "label": f"Câu thoại dài {ls['word_count']} từ (> {max_spoken} từ, đọc thành tiếng dễ hụt hơi)",
                "snippet": ls["text"][:90],
                "line": ls["line"],
                "col": 1,
                "suggestion": f"Ngắt thành 2 nhịp nói ngắn ≤ {max_spoken} từ để đọc lên trôi tự nhiên như nói chuyện thật.",
            })

    # 7. Kiểm tra ngân sách chữ trên ảnh / carousel / static card (check_visual_budget)
    visual_overflow_count = 0
    if genre_cfg.get("check_visual_budget"):
        max_vis_block = int(genre_cfg.get("max_words_per_visual_block", 38))
        max_head = int(genre_cfg.get("max_headline_words", 14))
        blocks = [b.strip() for b in re.split(r"\n\s*\n", text) if b.strip() and not re.match(r"^[-=*_]{3,}$", b.strip())]
        for bi, blk in enumerate(blocks, 1):
            bw = len(WORD_RE.findall(blk))
            if bw > max_vis_block:
                visual_overflow_count += 1
                pos = text.find(blk[:30])
                ln = text.count("\n", 0, max(0, pos)) + 1
                findings.append({
                    "rule_id": "CAD_VISUAL_BLOCK_OVERFLOW",
                    "code": "VIS3",
                    "dimension": "cadence",
                    "severity": "warn",
                    "weight": 6,
                    "label": f"Thẻ/slide {bi} nhồi {bw} từ (> {max_vis_block} từ, gây chật chữ trên ảnh)",
                    "snippet": blk[:90].replace("\n", " "),
                    "line": ln,
                    "col": 1,
                    "suggestion": f"Rút gọn thẻ xuống ≤ {max_vis_block} từ (tốt nhất 12–28 từ) hoặc tách sang thẻ kế tiếp.",
                })
        first_line = next((ln.strip().lstrip("#").strip() for ln in text.splitlines() if ln.strip()), "")
        first_line_words = len(WORD_RE.findall(first_line))
        if first_line_words > max_head:
            findings.append({
                "rule_id": "VIS_HEADLINE_TOO_LONG",
                "code": "VIS4",
                "dimension": "cadence",
                "severity": "warn",
                "weight": 5,
                "label": f"Tiêu đề thẻ ảnh dài {first_line_words} từ (> {max_head} từ, mất lực dừng mắt)",
                "snippet": first_line[:90],
                "line": 1,
                "col": 1,
                "suggestion": f"Cắt tiêu đề ảnh xuống 4–10 từ (tối đa {max_head} từ) để đọc trọn trong 1 giây.",
            })

    # 8. Kiểm tra ngân sách chữ cho micro_social (status nền màu FB / Threads siêu ngắn)
    if genre_cfg.get("check_micro_budget"):
        max_micro = int(genre_cfg.get("max_words_micro", 45))
        total_w = len(WORD_RE.findall(text))
        if total_w > max_micro:
            findings.append({
                "rule_id": "CAD_MICRO_OVERFLOW",
                "code": "MIC1",
                "dimension": "cadence",
                "severity": "warn",
                "weight": 5,
                "label": f"Bài micro_social dài {total_w} từ (> {max_micro} từ, quá dài cho status nền màu Facebook / 1-liner Threads)",
                "snippet": text[:90].replace("\n", " "),
                "line": 1,
                "col": 1,
                "suggestion": "Nén gọn xuống 5–28 từ cho status nền màu Facebook (AR-12) hoặc đổi sang thể loại 'social' cho bài vừa/dài.",
            })

    stats = {
        "sentence_count": len(lengths),
        "mean_sentence_words": round(mean_len, 2),
        "sd_sentence_words": round(sd_len, 2),
        "cv_sentence_words": round(cv, 3),
        "min_sentence_words": min_len,
        "max_sentence_words": max_len,
        "max_min_ratio": round(ratio, 2),
        "paragraph_sd": round(para_sd, 2) if para_sd is not None else None,
        "long_paragraph_count": len(long_paras),
        "unbreathable_sentence_count": unbreathable_count,
        "visual_overflow_count": visual_overflow_count,
    }
    return findings, stats


def _analyze_redundancy(text: str, words: list[str], genre_cfg: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    low_words = [w.lower() for w in words]
    n = len(low_words)
    unique_n = len(set(low_words))
    root_ttr = (unique_n / math.sqrt(n)) if n > 0 else 0.0

    encoded = text.encode("utf-8")
    comp_ratio = (len(zlib.compress(encoded, level=6)) / len(encoded)) if len(encoded) >= 120 else 1.0

    # Trigram repetition (scale threshold with document length so long-form essays aren't penalized on core topic nouns)
    trigrams = [" ".join(low_words[i:i + 3]) for i in range(max(0, n - 2))]
    tri_counts = Counter(trigrams)
    min_tri_rep = max(4, (n // 250) + 2)
    repeated_tris = [(ng, c) for ng, c in tri_counts.most_common(5) if c >= min_tri_rep and len(ng) >= 10]
    if n >= 80 and repeated_tris and not genre_cfg.get("exempt_admin_formulas"):
        top_ng, top_c = repeated_tris[0]
        findings.append({
            "rule_id": "RED_TRIGRAM_REPEAT",
            "code": "G10",
            "dimension": "redundancy",
            "severity": "warn",
            "weight": 5,
            "label": f"Cụm 3 từ lặp dày ({top_c} lần): '{top_ng}'",
            "snippet": top_ng,
            "line": 1,
            "col": 1,
            "suggestion": "Giảm lặp cụm từ khóa hoặc gộp các câu trùng ý.",
        })

    # Compression ratio thấp bất thường (văn bản dài >= 450 byte lặp khuôn nhiều)
    if len(encoded) >= 450 and comp_ratio < 0.36 and not genre_cfg.get("exempt_admin_formulas"):
        findings.append({
            "rule_id": "RED_LOW_ENTROPY_COMPRESS",
            "code": "RED2",
            "dimension": "redundancy",
            "severity": "info",
            "weight": 5,
            "label": f"Độ lặp cấu trúc cao bất thường (tỉ lệ nén zlib={comp_ratio:.2f} < 0.36)",
            "snippet": f"{n} từ, {unique_n} từ duy nhất (Root-TTR={root_ttr:.2f})",
            "line": 1,
            "col": 1,
            "suggestion": "Cắt các câu diễn giải lặp lại cùng một ý bằng cách nói gần giống nhau.",
        })

    return findings, {
        "total_words": n,
        "unique_words": unique_n,
        "root_ttr": round(root_ttr, 2),
        "compression_ratio": round(comp_ratio, 3),
        "repeated_trigrams": repeated_tris,
    }


def _analyze_formatting(
    text: str,
    genre_cfg: dict[str, Any],
    voice_profile: dict[str, Any],
    lang: str,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    bold_bullets: list[re.Match[str]] = []

    if "**" in text:
        # 1. Bôi đậm giữa câu (D1)
        m_mid = BOLD_MID_RE.search(text)
        if m_mid:
            line, col = line_col_from_offset(text, m_mid.start())
            findings.append({
                "rule_id": "FMT_BOLD_MID_SENTENCE",
                "code": "D1",
                "dimension": "formatting",
                "severity": "warn",
                "weight": 4,
                "label": "Bôi đậm trang trí rải rác giữa câu",
                "snippet": m_mid.group(0).strip()[:80],
                "line": line,
                "col": col,
                "suggestion": "Bỏ bôi đậm giữa câu văn xuôi; chỉ bôi đậm tiêu đề hoặc nhãn thật sự cần.",
            })

        # 2. Gạch đầu dòng nhãn đậm dày (D2)
        bold_bullets = list(BOLD_BULLET_RE.finditer(text))
        if len(bold_bullets) >= 3 and not genre_cfg.get("exempt_short_steps"):
            line, col = line_col_from_offset(text, bold_bullets[0].start())
            findings.append({
                "rule_id": "FMT_BOLD_LABEL_BULLETS",
                "code": "D2",
                "dimension": "formatting",
                "severity": "warn",
                "weight": 5,
                "label": f"Lạm dụng danh sách gạch đầu dòng có nhãn in đậm ({len(bold_bullets)} dòng)",
                "snippet": bold_bullets[0].group(0).strip()[:80],
                "line": line,
                "col": col,
                "suggestion": "Gộp thành 2–3 đoạn văn xuôi nếu không phải bảng thông số hay bước thao tác thật.",
            })

    # 3. Tiêu đề Viết Hoa Từng Chữ (D3 — tiếng Việt)
    if lang == "vi" and "#" in text:
        tc = TITLE_CASE_HEADING_RE.search(text)
        if tc:
            line, col = line_col_from_offset(text, tc.start())
            findings.append({
                "rule_id": "FMT_TITLE_CASE_VI",
                "code": "D3",
                "dimension": "formatting",
                "severity": "info",
                "weight": 3,
                "label": "Tiêu đề tiếng Việt viết hoa từng chữ kiểu tiếng Anh",
                "snippet": tc.group(0).strip()[:80],
                "line": line,
                "col": col,
                "suggestion": "Chỉ viết hoa chữ cái đầu câu và tên riêng theo chuẩn tiếng Việt.",
            })

    # 4. Lạm dụng dấu gạch ngang dài em-dash (B6)
    em_dash_count = text.count("—")
    allow_em_dash = bool(voice_profile.get("uses_em_dash", False))
    if em_dash_count >= 2 and not allow_em_dash:
        first_em = text.find("—")
        line, col = line_col_from_offset(text, first_em)
        findings.append({
            "rule_id": "FMT_EM_DASH",
            "code": "B6",
            "dimension": "formatting",
            "severity": "warn",
            "weight": 4 if em_dash_count == 2 else 6,
            "label": f"Lạm dụng dấu gạch ngang dài '—' ({em_dash_count} lần)",
            "snippet": text[max(0, first_em - 25): min(len(text), first_em + 35)].replace("\n", " "),
            "line": line,
            "col": col,
            "suggestion": "Thay bằng dấu phẩy, ngoặc đơn hoặc tách thành câu mới.",
        })

    # 5. Lạm dụng dấu hai chấm trong văn xuôi (dấu hiệu thay thế em-dash 2026)
    if ":" in text and not genre_cfg.get("exempt_admin_formulas") and not genre_cfg.get("exempt_short_steps"):
        prose_colons = PROSE_COLON_RE.findall(text)
        if len(prose_colons) >= 6:
            findings.append({
                "rule_id": "FMT_COLON_OVERUSE_2026",
                "code": "B6",
                "dimension": "formatting",
                "severity": "info",
                "weight": 4,
                "label": f"Mật độ dấu hai chấm giải thích cao ({len(prose_colons)} dòng)",
                "snippet": prose_colons[0].strip()[:80],
                "line": 1,
                "col": 1,
                "suggestion": "Chuyển bớt cấu trúc 'Nhãn: giải thích' thành câu văn xuôi tự nhiên.",
            })

    # 6. Emoji flood & emoji đầu dòng (nới nhẹ cho khung thẻ báo cáo Telegram Bento ở general/technical)
    is_bento_report = (not genre_cfg.get("check_mobile_paragraphs")) and bool(BENTO_QUOTE_LINE_RE.search(text))
    emojis = EMOJI_RE.findall(text)
    bullet_emoji_lines = (
        sum(1 for ln in text.splitlines() if EMOJI_LINE_START_RE.match(ln))
        if emojis else 0
    )
    max_e = int(voice_profile.get("max_emoji_total", genre_cfg.get("max_emoji_total", 4)))
    max_eb = int(genre_cfg.get("max_emoji_bullet_lines", 2))
    if is_bento_report:
        max_eb = max(max_eb, 3)
        max_e = max(max_e, 6)
    if len(emojis) > max_e or (max_eb >= 0 and bullet_emoji_lines > max_eb):
        findings.append({
            "rule_id": "FMT_EMOJI_BULLETS",
            "code": "D3",
            "dimension": "formatting",
            "severity": "warn",
            "weight": 6,
            "label": f"Emoji công nghiệp ({len(emojis)} emoji, {bullet_emoji_lines} dòng mở bằng icon)",
            "snippet": "".join(emojis[:10]),
            "line": 1,
            "col": 1,
            "suggestion": f"Cắt giảm emoji xuống tối đa {max_e} điểm nhấn; bỏ icon đầu đề mục.",
        })

    # 7. Tiêu đề / dòng đứng riêng VIẾT HOA TOÀN BỘ (>= 4 từ) trong bài social/sales (bóc thẻ màu Zalo trước khi đo)
    if genre_cfg.get("check_mobile_paragraphs"):
        allcaps_headings: list[tuple[int, str]] = []
        for idx_ln, raw_ln in enumerate(text.splitlines(), 1):
            stripped = ZALO_COLOR_TAG_RE.sub("", raw_ln).strip().lstrip("#").strip()
            if not stripped or len(stripped) < 16:
                continue
            letters = [ch for ch in stripped if ch.isalpha()]
            if len(letters) < 12:
                continue
            words_ln = WORD_RE.findall(stripped)
            if len(words_ln) >= 4 and all(ch.isupper() for ch in letters):
                allcaps_headings.append((idx_ln, stripped[:90]))
        for ln_no, snip in allcaps_headings[:4]:
            findings.append({
                "rule_id": "FMT_HEADING_ALLCAPS_SOCIAL",
                "code": "VIS5",
                "dimension": "formatting",
                "severity": "error" if ln_no <= 2 or len(allcaps_headings) >= 2 else "warn",
                "weight": 8 if ln_no <= 2 else 6,
                "label": "Tiêu đề/dòng mở bài VIẾT HOA toàn bộ kiểu bài dịch AI gây chối mắt trên Facebook",
                "snippet": snip,
                "line": ln_no,
                "col": 1,
                "suggestion": "Viết chữ thường tự nhiên (chỉ viết hoa chữ cái đầu câu và tên riêng); trên Facebook cá nhân bỏ kiểu chẻ nhiều tiêu đề ALL CAPS.",
            })

    return findings, {
        "em_dash_count": em_dash_count,
        "emoji_count": len(emojis),
        "emoji_bullet_lines": bullet_emoji_lines,
        "bold_bullet_count": len(bold_bullets),
    }


def _extract_sentence_triad(sent_text: str) -> str | None:
    """Phát hiện 3 cụm danh/động từ song song cùng cỡ độ dài ngăn bằng dấu phẩy ở cuối câu."""
    cleaned = sent_text.strip().rstrip(".!?…\"'”’)]")
    if "," not in cleaned:
        return None
    clause = re.split(r"[:;—–]", cleaned)[-1].strip()
    parts = [p.strip() for p in clause.split(",") if p.strip()]
    if len(parts) >= 3:
        a_raw, b_raw, c_raw = parts[-3], parts[-2], _G4_TRIAD_CONJ_LEAD_RE.sub("", parts[-1]).strip()
    elif len(parts) == 2:
        conj_matches = list(_G4_TRIAD_TAIL_CONJ_RE.finditer(parts[1]))
        if not conj_matches:
            return None
        last_m = conj_matches[-1]
        a_raw = parts[0]
        b_raw = parts[1][:last_m.start()].strip()
        c_raw = parts[1][last_m.end():].strip()
    else:
        return None

    for seg in (b_raw, c_raw):
        if any(ch.isdigit() or ch in "\"“”()" for ch in seg):
            return None
    wa = WORD_RE.findall(a_raw)
    wb = WORD_RE.findall(b_raw)
    wc = WORD_RE.findall(c_raw)
    if not (2 <= len(wb) <= 6 and 2 <= len(wc) <= 6):
        return None
    if abs(len(wb) - len(wc)) > 1:
        return None
    if len(wa) < max(2, min(len(wb), len(wc)) - 1):
        return None
    a_tail = wa[-max(len(wb), len(wc)):]
    if any(any(ch.isdigit() for ch in w) for w in a_tail):
        return None
    if len(wa) <= 3 and " ".join(w.lower() for w in wa) in _G4_TRIAD_LEAD_EXCLUDES:
        return None
    if b_raw.lower() == c_raw.lower():
        return None
    for ws in (wb, wc):
        w0 = ws[0].lower()
        w01 = f"{w0} {ws[1].lower()}" if len(ws) >= 2 else w0
        if w0 in _G4_TRIAD_CONJ_STARTS or w01 in _G4_TRIAD_CONJ_STARTS:
            return None
    return f"{' '.join(a_tail)}, {b_raw}, {c_raw}"


def _analyze_g4_soft_slop(
    text: str,
    sentences: list[dict[str, Any]],
    total_words: int,
    rules_data: dict[str, Any],
    genre: str,
    lang: str,
    allowlist: set[str],
    disabled: set[str],
    *,
    voice_profile: dict[str, Any] | None = None,
    existing_findings: list[dict[str, Any]] | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Chạy các luật cấu trúc Soft-AI Gen-4 (G4-*) đọc cấu hình từ rules/rules.json và tính anchor_density."""
    ad = compute_anchor_density(text, total_words=total_words)
    anchor_count = ad["anchor_count"]
    anchor_density = ad["anchor_density"]
    raw_density = ad["_raw_density"]
    stats = {"anchor_count": anchor_count, "anchor_density": anchor_density}
    vp = voice_profile or {}
    existing_not_x_lines = {
        int(f.get("line", -1))
        for f in (existing_findings or [])
        if f.get("rule_id") in {"SYN_NOT_X_BUT_Y_VI", "SYN_NEG_PARALLEL_VI"}
    }

    active_by_matcher: dict[str, tuple[dict[str, Any], int]] = {}
    for rule in rules_data.get("rules", []):
        matcher = rule.get("matcher")
        if not matcher or not str(matcher).startswith("g4_"):
            continue
        rid = rule["id"]
        if disabled and (rid in disabled or rule.get("code") in disabled):
            continue
        genres_only = rule.get("genres_only")
        if genres_only and genre not in genres_only:
            continue
        eff_w = _effective_rule_weight(rule, genre)
        if eff_w is None:
            continue
        rlang = rule.get("lang", "any")
        if rlang != "any" and rlang != lang:
            continue
        active_by_matcher[str(matcher)] = (rule, eff_w)

    findings: list[dict[str, Any]] = []

    def _emit(
        rule: dict[str, Any],
        eff_w: int,
        *,
        snippet: str,
        line: int,
        col: int,
        label: str | None = None,
    ) -> None:
        if allowlist and rule.get("severity", "warn") != "error" and _matches_allowlist(snippet, allowlist, structural=True):
            return
        findings.append({
            "rule_id": rule["id"],
            "code": rule.get("code", rule["id"]),
            "dimension": rule["dimension"],
            "severity": rule.get("severity", "warn"),
            "weight": eff_w,
            "label": label or rule["label"],
            "snippet": snippet[:100].replace("\n", " "),
            "line": max(1, line),
            "col": max(1, col),
            "suggestion": rule.get("suggestion", ""),
        })

    def _sent_loc(sent: dict[str, Any], local_offset: int) -> tuple[int, int]:
        base = sent.get("start")
        if isinstance(base, int):
            return line_col_from_offset(text, max(0, base + max(0, local_offset)))
        return sent["line"], max(1, local_offset + 1)

    first_sent = sentences[0] if sentences else None

    if first_sent and "g4_sector_opener" in active_by_matcher:
        rule, eff_w = active_by_matcher["g4_sector_opener"]
        m = G4_SECTOR_OPENER_RE.search(first_sent["text"])
        if m:
            f_line, f_col = _sent_loc(first_sent, m.start())
            _emit(rule, eff_w, snippet=first_sent["text"], line=f_line, col=f_col)

    if first_sent and "g4_scene_cliche" in active_by_matcher:
        rule, eff_w = active_by_matcher["g4_scene_cliche"]
        m = G4_SCENE_CLICHE_RE.search(first_sent["text"])
        if m:
            f_line, f_col = _sent_loc(first_sent, m.start())
            _emit(rule, eff_w, snippet=m.group(0), line=f_line, col=f_col)

    if first_sent and "g4_abstract_opener" in active_by_matcher:
        rule, eff_w = active_by_matcher["g4_abstract_opener"]
        m = G4_ABSTRACT_NOUN_RE.search(first_sent["text"])
        if m and not _find_concrete_anchors(first_sent["text"]):
            f_line, f_col = _sent_loc(first_sent, m.start())
            _emit(
                rule,
                eff_w,
                snippet=first_sent["text"],
                line=f_line,
                col=f_col,
                label=f"Soft-AI Gen-4 — Câu mở bài trừu tượng không có mốc cụ thể (chứa '{m.group(0).lower()}')",
            )

    if sentences and "g4_not_x_but_y" in active_by_matcher:
        rule, eff_w = active_by_matcher["g4_not_x_but_y"]
        all_hits: list[tuple[int, int, str]] = []
        in_first_two = False
        for idx, sent in enumerate(sentences):
            for m in G4_NOT_X_BUT_Y_RE.finditer(sent["text"]):
                h_line, h_col = _sent_loc(sent, m.start())
                all_hits.append((h_line, h_col, m.group(0).strip()))
                if idx < 2:
                    in_first_two = True
        # Ở thể loại micro_social (status nền màu 1-2 câu), tránh phạt kép nếu đã dính SYN_NOT_X_BUT_Y_VI/SYN_NEG_PARALLEL_VI ở câu đầu
        micro_short = (genre == "micro_social")
        should_emit = (len(all_hits) >= 2) or (in_first_two and not micro_short)
        if should_emit and all_hits:
            h_line, h_col, h_snip = all_hits[0]
            if not (len(all_hits) == 1 and h_line in existing_not_x_lines and micro_short):
                where = "ở 2 câu đầu" if in_first_two and len(all_hits) < 2 else f"{len(all_hits)} lần trong bài"
                _emit(
                    rule,
                    eff_w,
                    snippet=h_snip,
                    line=h_line,
                    col=h_col,
                    label=f"Soft-AI Gen-4 — Khung đối lập 'không phải X mà Y' / 'không chỉ ... mà còn' ({where})",
                )

    if sentences and "g4_triad" in active_by_matcher:
        rule, eff_w = active_by_matcher["g4_triad"]
        triads: list[tuple[int, int, str]] = []
        for sent in sentences:
            tri = _extract_sentence_triad(sent["text"])
            if tri:
                stxt = sent["text"]
                lead_frag = tri.split(",", 1)[0].strip()
                clause_breaks = [m.end() for m in re.finditer(r"[:;—–]", stxt)]
                clause_start = clause_breaks[-1] if clause_breaks else 0
                local_pos = stxt.rfind(lead_frag, clause_start) if lead_frag else -1
                if local_pos < 0:
                    local_pos = stxt.rfind(",", clause_start)
                if local_pos < 0:
                    local_pos = 0
                t_line, t_col = _sent_loc(sent, local_pos)
                triads.append((t_line, t_col, tri))
        if len(triads) >= 2:
            t_line, t_col, t_snip = triads[0]
            _emit(
                rule,
                eff_w,
                snippet=t_snip,
                line=t_line,
                col=t_col,
                label=f"Soft-AI Gen-4 — Lặp khuôn liệt kê 3 cụm song song cuối câu ({len(triads)} câu)",
            )

    if "g4_no_anchor" in active_by_matcher and total_words > 60 and raw_density < 1.5:
        rule, eff_w = active_by_matcher["g4_no_anchor"]
        _emit(
            rule,
            eff_w,
            snippet=f"{total_words} từ, {anchor_count} mốc cụ thể ({anchor_density:.2f}/100 từ)",
            line=1,
            col=1,
            label=f"Soft-AI Gen-4 — Bài dài {total_words} từ thiếu mốc cụ thể (anchor_density={anchor_density:.2f}/100 từ < 1.5)",
        )

    if "g4_broetry_layout" in active_by_matcher and float(vp.get("one_sentence_paragraph_share") or 0.0) < 0.45:
        rule, eff_w = active_by_matcher["g4_broetry_layout"]
        norm_text = text.replace("\r\n", "\n")
        cur_line = 1
        cur_len = 0
        cur_first_line = 1
        cur_samples: list[str] = []
        cur_run_texts: list[str] = []
        best_len = 0
        best_first_line = 1
        best_samples: list[str] = []
        best_run_texts: list[str] = []
        block_lines: list[str] = []
        block_start_line = 1
        _broetry_list_re = re.compile(
            r"^(?:\d{1,2}[\.\):/]|[-•*+–—]|->|→|👉|✅|✔|📌|"
            r"(?:thẻ|slide|card|bước|phần|mục|điểm|ngày|tuần|tháng)\s+\d+)\s",
            re.I,
        )

        def _flush_block() -> None:
            nonlocal cur_len, cur_first_line, cur_samples, cur_run_texts, best_len, best_first_line, best_samples, best_run_texts
            if not block_lines:
                return
            is_single_line = len(block_lines) == 1
            btxt = block_lines[0].strip() if is_single_line else ""
            if is_single_line and btxt and not btxt.startswith("#"):
                is_list_item = bool(_broetry_list_re.match(btxt))
                bwc = len(WORD_RE.findall(btxt))
                sent_breaks = len(re.findall(r"[.!?…]+(?:\s+|$)", btxt))
                if (not is_list_item) and sent_breaks <= 1 and (4 <= bwc <= 18):
                    if cur_len == 0:
                        cur_first_line = block_start_line
                        cur_samples = []
                        cur_run_texts = []
                    cur_len += 1
                    cur_run_texts.append(btxt)
                    if len(cur_samples) < 3:
                        cur_samples.append(btxt[:32])
                    if cur_len > best_len:
                        best_len = cur_len
                        best_first_line = cur_first_line
                        best_samples = list(cur_samples)
                        best_run_texts = list(cur_run_texts)
                    return
            cur_len = 0
            cur_samples = []
            cur_run_texts = []

        for raw_ln in norm_text.split("\n"):
            if raw_ln.strip():
                if not block_lines:
                    block_start_line = cur_line
                block_lines.append(raw_ln)
            else:
                _flush_block()
                block_lines = []
            cur_line += 1
        _flush_block()

        if best_len >= 5:
            _emit(
                rule,
                eff_w,
                snippet=" / ".join(best_samples),
                line=best_first_line,
                col=1,
                label=f"Soft-AI Gen-4 — Bố cục cắt dòng kiểu LinkedIn Broetry ({best_len} đoạn liên tiếp, mỗi đoạn 1 câu ngắn 4–18 từ)",
            )

    return findings, stats


def _compute_human_counterweight(
    text: str,
    rules_data: dict[str, Any],
    genre_cfg: dict[str, Any],
    lang: str,
) -> tuple[int, list[str]]:
    """Điểm thưởng cho tín hiệu giọng người thật (giá trị âm để trừ vào slop thô, tối đa -18)."""
    bonus = 0
    signals: list[str] = []
    low = text.lower()

    nums = NUMBER_UNIT_RE.findall(text)
    times = TIME_DATE_RE.findall(text)
    if nums or times:
        pts = min(8, (len(nums) + len(times)) * 2)
        bonus += pts
        signals.append(f"có {len(nums) + len(times)} số liệu/mốc thời gian cụ thể (-{pts})")

    quotes = QUOTE_RE.findall(text)
    if quotes:
        pts = min(4, len(quotes) * 2)
        bonus += pts
        signals.append(f"có trích dẫn trực tiếp (-{pts})")

    if lang == "vi" and genre_cfg.get("human_particle_bonus"):
        particles = rules_data.get("human_signals", {}).get("vi_final_particles", [])
        if particles:
            pkey = tuple(particles)
            prx = _PARTICLE_RX_CACHE.get(pkey)
            if prx is None:
                prx = re.compile(r"\b(?:" + "|".join(re.escape(p) for p in particles) + r")\b", re.UNICODE)
                _PARTICLE_RX_CACHE[pkey] = prx
            hit_p = list(dict.fromkeys(prx.findall(low)))
            if hit_p:
                pts = min(4, len(hit_p))
                bonus += pts
                signals.append(f"tiểu từ tự nhiên ({', '.join(hit_p[:4])}) (-{pts})")

        redups = rules_data.get("human_signals", {}).get("vi_reduplicatives", [])
        hit_r = [r for r in redups if r in low]
        if hit_r:
            pts = min(4, len(hit_r) * 2)
            bonus += pts
            signals.append(f"từ láy tiếng Việt ({', '.join(hit_r[:3])}) (-{pts})")

    return min(18, bonus), signals


def _infer_platform(findings: list[dict[str, Any]], rules_data: dict[str, Any]) -> dict[str, Any]:
    rule_ids = {f["rule_id"] for f in findings}
    scored: list[tuple[int, str, str, list[str]]] = []
    for code, info in rules_data.get("platform_signatures", {}).items():
        matched = [sig for sig in info.get("signals", []) if sig in rule_ids]
        if matched:
            scored.append((len(matched), code, info["name"], matched))
    scored.sort(reverse=True)
    if not scored:
        return {
            "leaning": None,
            "confidence": "none",
            "matched_signals": [],
            "disclaimer": "Không đủ căn cứ để đoán xu hướng kiểu nền tảng; đây chỉ là thống kê thói quen viết, không chứng minh tác giả.",
        }
    top_cnt, top_code, top_name, top_matched = scored[0]
    has_hard_tech = any(s.startswith(("H3_", "H6_")) for s in top_matched)
    if has_hard_tech and top_cnt >= 2:
        conf = "cao"
    elif top_cnt >= 3:
        conf = "vừa"
    else:
        conf = "thấp"
    return {
        "leaning": top_code,
        "name": top_name,
        "confidence": conf,
        "matched_signals": top_matched,
        "alternatives": [{"code": c, "name": n, "hits": cnt} for cnt, c, n, _ in scored[1:3]],
        "disclaimer": "Đây là ước lượng theo thói quen trình bày và cú pháp, không phải bằng chứng chứng minh công cụ hay người viết; không dùng để buộc tội.",
    }


_NARRATIVE_STOPWORDS = frozenset({
    "và", "là", "của", "các", "những", "một", "được", "đã", "đang", "sẽ", "với", "cho",
    "từ", "đến", "về", "tại", "ở", "trong", "khi", "thì", "nhưng", "nên", "mà", "còn",
    "này", "đó", "kia", "có", "không", "rất", "quá", "cũng", "vẫn", "như", "để", "hay",
    "người", "việc", "nhiều", "hơn", "nhất", "phải", "nếu", "mình", "bạn", "chúng", "anh",
})


def _mask_quoted_text(text: str) -> str:
    """Thay thế nội dung bên trong dấu ngoặc kép trích dẫn bằng khoảng trắng cùng độ dài để giữ nguyên line/col."""
    def _blank(m: re.Match[str]) -> str:
        s = m.group(0)
        return "".join("\n" if ch == "\n" else " " for ch in s)
    masked = re.sub(r"“[^”\n]{2,180}”", _blank, text)
    masked = re.sub(r'"[^"\n]{2,180}"', _blank, masked)
    return masked


def _analyze_dialect(
    text: str,
    dialect: str | None,
    allowlist: set[str],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Kiểm định nhất quán phương ngữ 3 miền VN (DIALECT_MIX_CLASH & DIALECT_CARICATURE_OVERLOAD)."""
    if not dialect:
        return [], {"dialect": None, "clash_count": 0, "caricature_flags": 0}
    d_key = dialect.strip().lower()
    d_all = load_dialects().get("dialects", {})
    if d_key not in d_all:
        raise ValueError(f"Phương ngữ không hợp lệ: {dialect!r}. Chọn một trong: {', '.join(d_all.keys())}")
    d_cfg = d_all[d_key]
    masked = _mask_quoted_text(text)
    findings: list[dict[str, Any]] = []

    # Tính các vùng bảo vệ (protected spans) từ cụm dài trong allowlist (vd "nói thiệt là" bảo vệ "nói thiệt")
    protected_spans: list[tuple[int, int]] = []
    if allowlist:
        masked_low = masked.lower()
        for phrase in allowlist:
            if len(phrase) >= 3 and phrase in masked_low:
                prx = _compile_cached(rf"(?<!\w){re.escape(phrase)}(?!\w)", FLAGS_IU)
                for pm in prx.finditer(masked):
                    protected_spans.append((pm.start(), pm.end()))

    def _in_protected_span(s: int, e: int) -> bool:
        return any(ps <= s and e <= pe for ps, pe in protected_spans)

    # 1. DIALECT_MIX_CLASH: phát hiện trộn tiểu từ/khẩu ngữ đối lập với miền đã chọn
    clash_hits: list[str] = []
    for marker in d_cfg.get("forbidden_clash_markers", []):
        ml = marker.lower().strip()
        if not ml or ml in allowlist:
            continue
        rx = _compile_cached(rf"(?<!\w){re.escape(ml)}(?!\w)", FLAGS_IU)
        for m in rx.finditer(masked):
            if _in_protected_span(m.start(), m.end()):
                continue
            line, col = line_col_from_offset(text, m.start())
            clash_hits.append(ml)
            if len(clash_hits) <= 5:
                findings.append({
                    "rule_id": "DIALECT_MIX_CLASH",
                    "code": "DIA1",
                    "dimension": "lexical",
                    "severity": "warn",
                    "weight": 7,
                    "label": f"Lệch/trộn phương ngữ '{m.group(0)}' trong văn bản giọng {d_cfg['name']}",
                    "snippet": m.group(0),
                    "line": line,
                    "col": col,
                    "suggestion": f"Đổi sang khẩu khí tự nhiên của '{d_key}' (gợi ý: {', '.join(d_cfg.get('final_particles', [])[:4]) or 'phổ thông chuẩn'}) hoặc đưa vào protect_list nếu cố ý.",
                })

    # 2. DIALECT_CARICATURE_OVERLOAD: chặn giả giọng địa phương lố hoặc nhồi dày đặc quá tự nhiên
    caricature_flags = 0
    for cm in d_cfg.get("caricature_heavy_markers", []):
        cl = cm.lower().strip()
        if not cl or cl in allowlist:
            continue
        rx = _compile_cached(rf"(?<!\w){re.escape(cl)}(?!\w)", FLAGS_IU)
        m = rx.search(masked)
        if m:
            caricature_flags += 1
            line, col = line_col_from_offset(text, m.start())
            findings.append({
                "rule_id": "DIALECT_CARICATURE_OVERLOAD",
                "code": "DIA2",
                "dimension": "lexical",
                "severity": "warn",
                "weight": 6,
                "label": f"Giả giọng địa phương quá đà ('{m.group(0)}') làm bài mất tự nhiên",
                "snippet": m.group(0),
                "line": line,
                "col": col,
                "suggestion": "Giữ ~90% từ vựng phổ thông dễ đọc toàn quốc, chỉ điểm xuyết 1–2 tiểu từ bản sắc đúng điểm rơi.",
            })

    distinctive = [x.lower().strip() for x in d_cfg.get("distinctive_markers", []) if x.strip()]
    if distinctive and caricature_flags == 0:
        dist_rx = _compile_cached(
            r"(?<!\w)(?:" + "|".join(re.escape(x) for x in distinctive) + r")(?!\w)",
            FLAGS_IU,
        )
        for p in split_paragraphs(masked):
            hits_p = dist_rx.findall(p["text"])
            if len(hits_p) >= 4 and p["word_count"] <= 40:
                caricature_flags += 1
                findings.append({
                    "rule_id": "DIALECT_CARICATURE_OVERLOAD",
                    "code": "DIA2",
                    "dimension": "lexical",
                    "severity": "warn",
                    "weight": 6,
                    "label": f"Nhồi quá dày {len(hits_p)} từ vùng miền trong 1 đoạn ngắn ({p['word_count']} từ)",
                    "snippet": ", ".join(hits_p[:5]),
                    "line": p["line"],
                    "col": 1,
                    "suggestion": "Tiết chế xuống 1–2 tiểu từ vùng miền/đoạn để nghe như người bản xứ nói thật chứ không diễn giọng.",
                })
                break

    return findings, {
        "dialect": d_key,
        "dialect_name": d_cfg["name"],
        "clash_count": len(clash_hits),
        "caricature_flags": caricature_flags,
    }


def _check_narrative_loop(sentences: list[dict[str, Any]], total_words: int) -> dict[str, Any]:
    """Đo độ khóa vòng mở–kết (Narrative Loop Closure) cho bài trung/dài (>= 140 từ)."""
    if total_words < 140 or len(sentences) < 5:
        return {"narrative_loop_applicable": False, "narrative_loop_closed": None, "loop_shared_terms": []}
    open_words = {
        w.lower()
        for s in sentences[:2]
        for w in s.get("words", [])
        if len(w) >= 3 and w.lower() not in _NARRATIVE_STOPWORDS and not w.isdigit()
    }
    close_words = {
        w.lower()
        for s in sentences[-2:]
        for w in s.get("words", [])
        if len(w) >= 3 and w.lower() not in _NARRATIVE_STOPWORDS and not w.isdigit()
    }
    shared = sorted(open_words & close_words)
    return {
        "narrative_loop_applicable": True,
        "narrative_loop_closed": len(shared) >= 1,
        "loop_shared_terms": shared[:6],
    }


def analyze_text(
    text: str,
    *,
    label: str = "<văn bản>",
    genre: str = "general",
    rules_data: dict[str, Any] | None = None,
    user_config: dict[str, Any] | None = None,
    voice_profile: dict[str, Any] | None = None,
    persona_profile: dict[str, Any] | None = None,
    dialect: str | None = None,
    target_archetype: str | None = None,
    include_custom_tells: bool = True,
    raw_html: str | None = None,
    fail_above: int = 40,
    recent_texts: list[str] | None = None,
    brief: dict[str, Any] | None = None,
    channel: str | None = None,
) -> dict[str, Any]:
    rules = rules_data or load_rules()
    cfg = user_config or {}
    vp = dict(voice_profile or {})
    persona = persona_mod.normalize_persona(persona_profile) if persona_profile else None

    if persona:
        vm = persona.get("voice_metrics", {})
        if "max_emoji_total" not in vp and "max_emoji_total" in vm:
            vp["max_emoji_total"] = vm["max_emoji_total"]
        if "min_cv_cadence" not in vp and "min_cv_cadence" in vm:
            vp["min_cv_cadence"] = vm["min_cv_cadence"]

    eff_dialect = dialect or (persona.get("dialect") if persona else None) or vp.get("dialect")

    if genre not in rules["genres"]:
        raise ValueError(f"Thể loại không hợp lệ: {genre!r}. Chọn một trong: {', '.join(rules['genres'])}")

    if len(text) > MAX_TEXT_CHARS:
        raise ValueError(f"Văn bản vượt giới hạn an toàn {MAX_TEXT_CHARS:,} ký tự ({len(text):,}). Hãy chia nhỏ trước khi kiểm định.")
    normalized = unicodedata.normalize("NFC", text).replace("\r\n", "\n").replace("\r", "\n")
    # Có chủ đích: `analysis_text` (đã bóc thẻ màu Zalo) chỉ dùng cho thống kê từ/đoạn/câu/ngôn ngữ;
    # các luật regex, cadence, redundancy và formatting chạy trên `normalized` để line/col khớp văn bản gốc người dùng.
    analysis_text = ZALO_COLOR_TAG_RE.sub("", normalized)
    genre_cfg = dict(rules["genres"][genre])
    if genre == "social":
        eff_arch = (target_archetype or "").strip().upper()
        if eff_arch in {"AR-14", "AR-04"}:
            genre_cfg["max_words_per_paragraph"] = max(int(genre_cfg.get("max_words_per_paragraph", 45)), 72)
        if persona:
            p_max_para = int(persona.get("voice_metrics", {}).get("max_para_words") or 0)
            if p_max_para > 45:
                genre_cfg["max_words_per_paragraph"] = max(int(genre_cfg.get("max_words_per_paragraph", 45)), min(p_max_para, 120))
        vp_max_para = int(vp.get("max_para_words") or 0)
        if vp_max_para > 45:
            genre_cfg["max_words_per_paragraph"] = max(int(genre_cfg.get("max_words_per_paragraph", 45)), min(vp_max_para, 120))
    lang = "en" if genre == "english" else detect_language(analysis_text)
    words = WORD_RE.findall(analysis_text)
    paragraphs = split_paragraphs(analysis_text)
    sentences = split_sentences(analysis_text)

    allowlist = {unicodedata.normalize("NFC", w).lower() for w in cfg.get("allowlist", [])} | {
        unicodedata.normalize("NFC", w).lower() for w in vp.get("allowlist", [])
    }
    if persona:
        allowlist |= {unicodedata.normalize("NFC", w).lower() for w in persona.get("protect_list", []) if w.strip()}
        allowlist |= {unicodedata.normalize("NFC", w).lower() for w in persona.get("signature_phrases", []) if w.strip()}

    disabled = set(cfg.get("disable_rules", []))
    extra_rules: list[dict[str, Any]] = list(cfg.get("custom_rules", []))
    if include_custom_tells:
        extra_rules.extend(persona_mod.load_custom_tells())
    if persona and persona.get("never_say"):
        for idx_ns, phrase in enumerate(persona["never_say"], 1):
            p_clean = phrase.strip()
            if not p_clean:
                continue
            extra_rules.append({
                "id": f"PERSONA_NEVER_SAY_{idx_ns}",
                "code": "PER1",
                "dimension": "lexical",
                "severity": "warn",
                "weight": 8,
                "lang": "any",
                "label": f"Vi phạm từ cấm cá nhân (never_say của '{persona['slug']}'): '{p_clean}'",
                "pattern": rf"(?<!\w){re.escape(p_clean)}(?!\w)",
                "suggestion": f"Xóa bỏ '{p_clean}' theo hồ sơ persona '{persona['slug']}' và đổi sang cách nói đời thường của chính tác giả.",
            })

    if not normalized.strip():
        return {
            "version": VERSION,
            "label": label,
            "genre": genre,
            "dialect": eff_dialect,
            "persona_slug": persona["slug"] if persona else None,
            "language": lang,
            "slop_score": 0,
            "humanity_score": 100,
            "band": "Trống",
            "passed": True,
            "fail_above": fail_above,
            "hard_errors": 0,
            "total_findings": 0,
            "dimensions": {d: 0 for d in ("artifacts", "lexical", "syntax", "cadence", "redundancy", "formatting", "discourse", "human_counterweight")},
            "findings": [],
            "skipped_rules": [],
            "human_signals": [],
            "metrics": {"total_words": 0, "sentence_count": 0, "paragraph_count": 0, "anchor_count": 0, "anchor_density": 0.0},
            "platform_hint": _infer_platform([], rules),
        }

    findings: list[dict[str, Any]] = []
    skipped_rules: list[dict[str, str]] = []
    findings.extend(_match_regex_rules(normalized, rules, genre, lang, allowlist, disabled, extra_rules, skipped_rules))

    dialect_stats: dict[str, Any] = {"dialect": eff_dialect, "clash_count": 0, "caricature_flags": 0}
    if eff_dialect and lang == "vi":
        dia_findings, dialect_stats = _analyze_dialect(normalized, eff_dialect, allowlist)
        findings.extend(dia_findings)

    cad_findings, cad_stats = _analyze_cadence(normalized, paragraphs, sentences, genre_cfg, vp, lang)
    findings.extend(cad_findings)

    red_findings, red_stats = _analyze_redundancy(normalized, words, genre_cfg)
    findings.extend(red_findings)

    fmt_findings, fmt_stats = _analyze_formatting(normalized, genre_cfg, vp, lang)
    findings.extend(fmt_findings)

    g4_findings, g4_stats = _analyze_g4_soft_slop(
        analysis_text,
        sentences,
        len(words),
        rules,
        genre,
        lang,
        allowlist,
        disabled,
        voice_profile=vp,
        existing_findings=findings,
    )
    findings.extend(g4_findings)
    findings.extend(human_voice_mod.scan(
        analysis_text, sentences, genre=genre, lang=lang, allowlist=allowlist, disabled=disabled,
        recent_texts=recent_texts, brief=brief,
    ))

    # Kiểm tra mở bài 3 giây cho social/sales/micro_social
    if genre_cfg.get("check_hook_3s") and paragraphs:
        first_two = "\n".join(p["text"] for p in paragraphs[:2])
        if HOOK_BAD_RE.search(first_two):
            findings.append({
                "rule_id": "GATE_WEAK_HOOK_3S",
                "code": "G3-HOOK",
                "dimension": "lexical",
                "severity": "warn",
                "weight": 8,
                "label": "Mở bài 3 giây yếu (dọn họng / chào sáo ở 2 dòng đầu)",
                "snippet": paragraphs[0]["text"][:90],
                "line": paragraphs[0]["line"],
                "col": 1,
                "suggestion": "Cắt câu chào/dọn đường; mở thẳng bằng nghịch lý, con số thật hoặc nỗi đau cụ thể.",
            })

    # Kiểm tra kỹ thuật HTML nếu có raw_html
    html_checks: dict[str, Any] = {}
    if raw_html is not None:
        has_lang_vi = bool(re.search(r'<html[^>]+lang=["\']vi', raw_html, re.IGNORECASE))
        has_purple_grad = bool(re.search(r"linear-gradient\([^)]*(?:#6366f1|#7c3aed|#8b5cf6|purple|violet)", raw_html, re.IGNORECASE))
        html_checks = {"has_lang_vi": has_lang_vi, "has_purple_gradient": has_purple_grad}
        if has_purple_grad:
            findings.append({
                "rule_id": "HTML_PURPLE_GRADIENT",
                "code": "VIS1",
                "dimension": "formatting",
                "severity": "warn",
                "weight": 5,
                "label": "Phát hiện gradient tím khuôn AI trong HTML/CSS",
                "snippet": "linear-gradient(...purple/indigo...)",
                "line": 1,
                "col": 1,
                "suggestion": "Dùng bảng màu có chủ đích, nền sáng sạch hoặc tối rõ tương phản, bỏ gradient tím mặc định.",
            })

    # Chấm cả bài: giống bài AI thì chặn; rõ giọng người thì lỗi hình thức chỉ còn để tham khảo
    likeness = ai_likeness_mod.apply(analysis_text, findings, genre=genre, lang=lang, disabled=disabled)


    # Ngoại lệ HV1 chỉ xét sau HV21; không miễn HV2/HV3/HV21 dù ở cuối bài.
    teasers = [f for f in findings if f.get("code") == "HV1"]
    if len(words) > 800 and len(teasers) == 1 and not any(f.get("code") in {"HV2", "HV3", "HV21"} for f in findings):
        teasers[0].update(severity="warn", weight=0, blocks_publish=False, gate_warning_only=True)
    # Tổng hợp điểm theo các chiều đo (gồm chiều discourse cho Tropes 2026)
    dim_raw: dict[str, int] = {
        "artifacts": 0,
        "lexical": 0,
        "syntax": 0,
        "cadence": 0,
        "redundancy": 0,
        "formatting": 0,
        "discourse": 0,
    }
    for f in findings:
        d = f["dimension"]
        if d in dim_raw:
            dim_raw[d] += int(f.get("weight", 5))
        else:
            dim_raw[d] = int(f.get("weight", 5))

    human_bonus, human_signals = _compute_human_counterweight(normalized, rules, genre_cfg, lang)
    total_raw = sum(dim_raw.values())
    word_count = max(1, len(words))

    # Chuẩn hóa mật độ về khung 300 từ — giữ sàn 0.65 để bài dài 800-1500 từ không pha loãng lỗi slop
    scale = max(0.65, min(1.5, 300.0 / max(100.0, float(word_count))))
    raw_scaled = round(total_raw * scale)
    # Tín hiệu người thật bù tối đa 35% điểm slop (làm tròn xuống để không bao giờ vượt 35%)
    effective_bonus = min(human_bonus, math.floor(raw_scaled * 0.35)) if raw_scaled > 0 else 0
    scaled_score = raw_scaled - effective_bonus
    slop_score = max(0, min(100, int(scaled_score)))
    humanity_score = 100 - slop_score

    if slop_score <= 20:
        band = "Tự nhiên"
    elif slop_score <= 45:
        band = "Có vài dấu vết"
    elif slop_score <= 70:
        band = "Giọng máy rõ"
    else:
        band = "Nặng mùi máy"

    hard_errors = sum(1 for f in findings if f["severity"] == "error")
    passed = (slop_score <= fail_above) and (hard_errors == 0)

    # Sắp xếp findings: error -> warn -> info, rồi theo dòng
    sev_order = {"error": 0, "warn": 1, "info": 2}
    findings.sort(key=lambda f: (sev_order.get(f["severity"], 9), f["line"], f["col"]))

    wpm = 155.0 if lang == "vi" else 145.0
    spoken_seconds = round((len(words) / wpm) * 60.0, 1) if words else 0.0
    loop_stats = _check_narrative_loop(sentences, len(words))
    metrics = {
        "total_words": len(words),
        "paragraph_count": len(paragraphs),
        "estimated_spoken_seconds": spoken_seconds,
        **cad_stats,
        **red_stats,
        **fmt_stats,
        **g4_stats,
        **dialect_stats,
        **loop_stats,
        **html_checks,
    }
    dimensions = {**dim_raw, "human_counterweight": -effective_bonus}
    score_breakdown = {
        "raw_score": total_raw,
        "scale": round(scale, 3),
        "scaled_score": raw_scaled,
        "human_bonus_raw": human_bonus,
        "human_bonus_applied": effective_bonus,
        "final_score": slop_score,
    }

    return {
        "version": VERSION,
        "label": label,
        "genre": genre,
        "dialect": eff_dialect,
        "persona_slug": persona["slug"] if persona else None,
        "language": lang,
        "slop_score": slop_score,
        "humanity_score": humanity_score,
        "band": band,
        "passed": passed,
        "fail_above": fail_above,
        "hard_errors": hard_errors,
        "total_findings": len(findings),
        "dimensions": dimensions,
        "score_breakdown": score_breakdown,
        "findings": findings,
        # Cảnh báo cho người đọc lại: không cộng vào điểm, không làm trượt cổng.
        "advisories": short_form_mod.advisories(normalized, channel=channel, brief=brief),
        "char_count": len(ZALO_COLOR_TAG_RE.sub("", normalized).strip()),
        "skipped_rules": skipped_rules,
        "human_signals": human_signals,
        "metrics": metrics,
        "ai_likeness": likeness,
        "platform_hint": _infer_platform(findings, rules),
    }


def check_persona_alignment(
    text: str,
    persona_profile: dict[str, Any],
    *,
    genre: str = "social",
    include_custom_tells: bool = True,
    precomputed_report: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Blind Voice Check: đối chiếu văn bản với hồ sơ Living Persona trên 5 tiêu chí bản sắc."""
    persona = persona_mod.normalize_persona(persona_profile)
    rep = precomputed_report or analyze_text(
        text, genre=genre, persona_profile=persona, include_custom_tells=include_custom_tells
    )
    low = unicodedata.normalize("NFC", text).lower()

    never_hits = [f for f in rep["findings"] if f["rule_id"].startswith("PERSONA_NEVER_SAY_")]
    dialect_clashes = [f for f in rep["findings"] if f["rule_id"] in {"DIALECT_MIX_CLASH", "DIALECT_CARICATURE_OVERLOAD"}]
    protected_used = [p for p in persona.get("protect_list", []) if p.lower() in low]

    p_self = persona["pronouns"]["self"].lower()
    p_aud = persona["pronouns"]["audience"].lower()
    has_self = bool(p_self and re.search(rf"(?<!\w){re.escape(p_self)}(?!\w)", low))
    has_aud = bool(p_aud and re.search(rf"(?<!\w){re.escape(p_aud)}(?!\w)", low))
    pronoun_ok = has_self or has_aud or (rep["metrics"].get("total_words", 0) <= 28)

    emoji_cnt = rep["metrics"].get("emoji_count", 0)
    emoji_ok = emoji_cnt <= persona["emoji_budget"]

    # Kiểm có gắn chi tiết cụ thể / Story & Proof Bank
    has_concrete = _has_concrete_anchor(text)
    proof_matches: list[str] = []
    for sp in persona.get("story_proof_bank", []):
        tokens = [w.lower() for w in WORD_RE.findall(sp.get("fact", "")) if len(w) >= 4 and w.lower() not in _NARRATIVE_STOPWORDS]
        if tokens and sum(1 for tk in set(tokens) if tk in low) >= 2:
            proof_matches.append(sp["id"])

    score = 100
    gaps: list[str] = []
    if never_hits:
        score -= min(40, len(never_hits) * 20)
        gaps.append(f"Dính {len(never_hits)} từ cấm never_say: {', '.join(h['snippet'] for h in never_hits[:3])}.")
    if dialect_clashes:
        score -= min(30, len(dialect_clashes) * 15)
        gaps.append(f"Lệch/trộn phương ngữ ({persona['dialect']}): {', '.join(h['snippet'] for h in dialect_clashes[:3])}.")
    if not pronoun_ok:
        score -= 10
        gaps.append(f"Chưa thấy cặp xưng hô đã khóa ({persona['pronouns']['self']}/{persona['pronouns']['audience']}).")
    if not emoji_ok:
        score -= 10
        gaps.append(f"Vượt ngân sách emoji của persona ({emoji_cnt} > {persona['emoji_budget']}).")
    if not has_concrete and not proof_matches and rep["metrics"].get("total_words", 0) > 35:
        score -= 10
        gaps.append("Chưa thấy số liệu/mốc giờ hoặc chi tiết rút từ Story & Proof Bank.")

    score = max(0, min(100, score))
    return {
        "schema_version": VERSION,
        "persona_slug": persona["slug"],
        "dialect": persona["dialect"],
        "persona_fit_score": score,
        "passed": (len(never_hits) == 0 and len(dialect_clashes) == 0 and score >= 75),
        "checks": {
            "never_say_violations": [h["snippet"] for h in never_hits],
            "dialect_issues": [h["label"] for h in dialect_clashes],
            "pronouns_matched": pronoun_ok,
            "emoji_within_budget": emoji_ok,
            "protected_phrases_used": protected_used,
            "story_proof_ids_matched": proof_matches,
        },
        "gaps": gaps,
        "slop_score": rep["slop_score"],
    }


def run_publish_gate(
    text: str,
    *,
    label: str = "<văn bản>",
    genre: str = "social",
    raw_html: str | None = None,
    rules_data: dict[str, Any] | None = None,
    user_config: dict[str, Any] | None = None,
    voice_profile: dict[str, Any] | None = None,
    persona_profile: dict[str, Any] | None = None,
    dialect: str | None = None,
    include_custom_tells: bool = True,
    target_archetype: str | None = None,
    corpus_label: str | None = None,
    humanness_model: str | bool | None = None,
    recent_texts: list[str] | None = None,
    brief: dict[str, Any] | None = None,
    channel: str | None = None,
) -> dict[str, Any]:
    """Chạy 5 Cổng Xuất Bản + kiểm tra 3 Vùng Đỏ + tùy chọn Living Persona, Phương ngữ 3 miền & Archetype.

    Khi truyền `corpus_label` và/hoặc `humanness_model` (True = mô hình mặc định, hoặc đường dẫn tệp),
    thêm Cổng 6 "Văn phong người thật" (độ khớp corpus, rủi ro chép nguyên văn, p_human).
    """
    rules = rules_data or load_rules()
    normalized = unicodedata.normalize("NFC", text).replace("\r\n", "\n").replace("\r", "\n")
    fail_threshold = 25 if genre in {"social", "micro_social", "sales", "script", "visual_text"} else 35
    report = analyze_text(
        normalized,
        label=label,
        genre=genre,
        rules_data=rules,
        user_config=user_config,
        voice_profile=voice_profile,
        persona_profile=persona_profile,
        dialect=dialect,
        target_archetype=target_archetype,
        include_custom_tells=include_custom_tells,
        raw_html=raw_html,
        fail_above=fail_threshold,
        recent_texts=recent_texts,
        brief=brief,
        channel=channel,
    )
    findings = report["findings"]
    paragraphs = split_paragraphs(normalized)

    # P0 Guard: Chặn tuyệt đối văn bản rỗng / chỉ có khoảng trắng / chỉ có thẻ định dạng rỗng trên MỌI 10 thể loại
    visible_text = ZALO_COLOR_TAG_RE.sub("", normalized).strip()
    visible_words = WORD_RE.findall(visible_text)
    if not visible_words:
        empty_verdict = "EMPTY_CONTENT (THIẾU NỘI DUNG — CẤM XUẤT BẢN)"
        empty_out: dict[str, Any] = {
            "label": label,
            "genre": genre,
            "dialect": report.get("dialect"),
            "persona_slug": report.get("persona_slug"),
            "passed": False,
            "verdict": empty_verdict,
            "slop_score": report["slop_score"],
            "humanity_score": 0,
            "estimated_spoken_seconds": 0.0,
            "gates": [
                {"gate": 1, "name": "Nguyên liệu thật", "passed": False, "detail": "Văn bản rỗng hoặc không có nội dung chữ hiển thị."},
                {"gate": 2, "name": "Bộ lọc slop 7 chiều", "passed": False, "detail": "Không có nội dung hợp lệ để chấm điểm xuất bản."},
                {"gate": 3, "name": "Mở bài 3 giây & Dừng mắt", "passed": False, "detail": "Thiếu câu mở đầu hiển thị."},
                {"gate": 4, "name": "Kỹ thuật, định dạng kênh & 3 Vùng Đỏ", "passed": False, "detail": "Thiếu nội dung hợp lệ để kiểm tra định dạng."},
                {"gate": 5, "name": "Phán quyết xuất bản", "passed": False, "detail": empty_verdict},
            ],
            "report": report,
            "needs_human_read": [],
            "advisories": [],
            "char_count": 0,
        }
        if corpus_label or humanness_model:
            empty_out["gates"].append(
                {"gate": 6, "name": "Văn phong người thật", "passed": False, "detail": "Không có nội dung để đối chiếu văn phong."}
            )
        return empty_out

    # Cổng 1: Nguyên liệu thật (hỗ trợ cả chữ số lẫn số từ & mốc đời thật tiếng Việt)
    h1_hits = [f for f in findings if f["rule_id"] == "H1_PLACEHOLDER"]
    total_w = report["metrics"].get("total_words", 0)
    has_concrete = _has_concrete_anchor(normalized) or bool(
        (EN_CONCRETE_RE if report["language"] == "en" else VI_COUNTED_RE).search(normalized)
    )
    short_visual_ok = (genre == "visual_text" and 4 <= total_w <= 60)
    micro_social_ok = (
        (genre == "micro_social" and 4 <= total_w <= 45)
        or (genre == "social" and (target_archetype or "").upper() == "AR-12" and 4 <= total_w <= 32)
    )
    gate1_ok = (len(h1_hits) == 0) and (has_concrete or short_visual_ok or micro_social_ok or genre in {"administrative", "academic"})
    gate1_reason = (
        "Đủ nguyên liệu thật / độ nén sắc và không còn chỗ trống [Tên...]."
        if gate1_ok
        else ("Còn chỗ trống chưa điền (H1)." if h1_hits else "Thiếu số liệu/mốc thời gian/chi tiết thật — cần bổ sung nguyên liệu thật hoặc đánh dấu [cần bổ sung: ...].")
    )

    # Cổng 2: Bộ lọc slop 7 chiều
    slop_hard = [f for f in findings if f["severity"] == "error"]
    warn_count = sum(1 for f in findings if f["severity"] == "warn" and not f.get("gate_warning_only"))
    many_warns = genre in {"social", "micro_social", "sales", "script"} and warn_count >= 5
    # Chế độ corpus (docs/decisions/2026-12-15-gate2-corpus-mode.md): "≥ 5 cảnh báo" làm trượt 45,1% bài người thật
    # (AI 18,6%) nên không còn là tiêu chí trượt; vẫn giữ lỗi cứng & trần SlopScore, Cổng 6 đo văn phong.
    too_many_warns = many_warns and not corpus_label
    ai_sounding = human_voice_mod.blocking_findings(findings)
    gate2_ok = (len(slop_hard) == 0) and (report["slop_score"] <= fail_threshold) and (not too_many_warns) and (not ai_sounding)
    gate2_reason = (
        f"SlopScore {report['slop_score']}/100 (≤ {fail_threshold}), 0 lỗi cứng."
        + (
            f" Chế độ corpus: {warn_count} cảnh báo chỉ để tham khảo, không làm trượt (văn phong do Cổng 6 đo)."
            if many_warns and corpus_label
            else ""
        )
        if gate2_ok
        else (
            f"Còn dồn {warn_count} cảnh báo cần gọt (SlopScore {report['slop_score']}/100, {len(slop_hard)} lỗi cứng)."
            if too_many_warns and len(slop_hard) == 0 and report["slop_score"] <= fail_threshold
            else f"SlopScore {report['slop_score']}/100 (> {fail_threshold}) hoặc còn {len(slop_hard)} lỗi cứng."
        )
    )

    if ai_sounding:
        gate2_reason = f"Có {len(ai_sounding)} chỗ đọc là biết AI, phải viết lại: " + "; ".join(
            f"dòng {f['line']} {f['snippet'][:60]!r} ({f['code']})" for f in ai_sounding[:4]
        )

    # Cổng 3: Mở bài 3 giây / Nhịp nói / Tiêu đề ảnh (chỉ xét vùng mở đầu: dòng 1-2 hoặc đoạn 1)
    first_para_end_line = (
        paragraphs[0]["line"] + paragraphs[0]["text"].count("\n")
        if paragraphs else 2
    )
    opening_max_line = max(2, first_para_end_line)
    hook_hits = [
        f for f in findings
        if f["rule_id"] in {
            "GATE_WEAK_HOOK_3S", "SCR_OPEN_CLICHE", "A7_RHETORICAL_TITLE_HOOK", "A7_CLICKBAIT_EMPTY_HOOK",
            "LEX_IMAGINE_OPENER", "FMT_HEADING_ALLCAPS_SOCIAL",
            "G3_FAKE_NOSTALGIA_OPENER", "G3_PHANTOM_CROWD_OPENER", "G3_VAGUE_PLURAL_OPENER", "G3_SAFE_DIARY_OPENER",
            "G4_SECTOR_OPENER", "G4_ABSTRACT_OPENER", "G4_SCENE_CLICHE",
        }
        and not f.get("relaxed")
        and f.get("line", 99) <= opening_max_line
    ]
    vis_head_hits = [f for f in findings if f["rule_id"] in {"VIS_HEADLINE_TOO_LONG", "VIS_ALL_CAPS_SCREAM"}]
    first_line = paragraphs[0]["text"][:80] if paragraphs else ""
    if genre in {"social", "micro_social", "sales", "script"}:
        gate3_ok = bool(first_line) and not hook_hits and not HOOK_BAD_RE.search(first_line)
        extra_spoken = f" (~{report['metrics'].get('estimated_spoken_seconds', 0)}s đọc)" if genre == "script" else ""
        gate3_reason = (
            f"Câu mở vào thẳng ý{extra_spoken}: {first_line!r}"
            if gate3_ok
            else (
                f"Mở bài dính lỗi ({'; '.join(dict.fromkeys(h['code'] for h in hook_hits))}): {first_line!r}"
                if hook_hits
                else f"Mở bài còn dọn họng/chào sáo: {first_line!r}"
            )
        )
    elif genre == "visual_text":
        gate3_ok = bool(first_line) and not vis_head_hits
        gate3_reason = (
            f"Tiêu đề thẻ ảnh gọn sắc: {first_line!r}"
            if gate3_ok
            else "; ".join(h["label"] for h in vis_head_hits)
        )
    else:
        gate3_ok = True
        gate3_reason = f"Thể loại '{genre}' không áp hook 3 giây kiểu MXH."

    # Cổng 4: Kỹ thuật & Trình bày + Vùng Đỏ
    tech_issues = [
        f for f in findings
        if f["rule_id"] in {
            "H6_THINK_TAG", "H6_FOREIGN_SCRIPT_LEAK", "H3_TOOL_CITATION",
            "H4_ASSISTANT_OPENING", "H4_ASSISTANT_CLOSING", "HTML_PURPLE_GRADIENT",
            "RED3_SECRET_LEAK", "RED1_UNVERIFIED_MONEY_CLAIM",
            "CAD_VISUAL_BLOCK_OVERFLOW", "CAD_SPOKEN_UNBREATHABLE", "CAD_MICRO_OVERFLOW",
            "G3_IMAGE_NOTE_LEAK",
        }
    ]
    gate4_ok = len(tech_issues) == 0
    gate4_reason = (
        "Sạch rác kỹ thuật, đúng định dạng kênh và không chạm cảnh báo Vùng Đỏ."
        if gate4_ok
        else "; ".join(f"{t['code']}: {t['label']}" for t in tech_issues[:4])
    )

    persona_align = (
        check_persona_alignment(
            normalized,
            persona_profile,
            genre=genre,
            include_custom_tells=include_custom_tells,
            precomputed_report=report,
        )
        if persona_profile
        else None
    )
    persona_hard_fail = bool(
        persona_align
        and (
            persona_align["checks"].get("never_say_violations")
            or persona_align["checks"].get("dialect_issues")
        )
    )

    # Cổng 5: Phán quyết (bắt buộc không vi phạm never_say / lệch phương ngữ của Persona nếu đã nạp)
    passed_count = sum([gate1_ok, gate2_ok, gate3_ok, gate4_ok])
    gate5_ok = (passed_count == 4) and (not persona_hard_fail)
    if gate5_ok:
        verdict = "XUẤT BẢN (PASS 5/5)"
    elif passed_count == 4 and persona_hard_fail:
        verdict = "SỬA TIẾP (TRƯỢT BẢN SẮC PERSONA: NEVER_SAY / PHƯƠNG NGỮ)"
    else:
        verdict = f"SỬA TIẾP (ĐẠT {passed_count}/4 CỔNG TRƯỚC PHÁN QUYẾT)"

    out: dict[str, Any] = {
        "label": label,
        "genre": genre,
        "dialect": report.get("dialect"),
        "persona_slug": report.get("persona_slug"),
        "passed": gate5_ok,
        "verdict": verdict,
        "slop_score": report["slop_score"],
        "humanity_score": report["humanity_score"],
        "estimated_spoken_seconds": report["metrics"].get("estimated_spoken_seconds", 0.0),
        "gates": [
            {"gate": 1, "name": "Nguyên liệu thật", "passed": gate1_ok, "detail": gate1_reason},
            {"gate": 2, "name": "Bộ lọc slop 7 chiều", "passed": gate2_ok, "detail": gate2_reason},
            {"gate": 3, "name": "Mở bài 3 giây & Dừng mắt", "passed": gate3_ok, "detail": gate3_reason},
            {"gate": 4, "name": "Kỹ thuật, định dạng kênh & 3 Vùng Đỏ", "passed": gate4_ok, "detail": gate4_reason},
            {"gate": 5, "name": "Phán quyết xuất bản", "passed": gate5_ok, "detail": verdict},
        ],
        "needs_human_read": human_voice_mod.needs_human_read(normalized, recent_texts),
        "advisories": report["advisories"],
        "char_count": report["char_count"],
        "report": report,
    }
    if target_archetype:
        out["archetype_match"] = match_archetype(normalized, target_id=target_archetype)
    if persona_align is not None:
        out["persona_alignment"] = persona_align
    if corpus_label or humanness_model:
        gate6, style = _corpus_style_gate(normalized, corpus_label, humanness_model)
        out["gates"].append(gate6)
        out["corpus_style"] = style
        if gate5_ok:
            out["gates"][4]["detail"] = "ĐẠT 5 CỔNG NỀN — phán quyết cuối theo Cổng 6"
        if not gate6["passed"]:
            out["passed"] = False
            if gate5_ok:
                out["verdict"] = "SỬA TIẾP (TRƯỢT CỔNG 6: VĂN PHONG NGƯỜI THẬT)"
        elif gate5_ok:
            out["verdict"] = "XUẤT BẢN (PASS 6/6)"
    return out


# Chỗ giữ chỗ do người/AI để lại ("[cần bổ sung: …]", "[...]", "[Tên…]"): cấm xuất bản ở chế độ Cổng 6
PLACEHOLDER_SLOT_RE = re.compile(
    r"\[\s*(?:cần bổ sung|bổ sung|cần điền|điền|chèn|thêm|todo|tbd|placeholder)[^\]\n]{0,80}\](?!\()"
    r"|\[[^\[\]\n]{0,60}(?:\.\.\.|…)[^\[\]\n]{0,20}\](?!\()",
    re.IGNORECASE,
)


def _corpus_style_gate(
    text: str, corpus_label: str | None, humanness_model: str | bool | None
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Cổng 6: độ khớp corpus ≥ ngưỡng, không chép nguyên văn quá ngưỡng, p_human ≥ ngưỡng mô hình."""
    import unslop_corpus as corpus_mod  # noqa: PLC0415 — nạp muộn tránh vòng import

    style: dict[str, Any] = {}
    parts: list[str] = []
    slots = [m.group(0)[:60] for m in PLACEHOLDER_SLOT_RE.finditer(text)]
    ok = not slots
    if slots:
        style["placeholders"] = slots
        parts.append(f"còn {len(slots)} chỗ giữ chỗ chưa điền (VD: {slots[0]}) — điền dữ kiện thật hoặc bỏ câu")
    if corpus_label:
        fit = corpus_mod.corpus_fit(text, corpus_label)
        risk = corpus_mod.copy_risk(text, corpus_label)
        style.update({"corpus_label": fit["label"], "fit": fit, "copy_risk": risk})
        ok = ok and fit["passed"] and not risk["flagged"]
        parts.append(f"Khớp corpus '{fit['label']}' {fit['fit_score']}/100 (≥ {fit['threshold']})")
        parts.append(f"trùng nguyên văn {risk['share']:.0%}" + (" — QUÁ NGƯỠNG" if risk["flagged"] else ""))
    if humanness_model:
        hm = corpus_mod.score_humanness(text, model_path=None if humanness_model is True else str(humanness_model))
        style["humanness"] = hm
        ok = ok and hm["passed"]
        parts.append(f"p_human {hm['p_human']:.2f} (≥ {hm['threshold']:.2f})")
    return {"gate": 6, "name": "Văn phong người thật", "passed": ok, "detail": " · ".join(parts)}, style


def export_content_bundle(
    text: str,
    *,
    genre: str = "social",
    topic: str | None = None,
    dialect: str | None = None,
    persona_profile: dict[str, Any] | None = None,
    visual_style: str | None = None,
    target_archetype: str | None = None,
    include_custom_tells: bool = True,
) -> dict[str, Any]:
    """Đóng gói ContentBundle v1.1 từ văn bản gốc kèm kiểm định 5 cổng & kiểm định headline visual_text."""
    eff_dialect = dialect or (persona_profile.get("dialect") if persona_profile else None) or "neutral"
    gate_res = run_publish_gate(
        text,
        label="bundle-source",
        genre=genre,
        dialect=eff_dialect,
        persona_profile=persona_profile,
        target_archetype=target_archetype,
        include_custom_tells=include_custom_tells,
    )
    return research_mod.build_content_bundle(
        text,
        gate_result=gate_res,
        visual_gate_fn=lambda vis_txt: run_publish_gate(
            vis_txt,
            label="bundle-visual",
            genre="visual_text",
            dialect=eff_dialect,
            include_custom_tells=include_custom_tells,
        ),
        topic=topic,
        dialect=eff_dialect,
        persona=persona_profile,
        visual_style=visual_style,
    )


def clean_safe_artifacts(text: str) -> tuple[str, list[str]]:
    """Dọn tự động chỉ các rác kỹ thuật chắc chắn an toàn (H3, H4 mở/kết, H6 <think>), không làm đổi nghĩa."""
    changes: list[str] = []
    out = unicodedata.normalize("NFC", text).replace("\r\n", "\n").replace("\r", "\n")

    # 1. Xóa khối <think>...</think>
    new_out, n = re.subn(r"<think(?:ing)?>[\s\S]*?</think(?:ing)?>\s*", "", out, flags=re.IGNORECASE)
    if n:
        changes.append(f"Đã xóa {n} khối thẻ <think>...</think> (H6).")
        out = new_out

    # 2. Xóa ký hiệu trích nguồn công cụ AI
    new_out, n = re.subn(r"\s*(?:【[^】]{1,40}】|:contentReference\[[^\]]*\]|\bciteturn\d+[a-z0-9_]+\b|oaicite:\d+)", "", out)
    if n:
        changes.append(f"Đã xóa {n} ký hiệu trích nguồn kỹ thuật (H3).")
        out = new_out

    # 3. Xóa dòng mở đầu của trợ lý AI ở đầu văn bản
    open_rx = re.compile(
        r"^\s*(?:(?:Chắc chắn rồi|Tuyệt vời|Câu hỏi rất hay)!\s*)?(?:Dưới đây là[^\n:]{0,80}:|Here is (?:a |the )?[^\n:]{0,80}:|Sure!\s*Here(?:'s| is)[^\n:]{0,80}:)\s*\n+",
        re.IGNORECASE,
    )
    new_out, n = open_rx.subn("", out)
    if n:
        changes.append("Đã cắt lời mở đầu của trợ lý AI (H4).")
        out = new_out

    # 4. Xóa đoạn kết mời gọi của trợ lý AI ở cuối văn bản
    close_rx = re.compile(
        r"\n+\s*(?:Hy vọng (?:bài viết|mẫu|nội dung|thông tin) này[^\n]{0,120}|Nếu bạn (?:muốn|cần)[^\n]{0,140}|Bạn có muốn (?:mình|tôi)[^\n]{0,140}|I hope this helps[^\n]{0,120}|Let me know if you[^\n]{0,140})\s*$",
        re.IGNORECASE,
    )
    new_out, n = close_rx.subn("", out)
    if n:
        changes.append("Đã cắt lời mời gọi cuối bài của trợ lý AI (H4).")
        out = new_out

    # 5. Chỉ dọn khoảng trắng thừa khi đã dọn rác hoặc phát hiện dòng trống thừa liên tiếp
    if changes or re.search(r"[ \t]+\n|\n{3,}", out):
        cleaned_ws = re.sub(r"[ \t]+\n", "\n", out)
        cleaned_ws = re.sub(r"\n{3,}", "\n\n", cleaned_ws).strip() + ("\n" if text.endswith("\n") else "")
        if not changes and cleaned_ws != out:
            changes.append("Đã dọn khoảng trắng thừa cuối dòng và dòng trống liên tiếp.")
        out = cleaned_ws
    return out, changes


def extract_voice_fingerprint(samples: list[str], name: str = "custom-voice") -> dict[str, Any]:
    """Trích xuất Hồ Sơ Giọng (Style Fingerprint) định lượng từ 1..N bài mẫu người viết."""
    combined = unicodedata.normalize("NFC", "\n\n".join(s.strip() for s in samples if s.strip()))
    sentences = split_sentences(combined)
    words = WORD_RE.findall(combined)
    lengths = [s["word_count"] for s in sentences]
    mean_len = _fast_mean(lengths)
    sd_len = _fast_pstdev(lengths)
    cv = (sd_len / mean_len) if mean_len > 0 else 0.0

    low = combined.lower()
    pronoun_candidates = ["tôi", "mình", "em", "anh", "chị", "tui", "chúng tôi", "chúng ta", "bạn", "quý khách", "mọi người"]
    pronoun_counts = {
        p: len(re.findall(rf"\b{re.escape(p)}\b", low))
        for p in pronoun_candidates
    }
    top_pronouns = [p for p, c in sorted(pronoun_counts.items(), key=lambda x: -x[1]) if c > 0][:5]

    em_dash_count = combined.count("—")
    excl_count = combined.count("!")
    ellipsis_count = combined.count("...") + combined.count("…")
    emoji_count = len(EMOJI_RE.findall(combined))

    rules = load_rules()
    particles = [
        p for p in rules["human_signals"]["vi_final_particles"]
        if re.search(rf"\b{re.escape(p)}\b", low)
    ]

    return {
        "schema_version": VERSION,
        "name": name,
        "sample_count": len(samples),
        "total_words": len(words),
        "sentence_count": len(lengths),
        "avg_sentence_words": round(mean_len, 2),
        "sd_sentence_words": round(sd_len, 2),
        "cv_sentence_words": round(cv, 3),
        "min_cv_cadence": round(max(0.15, cv * 0.7), 3) if cv > 0 else 0.22,
        "uses_em_dash": em_dash_count >= 2,
        "uses_exclamation": excl_count >= 2,
        "uses_ellipsis": ellipsis_count >= 2,
        "max_emoji_total": max(2, round(emoji_count / max(1, len(samples))) + 1),
        "preferred_pronouns": top_pronouns,
        "natural_particles": particles[:8],
        "allowlist": [],
        "notes": "Hồ sơ giọng định lượng trích từ bài viết mẫu thật. Truyền qua --voice <file.json> để linter tôn trọng phong cách riêng.",
    }


def list_voices() -> list[dict[str, str]]:
    """Đọc danh mục tất cả mã giọng từ references/giong-viet.md."""
    if not VOICES_INDEX_PATH.exists():
        return []
    text = VOICES_INDEX_PATH.read_text(encoding="utf-8")
    voices: list[dict[str, str]] = []
    current_group = ""
    current_file = ""
    for line in text.splitlines():
        h = re.match(r"^##\s+([A-Z]+)\s+–\s+([^·]+)(?:·\s*`([^`]+)`)?", line)
        if h:
            current_group = h.group(2).strip()
            current_file = (h.group(3) or "").strip()
            continue
        row = re.match(r"^\|\s*([A-Z]{2}-\d{2})\s*\|\s*(.+?)\s*\|$", line)
        if row:
            voices.append({
                "code": row.group(1),
                "name": row.group(2).strip(),
                "group": current_group,
                "reference": f"references/{current_file}" if current_file else "",
            })
    return voices


def find_voice(query: str) -> list[dict[str, str]]:
    q = query.strip().lower()
    voices = list_voices()
    exact = [v for v in voices if v["code"].lower() == q]
    if exact:
        return exact
    return [v for v in voices if q in v["code"].lower() or q in v["name"].lower() or q in v["group"].lower()]


def build_rewrite_prompt(
    text: str,
    report: dict[str, Any],
    *,
    mode: str = "sua",
    voice_code: str | None = None,
    voice_profile: dict[str, Any] | None = None,
    voice_pack: dict[str, Any] | None = None,
) -> str:
    """Tạo prompt biên tập 2 lượt (Two-Pass Rewrite) có bằng chứng từng dòng."""
    lines = [
        f"Bạn là biên tập viên tiếng Việt thực chiến. Hãy viết lại văn bản bên dưới theo quy trình 2 lượt (chế độ: {mode}, thể loại: {report['genre']}).",
        "Nguyên tắc bất biến: đổi cách nói, KHÔNG đổi sự kiện, số liệu, tên riêng, căn cứ hay ý chính; thiếu dữ kiện thật thì đánh dấu [cần bổ sung: ...], tuyệt đối không tự bịa; không thay từ quen bằng từ đồng nghĩa lạ tai.",
        "",
    ]
    if voice_code:
        lines.append(f"- Giọng mục tiêu: mã `{voice_code}` (tra `references/giong-viet.md`).")
    if voice_profile:
        lines.append(
            f"- Hồ sơ giọng riêng `{voice_profile.get('name', 'custom')}`: độ dài câu TB ~{voice_profile.get('avg_sentence_words')} từ (CV ~{voice_profile.get('cv_sentence_words')}), xưng hô ưu tiên: {', '.join(voice_profile.get('preferred_pronouns', [])) or 'giữ theo gốc'}."
        )

    lines.append("")
    lines.append(f"## LƯỢT 1 — CẮT SẠCH DẤU VẾT MÁY (SlopScore hiện tại: {report['slop_score']}/100)")
    if report["findings"]:
        for idx, f in enumerate(report["findings"][:25], 1):
            lines.append(
                f"{idx}. [Dòng {f['line']} · {f['code']}/{f['dimension']}] `{f['snippet']}` → {f['suggestion']}"
            )
    else:
        lines.append("Không có lỗi cứng từ linter; chỉ gọt nhịp câu cho tự nhiên nếu đọc thành tiếng thấy gượng.")

    lines.extend([
        "",
        "## LƯỢT 2 — THỔI GIỌNG NGƯỜI & TỰ KIỂM",
        "1. Đảm bảo câu dài (20–30 từ) xen câu ngắn (4–7 từ), không để 3 câu liền nhau cùng khuôn hoặc cùng từ mở đầu.",
        "2. Giữ các chi tiết riêng, con số cụ thể, cảm xúc thật; đọc nhẩm thành tiếng để chắc người thật ngoài đời nói đúng như vậy.",
        "3. Trả về: bản cuối trọn vẹn trước, sau đó 3–5 dòng liệt kê các thay đổi chính và mục [cần bổ sung] (nếu có).",
        "",
        "--- VĂN BẢN GỐC ---",
        text.strip(),
    ])
    if voice_pack:
        raw_ex = voice_pack.get("exemplars")
        ex_pool: list[tuple[float, str]] = []
        if isinstance(raw_ex, dict):
            bucket_order = [b for b in ("short", "micro", "long", "sales") if b in raw_ex]
            bucket_order += sorted(b for b in raw_ex if b not in bucket_order)
            for b in bucket_order:
                for item in (raw_ex.get(b) or []):
                    if isinstance(item, dict) and str(item.get("text") or "").strip():
                        ex_pool.append((float(item.get("engagement") or 0.0), str(item["text"]).strip()))
        elif isinstance(raw_ex, list):
            for item in raw_ex:
                if isinstance(item, dict) and str(item.get("text") or "").strip():
                    ex_pool.append((float(item.get("engagement") or 0.0), str(item["text"]).strip()))
                elif isinstance(item, str) and item.strip():
                    ex_pool.append((0.0, item.strip()))
        # Ưu tiên bài mẫu gần chủ đề văn bản đang sửa (BM25 overlap đơn giản + engagement)
        draft_terms = {w.lower() for w in WORD_RE.findall(text) if len(w) >= 3}
        def _ex_rank(pair: tuple[float, str]) -> tuple[float, float, str]:
            eng, txt = pair
            if not draft_terms:
                return (0.0, -eng, txt)
            ex_terms = {w.lower() for w in WORD_RE.findall(txt) if len(w) >= 3}
            ov = len(draft_terms & ex_terms) / max(1, len(draft_terms | ex_terms))
            return (-ov, -eng, txt)
        ex_pool.sort(key=_ex_rank)
        chosen_ex: list[str] = []
        seen_ex: set[str] = set()
        for _, ex_txt in ex_pool:
            if ex_txt in seen_ex:
                continue
            seen_ex.add(ex_txt)
            chosen_ex.append(ex_txt)
            if len(chosen_ex) >= 2:
                break
        raw_moves = voice_pack.get("moves")
        move_bullets = (
            raw_moves.get("bullets") if isinstance(raw_moves, dict)
            else raw_moves if isinstance(raw_moves, list)
            else []
        )
        bullets = [str(b).strip() for b in (move_bullets or []) if str(b).strip()][:10]
        spacing_bullets = [
            str(b).strip()
            for b in ((voice_pack.get("spacing_dna") or {}).get("spacing_bullets") or [])
            if str(b).strip()
        ][:5]
        typo_directives = [
            str(b).strip()
            for b in ((voice_pack.get("typography_dna") or {}).get("directives") or [])
            if str(b).strip()
        ][:4]
        ban_phrases: list[str] = []
        edit_mem = voice_pack.get("edit_memory") if isinstance(voice_pack.get("edit_memory"), dict) else {}
        for eb in (edit_mem.get("edit_bans") or []):
            if isinstance(eb, dict) and eb.get("phrase") and (eb.get("confidence") == "high" or int(eb.get("count") or 0) >= 2):
                ban_phrases.append(str(eb["phrase"]).strip())
        for lb in (voice_pack.get("learned_bans") or []):
            ph = str(lb["phrase"]).strip() if isinstance(lb, dict) and lb.get("phrase") else (str(lb).strip() if isinstance(lb, str) else "")
            if ph and ph not in ban_phrases:
                ban_phrases.append(ph)
        ban_phrases = ban_phrases[:24]
        replacements = [
            r for r in (edit_mem.get("edit_replacements") or [])
            if isinstance(r, dict) and r.get("before") and r.get("after")
        ][:6]

        if chosen_ex:
            lines.extend(["", "## BÀI THẬT MẪU — học giọng, nhịp, cách mở, KHÔNG chép câu"])
            for idx, ex_txt in enumerate(chosen_ex, 1):
                lines.append(f"### Mẫu {idx}")
                lines.append(ex_txt)
        if bullets:
            lines.extend(["", "## THÓI QUEN VIẾT TỪ VOICE PACK"])
            for b in bullets:
                lines.append(f"- {b}")
        if spacing_bullets:
            lines.extend(["", "## NHỊP SPACING & BỐ CỤC TỪ BÀI THẬT"])
            for b in spacing_bullets:
                lines.append(f"- {b}")
        if typo_directives:
            lines.extend(["", "## DẤU CÂU & VIẾT HOA TỪ BÀI THẬT"])
            for b in typo_directives:
                lines.append(f"- {b}")
        if ban_phrases:
            lines.extend(["", "## CỤM KHÔNG DÙNG (HỌC TỪ VOICE PACK & SỬA TAY)"])
            lines.append("- " + " · ".join(ban_phrases))
        if replacements:
            lines.extend(["", "## ĐỔI CÁCH DIỄN ĐẠT THEO LỊCH SỬ SỬA TAY"])
            for rep_item in replacements:
                lines.append(f"- Tránh `{rep_item['before']}` → dùng kiểu `{rep_item['after']}`")
    return "\n".join(lines)


def format_report_text(report: dict[str, Any]) -> str:
    icon = "✅" if report["passed"] else "❌"
    lines = [
        f"{icon} {report['label']} | SlopScore: {report['slop_score']}/100 ({report['band']}) | Humanity: {report['humanity_score']}/100 | Thể loại: {report['genre']} | Ngôn ngữ: {report['language']}",
    ]
    dims = report["dimensions"]
    dim_str = " · ".join(f"{k}={v}" for k, v in dims.items())
    lines.append(f"   7 chiều: {dim_str}")
    m = report["metrics"]
    if m.get("total_words"):
        lines.append(
            f"   Thống kê: {m['total_words']} từ · {m.get('sentence_count', 0)} câu (TB {m.get('mean_sentence_words', 0)} từ, SD {m.get('sd_sentence_words', 0)}, CV {m.get('cv_sentence_words', 0)}) · Root-TTR {m.get('root_ttr', 0)} · nén zlib {m.get('compression_ratio', 1)} · anchor_density {m.get('anchor_density', 0)} ({m.get('anchor_count', 0)} mốc)"
        )
    if report["human_signals"]:
        lines.append(f"   Tín hiệu người thật: {'; '.join(report['human_signals'])}")
    if not report["findings"]:
        lines.append("   Không phát hiện dấu hiệu slop.")
    else:
        lines.append(f"   Phát hiện ({len(report['findings'])} mục, {report['hard_errors']} lỗi cứng):")
        sev_badge = {"error": "❌", "warn": "⚠️", "info": "ℹ️"}
        for f in report["findings"]:
            b = sev_badge.get(f["severity"], "•")
            lines.append(f"   {b} L{f['line']}:{f['col']} [{f['code']}/{f['dimension']}] {f['label']} — {f['snippet']!r}")
            if f.get("suggestion"):
                lines.append(f"      ↳ {f['suggestion']}")
    lines.extend(f"   {line}" for line in short_form_mod.format_advisories(report.get("advisories") or []))
    return "\n".join(lines)


def format_report_markdown(report: dict[str, Any]) -> str:
    status = "PASS" if report["passed"] else "FAIL"
    lines = [
        f"## Báo cáo `unslop-text` — `{report['label']}` ({status})",
        "",
        f"- **SlopScore:** `{report['slop_score']}/100` ({report['band']}) · **HumanityScore:** `{report['humanity_score']}/100`",
        f"- **Thể loại:** `{report['genre']}` · **Ngôn ngữ:** `{report['language']}` · **Lỗi cứng:** `{report['hard_errors']}`",
        "",
        "| Chiều | Điểm thô |",
        "|---|---:|",
    ]
    for k, v in report["dimensions"].items():
        lines.append(f"| `{k}` | {v} |")
    if report["findings"]:
        lines.extend(["", "| Vị trí | Mã | Mức | Phát hiện | Gợi ý sửa |", "|---|---|---|---|---|"])
        for f in report["findings"]:
            snip = f["snippet"].replace("|", "\\|")
            sug = f["suggestion"].replace("|", "\\|")
            lines.append(f"| L{f['line']}:{f['col']} | `{f['code']}` | `{f['severity']}` | {f['label']} (`{snip}`) | {sug} |")
    if report.get("advisories"):
        lines.extend(["", "**Cảnh báo trước khi đăng:**"])
        lines.extend(f"- {line}" for line in short_form_mod.format_advisories(report["advisories"]))
    lines.append("")
    lines.append(f"_Kiểm định bởi [unslop-text v{VERSION}]({REPO_URL}) ({BRAND_NAME}) · ⭐ Thả sao nếu hữu ích._")
    return "\n".join(lines)


def format_gate_markdown(res: dict[str, Any]) -> str:
    n_gates = len(res["gates"])
    status = f"PASS {n_gates}/{n_gates}" if res["passed"] else "FAIL"
    lines = [
        f"## {n_gates} Cổng Xuất Bản `unslop-text` — `{res['label']}` ({status})",
        "",
        f"- **Thể loại:** `{res['genre']}` · **SlopScore:** `{res['slop_score']}/100` · **HumanityScore:** `{res['humanity_score']}/100`",
    ]
    if res["genre"] == "script":
        lines.append(f"- **Ước lượng thời lượng nói:** `~{res.get('estimated_spoken_seconds', 0)} giây`")
    lines.extend(["", "| Cổng | Hạng mục | Kết quả | Chi tiết |", "|---:|---|---|---|"])
    for g in res["gates"]:
        mark = "✅ ĐẠT" if g["passed"] else "❌ TRƯỢT"
        detail = str(g["detail"]).replace("|", "\\|")
        lines.append(f"| {g['gate']} | {g['name']} | {mark} | {detail} |")
    if "archetype_match" in res:
        sel = res["archetype_match"]["selected"]
        lines.append("")
        lines.append(f"- **Khuôn đối chiếu (`{sel['id']}` — {sel['name']}):** độ khớp `{sel['fit_score']}/100`")
        for gap in sel["gaps"]:
            lines.append(f"  - {gap}")
    if res.get("advisories"):
        lines.extend(["", "**Cảnh báo trước khi đăng:**"])
        lines.extend(f"- {line}" for line in short_form_mod.format_advisories(res["advisories"]))
    if res.get("needs_human_read"):
        lines.extend(["", "**Còn phải người đọc:**"])
        lines.extend(f"- {item}" for item in res["needs_human_read"])
    lines.append("")
    lines.append(f"_Kiểm định bởi [unslop-text v{VERSION}]({REPO_URL}) ({BRAND_NAME}) · ⭐ Thả sao nếu hữu ích._")
    return "\n".join(lines)


def format_reports_sarif(reports: list[dict[str, Any]]) -> dict[str, Any]:
    """Xuất SARIF 2.1.0 chuẩn cho GitHub Code Scanning / CI."""
    rules_seen: dict[str, dict[str, Any]] = {}
    results: list[dict[str, Any]] = []
    level_map = {"error": "error", "warn": "warning", "info": "note"}

    for rep in reports:
        uri = rep["label"]
        for f in rep["findings"]:
            rid = f["rule_id"]
            if rid not in rules_seen:
                rules_seen[rid] = {
                    "id": rid,
                    "shortDescription": {"text": f["label"]},
                    "help": {"text": f.get("suggestion", "")},
                    "properties": {"tags": [f["dimension"], f["code"]]},
                }
            results.append({
                "ruleId": rid,
                "level": level_map.get(f["severity"], "warning"),
                "message": {"text": f"{f['label']} ({f['snippet']}) — {f.get('suggestion', '')}"},
                "locations": [{
                    "physicalLocation": {
                        "artifactLocation": {"uri": uri},
                        "region": {"startLine": max(1, int(f["line"])), "startColumn": max(1, int(f["col"]))},
                    }
                }],
            })

    return {
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "version": "2.1.0",
        "runs": [{
            "tool": {
                "driver": {
                    "name": "unslop-text",
                    "version": VERSION,
                    "informationUri": REPO_URL,
                    "rules": list(rules_seen.values()),
                }
            },
            "results": results,
        }],
    }


PII_URL_RE = re.compile(r"https?://\S+|www\.\S+|(?:fb|facebook|instagram|tiktok|youtube|youtu|linkedin|x|t)\.(?:com|me|be)/\S+", re.IGNORECASE)
PII_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
# Không dùng \s (tránh nuốt \n phá spacing), vẫn bắt SĐT đứng sát dấu câu ('Liên hệ,0912345678') nhưng không khớp số tiền hàng tỷ kiểu 20.000.000.000
PII_PHONE_RE = re.compile(r"(?<!\d)(?<!\d[.,])(?<!\+)(?:\+?84[ \t.\-]?[235789]|0[235789])(?:[ \t.\-]?\d){7,9}\b(?![.,]\d)")
PII_HANDLE_RE = re.compile(r"(?<!\w)@[A-Za-z0-9._-]{2,40}\b")
PII_PATH_RE = re.compile(
    r"(?:/Users/[A-Za-z0-9._/-]+|/home/[A-Za-z0-9._/-]+|/root/[A-Za-z0-9._/-]+|/srv/[A-Za-z0-9._/-]+|[A-Za-z]:\\Users\\[^\s\"']+)"
)
PII_SECRET_RE = re.compile(
    r"\b(?:sk-[A-Za-z0-9_\-]{16,}|gh[pousr]_[A-Za-z0-9_]{16,}|github_pat_[A-Za-z0-9_]{22,}|AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_\-]{20,}|xox[baprs]-[A-Za-z0-9\-]{12,})\b"
)
PII_THINK_RE = re.compile(r"<think>[\s\S]*?(?:</think>|$)", re.IGNORECASE)


def sanitize_for_learning(text: str) -> tuple[str, int]:
    """Ẩn danh hóa URL, handle, email, số điện thoại, token bí mật, <think> và đường dẫn cục bộ trước khi học corpus."""
    cleaned = unicodedata.normalize("NFC", text).replace("\r\n", "\n").replace("\r", "\n")
    redactions = 0
    for rx in (PII_THINK_RE, PII_SECRET_RE, PII_URL_RE, PII_EMAIL_RE, PII_PHONE_RE, PII_HANDLE_RE, PII_PATH_RE):
        cleaned, n = rx.subn(" ", cleaned)
        redactions += n
    cleaned = re.sub(r"[ \t]{2,}", " ", cleaned)
    cleaned = re.sub(r"[ \t]+\n", "\n", cleaned)
    cleaned = re.sub(r"\n[ \t]+", "\n", cleaned)
    # Gộp dòng trống dôi dư sinh ra khi xóa URL/handle đứng riêng 1 dòng, bảo toàn spacing thật
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip(), redactions


_THOUSANDS_NUM_RE = re.compile(r"^\d{1,3}(?:,\d{3})+(?:\.\d+)?$")


def _parse_num_metric(val: Any) -> float | None:
    if val in (None, ""):
        return None
    if isinstance(val, str):
        s = val.strip()
        if _THOUSANDS_NUM_RE.match(s):
            s = s.replace(",", "")
        try:
            return float(s)
        except ValueError:
            return None
    try:
        return float(val)
    except (TypeError, ValueError):
        return None


def _extract_engagement(row: dict[str, Any]) -> float:
    for key in ("engagement", "score", "total_engagement"):
        if key in row:
            v = _parse_num_metric(row[key])
            if v is not None:
                return v
    likes = 0.0
    comments = 0.0
    shares = 0.0
    for k in ("reactions", "reaction_count", "likes", "like_count", "reactions_count"):
        if k in row:
            v = _parse_num_metric(row[k])
            if v is not None:
                likes = v
                break
    for k in ("comments", "comment_count", "comments_count"):
        if k in row:
            v = _parse_num_metric(row[k])
            if v is not None:
                comments = v
                break
    for k in ("shares", "share_count", "shares_count"):
        if k in row:
            v = _parse_num_metric(row[k])
            if v is not None:
                shares = v
                break
    return likes + comments * 2.0 + shares * 4.0


def _normalize_record(obj: Any) -> dict[str, Any] | None:
    if isinstance(obj, str):
        t = obj.strip()
        return {"text": t, "engagement": 0.0, "has_image": False, "created_at": ""} if t else None
    if not isinstance(obj, dict):
        return None
    text = ""
    for k in ("text", "content", "body", "message", "post_text", "caption"):
        if obj.get(k):
            text = str(obj[k]).strip()
            break
    if not text:
        return None
    has_img = bool(obj.get("has_image") or obj.get("images") or obj.get("media") or obj.get("image_url"))
    if isinstance(obj.get("has_image"), str):
        has_img = obj["has_image"].strip().lower() in {"1", "true", "yes", "y"}
    created = str(obj.get("created_at") or obj.get("timestamp") or obj.get("date") or "").strip()
    return {
        "text": text,
        "engagement": _extract_engagement(obj),
        "has_image": has_img,
        "created_at": created,
    }


MAX_CORPUS_FILE_BYTES = 20 * 1024 * 1024


def _assert_safe_corpus_file(p: pathlib.Path) -> None:
    if p.is_symlink():
        raise ValueError(f"Từ chối đường dẫn symlink không an toàn: {p}")
    st = os.lstat(p)
    if not stat.S_ISREG(st.st_mode):
        raise ValueError(f"Đường dẫn nguồn corpus phải là tệp thường: {p}")
    if st.st_size > MAX_CORPUS_FILE_BYTES:
        raise ValueError(f"Tệp corpus '{p.name}' vượt giới hạn {MAX_CORPUS_FILE_BYTES:,} byte.")


def load_corpus_records(source: pathlib.Path | str) -> list[dict[str, Any]]:
    """Đọc tập 10–500+ bài mẫu từ tệp .jsonl / .json / .csv / .md / .txt hoặc cả thư mục."""
    p = pathlib.Path(source)
    if p.is_symlink():
        raise ValueError(f"Từ chối đường dẫn symlink không an toàn: {source}")
    if not p.exists():
        raise FileNotFoundError(f"Không tìm thấy nguồn corpus: {source}")
    records: list[dict[str, Any]] = []
    if p.is_dir():
        for f in sorted(p.rglob("*")):
            if any(part in SKIP_DIRS for part in f.parts) or f.is_symlink() or not f.is_file():
                continue
            ext = f.suffix.lower()
            if ext in {".jsonl", ".json", ".csv"}:
                records.extend(load_corpus_records(f))
            elif ext in {".md", ".markdown", ".txt"}:
                _assert_safe_corpus_file(f)
                txt = f.read_text(encoding="utf-8", errors="replace").strip()
                if txt:
                    records.append({"text": txt, "engagement": 0.0, "has_image": False, "created_at": ""})
        return records

    _assert_safe_corpus_file(p)
    ext = p.suffix.lower()
    if ext == ".jsonl":
        for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
            s = line.strip()
            if not s:
                continue
            try:
                rec = _normalize_record(json.loads(s))
                if rec:
                    records.append(rec)
            except json.JSONDecodeError:
                continue
    elif ext == ".json":
        raw = json.loads(p.read_text(encoding="utf-8", errors="replace"))
        items = raw if isinstance(raw, list) else raw.get("posts", raw.get("items", raw.get("records", [raw])))
        for item in items:
            rec = _normalize_record(item)
            if rec:
                records.append(rec)
    elif ext == ".csv":
        with p.open("r", encoding="utf-8", errors="replace", newline="") as fh:
            for row in csv.DictReader(fh):
                rec = _normalize_record(row)
                if rec:
                    records.append(rec)
    else:
        raw_txt = p.read_text(encoding="utf-8", errors="replace")
        # Cho phép 1 tệp Markdown gồm nhiều bài phân tách bởi đường kẻ '---'
        chunks = [c.strip() for c in re.split(r"\n\s*---+\s*\n", raw_txt) if c.strip()]
        for c in chunks:
            records.append({"text": c, "engagement": 0.0, "has_image": False, "created_at": ""})
    return records


def _classify_hook(first_line: str) -> str:
    fl = first_line.strip()
    if not fl:
        return "other"
    if fl.startswith(('"', "“", "'")):
        return "quote_reversal"
    if fl.endswith("?"):
        return "question"
    if re.search(r"\d", fl):
        return "number_anchor"
    if len(WORD_RE.findall(fl)) <= 8:
        return "short_punch"
    return "direct_story"


def _percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = (len(ordered) - 1) * pct
    lo = int(math.floor(idx))
    hi = min(len(ordered) - 1, int(math.ceil(idx)))
    if lo == hi:
        return float(ordered[lo])
    return float(ordered[lo] + (ordered[hi] - ordered[lo]) * (idx - lo))


def learn_from_corpus(
    records: list[dict[str, Any]],
    *,
    name: str = "custom-archetype",
    archetype_id: str | None = None,
    max_sample_slop: int = 45,
    genre: str = "social",
    include_custom_tells: bool = True,
) -> dict[str, Any]:
    """
    Chưng cất ẩn danh 100% DNA văn phong, spacing, nhịp câu, phân tầng TOP vs BOTTOM
    từ tập bài mẫu (10–500+ bài) thành Voice Profile + Archetype Candidate sạch Zero-Leak.
    """
    rules = load_rules()
    total_input = len(records)
    total_redactions = 0
    skipped_short = 0
    skipped_slop = 0
    skipped_long = 0
    analyzed: list[dict[str, Any]] = []
    clean_texts: list[str] = []

    for rec in records:
        norm = _normalize_record(rec)
        if not norm:
            continue
        sanitized, red = sanitize_for_learning(norm["text"])
        total_redactions += red
        if len(sanitized) > MAX_TEXT_CHARS:
            skipped_long += 1
            continue
        words = WORD_RE.findall(sanitized)
        if len(words) < 12:
            skipped_short += 1
            continue
        rep = analyze_text(sanitized, label="sample", genre=genre, rules_data=rules, include_custom_tells=include_custom_tells)
        if rep["slop_score"] > max_sample_slop:
            skipped_slop += 1
            continue
        has_dbl = bool(re.search(r"\n\s*\n", sanitized))
        if has_dbl:
            blocks = [b.strip() for b in re.split(r"\n\s*\n", sanitized) if b.strip()]
        else:
            blocks = [p["text"] for p in split_paragraphs(sanitized)]
        b_lens = [len(WORD_RE.findall(b)) for b in blocks if b]
        b_sd = statistics.pstdev(b_lens) if len(b_lens) >= 2 else 0.0
        avg_pw = len(words) / max(1, len(blocks))
        first_ln = blocks[0].splitlines()[0] if blocks else ""
        ends_q = bool(blocks and blocks[-1].strip().endswith("?"))
        clean_texts.append(sanitized)
        analyzed.append({
            "words": len(words),
            "avg_para_words": avg_pw,
            "block_sd": b_sd,
            "avg_sentence_words": rep["metrics"].get("mean_sentence_words", 0.0),
            "cv": rep["metrics"].get("cv_sentence_words", 0.0),
            "double_nl": has_dbl,
            "emoji": rep["metrics"].get("emoji_count", 0),
            "ends_q": ends_q,
            "slop": rep["slop_score"],
            "hook_type": _classify_hook(first_ln),
            "engagement": float(norm["engagement"]),
            "has_image": bool(norm["has_image"]),
            "created_at": norm["created_at"],
        })

    if not analyzed:
        raise ValueError(
            f"Không đủ bài mẫu hợp lệ để học (đầu vào={total_input}, quá ngắn={skipped_short}, quá dài>{MAX_TEXT_CHARS:,} ký tự={skipped_long}, bị lọc do slop>{max_sample_slop}={skipped_slop})."
        )

    def _summarize(group: list[dict[str, Any]]) -> dict[str, Any]:
        ws = [x["words"] for x in group]
        pws = [x["avg_para_words"] for x in group]
        bsds = [x["block_sd"] for x in group]
        sws = [x["avg_sentence_words"] for x in group if x["avg_sentence_words"] > 0]
        cvs = [x["cv"] for x in group if x["cv"] > 0]
        ems = [x["emoji"] for x in group]
        return {
            "count": len(group),
            "median_words": round(statistics.median(ws), 1),
            "p25_words": round(_percentile(ws, 0.25), 1),
            "p75_words": round(_percentile(ws, 0.75), 1),
            "avg_para_words": round(statistics.median(pws), 1),
            "block_sd": round(statistics.median(bsds), 1),
            "avg_sentence_words": round(statistics.median(sws), 1) if sws else 0.0,
            "cv": round(statistics.median(cvs), 3) if cvs else 0.0,
            "double_newline_ratio": round(sum(1 for x in group if x["double_nl"]) / len(group), 3),
            "emoji_median": round(statistics.median(ems), 1),
            "emoji_p90": round(_percentile(ems, 0.90), 1),
            "ends_with_question_ratio": round(sum(1 for x in group if x["ends_q"]) / len(group), 3),
            "image_ratio": round(sum(1 for x in group if x["has_image"]) / len(group), 3),
            "avg_slop_score": round(statistics.mean([x["slop"] for x in group]), 1),
        }

    overall = _summarize(analyzed)
    hook_counts = Counter(x["hook_type"] for x in analyzed)
    hook_dist = {k: round(v / len(analyzed), 3) for k, v in hook_counts.most_common()}

    # Phân tầng TOP 20% vs BOTTOM 50% nếu có dữ liệu tương tác
    with_eng = [x for x in analyzed if x["engagement"] > 0]
    top_vs_bottom: dict[str, Any] | None = None
    if len(with_eng) >= 6:
        ordered = sorted(with_eng, key=lambda x: -x["engagement"])
        top_n = max(1, int(round(len(ordered) * 0.20)))
        bot_n = max(1, len(ordered) // 2)
        top_grp = ordered[:top_n]
        bot_grp = ordered[-bot_n:]
        top_med_eng = statistics.median([x["engagement"] for x in top_grp])
        bot_med_eng = max(1.0, statistics.median([x["engagement"] for x in bot_grp]))
        top_vs_bottom = {
            "sample_with_engagement": len(with_eng),
            "engagement_multiplier": round(top_med_eng / bot_med_eng, 2),
            "top_20_pct": _summarize(top_grp),
            "bottom_50_pct": _summarize(bot_grp),
        }

    # Xu hướng theo thời gian nếu có mốc created_at
    with_ts = [x for x in analyzed if x["created_at"]]
    longitudinal: dict[str, Any] | None = None
    if len(with_ts) >= 6:
        by_time = sorted(with_ts, key=lambda x: x["created_at"])
        mid = len(by_time) // 2
        longitudinal = {
            "early_half": _summarize(by_time[:mid]),
            "recent_half": _summarize(by_time[mid:]),
        }

    voice_fp = extract_voice_fingerprint(clean_texts, name=name)
    voice_fp["privacy_note"] = (
        "Đã khử các thông tin liên hệ được hỗ trợ (URL, handle @, email, SĐT, đường dẫn) trước khi đo "
        "và chỉ lưu thống kê định lượng tổng hợp (0 trích dẫn nguyên văn); không thay thế kiểm duyệt tên riêng trong văn bản gốc."
    )

    # Dựng Archetype Candidate sạch Zero-Leak, đúng schema rules/archetypes.json
    existing_ars = load_archetypes().get("archetypes", [])
    next_num = len(existing_ars) + 1
    ar_id = archetype_id or f"AR-{next_num:02d}"
    target_src = top_vs_bottom["top_20_pct"] if top_vs_bottom else overall
    w_lo = max(20, int(round(overall["p25_words"])))
    w_hi = max(w_lo + 40, int(round(overall["p75_words"] * 1.4)))
    v_lo = max(20, int(round(target_src["p25_words"])))
    v_hi = max(v_lo + 30, int(round(target_src["p75_words"])))
    p_lo = max(8, int(round(overall["avg_para_words"] * 0.7)))
    p_hi = max(p_lo + 8, int(round(overall["avg_para_words"] * 1.35)))
    s_lo = max(6, int(round(overall["avg_sentence_words"] * 0.75)))
    s_hi = max(s_lo + 5, int(round(overall["avg_sentence_words"] * 1.3)))
    top_hook = next(iter(hook_dist.keys()), "direct_story")
    hook_label_map = {
        "quote_reversal": "Mở bằng trích dẫn phổ biến trong ngoặc kép rồi lật ngược bằng trải nghiệm thật ở dòng 2.",
        "question": "Mở bằng câu hỏi ngắn tự soi chiếu thật (không rào đón xã giao).",
        "number_anchor": "Mở bằng con số hoặc mốc thời gian thật tạo neo tin cậy ngay dòng đầu.",
        "short_punch": "Mở bằng 1 dòng cực ngắn (≤ 8 từ) dứt khoát rồi xuống dòng trống tạo lực dừng mắt.",
        "direct_story": "Vào thẳng cảnh thật hoặc tình huống cụ thể ngay câu 1, bỏ hoàn toàn mở bài dọn họng.",
    }

    archetype_candidate = {
        "id": ar_id,
        "name": f"Khuôn học từ tập mẫu — {name}",
        "use_cases": [f"Nội dung {genre} theo DNA chưng cất ẩn danh ({len(analyzed)} bài mẫu sạch)"],
        "metrics_target": {
            "median_words": [w_lo, w_hi],
            "viral_sweet_spot_words": [v_lo, v_hi],
            "avg_para_words": [p_lo, p_hi],
            "avg_sentence_words": [s_lo, s_hi],
            "cv_min": round(max(0.22, overall["cv"] * 0.85), 2),
            "block_sd_min": round(max(4.0, overall["block_sd"] * 0.75), 1),
            "double_newline_spacing": overall["double_newline_ratio"] >= 0.55,
            "emoji_max": int(round(overall["emoji_p90"])),
            "ends_with_question": overall["ends_with_question_ratio"] >= 0.50,
        },
        "spacing_and_layout": (
            f"Trung vị {overall['median_words']} từ/bài, khối TB {overall['avg_para_words']} từ "
            f"(bSD {overall['block_sd']}, CV {overall['cv']}), "
            f"{int(round(overall['double_newline_ratio'] * 100))}% bài tách dòng trống, "
            f"emoji trung vị {overall['emoji_median']}."
        ),
        "visual_language": (
            f"Tỷ lệ bài kèm ảnh {int(round(overall['image_ratio'] * 100))}% — ưu tiên ảnh thật hoặc sơ đồ tối giản, tránh ảnh AI bóng lộn."
        ),
        "hook_pattern": hook_label_map.get(top_hook, hook_label_map["direct_story"]),
        "psychology_insight": (
            f"Chưng cất định lượng ẩn danh từ {len(analyzed)} bài mẫu đạt chuẩn sạch (SlopScore TB {overall['avg_slop_score']}/100"
            + (f", nhóm Top 20% tương tác gấp {top_vs_bottom['engagement_multiplier']}x nhóm dưới)." if top_vs_bottom else ").")
        ),
    }

    return {
        "schema_version": VERSION,
        "name": name,
        "privacy": {
            "anonymized": True,
            "pii_tokens_redacted": total_redactions,
            "raw_quotes_stored": 0,
        },
        "corpus_summary": {
            "total_input": total_input,
            "kept_clean": len(analyzed),
            "skipped_short": skipped_short,
            "skipped_high_slop": skipped_slop,
            "skipped_long": skipped_long,
            "max_sample_slop": max_sample_slop,
        },
        "overall_metrics": overall,
        "hook_distribution": hook_dist,
        "top_vs_bottom": top_vs_bottom,
        "longitudinal": longitudinal,
        "voice_profile": voice_fp,
        "archetype_candidate": archetype_candidate,
    }


_FACT_CTX_STOPWORDS = frozenset({
    "và", "là", "của", "các", "những", "một", "được", "đã", "đang", "sẽ", "với", "cho",
    "từ", "đến", "về", "tại", "ở", "trong", "khi", "thì", "nhưng", "nên", "mà", "còn",
    "khoảng", "gần", "hơn", "dưới", "trên", "tới", "cỡ", "lên", "xuống", "đạt", "bằng",
    "the", "and", "of", "to", "in", "for", "at", "by", "from", "with", "is", "are", "was",
})


_FACT_COUNT_NOUN_RE = re.compile(
    rf"\b{_GROUPED_NUM}\s*(?:"
    r"đơn\s+hàng|vận\s+đơn|mã\s+hàng|hóa\s+đơn|giao\s+dịch|nhân\s+sự|nhân\s+viên|khách\s+hàng|cửa\s+hàng|"
    r"đơn|mã|bước|cột|tab|hộp|kiện|khách|chiếc|phiếu|thùng|tệp|file|dòng|lỗi|ca|cặp|luật|vòng|người|bàn|gói|mẫu|suất|điểm|lần|thẻ|slide|cái|"
    r"rows?|chunks?|errors?|failures?|rules?|weeks?|days?|hours?|minutes?|seconds?|tb|kb"
    r")(?![A-Za-zÀ-ỹ])"
    r"|\b(?:ngày|tháng)\s+\d{1,2}\b"
    r"|\b[a-z_][a-z0-9_]{1,24}=\d+(?:[.,]\d+)?\b",
    re.IGNORECASE,
)


def _extract_fact_occurrences(text: str) -> list[tuple[str, tuple[str, ...]]]:
    """Trích từng lần xuất hiện số liệu/mốc thời gian kèm ngữ cảnh chủ thể cục bộ cùng vế câu."""
    norm = unicodedata.normalize("NFC", text).lower()
    raw_spans: list[tuple[int, int, str]] = []
    for rx in (NUMBER_UNIT_RE, TIME_DATE_RE):
        for m in rx.finditer(norm):
            tok = re.sub(r"\s+", " ", m.group(0).strip())
            if tok:
                raw_spans.append((m.start(), m.end(), tok))
    raw_spans.sort(key=lambda x: (x[0], -(x[1] - x[0])))
    dedup_spans: list[tuple[int, int, str]] = []
    last_end = -1
    for s, e, tok in raw_spans:
        if s < last_end:
            continue
        dedup_spans.append((s, e, tok))
        last_end = e

    out: list[tuple[str, tuple[str, ...]]] = []
    for s, _e, tok in dedup_spans:
        # Lấy đoạn ngay trước số liệu trong cùng vế câu (ngăn bởi , ; : . ! ? xuống dòng)
        clause_start = 0
        for sep in ("\n", ".", "!", "?", ";", ",", ":"):
            pos = norm.rfind(sep, 0, s)
            if pos >= clause_start:
                clause_start = pos + 1
        prefix = norm[clause_start:s]
        p_words = [
            w for w in WORD_RE.findall(prefix)
            if len(w) >= 1 and not w.isdigit() and w not in _FACT_CTX_STOPWORDS
        ]
        anchor = tuple(p_words[-3:]) if p_words else ()
        out.append((tok, anchor))
    return out


def _extract_fact_tokens(text: str) -> set[str]:
    return {tok for tok, _ in _extract_fact_occurrences(text)}


def _detect_fact_context_swaps(
    occ_before: list[tuple[str, tuple[str, ...]]],
    occ_after: list[tuple[str, tuple[str, ...]]],
) -> list[dict[str, Any]]:
    """Phát hiện trường hợp giữ nguyên tập số nhưng đảo chủ thể/ngữ cảnh giữa 2 số liệu (vd: A 27%, B 40% -> A 40%, B 27%)."""
    b_map: dict[str, set[tuple[str, ...]]] = {}
    a_map: dict[str, set[tuple[str, ...]]] = {}
    for tok, anc in occ_before:
        if anc:
            b_map.setdefault(tok, set()).add(anc)
    for tok, anc in occ_after:
        if anc:
            a_map.setdefault(tok, set()).add(anc)

    common = sorted(set(b_map) & set(a_map))
    if len(common) < 2:
        return []

    swaps: list[dict[str, Any]] = []
    seen_pairs: set[tuple[str, str]] = set()
    for i, t1 in enumerate(common):
        for t2 in common[i + 1:]:
            if t1 == t2:
                continue
            # Kiểm tra t1 hiện mang ngữ cảnh cũ của t2 VÀ t2 hiện mang ngữ cảnh cũ của t1 (trong khi không còn giữ nguyên)
            t1_kept = bool(b_map[t1] & a_map[t1])
            t2_kept = bool(b_map[t2] & a_map[t2])
            if t1_kept and t2_kept:
                continue
            t1_took_t2 = bool(a_map[t1] & b_map[t2])
            t2_took_t1 = bool(a_map[t2] & b_map[t1])
            if t1_took_t2 and t2_took_t1:
                pair = (t1, t2)
                if pair not in seen_pairs:
                    seen_pairs.add(pair)
                    swaps.append({
                        "facts": [t1, t2],
                        "before_contexts": {t1: [" ".join(x) for x in sorted(b_map[t1])], t2: [" ".join(x) for x in sorted(b_map[t2])]},
                        "after_contexts": {t1: [" ".join(x) for x in sorted(a_map[t1])], t2: [" ".join(x) for x in sorted(a_map[t2])]},
                    })
    return swaps


def compare_before_after(
    before_text: str,
    after_text: str,
    *,
    genre: str = "general",
    voice_profile: dict[str, Any] | None = None,
    persona_profile: dict[str, Any] | None = None,
    dialect: str | None = None,
    include_custom_tells: bool = True,
) -> dict[str, Any]:
    """Đối chiếu Trước → Sau: đo delta SlopScore 7 chiều + bảo toàn số liệu, số lần xuất hiện và ghép cặp chủ thể cục bộ."""
    rep_before = analyze_text(before_text, label="before", genre=genre, voice_profile=voice_profile, persona_profile=persona_profile, dialect=dialect, include_custom_tells=include_custom_tells)
    rep_after = analyze_text(after_text, label="after", genre=genre, voice_profile=voice_profile, persona_profile=persona_profile, dialect=dialect, include_custom_tells=include_custom_tells)

    occ_before = _extract_fact_occurrences(before_text)
    occ_after = _extract_fact_occurrences(after_text)
    cnt_before = Counter(tok for tok, _ in occ_before)
    cnt_after = Counter(tok for tok, _ in occ_after)
    facts_before = set(cnt_before)
    facts_after = set(cnt_after)
    preserved = sorted(facts_before & facts_after)
    dropped = sorted(facts_before - facts_after)
    added = sorted(facts_after - facts_before)
    count_mismatches = [
        {"fact": tok, "before_count": cnt_before[tok], "after_count": cnt_after[tok]}
        for tok in preserved
        if cnt_before[tok] != cnt_after[tok]
    ]
    swapped_context_facts = _detect_fact_context_swaps(occ_before, occ_after)

    delta_slop = rep_after["slop_score"] - rep_before["slop_score"]
    delta_humanity = rep_after["humanity_score"] - rep_before["humanity_score"]
    delta_hard = rep_after["hard_errors"] - rep_before["hard_errors"]
    dim_deltas = {
        k: rep_after["dimensions"][k] - rep_before["dimensions"][k]
        for k in rep_before["dimensions"]
    }

    fact_drift = bool(dropped or added or swapped_context_facts)
    if fact_drift:
        verdict = "FACT_DRIFT_WARNING"
    elif delta_slop < 0 or (delta_hard < 0 and delta_slop <= 0):
        verdict = "IMPROVED"
    elif delta_slop == 0 and delta_hard == 0:
        verdict = "UNCHANGED"
    else:
        verdict = "REGRESSED"

    return {
        "version": VERSION,
        "genre": genre,
        "verdict": verdict,
        "slop_before": rep_before["slop_score"],
        "slop_after": rep_after["slop_score"],
        "delta_slop": delta_slop,
        "humanity_before": rep_before["humanity_score"],
        "humanity_after": rep_after["humanity_score"],
        "delta_humanity": delta_humanity,
        "hard_errors_before": rep_before["hard_errors"],
        "hard_errors_after": rep_after["hard_errors"],
        "delta_hard_errors": delta_hard,
        "dimension_deltas": dim_deltas,
        "cadence": {
            "cv_before": rep_before["metrics"].get("cv_sentence_words", 0.0),
            "cv_after": rep_after["metrics"].get("cv_sentence_words", 0.0),
            "words_before": rep_before["metrics"].get("total_words", 0),
            "words_after": rep_after["metrics"].get("total_words", 0),
        },
        "fact_preservation": {
            "safe": not fact_drift,
            "preserved_facts": preserved,
            "dropped_facts": dropped,
            "added_ungrounded_numbers": added,
            "count_mismatches": count_mismatches,
            "swapped_context_facts": swapped_context_facts,
            "verification_scope": "Đã kiểm tra bảo toàn token số liệu/mốc thời gian, số lần xuất hiện và ghép cặp chủ thể cục bộ; không thay thế việc xác minh nguồn dữ kiện bên ngoài.",
        },
        "before_passed": rep_before["passed"],
        "after_passed": rep_after["passed"],
    }


def format_compare_text(cmp_res: dict[str, Any]) -> str:
    icon = {"IMPROVED": "✅", "UNCHANGED": "➖", "REGRESSED": "❌", "FACT_DRIFT_WARNING": "⚠️"}.get(cmp_res["verdict"], "•")
    lines = [
        f"{icon} ĐỐI CHIẾU TRƯỚC → SAU ({cmp_res['genre']}) | Phán quyết: {cmp_res['verdict']}",
        f"   SlopScore: {cmp_res['slop_before']} → {cmp_res['slop_after']} ({cmp_res['delta_slop']:+d}) | Humanity: {cmp_res['humanity_before']} → {cmp_res['humanity_after']} ({cmp_res['delta_humanity']:+d})",
        f"   Lỗi cứng: {cmp_res['hard_errors_before']} → {cmp_res['hard_errors_after']} ({cmp_res['delta_hard_errors']:+d}) | CV nhịp câu: {cmp_res['cadence']['cv_before']} → {cmp_res['cadence']['cv_after']}",
    ]
    fp = cmp_res["fact_preservation"]
    if fp["safe"]:
        lines.append(f"   Bảo toàn dữ kiện thật: ✅ AN TOÀN (giữ nguyên {len(fp['preserved_facts'])} mốc số/thời gian).")
    else:
        if fp["dropped_facts"]:
            lines.append(f"   ⚠️ Rơi dữ kiện gốc: {', '.join(fp['dropped_facts'])}")
        if fp["added_ungrounded_numbers"]:
            lines.append(f"   ⚠️ Xuất hiện số liệu mới cần kiểm chứng: {', '.join(fp['added_ungrounded_numbers'])}")
    return "\n".join(lines)


def format_compare_markdown(cmp_res: dict[str, Any]) -> str:
    fp = cmp_res["fact_preservation"]
    lines = [
        f"## Đối chiếu Trước → Sau `unslop-text` (`{cmp_res['verdict']}`)",
        "",
        "| Chỉ số | Trước | Sau | Thay đổi |",
        "|---|---:|---:|---:|",
        f"| SlopScore (thấp hơn là tốt) | {cmp_res['slop_before']} | {cmp_res['slop_after']} | {cmp_res['delta_slop']:+d} |",
        f"| HumanityScore | {cmp_res['humanity_before']} | {cmp_res['humanity_after']} | {cmp_res['delta_humanity']:+d} |",
        f"| Lỗi cứng | {cmp_res['hard_errors_before']} | {cmp_res['hard_errors_after']} | {cmp_res['delta_hard_errors']:+d} |",
        f"| CV nhịp câu | {cmp_res['cadence']['cv_before']} | {cmp_res['cadence']['cv_after']} | {cmp_res['cadence']['cv_after'] - cmp_res['cadence']['cv_before']:+.3f} |",
        "",
        f"- **Bảo toàn dữ kiện gốc:** {'✅ An toàn' if fp['safe'] else '⚠️ Cảnh báo lệch số liệu'} "
        f"(giữ `{len(fp['preserved_facts'])}`, rơi `{len(fp['dropped_facts'])}`, mới thêm `{len(fp['added_ungrounded_numbers'])}`)",
        "",
        f"_Kiểm định bởi [unslop-text v{VERSION}]({REPO_URL}) ({BRAND_NAME}) · ⭐ Thả sao nếu hữu ích._",
    ]
    return "\n".join(lines)


def run_benchmark(eval_path: pathlib.Path | None = None) -> dict[str, Any]:
    """Chạy benchmark Precision / Recall / F1 / False Positive Rate trên bộ evals/evals.json."""
    ep = eval_path or (ROOT / "evals" / "evals.json")
    data = json.loads(ep.read_text(encoding="utf-8"))
    cases = data.get("cases", [])
    rules = load_rules()

    tp = fp = tn = fn = 0
    per_genre: dict[str, dict[str, int]] = {}
    slop_scores: list[int] = []
    clean_scores: list[int] = []

    for c in cases:
        genre = c.get("genre", "general")
        rep = analyze_text(c["input"], label=c["id"], genre=genre, rules_data=rules)
        score = rep["slop_score"]
        gstat = per_genre.setdefault(genre, {"cases": 0, "slop_cases": 0, "clean_cases": 0, "correct": 0})
        gstat["cases"] += 1

        if "min_score" in c:
            gstat["slop_cases"] += 1
            slop_scores.append(score)
            predicted_slop = score >= c["min_score"]
            if predicted_slop:
                tp += 1
                gstat["correct"] += 1
            else:
                fn += 1
        elif "max_score" in c:
            gstat["clean_cases"] += 1
            clean_scores.append(score)
            predicted_clean = score <= c["max_score"]
            if predicted_clean:
                tn += 1
                gstat["correct"] += 1
            else:
                fp += 1

    precision = tp / max(1, tp + fp)
    recall = tp / max(1, tp + fn)
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
    fpr = fp / max(1, fp + tn)
    return {
        "version": VERSION,
        "total_cases": len(cases),
        "confusion_matrix": {"tp": tp, "fp": fp, "tn": tn, "fn": fn},
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
        "false_positive_rate": round(fpr, 4),
        "avg_slop_case_score": round(statistics.mean(slop_scores), 1) if slop_scores else 0.0,
        "avg_clean_case_score": round(statistics.mean(clean_scores), 1) if clean_scores else 0.0,
        "separation_gap": round((statistics.mean(slop_scores) if slop_scores else 0.0) - (statistics.mean(clean_scores) if clean_scores else 0.0), 1),
        "by_genre": per_genre,
        "passed": (fp == 0 and fn == 0 and len(cases) >= 40),
    }


_BLOAT_PHRASES_RE = re.compile(
    r"(?:bắt\s+đầu\s+bằng\s+việc|có\s+thể\s+nói\s+(?:là|rằng)|thực\s+sự\s+là|một\s+cách\s+\w+|giúp\s+(?:cho\s+)?việc|tạo\s+thêm\s+cơ\s+hội|dành\s+thời\s+gian\s+để|bên\s+cạnh\s+đó|nhìn\s+chung|nói\s+tóm\s+lại|điều\s+quan\s+trọng\s+là|không\s+chỉ\s+[^,.\n]{3,35}\s+mà\s+còn)",
    FLAGS_IU,
)
_COLLOQUIAL_ALIVE_RE = re.compile(
    r"(?:\b(?:ko|đc|hông|hem|hơm|chớ|dồi|thiệt|vãi|sml|kkkk|keke|haha|hihi|huhu|hén|nhen|nghen|mấy\s+bồ|quí\s+dị|trời\s+ơi|bỏ\s+mẹ|bữa|nè|nha|gọn\s+ơ|quá\s+trời|mấy\s+(?:đứa|anh|chị|bạn|hôm|tháng|năm|lần|đơn|cái)|hồi\s+(?:đó|trước|sáng|chiều|tối|mới))\b|:\)|:D|:\)\)|\([^()]{6,65}\))",
    FLAGS_IU,
)


# ---------------------------------------------------------------------------
# Gen-5 Structural Anti-AI Slop Detectors (calibrated on 5,020 real posts: FPR <= 0.78%)
# + Raw-Note De-Polisher (subtractive grounding audit)
# ---------------------------------------------------------------------------
_G5B_MAXIM_RE = re.compile(
    r"(?:\b(?:trong\s+khi|thay\s+vì|chứ\s+không\s+phải|đâu\s+phải\s+vì)\b|"
    r"\bthì\b[^.\n]{4,60}[.;]\s*còn\b[^.\n]{4,60}\b(?:thì|chấm|nhìn)\b|"
    r"\bcàng\s+[^,.\n]{3,28},\s*càng\s+[^,.\n]{3,35}\b|"
    r"\b(?:ai|máy)\s+không\s+[^.\n]{4,40}\.\s*chỉ\s+có\s+bạn\b)",
    FLAGS_IU,
)
_G5B_TAIL_RE = re.compile(
    r"\b(?:đừng\s+vội|đừng\s+đi\s+mua|đừng\s+quên|muốn\s+bài\s+bớt|bỏ\s+bớt\s+mấy|"
    r"rồi\s+kể\s+cho\s+nó|bước\s+sau\s+khó\s+hơn|bài\s+học|mình\s+muốn\s+nói\s+thẳng\s+với)\b",
    FLAGS_IU,
)
_G5C_OPEN_RE = re.compile(
    r"^(?:tối\s+nay|đêm\s+qua|sáng\s+nay|cả\s+tháng\s+nay|mấy\s+tuần\s+nay|gần\s+\d+\s*giờ\s+sáng|\d+h\s+sáng)\b",
    FLAGS_IU,
)
_G5C_ESC_RE = re.compile(
    r"\b(?:chưa\s+hết|thậm\s+chí|đỉnh\s+điểm|tréo\s+ngoe|ngồi\s+cười\s+trừ)\b",
    FLAGS_IU,
)
_G5C_SELF_RE = re.compile(
    r"\b(?:thiệt\s+tình|hơi\s+quê|mắc\s+cười|cười\s+trừ|tới\s+giờ|kể\s+tiếp|con\s+số\s+\d+)\b",
    FLAGS_IU,
)
_G5D_SLANG_RE = re.compile(r"\b(?:ko|đc|dc|kh|bít)\b", re.U)
_G5D_ROUGH_RE = re.compile(r"(?:[,.][^\s\d\x22\x27\)\.]|\([^)]{3,45}\)|(.)\1{2,}|\x22[^\x22\n]{8,80}\x22)", re.U)


def _word_ngrams(text: str, n: int = 3) -> set[tuple[str, ...]]:
    toks = [w.lower() for w in WORD_RE.findall(text)]
    if len(toks) < n:
        return set()
    return {tuple(toks[i : i + n]) for i in range(len(toks) - n + 1)}


def gen5_depolish_scan(text: str, *, raw_notes: str | None = None) -> dict[str, Any]:
    """Quét 4 dấu vân tay Gen-5 AI Slop (G5A..G5D, FPR <0.8% trên 5.020 bài người thật) & kiểm tra giữ hồn ghi chú thô."""
    import statistics as _stats

    text = unicodedata.normalize("NFC", text)
    if raw_notes is not None:
        raw_notes = unicodedata.normalize("NFC", raw_notes)
    paras = [p.strip() for p in re.split(r"\n\s*\n", text.replace("\r\n", "\n").strip()) if p.strip()]
    words = WORD_RE.findall(text)
    wc_total = len(words)
    hits: list[dict[str, Any]] = []

    # G5A: Uniform paragraph & sentence cadence flatness (FPR 0.777%)
    if len(paras) >= 6 and wc_total >= 100:
        list_paras = sum(1 for p in paras if re.match(r"^(?:\d+[\.\):]|[-•*+])\s", p))
        if list_paras < 2:
            pwc = [len(WORD_RE.findall(p)) for p in paras]
            pm = _stats.mean(pwc) if pwc else 0.0
            if pm >= 12.0:
                pcv = _stats.pstdev(pwc) / pm
                sents = [s.strip() for s in re.split(r"[.!?…\n]+", text) if len(WORD_RE.findall(s)) >= 3]
                if len(sents) >= 6:
                    swc = [len(WORD_RE.findall(s)) for s in sents]
                    sm = _stats.mean(swc)
                    scv = (_stats.pstdev(swc) / sm) if sm > 0 else 1.0
                    if pcv < 0.38 and scv < 0.40:
                        hits.append({
                            "code": "G5A_UNIFORM_CADENCE_FLATNESS",
                            "detail": f"Độ dài đoạn (CV={pcv:.2f}) và câu (CV={scv:.2f}) đều tăm tắp kiểu máy.",
                            "cut_action": "Gộp 2 đoạn gần ý thành 1 khối dài hoặc cắt hẳn 1 đoạn thừa để phá nhịp đều.",
                        })

    # G5B: Maxim symmetry + lesson/advisory tail (FPR 0.199%)
    if wc_total >= 90 and len(paras) >= 4:
        tail3 = "\n".join(paras[-3:])
        sym_n = len(_G5B_MAXIM_RE.findall(text))
        if sym_n >= 2 and _G5B_TAIL_RE.search(tail3):
            hits.append({
                "code": "G5B_MAXIM_SYMMETRY_LESSON_TAIL",
                "detail": f"Lặp {sym_n} câu đối xứng châm ngôn + kết bài giảng giải/khuyên nhủ.",
                "cut_action": "Xóa thẳng đoạn đúc kết bài học ở cuối và phá bớt câu đối xứng 'trong khi / thay vì / thì... còn... thì'.",
            })

    # G5C: Formulaic 3-act arc (Time opener + Escalator + Self-deprecating callback tail, FPR 0.000%)
    if len(paras) >= 4:
        first_p = paras[0]
        tail2 = "\n".join(paras[-2:])
        if _G5C_OPEN_RE.search(first_p) and _G5C_ESC_RE.search(text) and _G5C_SELF_RE.search(tail2):
            hits.append({
                "code": "G5C_FORMULAIC_THREE_ACT_ARC",
                "detail": "Đủ cả 3 dấu khuôn truyện AI: mở bằng mốc thời gian + leo thang ('Chưa hết/Thậm chí') + kết tự giễu quay lại đầu bài.",
                "cut_action": "Cắt bỏ câu mở dựng cảnh thời gian và bỏ câu tự giễu đóng gói cuối bài; vào thẳng dữ kiện thật rồi dừng ngang.",
            })

    # G5D: Fake colloquial grafting (slang >=2 inside 100% textbook prose with 0 real roughness, FPR 0.239%)
    if len(paras) >= 4 and len(_G5D_SLANG_RE.findall(text)) >= 2 and not _G5D_ROUGH_RE.search(text):
        clean_caps = all(p[0].isupper() for p in paras if p and p[0].isalpha())
        clean_ends = all(p[-1] in ".?!" for p in paras)
        if clean_caps and clean_ends:
            hits.append({
                "code": "G5D_FAKE_COLLOQUIAL_GRAFTING",
                "detail": "Gài viết tắt (ko/đc/kh) lên nền 100% câu viết hoa & chấm chuẩn không có độ gồ ghề thật.",
                "cut_action": "Gỡ bớt viết tắt gài giả tạo hoặc đưa trích dẫn nguyên văn/chi tiết đời thật vào thay thế.",
            })

    grounding: dict[str, Any] | None = None
    if raw_notes and raw_notes.strip():
        ng_draft = _word_ngrams(text, 3)
        ng_notes = _word_ngrams(raw_notes, 3)
        overlap = (len(ng_draft & ng_notes) / max(1, len(ng_notes))) if ng_notes else 0.0
        invented_opener = bool(paras and _G5C_OPEN_RE.search(paras[0]) and not _G5C_OPEN_RE.search(raw_notes.strip()))
        invented_lesson = bool(len(paras) >= 2 and _G5B_TAIL_RE.search("\n".join(paras[-2:])) and not _G5B_TAIL_RE.search(raw_notes))
        grounding = {
            "raw_note_3gram_retention": round(overlap, 3),
            "invented_time_opener": invented_opener,
            "invented_lesson_tail": invented_lesson,
            "grounded": (overlap >= 0.25 and not invented_opener and not invented_lesson),
        }
        if invented_opener:
            hits.append({
                "code": "G5_INVENTED_OPENER",
                "detail": "Bịa thêm câu mở dựng mốc thời gian không hề có trong ghi chú thô.",
                "cut_action": "Xóa câu mở dựng cảnh, vào thẳng dữ kiện đầu tiên trong ghi chú thô.",
            })
        if invented_lesson:
            hits.append({
                "code": "G5_INVENTED_LESSON_TAIL",
                "detail": "Tự đắp thêm kết bài rút ra bài học không có trong ghi chú thô.",
                "cut_action": "Cắt bỏ đoạn đúc kết bài học ở cuối bài, dừng ngay khi hết ý từ ghi chú thô.",
            })

    return {
        "gen5_flags": hits,
        "gen5_count": len(hits),
        "raw_note_grounding": grounding,
        "depolish_mode": "SUBTRACTIVE_ONLY (cắt câu/bỏ đoạn thừa, không đắp thêm)",
    }

def humanize_line_audit(
    text: str,
    *,
    genre: str = "social",
    corpus_label: str | None = None,
    raw_notes: str | None = None,
    include_custom_tells: bool = True,
    target_archetype: str | None = None,
    dialect: str | None = None,
    report: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Phân tích từng dòng/từng đoạn để phẫu thuật Humanizer: chỉ rõ chữ thừa, văn giáo trình, truyện bịa & fake khẩu ngữ."""
    norm_text = unicodedata.normalize("NFC", text).replace("\r\n", "\n").replace("\r", "\n")
    rep = report if report is not None else analyze_text(
        norm_text,
        genre=genre,
        dialect=dialect,
        target_archetype=target_archetype,
        include_custom_tells=include_custom_tells,
    )
    raw_lines = norm_text.split("\n")
    numbered_lines = [(orig_idx, ln.strip()) for orig_idx, ln in enumerate(raw_lines, 1) if ln.strip()]
    line_issues: list[dict[str, Any]] = []
    bloat_hits_total = 0
    total_wc = len(WORD_RE.findall(norm_text))
    eff_arch = (target_archetype or "").strip().upper()
    allow_deep_para = eff_arch in {"AR-14", "AR-04"}
    for orig_line, ln in numbered_lines:
        wc = len(WORD_RE.findall(ln))
        flags: list[str] = []
        cuts: list[str] = []
        for m in _BLOAT_PHRASES_RE.finditer(ln):
            bloat_hits_total += 1
            flags.append(f"thừa chữ: '{m.group(0)}'")
            cuts.append(f"cắt gọn cụm '{m.group(0)}' thành động từ trực tiếp")
        # Check findings landing on this line
        ln_low = ln.lower()
        for f in rep.get("findings", []):
            snip = str(f.get("snippet") or "").strip().lower()
            if snip and snip[:25] in ln_low:
                rid = f.get("rule_id", "")
                if rid.startswith(("G3_", "G4_", "A7_", "A8_")):
                    flags.append(f"{rid}: {f.get('label', '')}")
                    sug = f.get("suggestion") or f.get("fix")
                    if sug:
                        cuts.append(str(sug))
        if genre in ("social", "micro_social") and (not allow_deep_para) and wc > 32 and total_wc < 260:
            flags.append(f"dòng dài ({wc} chữ) khó thở trên mobile")
            cuts.append("chẻ thành 2 câu ngắn hoặc cắt bỏ 25% chữ giải thích")
        if flags:
            line_issues.append({
                "line": orig_line,
                "words": wc,
                "text": ln[:140],
                "flags": list(dict.fromkeys(flags)),
                "surgical_cuts": list(dict.fromkeys(cuts)),
            })

    # Global fake-colloquial cosplay check (sticks 1 "tui" into stiff textbook prose without any real spoken voice)
    low_all = norm_text.lower()
    tui_cnt = len(re.findall(r"\btui\b", low_all))
    alive_cnt = len(_COLLOQUIAL_ALIVE_RE.findall(norm_text))
    global_flags: list[str] = []
    if tui_cnt >= 1 and alive_cnt == 0 and genre in ("social", "micro_social") and not _has_concrete_anchor(norm_text):
        global_flags.append(
            "Fake colloquial cosplay: có gắn chữ 'tui' nhưng 0 khẩu ngữ sống/tự giễu/ngoặc đơn/cười nhẹ — đọc vẫn như văn giáo trình dịch."
        )
    if genre in ("social", "general", "sales") and re.search(r"(?:^|\n)[^\S\n]*(?:chị|anh|cô)\s+chủ\s+(?:shop|quán|tiệm)", low_all):
        global_flags.append(
            "Tránh bịa truyện ngắn ngôi 3 ('Chị chủ shop...') trong bài chia sẻ chuyên sâu — dùng luận điểm gai góc + góc nhìn trực diện ngôi 1."
        )

    corpus_fit: dict[str, Any] | None = None
    if corpus_label:
        try:
            import unslop_corpus as corpus_mod
            corpus_fit = corpus_mod.corpus_fit(norm_text, corpus_label)
            if not corpus_fit.get("passed", False):
                score_fit = corpus_fit.get("fit_score", 0)
                global_flags.append(
                    f"Lệch giọng corpus '{corpus_label}' (fit_score={score_fit}/100) — cân chỉnh nhịp câu và từ vựng theo bài mẫu thật."
                )
        except Exception as exc:
            corpus_fit = {"label": corpus_label, "passed": False, "error": str(exc)}
            global_flags.append(f"Không kiểm tra được corpus '{corpus_label}': {exc}")

    g5 = gen5_depolish_scan(norm_text, raw_notes=raw_notes)
    for gf in g5["gen5_flags"]:
        global_flags.append(f"{gf['code']}: {gf['detail']} -> {gf['cut_action']}")

    tot_lines = max(1, len(numbered_lines))
    clean_ratio = max(0.0, 1.0 - (len(line_issues) / tot_lines))
    readiness = max(0, min(100, round(100 - rep["slop_score"] * 1.3 - len(line_issues) * 7 - len(global_flags) * 15)))
    return {
        "humanizer_readiness": readiness,
        "passed": (readiness >= 80 and len(global_flags) == 0 and rep["hard_errors"] == 0),
        "slop_score": rep["slop_score"],
        "total_lines": len(numbered_lines),
        "flagged_lines": len(line_issues),
        "bloat_hits": bloat_hits_total,
        "clean_line_ratio": round(clean_ratio, 3),
        "global_flags": global_flags,
        "corpus_fit": corpus_fit,
        "gen5_depolish": g5,
        "line_audit": line_issues,
        "next_action": (
            "Đạt độ mộc người thật — có thể qua Gate 6/6."
            if (readiness >= 80 and len(global_flags) == 0 and rep["hard_errors"] == 0)
            else "Chạy Pha 2 Phẫu Thuật Cắt Bớt (Subtractive De-Polish): xóa câu mở dựng cảnh, xóa kết bài học, cắt 20-30% chữ thừa ở các dòng bị gắn cờ rồi chấm lại."
        ),
    }
