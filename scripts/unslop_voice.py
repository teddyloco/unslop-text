#!/usr/bin/env python3
"""
unslop_voice.py — Voice Pack learner & exemplar-grounded write prompt cho unslop-text (AgentSea · Apache-2.0 · stdlib-only).

Tách khỏi chỉ số trung bình: dựng gói giọng thật tại `$UNSLOP_HOME/voices/<label>/pack.json` gồm:
  - exemplars: bài thật đã khử PII, chia 4 nhóm (micro, short, long, sales), xếp theo tương tác và lọc đa dạng MMR (3-gram Jaccard, lambda=0.7).
  - moves: thói quen viết đo trực tiếp từ corpus (kiểu mở bài, xưng hô, trợ từ cuối câu, code-mix Anh-Việt, emoji, nhịp câu/đoạn, mẫu CTA) kèm 6–10 gạch đầu dòng rõ ràng.
  - learned_bans: cụm 1–3 từ AI dùng vượt trội tính bằng weighted log-odds với informative Dirichlet prior (Monroe et al. 2008, z > 2.5, count ≥ 3), hoặc fallback sang luật lexical trong rules/rules.json khi không có mẫu AI.
  - build_write_prompt: dựng prompt tiếng Việt có dữ kiện khóa cứng, k bài mẫu thật gần nhất (BM25 qua retrieve_exemplars trên phạm vi pack), moves, cụm cấm và 5 luật cứng.
"""
from __future__ import annotations

import json
import math
import os
import pathlib
import re
import statistics
import sys
from collections import Counter
from typing import Any

_THIS_DIR = pathlib.Path(__file__).resolve().parent
if str(_THIS_DIR) not in sys.path:
    sys.path.insert(0, str(_THIS_DIR))

import unslop_core as core  # noqa: E402
import unslop_corpus as corpus  # noqa: E402
import unslop_persona as persona_mod  # noqa: E402

VOICE_PACK_SCHEMA = "unslop.voice_pack.v1"
FORMAT_BUCKETS: tuple[str, ...] = ("micro", "short", "long", "sales")
MMR_LAMBDA = 0.7
MAX_LEARNED_BANS = 40
LOG_ODDS_MIN_Z = 2.5
LOG_ODDS_MIN_COUNT = 3
MICRO_MAX_WORDS = 40
SHORT_MAX_WORDS = 150

OPENER_TYPES: tuple[str, ...] = ("question", "number_first", "first_person_story", "quote", "bold_claim")
OPENER_LABELS: dict[str, str] = {
    "question": "câu hỏi",
    "number_first": "mở bằng con số/mốc cụ thể",
    "first_person_story": "kể chuyện ngôi thứ nhất (mình/tôi/em/anh/tui + động từ)",
    "quote": "trích lời thoại/ngoặc kép",
    "bold_claim": "nhận định thẳng/vào trực diện",
}

PRONOUN_KEYS: tuple[str, ...] = ("mình", "tôi", "em", "anh", "chị", "tui", "bạn", "các bạn", "anh chị")
_PRONOUN_RE = re.compile(
    r"(?<![^\W_])(?:các\s+bạn|anh\s+chị|mình|tôi|em|anh|chị|tui|bạn)(?![^\W_])",
    re.IGNORECASE | re.UNICODE,
)

PARTICLE_KEYS: tuple[str, ...] = ("nha", "nhé", "á", "nè", "đó", "thôi", "luôn", "ha", "hen")
_PARTICLE_SET = frozenset(PARTICLE_KEYS)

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
_NON_VI_DIGRAPH_RE = re.compile(r"ea|ee|oo|ae|ei|ou")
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
    })
)
_EN_SHORT_LOANWORDS = frozenset({
    "ads", "app", "bot", "bug", "cap", "ceo", "chat", "chip", "crm", "cta", "dev", "doc",
    "erp", "fit", "hub", "kit", "kpi", "lag", "log", "mic", "mix", "net", "ops", "pic",
    "ping", "pro", "rep", "roi", "saas", "seo", "sub", "sync", "tag", "tech", "tip", "top",
    "vip", "web",
})

STOPWORDS: frozenset[str] = frozenset(corpus.FUNCTION_WORDS) | persona_mod._STOPWORDS_DIFF

FORMAT_LABELS: dict[str, str] = {
    "micro": "micro (<40 từ)",
    "short": "short (40–150 từ)",
    "long": "long (>150 từ)",
    "sales": "sales (có giá/CTA bán hàng)",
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


def _fmt_num(x: float) -> str:
    return f"{x:.1f}".rstrip("0").rstrip(".")


def _word_count(text: str) -> int:
    return len(core.WORD_RE.findall(text))


def is_sales_post(text: str) -> bool:
    return bool(SALES_PRICE_RE.search(text) or SALES_CTA_RE.search(text))


def classify_format(text: str, word_count: int | None = None) -> str:
    """Phân loại 1 bài vào đúng 1 trong 4 nhóm: sales, micro, short, long."""
    if is_sales_post(text):
        return "sales"
    wc = _word_count(text) if word_count is None else word_count
    if wc < MICRO_MAX_WORDS:
        return "micro"
    if wc <= SHORT_MAX_WORDS:
        return "short"
    return "long"


def _word_trigrams(tokens: list[str]) -> frozenset[tuple[str, ...]]:
    if not tokens:
        return frozenset()
    n = min(3, len(tokens))
    return frozenset(tuple(tokens[i:i + n]) for i in range(len(tokens) - n + 1))


def _jaccard(a: frozenset[tuple[str, ...]], b: frozenset[tuple[str, ...]]) -> float:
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
    lines = [ln.strip() for ln in text.split("\n") if ln.strip()]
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


def _is_english_token(tok: str) -> bool:
    if len(tok) < 2 or not tok.isascii() or not tok.isalpha():
        return False
    if tok in _VN_ASCII_IGNORE or corpus.LAUGH_RE.fullmatch(tok):
        return False
    if tok in _EN_SHORT_LOANWORDS:
        return True
    if tok not in _VI_OO_EXCEPTIONS and _NON_VI_DIGRAPH_RE.search(tok):
        return True
    return not _VI_ASCII_SYLLABLE_RE.fullmatch(tok)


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

    pron_shares: dict[str, float] = moves["pronoun_shares"]
    ranked_prons = sorted(((k, v) for k, v in pron_shares.items() if v > 0), key=lambda kv: (-kv[1], kv[0]))
    if ranked_prons:
        top_prons = ranked_prons[:3]
        p_str = ", ".join(f"'{k}' ({v:.0%})" for k, v in top_prons)
        bullets.append(f"Xưng hô: dùng chính {p_str}; giữ nhất quán suốt bài.")
    else:
        bullets.append("Xưng hô: hạn chế xưng ngôi thứ nhất/hai, kể thẳng sự việc.")

    particles: dict[str, float] = moves["particles_per_100_sentences"]
    top_part = sorted(((k, v) for k, v in particles.items() if v > 0), key=lambda kv: (-kv[1], kv[0]))[:4]
    if top_part:
        pt_str = ", ".join(f"'{k}' (~{_fmt_num(v)}/100 câu)" for k, v in top_part)
        bullets.append(f"Trợ từ cuối câu: thỉnh thoảng chốt câu bằng {pt_str}; không rải đều mọi câu.")
    else:
        bullets.append("Trợ từ cuối câu: không dùng nha/nhé/á/nè/đó/thôi/luôn/ha/hen ở cuối câu.")

    med_s = moves["median_sentence_words"]
    bullets.append(f"Độ dài câu: trung vị khoảng {_fmt_num(med_s)} từ/câu; xen câu ngắn gãy gọn với câu kể dài hơn.")

    med_p = moves["median_paragraph_sentences"]
    bullets.append(f"Độ dài đoạn: trung vị khoảng {_fmt_num(med_p)} câu/đoạn; tách ý thoáng, không dồn thành khối dày.")

    one_share = moves["one_sentence_paragraph_share"]
    if one_share < 0.15:
        bullets.append(f"Đoạn 1 câu: dùng ít (~{one_share:.0%} số đoạn), ưu tiên đoạn liền mạch nhiều câu.")
    else:
        bullets.append(f"Đoạn 1 câu: khoảng {one_share:.0%} số đoạn chỉ dài 1 câu để ngắt nhịp hoặc nhấn ý.")

    cm_rate = moves["english_code_mix_rate"]
    if cm_rate < 0.02:
        cm_note = "giữ thuần Việt, chỉ dùng từ tiếng Anh khi là thuật ngữ bắt buộc"
    elif cm_rate <= 0.12:
        cm_note = "chêm tự nhiên đúng mức như bài mẫu, không dịch gượng"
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
    particle_counts: Counter[str] = Counter()
    all_sent_lens: list[int] = []
    all_para_sents: list[int] = []
    total_words = 0
    total_alpha_words = 0
    english_words = 0
    total_emojis = 0
    ending_candidates: list[tuple[bool, float, str, str]] = []

    for d in docs:
        text = d["text"]
        toks = d["_tokens"]
        total_words += d["word_count"]
        total_emojis += len(core.EMOJI_RE.findall(text))
        for tok in toks:
            if any(ch.isalpha() for ch in tok):
                total_alpha_words += 1
                if _is_english_token(tok):
                    english_words += 1

        for m in _PRONOUN_RE.finditer(text.lower()):
            key = re.sub(r"\s+", " ", m.group(0)).strip()
            pron_counts[key] += 1

        sents = core.split_sentences(text)
        opener_counts[_classify_opener(text, sents)] += 1
        for s in sents:
            all_sent_lens.append(int(s["word_count"]))
            if s["words"]:
                last_w = s["words"][-1].lower()
                if last_w in _PARTICLE_SET:
                    particle_counts[last_w] += 1

        paras = [blk.strip() for blk in corpus.BLANK_SPLIT_RE.split(text) if blk.strip()]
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
                ending_candidates.append((not is_cta, -d["engagement"], d["_key"], clipped))

    opener_types = {k: round(opener_counts[k] / n_docs, 4) if n_docs else 0.0 for k in OPENER_TYPES}
    total_prons = sum(pron_counts.values())
    pronoun_shares = {k: round(pron_counts[k] / total_prons, 4) if total_prons else 0.0 for k in PRONOUN_KEYS}

    n_sents = len(all_sent_lens)
    raw_particles = [
        (k, round(particle_counts[k] * 100.0 / n_sents, 2) if n_sents else 0.0)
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
        "opener_types": opener_types,
        "pronoun_shares": pronoun_shares,
        "particles_per_100_sentences": particles_per_100,
        "english_code_mix_rate": round(english_words / total_alpha_words, 4) if total_alpha_words else 0.0,
        "emoji_per_100_words": round(total_emojis * 100.0 / total_words, 2) if total_words else 0.0,
        "median_sentence_words": round(float(statistics.median(all_sent_lens)), 2) if all_sent_lens else 0.0,
        "median_paragraph_sentences": round(float(statistics.median(all_para_sents)), 2) if all_para_sents else 0.0,
        "one_sentence_paragraph_share": round(sum(1 for c in all_para_sents if c == 1) / n_paras, 4) if n_paras else 0.0,
        "cta_style_examples": cta_examples,
    }
    moves["bullets"] = _format_moves_bullets(moves)
    return moves


def _count_ngrams_by_order(texts: list[str]) -> dict[int, Counter[tuple[str, ...]]]:
    """Đếm word 1..3-gram trong phạm vi từng câu để tránh nối từ qua ranh giới câu."""
    counts: dict[int, Counter[tuple[str, ...]]] = {1: Counter(), 2: Counter(), 3: Counter()}
    for text in texts:
        for sent in core.split_sentences(text):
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
            var = (1.0 / num_ai) + (1.0 / num_hu)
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


def _fallback_lexical_bans(limit: int = MAX_LEARNED_BANS) -> list[dict[str, Any]]:
    """Rút danh sách cụm lexical cấm trực tiếp từ rules/rules.json khi không có tệp mẫu AI."""
    rules_data = core.load_rules()
    candidates = [
        r for r in rules_data.get("rules", [])
        if r.get("dimension") == "lexical"
        and r.get("lang") == "vi"
        and (not r.get("genres_only") or "social" in r.get("genres_only", []))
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


def build_voice_pack(
    label: str,
    *,
    ai_samples_path: str | os.PathLike[str] | None = None,
    per_format: int = 4,
) -> dict[str, Any]:
    """Dựng Voice Pack từ corpus `label` đã ingest và lưu nguyên tử vào `<unslop_home>/voices/<label>/pack.json`."""
    label = corpus.validate_label(label)
    per_format = int(per_format)
    if per_format < 1:
        raise ValueError("per_format phải >= 1.")

    raw_docs = corpus._load_docs(label)
    if not raw_docs:
        raise ValueError(f"Corpus '{label}' rỗng; hãy chạy: unslop corpus ingest {label} <tệp.jsonl>")

    pii_redacted = 0
    dedup_by_key: dict[str, dict[str, Any]] = {}
    for row in raw_docs:
        raw_text = str(row.get("text") or "")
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
            continue
        toks = corpus._tokens(cleaned)
        dedup_by_key[key] = {
            "text": cleaned,
            "word_count": _word_count(cleaned),
            "engagement": eng,
            "_tokens": toks,
            "_grams": _word_trigrams(toks),
            "_key": key,
        }

    if not dedup_by_key:
        raise ValueError(f"Corpus '{label}' không còn bài hợp lệ sau khi khử PII.")

    # Sắp tất định theo khóa nội dung để đầu ra không phụ thuộc thứ tự dòng JSONL
    docs = [dedup_by_key[k] for k in sorted(dedup_by_key)]

    buckets: dict[str, list[dict[str, Any]]] = {b: [] for b in FORMAT_BUCKETS}
    for d in docs:
        buckets[classify_format(d["text"], d["word_count"])].append(d)

    exemplars = {
        b: _select_mmr(buckets[b], per_format, lam=MMR_LAMBDA)
        for b in FORMAT_BUCKETS
    }
    moves = _measure_moves(docs)

    if ai_samples_path is not None:
        ai_texts: list[str] = []
        for obj in corpus._read_jsonl([ai_samples_path]):
            raw_ai = corpus._record_text(obj, "text")
            if not raw_ai:
                continue
            cleaned_ai, _ = core.sanitize_for_learning(raw_ai)
            if cleaned_ai and core.WORD_RE.search(cleaned_ai):
                ai_texts.append(cleaned_ai)
        if not ai_texts:
            raise ValueError(f"Không có bài hợp lệ (trường 'text') trong tệp mẫu AI: {ai_samples_path}")
        learned_bans = compute_log_odds_bans(ai_texts, [d["text"] for d in docs])
        bans_source = "log_odds"
    else:
        learned_bans = _fallback_lexical_bans(limit=MAX_LEARNED_BANS)
        bans_source = "rules_fallback"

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
        "learned_bans_source": bans_source,
        "learned_bans": learned_bans,
    }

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
    return pack


def load_voice_pack(label: str) -> dict[str, Any]:
    """Đọc Voice Pack đã lưu cho `label`; không lộ đường dẫn máy trong thông báo lỗi."""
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
    return pack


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
                "engagement": float(item.get("engagement", 0.0)),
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
        # Nếu truy vấn không trùng từ khóa BM25, bù thêm phần còn lại theo thứ tự đã chọn sẵn của pack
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
        fallback_pool.sort(key=lambda row: (-float(row[1].get("engagement", 0.0)), corpus._text_key(str(row[1]["text"]))))
        _take_from_pool(fallback_pool, k - len(picked))

    return picked


def build_write_prompt(brief: dict[str, Any], label: str, fmt: str, *, k: int = 3) -> str:
    """Dựng prompt viết bài tiếng Việt bám bài mẫu thật (exemplar-grounded) từ Voice Pack."""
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
    for opt_field in ("audience", "goal", "cta"):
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

    label = corpus.validate_label(label)
    fmt_norm = str(fmt or "").strip().lower()
    if fmt_norm not in FORMAT_BUCKETS:
        raise ValueError(f"Định dạng không hợp lệ: {fmt!r}. Chọn một trong: {', '.join(FORMAT_BUCKETS)}.")
    k = int(k)
    if k < 1:
        raise ValueError("k phải >= 1.")

    pack = load_voice_pack(label)
    query = " ".join([topic, *facts[:3], audience, goal]).strip()
    chosen_exemplars = _pick_pack_exemplars(pack, label, fmt_norm, query, k, target_words)

    moves = pack.get("moves") or {}
    bullets = [str(b).strip() for b in (moves.get("bullets") or []) if str(b).strip()][:10]
    bans_raw = pack.get("learned_bans") or []
    ban_phrases = [
        str(item["phrase"]).strip() if isinstance(item, dict) else str(item).strip()
        for item in bans_raw
    ]
    ban_phrases = [p for p in ban_phrases if p]

    lines: list[str] = [
        f"Hãy viết 1 bài tiếng Việt theo đúng giọng của voice pack `{label}`.",
        "",
        "## BRIEF",
        f"- Chủ đề: {topic}",
        f"- Định dạng: {FORMAT_LABELS[fmt_norm]}",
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
        "## DỮ KIỆN BẮT BUỘC — không bịa thêm số liệu/tên/giá",
        "Giữ đúng và đủ các dữ kiện dưới đây; tuyệt đối không bịa thêm số liệu/tên/giá.",
    ])
    if facts:
        for fact in facts:
            lines.append(f"- {fact}")
    else:
        lines.append("- (Không có dữ kiện riêng trong brief; không bịa thêm số liệu/tên/giá.)")

    lines.extend([
        "",
        "## BÀI THẬT MẪU — học giọng, nhịp, cách mở, KHÔNG chép câu",
    ])
    if chosen_exemplars:
        for idx, (b_name, item) in enumerate(chosen_exemplars, 1):
            wc = item.get("word_count") or _word_count(str(item["text"]))
            note = b_name if b_name == fmt_norm else f"{b_name}, mượn từ nhóm khác"
            lines.append(f"### Mẫu {idx} ({note} · {wc} từ)")
            lines.append(str(item["text"]).strip())
            lines.append("")
        if lines[-1] == "":
            lines.pop()
    else:
        lines.append("(Voice pack chưa có bài mẫu.)")

    lines.extend([
        "",
        "## THÓI QUEN VIẾT CẦN BÁM (6–10 điểm)",
    ])
    for bullet in bullets:
        lines.append(f"- {bullet}")

    lines.extend([
        "",
        "## DANH SÁCH KHÔNG DÙNG",
        "Tuyệt đối không dùng các từ/cụm từ sau:",
    ])
    if ban_phrases:
        for i in range(0, len(ban_phrases), 6):
            lines.append("- " + " · ".join(ban_phrases[i:i + 6]))
    else:
        lines.append("- (Không có cụm riêng vượt ngưỡng; vẫn giữ 5 luật cứng bên dưới.)")

    lines.extend([
        "",
        "## 5 LUẬT CỨNG",
        "1. Mở bài bằng một khoảnh khắc, con số hoặc con người cụ thể — không mở bằng câu nhận định chung chung.",
        '2. Không dùng câu bản lề "có một điều/chuyện ... hơn ...:", không dùng "không phải X mà là Y", không liệt kê bộ ba (A, B và C), không mở bài bằng "Với [ngành]...".',
        "3. Viết đúng cách tác giả các bài mẫu nói chuyện ngoài đời, không dựng bố cục bài văn/essay gọn gàng kiểu sách giáo khoa.",
        "4. Thay đổi độ dài đoạn linh hoạt giống các bài mẫu (xen đoạn ngắn và đoạn dài tự nhiên).",
        "5. Kết bài theo đúng kiểu các bài mẫu kết (không thêm đoạn răn dạy hay tóm tắt thừa).",
        "",
        "## ĐẦU RA",
        "Chỉ trả về bài viết hoàn chỉnh cuối cùng. Không giải thích, không tiêu đề thừa, không ghi chú trước hoặc sau bài.",
    ])
    return "\n".join(lines)


def format_voice_pack_summary(pack: dict[str, Any]) -> str:
    """Tóm tắt gọn tiếng Việt của Voice Pack cho lệnh CLI `unslop voice-pack show`."""
    label = pack["label"]
    counts = pack.get("format_counts") or {}
    ex_counts = {b: len((pack.get("exemplars") or {}).get(b) or []) for b in FORMAT_BUCKETS}
    bucket_str = " · ".join(f"{b}={ex_counts[b]}/{counts.get(b, ex_counts[b])}" for b in FORMAT_BUCKETS)
    bans = pack.get("learned_bans") or []
    src = pack.get("learned_bans_source", "rules_fallback")
    lines = [
        f"Voice pack '{label}' ({pack.get('doc_count', 0)} bài · đã khử {pack.get('pii_redacted', 0)} PII · MMR lambda={pack.get('mmr_lambda', MMR_LAMBDA)})",
        f"  Tệp: {voice_pack_path(label)}",
        f"  Bài mẫu (giữ/tổng): {bucket_str}",
        f"  Thói quen viết ({len((pack.get('moves') or {}).get('bullets') or [])} điểm):",
    ]
    for b in (pack.get("moves") or {}).get("bullets") or []:
        lines.append(f"    - {b}")
    lines.append(f"  Cụm cấm ({len(bans)} · nguồn: {src}):")
    if bans:
        preview = []
        for item in bans[:12]:
            ph = item["phrase"]
            z = item.get("z")
            preview.append(f"{ph} (z={z})" if z is not None else ph)
        lines.append("    " + ", ".join(preview) + (" ..." if len(bans) > 12 else ""))
    return "\n".join(lines)
