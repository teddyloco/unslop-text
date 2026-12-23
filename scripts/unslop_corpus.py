#!/usr/bin/env python3
"""
unslop_corpus.py — Corpus Style Engine cho unslop-text v7.2.0 (AgentSea · Apache-2.0 · zero-dependency).

Học văn phong người thật từ kho bài riêng (hàng nghìn bài FB/Substack dạng JSONL) và chấm bản nháp:
  - extract_features(text)      ~43 đặc trưng văn phong tiếng Việt (hình dòng/đoạn, nhịp câu, dấu câu,
                                  emoji/hashtag, đại từ, trợ từ, viết tắt đời thường, độ đa dạng từ, từ nối văn AI).
  - build_profile(docs)         Phân vị p10..p90 cho toàn kho & nhóm top 20% tương tác + Burrows mean/std hư từ.
  - ingest / list_corpora / remove
                                  Lưu tại $UNSLOP_HOME/corpora/<label>/ (mặc định ~/.unslop):
                                    profile.json  — chỉ số liệu thống kê, KHÔNG chứa văn bản gốc
                                    docs.jsonl    — văn bản gốc riêng tư (chỉ dùng lấy bài mẫu tham chiếu)
                                    shingles.bin  — băm 8-gram từ (đo rủi ro chép nguyên văn)
  - corpus_fit(text, label)     Điểm khớp 0–100 + gợi ý sửa ngắn tiếng Việt.
  - retrieve_exemplars(...)     BM25 + cộng điểm log-tương tác.
  - copy_risk(text, label)      Tỷ lệ 8-gram của nháp trùng kho bài.
  - train_humanness / score_humanness
                                  Hồi quy logistic thuần Python, ngưỡng p_human giữ FPR (người thật bị gắn AI) ≤ 5%.
"""
from __future__ import annotations

import array
import bisect
import datetime as dt
import hashlib
import json
import math
import os
import pathlib
import random
import re
import secrets
import shutil
import statistics
import sys
import tempfile
import unicodedata
from collections import Counter
from operator import mul
from typing import Any, Callable, Iterable, Iterator

import unslop_core as core
from unslop_persona import (
    _persona_file_path as persona_file_path,
    atomic_write_bytes as _atomic_write,
    get_unslop_home as unslop_home,
    sanitize_slug,
)

LABEL_RE = re.compile(r"[a-z0-9_-]{1,40}")
DEFAULT_FIT_THRESHOLD = 60
DEFAULT_COPY_THRESHOLD = 0.15
DEFAULT_MAX_FPR = 0.05
SHINGLE_SIZE = 8
TOP_SHARE = 0.2
MIN_TOP_DOCS = 5
QUANTILE_LEVELS = (0.1, 0.25, 0.5, 0.75, 0.9)
BURROWS_STD_FLOOR = 1.0
BURROWS_Z_CAP = 3.0
SPLIT_HALF_MIN_DOCS = 10
QUANTILE_WEIGHT = 0.7
BURROWS_WEIGHT = 0.3
ENGAGEMENT_BOOST = 0.3
BM25_K1 = 1.5
BM25_B = 0.75
SLOP_HYGIENE_MAX_SAMPLES = 200
SLOP_HYGIENE_SCORE_THRESHOLD = 20
SLOP_HYGIENE_MEDIUM_RATIO = 0.15
SLOP_HYGIENE_HIGH_RATIO = 0.30

BLANK_SPLIT_RE = re.compile(r"\n[ \t]*\n")
BULLET_LINE_RE = re.compile(r"^\s*[-•*+–]\s+")
NUMBERED_LINE_RE = re.compile(r"^\s*\d{1,2}[.)/]\s+")
ELLIPSIS_RE = re.compile(r"\.{2,}|…")
PERIOD_RE = re.compile(r"(?<![.\d])\.(?![.\d])")
DASH_RE = re.compile(r"[—–]|\s-\s")
QUOTE_CHAR_RE = re.compile(r"[\"“”]")
EMOTICON_RE = re.compile(r"[:=;]\)+|[:=;]\(+|[:=;]D\b|\^\^|<3")
HASHTAG_RE = re.compile(r"#[^\W_]\w*")
MARKDOWN_RE = re.compile(r"\*\*[^*\n]+\*\*|^\s*#{1,6}\s", re.MULTILINE)
NUMBER_RE = re.compile(r"\d+(?:[.,]\d+)*")
LAUGH_RE = re.compile(r"(?:ha){2,}|(?:hi){2,}|(?:he){2,}|k{2,}|hix|huhu|kaka|keke")
# Đặc trưng cấu trúc hay gặp ở văn AI "đã gọt": kết răn dạy, câu hỏi mời tương tác, bộ ba, đối xứng
MORAL_RE = re.compile(
    r"(?<![^\W_])(?:hãy|đừng|điều quan trọng|quan trọng nhất|nên nhớ|bài học|suy cho cùng|rốt cuộc|"
    r"chúng ta cần|chúng ta nên|ai cũng nên|mỗi người|hành trình)(?![^\W_])"
)
CTA_RE = re.compile(
    r"(?<![^\W_])(?:bạn thì sao|bạn nghĩ sao|còn bạn|bạn đã từng|mọi người thấy sao|mọi người nghĩ sao|"
    r"bình luận|comment|để lại|kể cho mình|kể cho tui|chia sẻ cùng)(?![^\W_])"
)
TRIAD_RE = re.compile(r"[^\W\d_][^,;:.!?\n]{0,30}, [^,;:.!?\n]{1,30},? (?:và|hoặc|hay|lẫn|cùng) [^,;:.!?\n]{1,30}")
PARALLEL_RE = re.compile(
    r"(?<![^\W_])(?:không phải|không chỉ|không nằm ở|chẳng phải)(?![^\W_])[^.!?\n]{1,80}?(?<![^\W_])mà(?![^\W_])"
)
THOUSANDS_RE = re.compile(r"\d{1,3}(?:\.\d{3})+")
# Văn "kể chuyện AI mềm": so sánh giải thích, dựng cảnh giả định, câu mở phiếm chỉ, kết hai vế "Còn …"
SIMILE_RE = re.compile(r"(?<![^\W_])(?:giống như|giống hệt|chẳng khác gì|như thể|tựa như|y như)(?![^\W_])")
IMAGINE_RE = re.compile(r"(?<![^\W_])(?:hình dung|tưởng tượng)(?![^\W_])")
VAGUE_OPEN_RE = re.compile(r"(?:có những|có một|có lúc|có khi|đôi khi|hình dung|tưởng tượng)(?![^\W_])")
DIARY_OPEN_RE = re.compile(
    r"^(?:chiều|tối|sáng|trưa|đêm|hôm|cuối tuần)\s+(?:nay|qua|kia|trước),?\s+"
    r"(?:mình|tôi|tui|em)\s+(?:mở lại|ngồi lại|lục lại|nhìn lại|dọn lại|lật lại|đọc lại|ngẫm lại)(?![^\W_])"
)
VAGUE_PEOPLE_CLAUSE_RE = re.compile(
    r"(?:^|(?<=[.!?\n])|\s)(?:có (?:người|anh|chị|em|bạn|bữa|lúc|khi)|cũng có (?:người|những người|cuộc)|người thì)\s+[^.!?\n]{4,70}"
)
DIALOGUE_LINE_RE = re.compile(
r'^\s*(?:["“\'—–-]|(?:anh|chị|em|bạn|khách|sếp|thầy|cô|bà|ông|tui|mình)\s+(?:nói|hỏi|nhắn|kêu|bảo)\s*:)'
)

PRON_TUI = frozenset({"tui"})
PRON_TOI = frozenset({"tôi"})
PRON_MINH = frozenset({"mình"})
PRON_EM = frozenset({"em"})
PRON_ANH_CHI = frozenset({"anh", "chị"})
PRON_AUDIENCE = frozenset({"bạn"})
PRON_AUDIENCE_BIGRAMS = frozenset({"mọi người", "cả nhà", "quý vị"})
PARTICLES_SOUTH = frozenset({"nha", "nhen", "nè", "hen", "nghen", "á", "nhá", "ha"})
PARTICLES = frozenset({"nhé", "đó", "luôn", "thôi", "nhỉ", "chứ", "ạ", "vậy", "ơi", "đâu", "hả", "lắm"})
CASUAL_SPELLINGS = frozenset({
    "ko", "k", "hok", "hông", "hong", "khum", "hum", "đc", "dc", "đk", "j", "z", "zậy", "ntn",
    "mn", "mng", "ng", "ok", "oke", "okie", "vs", "bít", "nhìu", "iu", "thui", "trùi", "cx",
})
AI_CONNECTORS = (
    "bên cạnh đó", "mặt khác", "hơn nữa", "ngoài ra", "tuy nhiên", "do đó", "vì vậy", "nhìn chung",
    "tóm lại", "qua đó", "không chỉ", "mà còn", "đặc biệt là", "điều này", "quan trọng hơn",
    "trong bối cảnh", "có thể nói", "nói cách khác", "hãy cùng", "nhằm", "góp phần", "đóng vai trò",
    "một cách",
)
AI_CONNECTOR_RE = re.compile(
    r"(?<![^\W_])(?:" + "|".join(re.escape(c) for c in sorted(AI_CONNECTORS, key=len, reverse=True)) + r")(?![^\W_])"
)
# Hư từ 1 âm tiết cho Burrows Delta (đồng thời là stopword khi xếp hạng BM25)
FUNCTION_WORDS = (
    "và", "là", "của", "các", "những", "một", "được", "đã", "đang", "sẽ", "với", "cho", "từ", "đến",
    "về", "tại", "ở", "trong", "khi", "thì", "nhưng", "nên", "mà", "còn", "này", "đó", "có", "không",
    "rất", "quá", "cũng", "vẫn", "như", "để", "hay", "rồi", "lại", "ra", "vào", "nếu", "vì", "bị",
    "cái", "chỉ", "thôi", "luôn", "nha", "nhé", "á", "ạ", "nè", "chứ", "vậy", "đi", "lắm", "nữa",
    "mới", "thật", "thế",
)
_FUNCTION_INDEX = {w: i for i, w in enumerate(FUNCTION_WORDS)}
_BM25_STOP = frozenset(FUNCTION_WORDS)

FEATURE_LABELS: dict[str, str] = {
    "words_log": "Độ dài bài (log số chữ)",
    "lines": "Số dòng có chữ",
    "blank_line_ratio": "Tỷ lệ dòng trống",
    "one_line_para_ratio": "Tỷ lệ đoạn chỉ 1 dòng",
    "para_words_mean": "Số chữ trung bình mỗi đoạn",
    "para_words_max": "Số chữ đoạn dài nhất",
    "line_words_mean": "Số chữ trung bình mỗi dòng",
    "sent_len_mean": "Độ dài câu trung bình",
    "sent_len_median": "Độ dài câu trung vị",
    "sent_len_std": "Độ lệch độ dài câu",
    "burstiness": "Độ giật nhịp câu (std/mean)",
    "short_sent_ratio": "Tỷ lệ câu ngắn ≤ 5 chữ",
    "lowercase_start_ratio": "Tỷ lệ câu mở bằng chữ thường",
    "question_ratio": "Tỷ lệ câu hỏi",
    "comma_p100": "Dấu phẩy /100 chữ",
    "period_p100": "Dấu chấm /100 chữ",
    "exclaim_p100": "Dấu ! /100 chữ",
    "question_p100": "Dấu ? /100 chữ",
    "ellipsis_p100": "Dấu ... /100 chữ",
    "colon_p100": "Dấu : /100 chữ",
    "dash_p100": "Gạch ngang /100 chữ",
    "quote_p100": "Ngoặc kép /100 chữ",
    "paren_p100": "Ngoặc đơn /100 chữ",
    "emoji_p100": "Emoji /100 chữ",
    "emoticon_p100": "Mặt cười :)) /100 chữ",
    "hashtag_p100": "Hashtag /100 chữ",
    "digit_p100": "Con số /100 chữ",
    "bullet_line_ratio": "Tỷ lệ dòng gạch đầu dòng",
    "numbered_line_ratio": "Tỷ lệ dòng đánh số",
    "markdown_p100": "Markdown (**đậm**, #) /100 chữ",
    "caps_word_ratio": "Tỷ lệ chữ VIẾT HOA",
    "pron_tui_p100": "Xưng 'tui' /100 chữ",
    "pron_toi_p100": "Xưng 'tôi' /100 chữ",
    "pron_minh_p100": "Xưng 'mình' /100 chữ",
    "pron_em_p100": "Xưng 'em' /100 chữ",
    "pron_anh_chi_p100": "Gọi 'anh/chị' /100 chữ",
    "pron_audience_p100": "Gọi 'bạn/mọi người/cả nhà' /100 chữ",
    "particle_south_p100": "Trợ từ nha/nè/hen/á /100 chữ",
    "particle_p100": "Trợ từ nhé/đó/luôn/thôi/nhỉ /100 chữ",
    "casual_spelling_p100": "Viết tắt đời thường ko/mn/đc /100 chữ",
    "laugh_p100": "Tiếng cười hihi/haha /100 chữ",
    "ttr": "Độ đa dạng từ (MATTR-50)",
    "ai_connector_p100": "Từ nối văn AI /100 chữ",
    "moral_ending": "Kết bài răn dạy/khuyên đời (hãy/đừng/bài học…)",
    "cta_ending": "Kết bằng câu hỏi/lời mời tương tác",
    "triad_p100": "Liệt kê bộ ba (A, B và C / 3 gạch đầu dòng) /100 chữ",
    "parallel_p100": "Câu đối xứng 'không phải X mà Y' /100 chữ",
    "anaphora_ratio": "Tỷ lệ câu liền nhau mở cùng một chữ",
    "para_sent_cv": "Độ so le độ dài câu trong đoạn (CV)",
    "round_number_ratio": "Tỷ lệ số tròn (chia hết cho 5)",
}
FEATURE_NAMES: tuple[str, ...] = tuple(FEATURE_LABELS)
CLASSIFIER_FEATURES: tuple[str, ...] = FEATURE_NAMES + tuple(f"fw:{w}" for w in FUNCTION_WORDS)
# Chỉ mô hình humanness dùng thêm nhóm này; hồ sơ corpus & mô hình calibrate giữ nguyên FEATURE_NAMES
# (không bắt nạp lại kho cũ). Mô hình humanness cũ thiếu các tên này vẫn chấm được.
STORY_FEATURE_LABELS: dict[str, str] = {
    "multi_sent_para_ratio": "Tỷ lệ đoạn ≥ 3 câu",
    "simile_p100": "So sánh 'giống như/như thể/chẳng khác gì' /100 chữ",
    "imagine_p100": "Dựng cảnh 'hình dung/tưởng tượng' /100 chữ",
    "vague_opener": "Câu mở phiếm chỉ (Có những/Có một/Đôi khi/Hình dung…)",
    "two_sided_close": "Đoạn cuối 2–3 câu có vế 'Còn …' đối xứng",
    "hook_words": "Số chữ dòng mở đầu (hook)",
    "wall_para_ratio": "Tỷ lệ đoạn dài ≥ 45 chữ ('viết cục')",
    "short_para_ratio": "Tỷ lệ đoạn ngắn ≤ 18 chữ",
    "para_len_cv": "Độ biến thiên độ dài đoạn (CV)",
    "dialogue_ratio": "Tỷ lệ dòng thoại / trích dẫn",
    "diary_opener": "Mở bài kiểu nhật ký an toàn ('Chiều nay mình mở lại…')",
    "vague_people_anaphora_p100": "Lặp liệt kê phiếm chỉ 'Có người… Có người…' /100 chữ",
    "concrete_anchor_p100": "Mốc/số liệu cụ thể /100 chữ",
}
STORY_FEATURE_NAMES: tuple[str, ...] = tuple(STORY_FEATURE_LABELS)
HUMANNESS_FEATURES: tuple[str, ...] = FEATURE_NAMES + STORY_FEATURE_NAMES
HUMANNESS_SCHEMA = "unslop.humanness_model.v1"


def _engagement(row: dict[str, Any]) -> float:
    """Điểm tương tác hữu hạn, không âm (NaN/Infinity/âm → 0) để JSON xuất ra luôn hợp lệ."""
    eng = core._extract_engagement(row)
    return max(0.0, eng) if math.isfinite(eng) else 0.0


def _is_number(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _validate_linear_model(model: Any, feature_names: tuple[str, ...] | None, what: str) -> None:
    """Kiểm schema mô hình logistic đã lưu; sai → ValueError (không lộ đường dẫn tệp)."""
    names = model.get("feature_names") if isinstance(model, dict) else None
    ok = (
        isinstance(names, list)
        and bool(names)
        and all(isinstance(f, str) for f in names)
        and len(set(names)) == len(names)
        and (list(feature_names) == names if feature_names else set(names) <= set(HUMANNESS_FEATURES))
        and all(
            isinstance(model.get(k), list) and len(model[k]) == len(names) and all(_is_number(v) for v in model[k])
            for k in ("mean", "std", "weights")
        )
        and all(v > 0 for v in model["std"])
        and _is_number(model.get("bias"))
    )
    if not ok:
        raise ValueError(f"{what} không hợp lệ hoặc tạo bởi phiên bản khác; hãy huấn luyện lại.")


# ---------------------------------------------------------------- tiện ích chung

def _nfc(text: str) -> str:
    return unicodedata.normalize("NFC", str(text or "")).replace("\r\n", "\n").replace("\r", "\n")


def _tokens(text: str) -> list[str]:
    return [w.lower() for w in core.WORD_RE.findall(_nfc(text))]


def _quantile(sorted_vals: list[float], q: float) -> float:
    n = len(sorted_vals)
    if n == 0:
        return 0.0
    pos = (n - 1) * q
    lo = int(math.floor(pos))
    hi = min(lo + 1, n - 1)
    return sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * (pos - lo)


def _quantiles(values: Iterable[float]) -> list[float]:
    ordered = sorted(values)
    return [round(_quantile(ordered, q), 6) for q in QUANTILE_LEVELS]


def _sigmoid(z: float) -> float:
    if z >= 0:
        return 1.0 / (1.0 + math.exp(-z))
    e = math.exp(z)
    return e / (1.0 + e)


def _mattr(tokens: list[str], window: int = 50) -> float:
    n = len(tokens)
    if n == 0:
        return 0.0
    if n <= window:
        return len(set(tokens)) / n
    counts = Counter(tokens[:window])
    uniq = len(counts)
    total = uniq
    for i in range(window, n):
        out = tokens[i - window]
        counts[out] -= 1
        if counts[out] == 0:
            uniq -= 1
        inn = tokens[i]
        if counts[inn] == 0:
            uniq += 1
        counts[inn] += 1
        total += uniq
    return total / ((n - window + 1) * window)


def _function_freqs(tokens: list[str]) -> list[float]:
    freqs = [0.0] * len(FUNCTION_WORDS)
    for t in tokens:
        idx = _FUNCTION_INDEX.get(t)
        if idx is not None:
            freqs[idx] += 1.0
    scale = 1000.0 / len(tokens) if tokens else 0.0
    return [f * scale for f in freqs]


def validate_label(label: str) -> str:
    raw = str(label or "").strip()
    if not LABEL_RE.fullmatch(raw):
        raise ValueError(f"Nhãn corpus không hợp lệ: {label!r}. Chỉ dùng a-z, 0-9, '-', '_' (1–40 ký tự).")
    return raw


_MANAGED_CORPUS_FILES = frozenset({"docs.jsonl", "shingles.bin", "profile.json"})


def _corpus_dir(label: str) -> pathlib.Path:
    root = unslop_home() / "corpora"
    if root.is_symlink():
        raise ValueError("Thư mục corpora không hợp lệ (không chấp nhận symlink).")
    safe = validate_label(label)
    cdir = root / safe
    if cdir.is_symlink():
        raise ValueError(f"Thư mục corpus '{safe}' không hợp lệ (không chấp nhận symlink).")
    resolved_root = root.resolve()
    resolved_cdir = cdir.resolve()
    if resolved_cdir == resolved_root or not resolved_cdir.is_relative_to(resolved_root):
        raise ValueError("Đường dẫn corpus nằm ngoài thư mục hợp lệ.")
    return cdir


def _models_dir() -> pathlib.Path:
    return unslop_home() / "models"


def _read_jsonl(paths: Iterable[str | os.PathLike[str]]) -> Iterator[dict[str, Any]]:
    for raw_path in paths:
        p = pathlib.Path(raw_path)
        if not p.is_file():
            raise FileNotFoundError(f"Không tìm thấy tệp JSONL: {p}")
        try:
            with p.open("r", encoding="utf-8") as fh:
                for lineno, line in enumerate(fh, 1):
                    if not line.strip():
                        continue
                    try:
                        obj = json.loads(line)
                    except json.JSONDecodeError as exc:
                        raise ValueError(f"{p}:{lineno} không phải JSON hợp lệ ({exc.msg}).") from exc
                    if not isinstance(obj, dict):
                        raise ValueError(f"{p}:{lineno} phải là đối tượng JSON (có trường văn bản).")
                    yield obj
        except UnicodeDecodeError:
            raise ValueError(f"{p} không phải tệp UTF-8 hợp lệ.") from None


def _record_text(obj: dict[str, Any], text_field: str) -> str:
    val = obj.get(text_field)
    return _nfc(val).strip() if isinstance(val, str) else ""


# ---------------------------------------------------------------- đặc trưng văn phong

def extract_features(text: str, *, story: bool = False) -> dict[str, float]:
    """Trích ~50 đặc trưng văn phong & cấu trúc tiếng Việt, tất định (cùng đầu vào → cùng đầu ra).

    `story=True` trả thêm STORY_FEATURE_NAMES (văn kể chuyện AI mềm) cho mô hình humanness.
    """
    norm = _nfc(text).strip()
    raw_lines = norm.split("\n") if norm else []
    lines = [ln for ln in raw_lines if ln.strip()]
    words = core.WORD_RE.findall(norm)
    toks = [w.lower() for w in words]
    n = len(toks)
    per100 = 100.0 / n if n else 0.0
    n_lines = len(lines)

    paras = [blk for blk in BLANK_SPLIT_RE.split(norm) if blk.strip()] if norm else []
    para_words = [len(core.WORD_RE.findall(p)) for p in paras]
    one_line_paras = sum(1 for p in paras if sum(1 for ln in p.split("\n") if ln.strip()) == 1)

    sents = core.split_sentences(norm) if n else []
    lens = [float(s["word_count"]) for s in sents]
    n_sent = len(lens)
    sent_mean = statistics.fmean(lens) if lens else 0.0
    sent_std = statistics.pstdev(lens) if lens else 0.0
    lower_starts = 0
    questions = 0
    for s in sents:
        first = next((c for c in s["text"] if c.isalpha()), "")
        if first and first.islower():
            lower_starts += 1
        if s["text"].rstrip().endswith("?"):
            questions += 1

    low = norm.lower()
    last_para = paras[-1].lower() if paras else ""
    bullet_runs: list[int] = []
    run = 0
    for ln in lines:
        if BULLET_LINE_RE.match(ln) or NUMBERED_LINE_RE.match(ln):
            run += 1
            continue
        if run:
            bullet_runs.append(run)
        run = 0
    if run:
        bullet_runs.append(run)
    firsts = [s["words"][0].lower() for s in sents]
    para_cvs: list[float] = []
    multi_sent_paras = 0
    for p in paras:
        p_lens = [float(s["word_count"]) for s in core.split_sentences(p)]
        if len(p_lens) >= 2:
            para_cvs.append(statistics.pstdev(p_lens) / statistics.fmean(p_lens))
        multi_sent_paras += len(p_lens) >= 3
    eligible_nums = 0
    round_nums = 0
    for tok in NUMBER_RE.findall(norm):
        if "," in tok or ("." in tok and not THOUSANDS_RE.fullmatch(tok)):
            continue
        # Xử lý trên chuỗi: không đổi sang int (chuỗi số > 4300 chữ số làm int() lỗi)
        digits = tok.replace(".", "")
        if len(digits.lstrip("0")) >= 2:
            eligible_nums += 1
            round_nums += digits[-1] in "05"

    counts = Counter(toks)
    bigrams = Counter(f"{a} {b}" for a, b in zip(toks, toks[1:]))

    def count_in(vocab: frozenset[str]) -> int:
        return sum(counts[w] for w in vocab)

    feats = {
        "words_log": math.log1p(n),
        "lines": float(n_lines),
        "blank_line_ratio": (len(raw_lines) - n_lines) / len(raw_lines) if raw_lines else 0.0,
        "one_line_para_ratio": one_line_paras / len(paras) if paras else 0.0,
        "para_words_mean": statistics.fmean(para_words) if para_words else 0.0,
        "para_words_max": float(max(para_words)) if para_words else 0.0,
        "line_words_mean": n / n_lines if n_lines else 0.0,
        "sent_len_mean": sent_mean,
        "sent_len_median": statistics.median(lens) if lens else 0.0,
        "sent_len_std": sent_std,
        "burstiness": sent_std / sent_mean if sent_mean else 0.0,
        "short_sent_ratio": sum(1 for x in lens if x <= 5) / n_sent if n_sent else 0.0,
        "lowercase_start_ratio": lower_starts / n_sent if n_sent else 0.0,
        "question_ratio": questions / n_sent if n_sent else 0.0,
        "comma_p100": norm.count(",") * per100,
        "period_p100": len(PERIOD_RE.findall(norm)) * per100,
        "exclaim_p100": norm.count("!") * per100,
        "question_p100": norm.count("?") * per100,
        "ellipsis_p100": len(ELLIPSIS_RE.findall(norm)) * per100,
        "colon_p100": norm.count(":") * per100,
        "dash_p100": len(DASH_RE.findall(norm)) * per100,
        "quote_p100": len(QUOTE_CHAR_RE.findall(norm)) * per100,
        "paren_p100": norm.count("(") * per100,
        "emoji_p100": len(core.EMOJI_RE.findall(norm)) * per100,
        "emoticon_p100": len(EMOTICON_RE.findall(norm)) * per100,
        "hashtag_p100": len(HASHTAG_RE.findall(norm)) * per100,
        "digit_p100": len(NUMBER_RE.findall(norm)) * per100,
        "bullet_line_ratio": sum(1 for ln in lines if BULLET_LINE_RE.match(ln)) / n_lines if n_lines else 0.0,
        "numbered_line_ratio": sum(1 for ln in lines if NUMBERED_LINE_RE.match(ln)) / n_lines if n_lines else 0.0,
        "markdown_p100": len(MARKDOWN_RE.findall(norm)) * per100,
        "caps_word_ratio": sum(1 for w in words if len(w) >= 2 and w.isupper()) / n if n else 0.0,
        "pron_tui_p100": count_in(PRON_TUI) * per100,
        "pron_toi_p100": count_in(PRON_TOI) * per100,
        "pron_minh_p100": count_in(PRON_MINH) * per100,
        "pron_em_p100": count_in(PRON_EM) * per100,
        "pron_anh_chi_p100": count_in(PRON_ANH_CHI) * per100,
        "pron_audience_p100": (count_in(PRON_AUDIENCE) + sum(bigrams[b] for b in PRON_AUDIENCE_BIGRAMS)) * per100,
        "particle_south_p100": count_in(PARTICLES_SOUTH) * per100,
        "particle_p100": count_in(PARTICLES) * per100,
        "casual_spelling_p100": count_in(CASUAL_SPELLINGS) * per100,
        "laugh_p100": sum(c for w, c in counts.items() if LAUGH_RE.fullmatch(w)) * per100,
        "ttr": _mattr(toks),
        "ai_connector_p100": len(AI_CONNECTOR_RE.findall(low)) * per100,
        "moral_ending": 1.0 if MORAL_RE.search(last_para) else 0.0,
        "cta_ending": 1.0 if (sents and sents[-1]["text"].rstrip().endswith("?")) or CTA_RE.search(last_para) else 0.0,
        "triad_p100": (len(TRIAD_RE.findall(low)) + sum(1 for r in bullet_runs if r == 3)) * per100,
        "parallel_p100": len(PARALLEL_RE.findall(low)) * per100,
        "anaphora_ratio": sum(1 for a, b in zip(firsts, firsts[1:]) if a == b) / (n_sent - 1) if n_sent > 1 else 0.0,
        "para_sent_cv": statistics.fmean(para_cvs) if para_cvs else 0.0,
        "round_number_ratio": round_nums / eligible_nums if eligible_nums else 0.0,
    }
    names = FEATURE_NAMES
    if story:
        last_sents = core.split_sentences(paras[-1]) if paras else []
        first_line_low = lines[0].lower().strip() if lines else ""
        first_sent_low = sents[0]["text"].lower() if sents else ""
        para_mean = statistics.fmean(para_words) if para_words else 0.0
        vague_people_hits = len(VAGUE_PEOPLE_CLAUSE_RE.findall(low))
        anchor_hits = (
            len(core.NUMBER_UNIT_RE.findall(norm))
            + len(core.TIME_DATE_RE.findall(norm))
            + len(core.QUOTE_RE.findall(norm))
        )
        feats.update({
            "multi_sent_para_ratio": multi_sent_paras / len(paras) if paras else 0.0,
            "simile_p100": len(SIMILE_RE.findall(low)) * per100,
            "imagine_p100": len(IMAGINE_RE.findall(low)) * per100,
            "vague_opener": 1.0 if sents and VAGUE_OPEN_RE.match(first_sent_low) else 0.0,
            "two_sided_close": 1.0 if 2 <= len(last_sents) <= 3 and any(
                s["words"][0].lower() == "còn" for s in last_sents[1:]
            ) else 0.0,
            "hook_words": float(len(core.WORD_RE.findall(lines[0]))) if lines else 0.0,
            "wall_para_ratio": sum(1 for pw in para_words if pw >= 45) / len(para_words) if para_words else 0.0,
            "short_para_ratio": sum(1 for pw in para_words if pw <= 18) / len(para_words) if para_words else 0.0,
            "para_len_cv": (statistics.pstdev(para_words) / para_mean) if len(para_words) >= 2 and para_mean > 0 else 0.0,
            "dialogue_ratio": sum(1 for ln in lines if DIALOGUE_LINE_RE.match(ln)) / n_lines if n_lines else 0.0,
            "diary_opener": 1.0 if (DIARY_OPEN_RE.match(first_line_low) or DIARY_OPEN_RE.match(first_sent_low)) else 0.0,
            "vague_people_anaphora_p100": (vague_people_hits * per100) if vague_people_hits >= 2 else 0.0,
            "concrete_anchor_p100": anchor_hits * per100,
        })
        names = HUMANNESS_FEATURES
    return {name: round(float(feats[name]), 6) for name in names}


# ---------------------------------------------------------------- hồ sơ văn phong

_Row = tuple[dict[str, float], list[float], float, dict[str, Any]]


def _doc_structure_meta(text: str, feats: dict[str, float]) -> dict[str, Any]:
    """Tóm tắt nhãn cấu trúc 1 bài (không giữ text thô) để tổng hợp structure_dna của corpus."""
    norm = _nfc(text).strip()
    lines = [ln for ln in norm.split("\n") if ln.strip()]
    paras = [blk for blk in BLANK_SPLIT_RE.split(norm) if blk.strip()] if norm else []
    para_ws = [len(core.WORD_RE.findall(p)) for p in paras]
    n_words = len(core.WORD_RE.findall(norm))
    if n_words <= 35:
        fmt = "micro"
    elif n_words <= 120:
        fmt = "short_caption"
    elif n_words <= 320:
        fmt = "medium_post"
    else:
        fmt = "longform"

    first_ln = lines[0].strip() if lines else ""
    hook_w = len(core.WORD_RE.findall(first_ln))
    if first_ln.endswith("?"):
        hook_type = "question"
    elif DIALOGUE_LINE_RE.match(first_ln):
        hook_type = "dialogue_quote"
    elif core.NUMBER_UNIT_RE.search(first_ln) or core.TIME_DATE_RE.search(first_ln) or NUMBER_RE.search(first_ln):
        hook_type = "number_time"
    elif hook_w <= 11:
        hook_type = "direct_punch"
    else:
        hook_type = "narrative"

    last_para = paras[-1].strip() if paras else ""
    last_w = len(core.WORD_RE.findall(last_para))
    if last_para.endswith("?") or CTA_RE.search(last_para.lower()):
        close_type = "question_cta"
    elif MORAL_RE.search(last_para.lower()):
        close_type = "moral"
    elif last_para.endswith(("...", "…")) or last_w <= 8:
        close_type = "open_cut"
    elif last_w <= 16:
        close_type = "short_punch"
    else:
        close_type = "wrap_up"

    n_para = len(para_ws) or 1
    sent_cnts = [len([s for s in re.split(r"[.!?…]+(?:\s+|$)", blk) if s.strip()]) for blk in paras]
    one_sent_ratio = sum(1 for c in sent_cnts if c <= 1) / n_para if sent_cnts else 0.0
    two_sent_ratio = sum(1 for c in sent_cnts if c == 2) / n_para if sent_cnts else 0.0
    multi_sent_ratio = sum(1 for c in sent_cnts if c >= 3) / n_para if sent_cnts else 0.0
    clean_nl = re.sub(r"[ \t]+\n", "\n", norm)
    clean_nl = re.sub(r"\n[ \t]+", "\n", clean_nl)
    n_single_nl = len(re.findall(r"(?<!\n)\n(?!\n)", clean_nl))
    n_double_nl = len(re.findall(r"\n{2,}", clean_nl))
    tot_nl = max(1, n_single_nl + n_double_nl)
    return {
        "fmt": fmt,
        "hook_words": float(hook_w),
        "hook_type": hook_type,
        "close_type": close_type,
        "n_paras": float(len(paras)),
        "para_med_words": float(statistics.median(para_ws)) if para_ws else 0.0,
        "short_para_ratio": sum(1 for pw in para_ws if pw <= 18) / n_para if para_ws else 0.0,
        "wall_para_ratio": sum(1 for pw in para_ws if pw >= 45) / n_para if para_ws else 0.0,
        "one_sent_para_ratio": one_sent_ratio,
        "two_sent_para_ratio": two_sent_ratio,
        "multi_sent_para_ratio": multi_sent_ratio,
        "single_nl_share": n_single_nl / tot_nl,
        "double_nl_share": n_double_nl / tot_nl,
        "has_bullet": 1.0 if feats["bullet_line_ratio"] > 0 else 0.0,
        "has_numbered": 1.0 if feats["numbered_line_ratio"] > 0 else 0.0,
        "has_dialogue": 1.0 if (any(DIALOGUE_LINE_RE.match(ln) for ln in lines) or ('"' in norm or "“" in norm)) else 0.0,
        "has_ellipsis": 1.0 if ("..." in norm or "…" in norm) else 0.0,
        "has_question": 1.0 if ("?" in norm) else 0.0,
        "has_exclaim": 1.0 if ("!" in norm) else 0.0,
    }


def _aggregate_structure_dna(metas: list[dict[str, Any]], ref_q: dict[str, list[float]]) -> dict[str, Any]:
    n = len(metas) or 1
    def dist(key: str, buckets: tuple[str, ...]) -> dict[str, float]:
        c = Counter(m[key] for m in metas)
        return {b: round(c[b] / n, 3) for b in buckets}

    hook_qs = _quantiles(m["hook_words"] for m in metas)
    return {
        "format_mix": dist("fmt", ("micro", "short_caption", "medium_post", "longform")),
        "hook_profile": {
            "hook_words_p25_p50_p75": [round(hook_qs[1], 1), round(hook_qs[2], 1), round(hook_qs[3], 1)],
            "fast_hook_pct": round(sum(1 for m in metas if m["hook_words"] <= 11) / n, 3),
            "types_pct": dist("hook_type", ("direct_punch", "question", "number_time", "dialogue_quote", "narrative")),
        },
        "layout_profile": {
            "paras_p25_p50_p75": [round(v, 1) for v in _quantiles(m.get("n_paras", 1.0) for m in metas)[1:4]],
            "para_words_p25_p50_p75": [round(v, 1) for v in _quantiles(m.get("para_med_words", 15.0) for m in metas)[1:4]],
            "one_line_para_p50": round(ref_q["one_line_para_ratio"][2], 3),
            "short_para_ratio": round(statistics.fmean(m["short_para_ratio"] for m in metas), 3),
            "wall_para_ratio": round(statistics.fmean(m["wall_para_ratio"] for m in metas), 3),
            "one_sent_para_pct": round(statistics.fmean(m.get("one_sent_para_ratio", 0.5) for m in metas), 3),
            "two_sent_para_pct": round(statistics.fmean(m.get("two_sent_para_ratio", 0.25) for m in metas), 3),
            "multi_sent_para_pct": round(statistics.fmean(m.get("multi_sent_para_ratio", 0.25) for m in metas), 3),
            "single_nl_share": round(statistics.fmean(m.get("single_nl_share", 0.2) for m in metas), 3),
            "double_nl_share": round(statistics.fmean(m.get("double_nl_share", 0.8) for m in metas), 3),
            "bullet_post_pct": round(sum(m["has_bullet"] for m in metas) / n, 3),
            "numbered_post_pct": round(sum(m["has_numbered"] for m in metas) / n, 3),
            "dialogue_post_pct": round(sum(m["has_dialogue"] for m in metas) / n, 3),
            "ellipsis_post_pct": round(sum(m.get("has_ellipsis", 0.0) for m in metas) / n, 3),
            "question_post_pct": round(sum(m.get("has_question", 0.0) for m in metas) / n, 3),
            "exclaim_post_pct": round(sum(m.get("has_exclaim", 0.0) for m in metas) / n, 3),
            "para_words_p50": round(ref_q["para_words_mean"][2], 1),
            "para_words_p90": round(ref_q["para_words_max"][3], 1),
            "blank_line_ratio_p50": round(ref_q["blank_line_ratio"][2], 3),
        },
        "closing_profile": dist("close_type", ("short_punch", "open_cut", "question_cta", "moral", "wrap_up")),
    }


def build_profile(docs: list[dict[str, Any]], *, label: str | None = None) -> dict[str, Any]:
    """Dựng hồ sơ thống kê (không chứa văn bản gốc) từ danh sách {text, likes/comments/shares | engagement}.

    Hiệu chuẩn điểm khớp trên bài thật mà hồ sơ tham chiếu chưa thấy: khi tham chiếu là nhóm top 20%
    thì đo các bài ngoài nhóm top; khi tham chiếu là toàn kho thì đo chéo split-half (dựng trên nửa này,
    đo nửa kia) → p50/p90 phản ánh đúng một bài mới "đúng giọng" cách hồ sơ bao xa.
    """
    rows: list[_Row] = []
    for d in docs:
        if not isinstance(d, dict):
            continue
        text = _record_text(d, "text")
        if not text:
            continue
        feats_doc = extract_features(text)
        rows.append((feats_doc, _function_freqs(_tokens(text)), _engagement(d), _doc_structure_meta(text, feats_doc)))
    if not rows:
        raise ValueError("Corpus rỗng: cần ít nhất 1 bài có trường văn bản.")
    profile, top_idx = _profile_stats(rows, label)
    dists: list[float] = []
    if profile["reference"] == "top":
        method = "non_top_holdout"
        top_set = set(top_idx)
        dists = [_distance(f, fr, profile)["distance"] for i, (f, fr, _, _) in enumerate(rows) if i not in top_set]
    elif len(rows) >= SPLIT_HALF_MIN_DOCS:
        method = "split_half"
        for part in (0, 1):
            half, _ = _profile_stats([r for i, r in enumerate(rows) if i % 2 != part], label)
            dists += [_distance(f, fr, half)["distance"] for i, (f, fr, _, _) in enumerate(rows) if i % 2 == part]
    else:
        method = "in_sample"
        dists = [_distance(f, fr, profile)["distance"] for f, fr, _, _ in rows]
    dists.sort()
    profile["calibration"] = {
        "method": method,
        "distance_p50": round(_quantile(dists, 0.5), 6),
        "distance_p90": round(_quantile(dists, 0.9), 6),
    }
    return profile


def _profile_stats(rows: list[_Row], label: str | None) -> tuple[dict[str, Any], list[int]]:
    n = len(rows)
    engagements = [r[2] for r in rows]
    has_eng = any(e > 0 for e in engagements)
    order = sorted(range(n), key=lambda i: (-engagements[i], i))
    top_n = max(1, math.ceil(n * TOP_SHARE)) if has_eng else n
    top_idx = order[:top_n]
    reference = "top" if has_eng and top_n >= MIN_TOP_DOCS else "all"
    ref_idx = top_idx if reference == "top" else list(range(n))

    quantiles = {
        "all": {f: _quantiles(r[0][f] for r in rows) for f in FEATURE_NAMES},
        "top": {f: _quantiles(rows[i][0][f] for i in top_idx) for f in FEATURE_NAMES},
    }
    fw_cols = list(zip(*(r[1] for r in rows)))
    burrows = {
        "words": list(FUNCTION_WORDS),
        "mean": [round(statistics.fmean(col), 6) for col in fw_cols],
        "std": [round(statistics.pstdev(col), 6) for col in fw_cols],
        "ref_mean": [round(statistics.fmean(col[i] for i in ref_idx), 6) for col in fw_cols],
    }
    structure_dna = _aggregate_structure_dna([rows[i][3] for i in ref_idx], quantiles[reference])
    return {
        "schema": "unslop.corpus_profile.v1",
        "schema_version": core.VERSION,
        "label": label,
        "doc_count": n,
        "top_count": top_n,
        "has_engagement": has_eng,
        "reference": reference,
        "top_engagement_min": engagements[order[top_n - 1]],
        "feature_names": list(FEATURE_NAMES),
        "quantile_levels": [int(q * 100) for q in QUANTILE_LEVELS],
        "quantiles": quantiles,
        "burrows": burrows,
        "structure_dna": structure_dna,
    }, top_idx


def _band_distance(x: float, q: list[float]) -> float:
    p10, p25, p50, p75, p90 = q
    floor = max(0.1 * abs(p50), 0.05)
    if p25 <= x <= p75:
        return 0.0
    if x < p25:
        if x >= p10:
            return 0.5 * (p25 - x) / max(p25 - p10, floor)
        return min(3.0, 0.5 + (p10 - x) / max(p90 - p10, floor))
    if x <= p90:
        return 0.5 * (x - p75) / max(p90 - p75, floor)
    return min(3.0, 0.5 + (x - p90) / max(p90 - p10, floor))


def _distance(feats: dict[str, float], freqs: list[float], profile: dict[str, Any]) -> dict[str, Any]:
    ref_q = profile["quantiles"][profile["reference"]]
    per_feature = {f: _band_distance(feats[f], ref_q[f]) for f in FEATURE_NAMES}
    qdist = statistics.fmean(per_feature.values())
    b = profile["burrows"]
    zs = [
        max(-BURROWS_Z_CAP, min(BURROWS_Z_CAP, (f - m) / max(s, BURROWS_STD_FLOOR)))
        for f, m, s in zip(freqs, b["ref_mean"], b["std"])
    ]
    delta = statistics.fmean(abs(z) for z in zs)
    return {
        "distance": QUANTILE_WEIGHT * qdist + BURROWS_WEIGHT * delta,
        "feature_distance": qdist,
        "burrows_delta": delta,
        "per_feature": per_feature,
        "z": zs,
    }


def _fit_from_distance(distance: float, calibration: dict[str, float]) -> float:
    p50 = calibration["distance_p50"]
    width = max(calibration["distance_p90"] - p50, 0.05)
    if distance <= p50:
        return 100.0
    if distance <= p50 + width:
        return 100.0 - 40.0 * (distance - p50) / width
    return 60.0 * math.exp(-(distance - p50 - width) / width)


# ---------------------------------------------------------------- kho corpus trên đĩa

def compute_slop_hygiene(
    docs: list[dict[str, Any]],
    *,
    max_samples: int = SLOP_HYGIENE_MAX_SAMPLES,
    genre: str = "social",
) -> dict[str, Any]:
    """Kiểm vệ sinh chống tích tụ slop cho corpus (Nguyên lý #8 — Slop Compounds).

    Quét tối đa `max_samples` bài mẫu (mặc định 200, chọn đều tất định) bằng `unslop_core.analyze_text`
    với `include_custom_tells=False` để phát hiện kho bài bị nhiễm AI trước khi tạo vòng lặp "slop nuôi slop".
    """
    valid_texts: list[str] = []
    for d in docs:
        if not isinstance(d, dict):
            continue
        txt = _record_text(d, "text")
        if txt:
            valid_texts.append(txt)

    if not valid_texts:
        return {
            "sampled_docs": 0,
            "flagged_docs": 0,
            "slop_ratio": 0.0,
            "mean_slop_score": 0.0,
            "compound_risk": "low",
            "warning": "",
        }

    cap = max(1, int(max_samples))
    if len(valid_texts) > cap:
        step = len(valid_texts) / cap
        sampled = [valid_texts[int(i * step)] for i in range(cap)]
    else:
        sampled = valid_texts

    rules = core.load_rules()
    scores: list[int] = []
    flagged = 0
    for txt in sampled:
        rep = core.analyze_text(txt, genre=genre, rules_data=rules, include_custom_tells=False)
        sc = int(rep["slop_score"])
        scores.append(sc)
        if sc >= SLOP_HYGIENE_SCORE_THRESHOLD or int(rep["hard_errors"]) > 0:
            flagged += 1

    n = len(sampled)
    ratio = round(flagged / n, 4)
    mean_score = round(sum(scores) / n, 2)
    if ratio >= SLOP_HYGIENE_HIGH_RATIO:
        risk = "high"
        warning = (
            f"Cảnh báo nguy cơ slop tích tụ mức cao (Nguyên lý #8 — Slop Compounds): "
            f"{flagged}/{n} bài mẫu ({ratio:.1%}, SlopScore TB {mean_score}) nhiễm dấu AI. "
            "Học giọng từ kho này sẽ tạo vòng lặp 'slop nuôi slop' — hãy lọc bỏ bài AI trước khi dùng."
        )
    elif ratio >= SLOP_HYGIENE_MEDIUM_RATIO:
        risk = "medium"
        warning = (
            f"Lưu ý nguy cơ slop tích tụ mức trung bình (Nguyên lý #8 — Slop Compounds): "
            f"{flagged}/{n} bài mẫu ({ratio:.1%}, SlopScore TB {mean_score}) có dấu hiệu AI. "
            "Nên rà soát và loại bớt bài nhiễm máy để chặn vòng lặp 'slop nuôi slop'."
        )
    else:
        risk = "low"
        warning = ""

    return {
        "sampled_docs": n,
        "flagged_docs": flagged,
        "slop_ratio": ratio,
        "mean_slop_score": mean_score,
        "compound_risk": risk,
        "warning": warning,
    }


def _ingest_prepared_docs(
    label: str,
    docs: list[dict[str, Any]],
    *,
    skipped: int = 0,
    duplicates: int = 0,
    slop_hygiene: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Ghi nguyên tử danh sách `docs` đã chuẩn hóa vào `$UNSLOP_HOME/corpora/<label>/` (bảo toàn file ngoài `_MANAGED_CORPUS_FILES`)."""
    label = validate_label(label)
    if not docs:
        raise ValueError("Danh sách bài nạp rỗng.")
    profile = build_profile(docs, label=label)
    profile["created_at"] = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    profile["slop_hygiene"] = slop_hygiene if slop_hygiene is not None else compute_slop_hygiene(docs)
    shingles = sorted({h for d in docs for h in _shingle_hashes(_tokens(d["text"]))})

    cdir = _corpus_dir(label)
    root = cdir.parent
    root.mkdir(parents=True, exist_ok=True)
    docs_blob = "".join(
        json.dumps({"id": i, "text": d["text"], "engagement": float(d.get("engagement") or 0.0)}, ensure_ascii=False, allow_nan=False) + "\n"
        for i, d in enumerate(docs)
    )
    arr = array.array("Q", shingles)
    if sys.byteorder != "little":
        arr.byteswap()
    profile_blob = (json.dumps(profile, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode("utf-8")

    stage = pathlib.Path(tempfile.mkdtemp(dir=root, prefix=f".tmp-{label}-"))
    try:
        os.chmod(stage, 0o700)
        _atomic_write(stage / "docs.jsonl", docs_blob.encode("utf-8"))
        _atomic_write(stage / "shingles.bin", arr.tobytes())
        _atomic_write(stage / "profile.json", profile_blob)
        backup: pathlib.Path | None = None
        preserved_names: list[str] = []
        if cdir.exists():
            preserved_names = [
                entry.name for entry in cdir.iterdir()
                if entry.name not in _MANAGED_CORPUS_FILES
            ]
            backup = root / f".bak-{label}-{os.getpid()}-{secrets.token_hex(6)}"
            os.replace(cdir, backup)
        moved_back: list[str] = []
        try:
            os.replace(stage, cdir)
            if backup is not None and preserved_names:
                for name in preserved_names:
                    os.replace(backup / name, cdir / name)
                    moved_back.append(name)
        except BaseException:
            if backup is not None and backup.exists():
                for name in moved_back:
                    src_back = cdir / name
                    if src_back.exists() or src_back.is_symlink():
                        try:
                            os.replace(src_back, backup / name)
                        except OSError:
                            pass
                if cdir.exists():
                    shutil.rmtree(cdir, ignore_errors=True)
                if not cdir.exists():
                    os.replace(backup, cdir)
            raise
        if backup is not None:
            shutil.rmtree(backup, ignore_errors=True)
    finally:
        if stage.exists():
            shutil.rmtree(stage, ignore_errors=True)
    return {
        "label": label,
        "path": str(cdir),
        "doc_count": profile["doc_count"],
        "top_count": profile["top_count"],
        "has_engagement": profile["has_engagement"],
        "reference": profile["reference"],
        "skipped": skipped,
        "duplicates": duplicates,
        "shingle_count": len(shingles),
        "slop_hygiene": profile["slop_hygiene"],
    }


def ingest(label: str, jsonl_paths: Iterable[str | os.PathLike[str]], text_field: str = "text") -> dict[str, Any]:
    """Nạp (thay thế toàn bộ) corpus `label` từ các tệp JSONL; mỗi dòng 1 bài + likes/comments/shares."""
    label = validate_label(label)
    docs: list[dict[str, Any]] = []
    seen: set[str] = set()
    skipped = 0
    duplicates = 0
    for obj in _read_jsonl(jsonl_paths):
        text = _record_text(obj, text_field)
        if not text or not core.WORD_RE.search(text):
            skipped += 1
            continue
        key = hashlib.sha256(text.encode("utf-8")).hexdigest()
        if key in seen:
            duplicates += 1
            continue
        seen.add(key)
        docs.append({"text": text, "engagement": _engagement(obj)})
    if not docs:
        raise ValueError(f"Không có bài hợp lệ (trường '{text_field}') trong nguồn đã cho.")
    return _ingest_prepared_docs(label, docs, skipped=skipped, duplicates=duplicates)


def refresh(label: str, jsonl_paths: Iterable[str | os.PathLike[str]], text_field: str = "text") -> dict[str, Any]:
    """Thêm bài mới vào corpus đang có, khử số điện thoại, email, link, khoá trước khi ghi như `voice-pack learn`.

    Bài cũ giữ nguyên. Bài trùng chỉ cập nhật số tương tác khi dòng mới có số.
    """
    label = validate_label(label)
    merged = {d["text"]: float(d.get("engagement") or 0.0) for d in _load_docs(label)}
    known = {core.sanitize_for_learning(t)[0]: t for t in merged}  # kho nạp bằng `ingest` còn giữ bản chưa khử
    before, skipped, duplicates = len(merged), 0, 0
    for obj in _read_jsonl(jsonl_paths):
        text, _ = core.sanitize_for_learning(_record_text(obj, text_field) or "")
        if not text or not core.WORD_RE.search(text):
            skipped += 1
            continue
        text = known.setdefault(text, text)
        engagement = _engagement(obj)
        duplicates += text in merged
        if text not in merged or engagement > 0:
            merged[text] = engagement
    added = len(merged) - before
    res = _ingest_prepared_docs(label, [{"text": t, "engagement": e} for t, e in merged.items()], skipped=skipped, duplicates=duplicates)
    return {**res, "added": added}


def _is_nonneg_int(x: Any) -> bool:
    return isinstance(x, int) and not isinstance(x, bool) and x >= 0


def _read_profile(label: str) -> dict[str, Any]:
    """Đọc profile.json và kiểm schema phần thống kê (chưa kiểm mô hình calibrate)."""
    path = _corpus_dir(label) / "profile.json"
    if not path.is_file():
        raise FileNotFoundError(f"Chưa có corpus '{label}'. Chạy: unslop corpus ingest {label} <tệp.jsonl>")
    try:
        profile = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        raise ValueError(f"Hồ sơ corpus '{label}' bị hỏng; chạy lại: unslop corpus ingest {label} <tệp.jsonl>") from None
    ref = profile.get("reference") if isinstance(profile, dict) else None
    quantiles = profile.get("quantiles") if isinstance(profile, dict) else None
    ref_q = quantiles.get(ref) if isinstance(quantiles, dict) and isinstance(ref, str) else None
    burrows = profile.get("burrows") if isinstance(profile, dict) else None
    cal = profile.get("calibration") if isinstance(profile, dict) else None
    ok = (
        isinstance(profile, dict)
        and profile.get("feature_names") == list(FEATURE_NAMES)
        and isinstance(profile.get("label"), str)
        and ref in ("all", "top")
        and _is_nonneg_int(profile.get("doc_count"))
        and _is_nonneg_int(profile.get("top_count"))
        and isinstance(ref_q, dict)
        and all(
            isinstance(ref_q.get(f), list)
            and len(ref_q[f]) == len(QUANTILE_LEVELS)
            and all(_is_number(v) for v in ref_q[f])
            for f in FEATURE_NAMES
        )
        and isinstance(burrows, dict)
        and burrows.get("words") == list(FUNCTION_WORDS)
        and all(
            isinstance(burrows.get(k), list)
            and len(burrows[k]) == len(FUNCTION_WORDS)
            and all(_is_number(v) for v in burrows[k])
            for k in ("std", "ref_mean")
        )
        and all(v >= 0 for v in burrows["std"])
        and isinstance(cal, dict)
        and _is_number(cal.get("distance_p50"))
        and _is_number(cal.get("distance_p90"))
        and (profile.get("structure_dna") is None or isinstance(profile.get("structure_dna"), dict))
        and (profile.get("slop_hygiene") is None or isinstance(profile.get("slop_hygiene"), dict))
    )
    if not ok:
        raise ValueError(f"Hồ sơ corpus '{label}' bị hỏng hoặc tạo bởi phiên bản khác; chạy lại: unslop corpus ingest {label} <tệp.jsonl>")
    return profile


def load_profile(label: str) -> dict[str, Any]:
    profile = _read_profile(label)
    clf = profile.get("classifier")
    if clf is not None:
        _validate_linear_model(clf, CLASSIFIER_FEATURES, f"Mô hình calibrate của corpus '{label}'")
        means_ok = all(
            isinstance(clf.get(k), list) and len(clf[k]) == len(CLASSIFIER_FEATURES) and all(_is_number(v) for v in clf[k])
            for k in ("label_mean", "negative_mean")
        )
        if not (means_ok and _is_number(clf.get("p_ref")) and 0.0 < clf["p_ref"] < 1.0):
            raise ValueError(f"Mô hình calibrate của corpus '{label}' không hợp lệ; chạy lại calibrate.")
    return profile


def _load_docs(label: str) -> list[dict[str, Any]]:
    path = _corpus_dir(label) / "docs.jsonl"
    if not path.is_file():
        raise FileNotFoundError(f"Chưa có corpus '{label}'. Chạy: unslop corpus ingest {label} <tệp.jsonl>")
    docs: list[dict[str, Any]] = []
    lineno = 0
    try:
        with path.open("r", encoding="utf-8") as fh:
            for lineno, line in enumerate(fh, 1):
                if not line.strip():
                    continue
                obj = json.loads(line)
                if not isinstance(obj, dict) or not isinstance(obj.get("text"), str):
                    raise ValueError(f"Tệp docs.jsonl của corpus '{label}' bị hỏng (dòng {lineno}); chạy lại ingest.")
                docs.append(obj)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        raise ValueError(f"Tệp docs.jsonl của corpus '{label}' bị hỏng (dòng {max(1, lineno)}); chạy lại ingest.") from None
    return docs


def list_corpora() -> list[dict[str, Any]]:
    root = unslop_home() / "corpora"
    if not root.is_dir():
        return []
    out: list[dict[str, Any]] = []
    for d in sorted(root.iterdir()):
        prof_path = d / "profile.json"
        if d.is_symlink() or not (d.is_dir() and LABEL_RE.fullmatch(d.name) and prof_path.is_file()):
            continue
        try:
            prof = json.loads(prof_path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError):
            prof = None
        if not isinstance(prof, dict):
            out.append({
                "label": d.name,
                "doc_count": 0,
                "top_count": 0,
                "has_engagement": False,
                "created_at": "",
                "corrupt": True,
            })
            continue
        dc = prof.get("doc_count", 0)
        tc = prof.get("top_count", 0)
        ca = prof.get("created_at", "")
        out.append({
            "label": d.name,
            "doc_count": dc if _is_nonneg_int(dc) else 0,
            "top_count": tc if _is_nonneg_int(tc) else 0,
            "has_engagement": bool(prof.get("has_engagement", False)),
            "created_at": ca if isinstance(ca, str) else "",
        })
    return out


def remove(label: str) -> dict[str, Any]:
    cdir = _corpus_dir(label)
    existed = cdir.is_dir()
    if existed:
        shutil.rmtree(cdir)
    return {"label": cdir.name, "removed": existed}


# ---------------------------------------------------------------- thẻ giọng

CARD_PRONOUNS = (
    ("pron_tui_p100", "tui"), ("pron_toi_p100", "tôi"), ("pron_minh_p100", "mình"),
    ("pron_em_p100", "em"), ("pron_anh_chi_p100", "anh/chị"),
)
CARD_PARTICLES = ("nha", "nè", "á", "nhé", "luôn", "thôi", "vậy", "chứ", "ạ", "đi", "lắm", "nữa")
CARD_TOP_FEATURES = 8
CARD_MIN_EFFECT = 0.2  # |label_mean − negative_mean| / std gộp tối thiểu để lên thẻ
# Số mức phân vị (p10..p90) ≥ 0.5 của đặc trưng nhị phân → tỷ lệ bài có đặc trưng đó
_SHARE_BUCKETS = ("< 10%", "~10–25%", "~25–50%", "~50–75%", "~75–90%", "> 90%")


def _feature_label(name: str) -> str:
    return f"Hư từ '{name[3:]}'" if name.startswith("fw:") else FEATURE_LABELS[name]


def _build_writing_blueprint(
    profile: dict[str, Any], q: dict[str, list[float]], main_pron: list[str], particles: list[str], distinctive: list[dict[str, Any]]
) -> dict[str, Any]:
    sd = profile.get("structure_dna") or {}
    fmt_mix = sd.get("format_mix") or {}
    hook_p = sd.get("hook_profile") or {}
    lay_p = sd.get("layout_profile") or {}
    close_p = sd.get("closing_profile") or {}

    words_lo, words_med, words_hi = (round(math.expm1(q["words_log"][i])) for i in (1, 2, 3))
    one_line_p50 = lay_p.get("one_line_para_p50", q["one_line_para_ratio"][2])
    wall_ratio = lay_p.get("wall_para_ratio", 0.0)
    bullet_pct = lay_p.get("bullet_post_pct", 0.0)

    if words_med <= 90 and one_line_p50 >= 0.65:
        fmt_arch = f"Status/Caption ngắn gãy gọn ({words_lo}–{words_hi} chữ, xuống dòng liên tục)"
    elif words_med <= 220 and one_line_p50 >= 0.5:
        fmt_arch = f"Bài MXH nhịp thoáng 1–2 dòng ({words_lo}–{words_hi} chữ)"
    elif bullet_pct >= 0.35:
        fmt_arch = f"Bài chia bước/checklist cấu trúc ({words_lo}–{words_hi} chữ)"
    elif words_med >= 350:
        fmt_arch = f"Bài phân tích / kể chuyện sâu ({words_lo}–{words_hi} chữ)"
    else:
        fmt_arch = f"Bài kể chuyện / chia sẻ đời thực ({words_lo}–{words_hi} chữ)"

    hw_qs = hook_p.get("hook_words_p25_p50_p75") or [6, 11, 17]
    types_pct = hook_p.get("types_pct") or {}
    top_hook = max(types_pct.items(), key=lambda kv: kv[1])[0] if types_pct else "direct_punch"
    hook_desc = {
        "direct_punch": "tuyên bố trực diện/va chạm ngay",
        "question": "câu hỏi gãi đúng chỗ ngứa",
        "number_time": "con số/mốc thời gian thật",
        "dialogue_quote": "câu thoại hoặc cảnh va chạm thật",
        "narrative": "vào thẳng tình huống có nhân vật/hành động",
    }.get(top_hook, "vào thẳng ý chính")
    hook_rule = (
        f"Dòng mở {int(round(hw_qs[0]))}–{int(round(hw_qs[2]))} chữ ({hook_desc}); "
        "TRÁNH mở nhật ký an toàn hay mở phiếm chỉ."
    )

    para_lo, para_hi = round(q["para_words_mean"][1], 1), round(q["para_words_mean"][3], 1)
    pmax_hi = round(q["para_words_max"][3])
    if wall_ratio <= 0.12:
        wall_warn = f"tuyệt đối tránh viết đoạn cục >{max(35, min(pmax_hi, 45))} chữ"
    else:
        wall_warn = f"đoạn dài nhất ≤ {max(35, pmax_hi)} chữ, xen kẽ câu chuyển 1 dòng"
    list_note = f", dùng gạch đầu dòng ({bullet_pct:.0%} bài có list)" if bullet_pct >= 0.25 else ""
    p_cnts = lay_p.get("paras_p25_p50_p75")
    p_cnt_note = f"{int(round(p_cnts[0]))}–{int(round(p_cnts[2]))} đoạn/bài (trung vị {int(round(p_cnts[1]))}), " if p_cnts else ""
    s1 = lay_p.get("one_sent_para_pct")
    s3 = lay_p.get("multi_sent_para_pct")
    sent_mix_note = f", nhịp câu/đoạn: {s1:.0%} đoạn 1 câu · {s3:.0%} đoạn ≥3 câu" if (s1 is not None and s3 is not None) else ""
    dnl = lay_p.get("double_nl_share")
    snl = lay_p.get("single_nl_share")
    br_note = f"tách ý bằng dòng trống ({dnl:.0%}) xen xuống dòng liền ({snl:.0%})" if (dnl is not None and snl is not None) else f"tách đoạn bằng dòng trống ({q['blank_line_ratio'][2]:.0%} dòng trống)"
    layout_rule = (
        f"{p_cnt_note}đoạn trung bình {para_lo}–{para_hi} chữ{sent_mix_note}, tỷ lệ đoạn 1 dòng ~{one_line_p50:.0%}, "
        f"{br_note}{list_note}; {wall_warn}."
    )

    ell_pct = lay_p.get("ellipsis_post_pct")
    q_pct = lay_p.get("question_post_pct")
    dlg_pct = lay_p.get("dialogue_post_pct")
    breath_note = (
        f" · tỷ lệ bài dùng: '...' {ell_pct:.0%}, '?' {q_pct:.0%}, thoại/ngoặc kép {dlg_pct:.0%}"
        if (ell_pct is not None and q_pct is not None and dlg_pct is not None)
        else f"; dấu câu/100 chữ: '...' {q['ellipsis_p100'][2]:.1f}, '!' {q['exclaim_p100'][2]:.1f}, '?' {q['question_p100'][2]:.1f}"
    )
    rhythm_rule = (
        f"Câu trung vị {q['sent_len_median'][2]:.0f} chữ ({q['short_sent_ratio'][2]:.0%} câu ≤5 chữ, "
        f"mở chữ thường {q['lowercase_start_ratio'][2]:.0%}){breath_note}."
    )

    voice_rule = (
        f"Xưng hô: {', '.join(w.split(' (')[0] for w in main_pron) or 'giữ giọng trung tính/ngôi 1 gọn'}"
        f" · gọi người đọc: {q['pron_audience_p100'][2]:.1f}/100 chữ"
        + (f" · tiểu từ: {', '.join(particles[:4])}" if particles else "")
        + (f" · nha/nè/hen/á: {q['particle_south_p100'][2]:.1f}/100 chữ" if q['particle_south_p100'][3] > 0 else "")
        + "."
    )

    top_close = max(close_p.items(), key=lambda kv: kv[1])[0] if close_p else "short_punch"
    close_map = {
        "short_punch": "Chốt 1 câu ngắn sắc ≤15 chữ, không răn dạy",
        "open_cut": "Kết gọn hoặc bỏ lửng, không giải thích thừa",
        "question_cta": "Kết bằng 1 câu hỏi thật hoặc lời mời bình luận gọn",
        "moral": "Đúc kết ngắn thực tế bằng giọng trải nghiệm, tránh văn răn dạy đối xứng",
        "wrap_up": "Chốt vừa đủ ý bằng hành động cụ thể tiếp theo",
    }
    closing_rule = close_map.get(top_close, "Kết gọn bằng 1 ý sắc") + "."

    avoid = []
    for d_item in distinctive:
        if d_item["d"] <= -0.35:
            avoid.append(f"Giảm {d_item['label'].lower()} (corpus TB {d_item['label_mean']} < AI {d_item['negative_mean']})")
        if len(avoid) >= 4:
            break
    if not avoid:
        avoid = ["Tránh đoạn văn dày chữ và câu chuyển 'tuy nhiên/bên cạnh đó/vì vậy'."]

    return {
        "format_archetype": fmt_arch,
        "format_mix": fmt_mix,
        "hook_rule": hook_rule,
        "layout_rule": layout_rule,
        "rhythm_rule": rhythm_rule,
        "voice_rule": voice_rule,
        "closing_rule": closing_rule,
        "avoid_list": avoid,
    }


def style_card(label: str) -> dict[str, Any]:
    """Thẻ mô tả giọng (≤ 25 dòng, tiếng Việt) sinh từ profile.json — chỉ số liệu, không có văn bản gốc.

    Dải p25–p75 của nhóm tham chiếu (top 20% tương tác, hoặc toàn kho khi thiếu tương tác) cho các đặc trưng
    dễ hành động, kèm tối đa 8 đặc trưng có chênh lệch chuẩn hóa |d| ≥ 0.2 lớn nhất so với đối chứng của `calibrate`.
    """
    profile = load_profile(label)
    ref = profile["reference"]
    q = profile["quantiles"][ref]

    def band(name: str, digits: int = 1) -> str:
        return f"{q[name][1]:.{digits}f}–{q[name][3]:.{digits}f}"

    def pct(name: str) -> str:
        return f"{q[name][1]:.0%}–{q[name][3]:.0%}"

    def share(name: str) -> str:
        return _SHARE_BUCKETS[sum(v >= 0.5 for v in q[name])]

    group = (
        f"top {TOP_SHARE:.0%} tương tác ({profile['top_count']}/{profile['doc_count']} bài)"
        if ref == "top"
        else f"toàn kho ({profile['doc_count']} bài)"
    )
    pronouns = sorted(CARD_PRONOUNS, key=lambda fw: (-q[fw[0]][2], -q[fw[0]][3], fw[1]))
    main_pron = [f"'{word}' ({band(feat)}/100 chữ)" for feat, word in pronouns[:2] if q[feat][3] > 0]
    burrows = profile["burrows"]
    ref_mean = dict(zip(burrows["words"], burrows["ref_mean"]))
    particles = sorted((w for w in CARD_PARTICLES if ref_mean[w] > 0), key=lambda w: (-ref_mean[w], w))[:5]
    words_lo, words_hi = (round(math.expm1(q["words_log"][i])) for i in (1, 3))
    lines = [
        f"Thẻ giọng '{profile['label']}' — nhóm tham chiếu: {group}; dải p25–p75, không chứa văn bản gốc.",
        f"Độ dài bài: {words_lo}–{words_hi} chữ · {band('lines', 0)} dòng có chữ.",
        f"Chữ/dòng: {band('line_words_mean')} · chữ/đoạn: {band('para_words_mean')} · đoạn chỉ 1 dòng: {pct('one_line_para_ratio')}.",
        f"Câu: trung vị {band('sent_len_median')} chữ · câu ≤ 5 chữ: {pct('short_sent_ratio')} · mở bằng chữ thường: {pct('lowercase_start_ratio')}.",
        f"Xưng hô chính: {', '.join(main_pron) or 'hiếm xưng ngôi thứ nhất'} · gọi 'bạn/mọi người/cả nhà': {band('pron_audience_p100')}/100 chữ.",
        "Tiểu từ hay dùng: "
        + (", ".join(f"{w} (~{_fmt(ref_mean[w])}/1000 chữ)" for w in particles) or "hiếm")
        + f" · nha/nè/hen/á: {band('particle_south_p100')}/100 chữ.",
        f"Viết tắt đời thường (ko/mn/đc): {band('casual_spelling_p100')}/100 chữ · cười chữ (haha/hihi): {band('laugh_p100')} · mặt cười :)): {band('emoticon_p100')}.",
        f"Emoji: {band('emoji_p100')}/100 chữ · hashtag: {band('hashtag_p100')}/100 chữ.",
        f"Dấu câu /100 chữ: phẩy {band('comma_p100')} · ! {band('exclaim_p100')} · ... {band('ellipsis_p100')} · gạch ngang {band('dash_p100')}.",
        f"Câu hỏi: {pct('question_ratio')} số câu.",
        f"Cách kết: răn dạy/khuyên đời {share('moral_ending')} số bài · câu hỏi/mời tương tác {share('cta_ending')} số bài.",
    ]
    clf = profile.get("classifier")
    distinctive: list[dict[str, Any]] = []
    if clf:
        # Chênh lệch chuẩn hóa theo std gộp của bước chuẩn hóa khi calibrate; bỏ đặc trưng gần bằng nhau
        effects = sorted(
            (
                ((own - neg) / std, name, own, neg)
                for name, own, neg, std in zip(clf["feature_names"], clf["label_mean"], clf["negative_mean"], clf["std"])
                if abs(own - neg) / std >= CARD_MIN_EFFECT
            ),
            key=lambda row: (-abs(row[0]), row[1]),
        )
        lines.append(
            f"Đặc trưng khác biệt rõ nhất so với bài AI & tác giả đối chứng khi calibrate (chênh chuẩn hóa d ≥ {CARD_MIN_EFFECT}):"
        )
        for i, (d, name, own, neg) in enumerate(effects[:CARD_TOP_FEATURES], 1):
            direction = "nhiều hơn" if d > 0 else "ít hơn"
            distinctive.append({
                "feature": name, "label": _feature_label(name), "d": round(d, 3), "direction": direction,
                "label_mean": round(own, 3), "negative_mean": round(neg, 3),
            })
            lines.append(f"  {i}. {_feature_label(name)}: {direction} (TB {_fmt(own)} so với {_fmt(neg)} · chênh d={d:+.2f})")
        if not effects:
            lines.append(f"  (không có đặc trưng nào chênh d ≥ {CARD_MIN_EFFECT})")
    else:
        lines.append("Chưa calibrate: chạy `unslop corpus calibrate` để thêm đặc trưng phân biệt với bài AI.")
    blueprint = _build_writing_blueprint(profile, q, main_pron, particles, distinctive)
    lines.extend([
        f"Khuôn bài chủ lực: {blueprint['format_archetype']}.",
        f"Khuôn mở bài: {blueprint['hook_rule']}",
        f"Khuôn bố cục: {blueprint['layout_rule']}",
        f"Khuôn kết bài: {blueprint['closing_rule']}",
    ])
    return {
        "label": profile["label"],
        "reference": ref,
        "calibrated": bool(clf),
        "lines": lines,
        "distinctive": distinctive,
        "structure_dna": profile.get("structure_dna"),
        "writing_blueprint": blueprint,
    }


# ---------------------------------------------------------------- chấm độ khớp

def _fmt(x: float) -> str:
    return f"{x:.2f}".rstrip("0").rstrip(".")


def _gap_action(name: str, val: float, lo: float, hi: float, direction: str) -> str:
    if name in {"one_line_para_ratio", "blank_line_ratio"} and direction == "tăng":
        return "Tách các đoạn dài thành câu/đoạn 1 dòng ngăn bởi dòng trống cho thoáng mắt."
    if name in {"para_words_mean", "para_words_max"} and direction == "giảm":
        return f"Cắt bớt các đoạn dày quá {max(20, round(hi))} chữ, không viết 1 cục."
    if name in {"sent_len_mean", "sent_len_median"} and direction == "giảm":
        return f"Rút ngắn câu xuống tầm {max(5, round(lo))}–{round(hi)} chữ, ngắt nhịp dứt khoát."
    if name == "short_sent_ratio" and direction == "tăng":
        return "Chêm thêm câu ngắn ≤5 chữ để tạo nhịp đấm."
    if name == "ai_connector_p100" and direction == "giảm":
        return "Xóa bớt từ nối văn viết (bên cạnh đó/tuy nhiên/hơn nữa/vì vậy)."
    if name == "moral_ending" and direction == "giảm":
        return "Bỏ câu chốt khuyên đời/bài học đạo lý; đổi sang chi tiết thực hoặc câu ngắn sắc."
    if name == "ellipsis_p100" and direction == "tăng":
        return "Thêm nhịp ngắt '...' tự nhiên kiểu văn nói."
    if name == "lowercase_start_ratio" and direction == "tăng":
        return "Có thể mở vài câu phụ/cảm thán tự nhiên bằng chữ thường theo đúng giọng mẫu."
    return f"Nên {direction} về dải {_fmt(lo)}–{_fmt(hi)}."


def _structural_alerts(norm: str, feats: dict[str, float], profile: dict[str, Any]) -> list[str]:
    alerts: list[str] = []
    lines = [ln.strip() for ln in norm.split("\n") if ln.strip()]
    paras = [blk for blk in BLANK_SPLIT_RE.split(norm) if blk.strip()] if norm else []
    para_ws = [len(core.WORD_RE.findall(p)) for p in paras]
    first_low = lines[0].lower() if lines else ""
    if first_low and DIARY_OPEN_RE.match(first_low):
        alerts.append("Dòng mở đầu dính khuôn nhật ký an toàn ('Chiều nay mình mở lại…'): thay bằng tình huống va chạm hoặc con số thật.")
    if len(VAGUE_PEOPLE_CLAUSE_RE.findall(norm.lower())) >= 2:
        alerts.append("Lặp liệt kê phiếm chỉ ('Có người… Có người…'): thay bằng 1–2 chuyện cụ thể có tên việc/mốc giờ.")
    sd = profile.get("structure_dna") or {}
    hook_qs = (sd.get("hook_profile") or {}).get("hook_words_p25_p50_p75")
    if lines and hook_qs:
        hw = len(core.WORD_RE.findall(lines[0]))
        if hw > max(15, round(hook_qs[2] * 1.4)) and hook_qs[1] <= 12:
            alerts.append(f"Câu mở bài hơi dài ({hw} chữ vs mẫu thường ≤{round(hook_qs[2])} chữ): rút dòng 1 gọn để giữ mắt 3 giây đầu.")
    lay_p = sd.get("layout_profile") or {}
    wall_p = lay_p.get("wall_para_ratio", 0.2)
    cur_wall = (sum(1 for w in para_ws if w >= 45) / len(para_ws)) if para_ws else 0.0
    if cur_wall >= 0.25 and wall_p <= 0.12:
        alerts.append("Bài còn nhiều đoạn dài ≥45 chữ ('viết cục'): chẻ xuống từng đoạn 1–2 dòng ngắn.")

    ref_q = (profile.get("quantiles") or {}).get(profile.get("reference", "all")) or {}
    # 1) Anti-AI pronoun "mình" overuse
    minh_q = ref_q.get("pron_minh_p100")
    if minh_q and feats.get("pron_minh_p100", 0.0) > max(3.2, minh_q[3] * 1.35):
        alerts.append(
            f"Lặp chữ 'mình' quá dày ({feats['pron_minh_p100']:.1f}/100 chữ vs mẫu thường ≤{minh_q[3]:.1f}): "
            "cắt hơn nửa chữ 'mình', kể thẳng hành động/cảnh/đối thoại."
        )
    # 2) Anti-flat sentence rhythm (burstiness) on deep/storytelling corpora
    std_q = ref_q.get("sent_len_std")
    if std_q and std_q[1] >= 7.0 and feats.get("sent_len_std", 0.0) < std_q[1] * 0.78:
        alerts.append(
            f"Nhịp câu quá đều (độ lệch chuẩn {feats['sent_len_std']:.1f} chữ vs mẫu {std_q[1]:.1f}–{std_q[3]:.1f}): "
            "chèn 2–4 câu rất ngắn 3–5 chữ xen câu kể dài 25–40 chữ để tạo nhịp co giãn."
        )
    # 3) Over-uniform blank lines when corpus mixes single-newline breaks
    bl_q = ref_q.get("blank_line_ratio")
    if bl_q and lay_p.get("single_nl_share", 0.0) >= 0.15 and feats.get("blank_line_ratio", 0.0) > bl_q[3] + 0.05:
        alerts.append(
            f"Tách dòng trống quá dày ({feats['blank_line_ratio']:.0%} vs mẫu ≤{bl_q[3]:.0%}): "
            "giữ vài câu liền mạch trong đoạn kể hoặc dùng xuống dòng liền (\n) thay vì dòng nào cũng cách dòng trống."
        )
    # 4) Soft philosophical tail ("Đôi khi.../Có lẽ...") when corpus prefers sharp/open endings
    close_p = sd.get("closing_profile") or {}
    if paras and (close_p.get("open_cut", 0.0) + close_p.get("short_punch", 0.0)) >= 0.4:
        last_low = paras[-1].strip().lower()
        if re.match(r"^(?:đôi khi|có lẽ|điều quan trọng là|sau cùng|cuối cùng thì)", last_low):
            alerts.append(
                "Câu kết còn kiểu đúc kết mềm ('Đôi khi…/Có lẽ…'): bỏ câu kết triết lý này, dừng ngay ở ý sắc phía trước."
            )
    return alerts


def corpus_fit(text: str, label: str, *, threshold: float = DEFAULT_FIT_THRESHOLD) -> dict[str, Any]:
    """Điểm khớp văn phong 0–100 kèm gợi ý sửa.

    Corpus đã `calibrate`: điểm = xác suất "đúng giọng" của mô hình phân biệt riêng cho nhãn, hiệu chỉnh để
    ~90% bài held-out của chính nhãn đạt ≥ 60; gợi ý ưu tiên đặc trưng có trọng số lớn.
    Chưa calibrate: điểm theo khoảng cách phân vị top 20% + Burrows Delta.
    """
    profile = load_profile(label)
    norm = _nfc(text)
    feats = extract_features(norm)
    freqs = _function_freqs(_tokens(norm))
    dist = _distance(feats, freqs, profile)
    clf = profile.get("classifier")
    importance: dict[str, float] = {}
    p_style = None
    if clf:
        p_style = _predict(clf, [feats[f] for f in FEATURE_NAMES] + freqs)
        fit = round(_fit_from_probability(p_style, clf["p_ref"]), 1)
        max_w = max(abs(w) for w in clf["weights"]) or 1.0
        importance = {name: abs(w) / max_w for name, w in zip(clf["feature_names"], clf["weights"])}
    else:
        fit = round(_fit_from_distance(dist["distance"], profile["calibration"]), 1)
    ref_q = profile["quantiles"][profile["reference"]]

    gaps: list[dict[str, Any]] = []
    feature_rank = sorted(
        ((name, d) for name, d in dist["per_feature"].items() if d >= 0.5),
        key=lambda kv: (-kv[1] * importance.get(kv[0], 1.0), kv[0]),
    )
    for name, d in feature_rank[:5]:
        x = feats[name]
        lo, hi = ref_q[name][1], ref_q[name][3]
        direction = "tăng" if x < lo else "giảm"
        action = _gap_action(name, x, lo, hi, direction)
        gaps.append({
            "feature": name,
            "label": FEATURE_LABELS[name],
            "value": round(x, 3),
            "typical": [round(lo, 3), round(hi, 3)],
            "distance": round(d, 3),
            "action": action,
            "suggestion": f"{FEATURE_LABELS[name]}: nháp {_fmt(x)}, mẫu {_fmt(lo)}–{_fmt(hi)} → {action}",
        })
    b = profile["burrows"]
    fw_gaps: list[dict[str, Any]] = []
    fw_rank = sorted(
        (i for i, z in enumerate(dist["z"]) if abs(z) >= 1.5),
        key=lambda i: (-abs(dist["z"][i]) * importance.get(f"fw:{b['words'][i]}", 1.0), i),
    )
    for i in fw_rank[:3]:
        z = dist["z"][i]
        word = b["words"][i]
        fw_gaps.append({
            "word": word,
            "z": round(z, 2),
            "suggestion": f"Hư từ '{word}' → {'dùng tự nhiên nhiều hơn' if z < 0 else 'bớt lại'} (bài mẫu ~{_fmt(b['ref_mean'][i])}/1000 chữ).",
        })
    structure_alerts = _structural_alerts(norm, feats, profile)
    return {
        "label": profile["label"],
        "fit_score": fit,
        "threshold": threshold,
        "passed": fit >= threshold,
        "method": "classifier" if clf else "distance",
        "p_style": None if p_style is None else round(p_style, 4),
        "distance": round(dist["distance"], 4),
        "feature_distance": round(dist["feature_distance"], 4),
        "burrows_delta": round(dist["burrows_delta"], 4),
        "reference": profile["reference"],
        "structure_alerts": structure_alerts,
        "gaps": gaps,
        "function_word_gaps": fw_gaps,
        "suggestions": structure_alerts + [g["suggestion"] for g in gaps] + [g["suggestion"] for g in fw_gaps],
    }


# ---------------------------------------------------------------- bài mẫu tham chiếu (BM25)

def _bm25_terms(tokens: list[str]) -> list[str]:
    content = [t for t in tokens if t not in _BM25_STOP]
    return content + [f"{a} {b}" for a, b in zip(tokens, tokens[1:]) if a not in _BM25_STOP or b not in _BM25_STOP]


def retrieve_exemplars(
    query: str,
    label: str,
    k: int = 3,
    *,
    max_chars: int = 1500,
    target_words: int | None = None,
    docs: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Lấy k bài mẫu gần chủ đề nhất (BM25 unigram + bigram) có cộng điểm log-tương tác."""
    if docs is None:
        docs = _load_docs(label)
    q_terms = set(_bm25_terms(_tokens(query)))
    results: list[dict[str, Any]] = []
    if q_terms and docs:
        tfs: list[Counter[str]] = []
        lens: list[int] = []
        df: Counter[str] = Counter()
        for d in docs:
            terms = _bm25_terms(_tokens(d["text"]))
            lens.append(len(terms))
            tf = Counter(t for t in terms if t in q_terms)
            tfs.append(tf)
            df.update(tf.keys())
        n_docs = len(docs)
        avgdl = (sum(lens) / n_docs) or 1.0
        engs = [_engagement(d) for d in docs]
        max_log = max(math.log1p(e) for e in engs) or 1.0
        scored: list[tuple[float, float, int]] = []
        for i, d in enumerate(docs):
            bm25 = 0.0
            for term, tf in tfs[i].items():
                idf = math.log(1.0 + (n_docs - df[term] + 0.5) / (df[term] + 0.5))
                bm25 += idf * tf * (BM25_K1 + 1) / (tf + BM25_K1 * (1 - BM25_B + BM25_B * lens[i] / avgdl))
            if bm25 <= 0:
                continue
            boost = 1.0 + ENGAGEMENT_BOOST * math.log1p(engs[i]) / max_log
            head = _nfc(d["text"]).lstrip().split("\n", 1)[0].lower()
            if VAGUE_OPEN_RE.match(head) or IMAGINE_RE.match(head) or DIARY_OPEN_RE.match(head):
                boost *= 0.25
            if target_words and target_words > 0:
                doc_w = max(1, len(core.WORD_RE.findall(d["text"])))
                boost *= 1.0 / (1.0 + 0.35 * abs(math.log1p(doc_w) - math.log1p(target_words)))
            scored.append((bm25 * boost, bm25, i))
        scored.sort(key=lambda s: (-s[0], s[2]))
        for rank, (score, bm25, i) in enumerate(scored[: max(1, int(k))], 1):
            d = docs[i]
            results.append({
                "rank": rank,
                "id": d.get("id", i),
                "score": round(score, 4),
                "bm25": round(bm25, 4),
                "engagement": engs[i],
                "text": d["text"][:max_chars],
            })
    return {"label": validate_label(label), "query": query, "count": len(results), "exemplars": results}


# ---------------------------------------------------------------- rủi ro chép nguyên văn

def _shingle_hashes(tokens: list[str]) -> Iterator[int]:
    for i in range(len(tokens) - SHINGLE_SIZE + 1):
        digest = hashlib.blake2b(" ".join(tokens[i:i + SHINGLE_SIZE]).encode("utf-8"), digest_size=8).digest()
        yield int.from_bytes(digest, "little")


def _load_shingles(label: str) -> array.array:
    path = _corpus_dir(label) / "shingles.bin"
    if not path.is_file():
        raise FileNotFoundError(f"Chưa có corpus '{label}'. Chạy: unslop corpus ingest {label} <tệp.jsonl>")
    arr = array.array("Q")
    try:
        arr.frombytes(path.read_bytes())
    except (OSError, ValueError):
        raise ValueError(f"Tệp shingles.bin của corpus '{label}' bị hỏng; chạy lại: unslop corpus ingest {label} <tệp.jsonl>") from None
    if sys.byteorder != "little":
        arr.byteswap()
    if any(arr[i] > arr[i + 1] for i in range(len(arr) - 1)):
        raise ValueError(f"Tệp shingles.bin của corpus '{label}' bị hỏng (không có thứ tự); chạy lại ingest.")
    return arr


def copy_risk(text: str, label: str, *, threshold: float = DEFAULT_COPY_THRESHOLD) -> dict[str, Any]:
    """Tỷ lệ 8-gram từ của bản nháp có sẵn nguyên văn trong kho bài; gắn cờ khi vượt ngưỡng."""
    arr = _load_shingles(label)
    hits: list[bool] = []
    for h in _shingle_hashes(_tokens(text)):
        pos = bisect.bisect_left(arr, h)
        hits.append(pos < len(arr) and arr[pos] == h)
    matched = sum(hits)
    longest = run = 0
    for hit in hits:
        run = run + 1 if hit else 0
        longest = max(longest, run)
    share = matched / len(hits) if hits else 0.0
    return {
        "label": validate_label(label),
        "shingle_size": SHINGLE_SIZE,
        "draft_shingles": len(hits),
        "matched_shingles": matched,
        "share": round(share, 4),
        "threshold": threshold,
        "longest_copied_words": longest + SHINGLE_SIZE - 1 if longest else 0,
        "flagged": share > threshold,
    }


# ---------------------------------------------------------------- mô hình "độ người thật"

def _auc(pos: list[float], neg: list[float]) -> float:
    """AUC = P(điểm người thật > điểm AI), tính theo hạng Mann–Whitney (hòa = 0,5)."""
    if not pos or not neg:
        return 0.0
    allv = sorted([(v, 1) for v in pos] + [(v, 0) for v in neg])
    rank_sum = 0.0
    i = 0
    while i < len(allv):
        j = i
        while j + 1 < len(allv) and allv[j + 1][0] == allv[i][0]:
            j += 1
        avg_rank = (i + j) / 2.0 + 1.0
        rank_sum += avg_rank * sum(lbl for _, lbl in allv[i:j + 1])
        i = j + 1
    n_p, n_n = len(pos), len(neg)
    return (rank_sum - n_p * (n_p + 1) / 2.0) / (n_p * n_n)


def _predict(model: dict[str, Any], vec: list[float]) -> float:
    x = [(v - m) / s for v, m, s in zip(vec, model["mean"], model["std"])]
    return _sigmoid(model["bias"] + sum(map(mul, model["weights"], x)))


def _logit(p: float) -> float:
    p = min(max(p, 1e-9), 1.0 - 1e-9)
    return math.log(p / (1.0 - p))


def _fit_from_probability(p: float, p_ref: float) -> float:
    """Dịch logit để p_ref (phân vị 10% của bài held-out đúng giọng) rơi đúng mốc 60 điểm."""
    return 100.0 * _sigmoid(_logit(p) - _logit(p_ref) + _logit(0.6))


def _style_vector(text: str) -> list[float]:
    norm = _nfc(text)
    feats = extract_features(norm)
    return [feats[f] for f in FEATURE_NAMES] + _function_freqs(_tokens(norm))


def _split_indices(n: int, rng: random.Random, ratios: tuple[float, ...]) -> list[list[int]]:
    """Xáo trộn rồi cắt [phần train, *các phần theo ratios]; mỗi phần theo ratios ≥ 1 mẫu."""
    idx = list(range(n))
    rng.shuffle(idx)
    parts: list[list[int]] = []
    start = 0
    for r in ratios:
        size = max(1, round(n * r))
        parts.append(idx[start:start + size])
        start += size
    return [idx[start:], *parts]


def _fit_logistic(
    xs: list[list[float]], ys: list[int], sample_w: list[float], *, iterations: int, learning_rate: float, l2: float
) -> dict[str, Any]:
    """Hồi quy logistic có trọng số mẫu trên đặc trưng chuẩn hóa (gradient toàn lô, tất định)."""
    cols = [list(c) for c in zip(*xs)]
    mean = [statistics.fmean(c) for c in cols]
    std = [statistics.pstdev(c) or 1.0 for c in cols]
    zs = [[(v - m) / s for v, m, s in zip(x, mean, std)] for x in xs]
    z_cols = [list(c) for c in zip(*zs)]
    n = len(zs)
    weights = [0.0] * len(cols)
    bias = 0.0
    for _ in range(iterations):
        err = [sw * (_sigmoid(bias + sum(map(mul, weights, z))) - y) for z, y, sw in zip(zs, ys, sample_w)]
        bias -= learning_rate * sum(err) / n
        for j, col in enumerate(z_cols):
            weights[j] -= learning_rate * (sum(map(mul, err, col)) / n + l2 * weights[j])
    return {
        "mean": [round(m, 8) for m in mean],
        "std": [round(s, 8) for s in std],
        "weights": [round(w, 8) for w in weights],
        "bias": round(bias, 8),
    }


def _training_texts(paths: Iterable[str | os.PathLike[str]], text_field: str) -> list[str]:
    return [t for t in (_record_text(obj, text_field) for obj in _read_jsonl(paths)) if t and core.WORD_RE.search(t)]


def _text_key(text: str) -> str:
    return hashlib.sha256(_nfc(text).strip().encode("utf-8")).hexdigest()


def _dedupe(texts: list[str], seen: set[str], banned: frozenset[str] = frozenset()) -> tuple[list[str], int, int]:
    """Giữ lần xuất hiện đầu (theo sha256 NFC); trả (bài giữ, số bài trùng bỏ, số bài thuộc `banned` bỏ)."""
    kept: list[str] = []
    dup = 0
    overlap = 0
    for t in texts:
        key = _text_key(t)
        if key in banned:
            overlap += 1
        elif key in seen:
            dup += 1
        else:
            seen.add(key)
            kept.append(t)
    return kept, dup, overlap


def _unique_name(name: str, used: set[str]) -> str:
    out = name
    i = 2
    while out in used:
        out = f"{name}#{i}"
        i += 1
    used.add(out)
    return out


def calibrate(
    label: str,
    negative_paths: Iterable[str | os.PathLike[str]],
    other_labels: Iterable[str] = (),
    *,
    text_field: str = "text",
    folds: int = 5,
    seed: int = 1337,
    iterations: int = 400,
    learning_rate: float = 0.5,
    l2: float = 1e-3,
    progress: Callable[[str], None] | None = None,
) -> dict[str, Any]:
    """Huấn luyện mô hình riêng cho `label`: bài của nhãn vs bài AI (negatives) + bài các corpus khác.

    Đặc trưng = ~50 đặc trưng văn phong/cấu trúc + tần suất hư từ (Burrows), chuẩn hóa theo mean/std gộp mọi
    tác giả trong tập train. Bài trùng (sha256 NFC) bị bỏ, bài có ở cả nhãn lẫn đối chứng bị loại khỏi đối chứng.
    Kiểm định chéo K-fold phân tầng theo từng nguồn (seed cố định): dự đoán out-of-fold dùng để báo AUC;
    p_ref = phân vị 10% điểm out-of-fold của bài đúng giọng thuộc fold 1..K-1, còn fold 0 giữ ngoài để báo
    `self` khách quan. Mô hình cuối huấn luyện trên toàn bộ dữ liệu; lưu trọng số + p_ref vào profile.json.
    """
    if isinstance(folds, bool) or not isinstance(folds, int) or folds < 2:
        raise ValueError("folds phải là số nguyên ≥ 2.")
    if isinstance(iterations, bool) or not isinstance(iterations, int) or iterations < 1:
        raise ValueError("iterations phải là số nguyên ≥ 1.")
    if not _is_number(learning_rate) or learning_rate <= 0:
        raise ValueError("learning_rate phải là số dương hữu hạn.")
    if not _is_number(l2) or l2 < 0:
        raise ValueError("l2 phải là số không âm hữu hạn.")
    label = validate_label(label)
    profile = _read_profile(label)  # mô hình cũ (kể cả hỏng/khác phiên bản) sẽ bị thay
    label_seen: set[str] = set()
    label_texts, dropped_dup, _ = _dedupe([d["text"] for d in _load_docs(label)], label_seen)
    label_keys = frozenset(label_seen)
    raw_groups: list[tuple[str, list[str]]] = [
        (pathlib.Path(path).stem, _training_texts([path], text_field)) for path in negative_paths
    ]
    seen_others: set[str] = set()
    for other in other_labels:
        other = validate_label(other)
        if other == label:
            raise ValueError(f"--others không được chứa chính nhãn '{label}'.")
        if other in seen_others:
            continue
        seen_others.add(other)
        raw_groups.append((f"corpus:{other}", [d["text"] for d in _load_docs(other)]))
    neg_seen: set[str] = set()
    used_names: set[str] = {label}
    dropped_overlap = 0
    neg_groups: list[tuple[str, list[str]]] = []
    for name, texts in raw_groups:
        kept, dup, overlap = _dedupe(texts, neg_seen, label_keys)
        dropped_dup += dup
        dropped_overlap += overlap
        if kept:
            neg_groups.append((_unique_name(name, used_names), kept))
    groups = [(label, label_texts), *neg_groups]
    if sum(len(texts) for _, texts in neg_groups) < 2:
        raise ValueError("Cần ít nhất 2 bài đối chứng (--negatives hoặc --others) có nội dung hợp lệ.")
    min_label_docs = max(8, folds)
    if len(groups[0][1]) < min_label_docs:
        raise ValueError(f"Corpus '{label}' cần tối thiểu {min_label_docs} bài để calibrate.")

    rng = random.Random(seed)
    # (vector, chỉ số nguồn, fold) — nguồn 0 là chính nhãn; chia fold xoay vòng sau khi xáo trộn trong từng nguồn
    all_groups = groups
    data: list[tuple[list[float], int, int]] = []
    for gi, (name, texts) in enumerate(all_groups):
        if progress:
            progress(f"calibrate {label}: trích đặc trưng {name} ({len(texts)} bài)")
        vecs = [_style_vector(t) for t in texts]
        order = list(range(len(vecs)))
        rng.shuffle(order)
        data += [(vecs[i], gi, (len(data) + rank) % folds) for rank, i in enumerate(order)]

    def fit_on(rows: list[tuple[list[float], int, int]]) -> dict[str, Any]:
        # Cân bằng: lớp đúng giọng nặng 1/2 tổng trọng số, mỗi nguồn đối chứng có mặt chia đều 1/2 còn lại
        counts = Counter(g for _, g, _ in rows)
        if counts[0] == 0 or len(counts) < 2:
            raise ValueError("Thiếu mẫu huấn luyện cho cả hai lớp trong một fold calibrate.")
        n_neg_groups = len(counts) - 1
        n = len(rows)
        sample_w = [n * (0.5 / counts[g] if g == 0 else 0.5 / n_neg_groups / counts[g]) for _, g, _ in rows]
        return _fit_logistic(
            [v for v, _, _ in rows], [int(g == 0) for _, g, _ in rows], sample_w,
            iterations=iterations, learning_rate=learning_rate, l2=l2,
        )

    oof: list[list[float]] = [[] for _ in all_groups]
    self_calib: list[float] = []
    self_holdout: list[float] = []
    for fold in range(folds):
        if progress:
            progress(f"calibrate {label}: fold {fold + 1}/{folds}")
        fold_model = fit_on([row for row in data if row[2] != fold])
        for vec, gi, f in data:
            if f == fold:
                p = _predict(fold_model, vec)
                oof[gi].append(p)
                if gi == 0:
                    (self_holdout if fold == 0 else self_calib).append(p)
    if progress:
        progress(f"calibrate {label}: mô hình cuối trên toàn bộ {len(data)} bài")
    model = fit_on(data)
    model["feature_names"] = list(CLASSIFIER_FEATURES)
    # Trung bình thô từng đặc trưng: bài của nhãn vs đối chứng (mỗi nguồn nặng như nhau) → chiều "nhiều hơn/ít hơn"
    # trên thẻ giọng là so sánh trực tiếp, không phụ thuộc dấu trọng số (dễ đảo khi đặc trưng tương quan)
    group_vecs = [[v for v, g, _ in data if g == gi] for gi in range(len(all_groups))]
    group_means = [[statistics.fmean(col) for col in zip(*vecs)] for vecs in group_vecs]
    model["label_mean"] = [round(m, 6) for m in group_means[0]]
    model["negative_mean"] = [round(statistics.fmean(col), 6) for col in zip(*group_means[1:])]
    p_pos = sorted(oof[0])
    p_ref = min(max(_quantile(sorted(self_calib), 0.1), 1e-9), 1.0 - 1e-9)
    model["p_ref"] = p_ref

    def fit_stats(ps: list[float]) -> dict[str, Any]:
        fits = [_fit_from_probability(p, p_ref) for p in ps]
        return {
            "n_test": len(fits),
            "median_fit": round(statistics.median(fits), 1),
            "share_fit_ge_60": round(sum(f >= DEFAULT_FIT_THRESHOLD for f in fits) / len(fits), 4),
        }

    sources = {
        name: {"auc": round(_auc(p_pos, oof[gi]), 4), **fit_stats(oof[gi])}
        for gi, (name, _) in enumerate(all_groups) if gi
    }
    metrics = {
        "auc": round(_auc(p_pos, [p for ps in oof[1:] for p in ps]), 4),
        "folds": folds,
        "n_train": len(data),
        "dropped_duplicates": dropped_dup,
        "dropped_overlap_with_label": dropped_overlap,
        # Fold 0 không dùng để chọn p_ref → tỷ lệ ≥60 ở đây là số đo khách quan (mục tiêu ~0.9)
        "self": {"basis": "fold 0 giữ ngoài (không dùng chọn p_ref)", "calibration_target": 0.9, **fit_stats(self_holdout)},
        "sources": sources,
    }
    model.update({
        "seed": seed,
        "negatives": [name for name, _ in neg_groups],
        "metrics": metrics,
        "calibrated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
    })
    profile["classifier"] = model
    _atomic_write(_corpus_dir(label) / "profile.json", (json.dumps(profile, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode("utf-8"))
    return {"label": label, "p_ref": round(p_ref, 6), "metrics": metrics}


def train_humanness(
    human_paths: Iterable[str | os.PathLike[str]],
    ai_paths: Iterable[str | os.PathLike[str]],
    out: str | os.PathLike[str] | None = None,
    *,
    text_field: str = "text",
    val_ratio: float = 0.2,
    test_ratio: float = 0.2,
    max_fpr: float = DEFAULT_MAX_FPR,
    seed: int = 1337,
    iterations: int = 400,
    learning_rate: float = 0.5,
    l2: float = 1e-3,
) -> dict[str, Any]:
    """Huấn luyện hồi quy logistic chuẩn hóa (thuần Python) phân biệt bài người thật / bài AI.

    Bài trùng (sha256 NFC) chỉ giữ 1 bản; bài có ở cả 2 lớp bị bỏ khỏi cả 2. Tách phân tầng train / validation /
    test (seed cố định): ngưỡng p_human chọn trên validation sao cho FPR (người thật bị gắn AI) ≤ max_fpr;
    AUC/FPR/TPR báo trên test riêng (khách quan, không dùng để chọn ngưỡng).
    """
    if not _is_number(val_ratio) or not _is_number(test_ratio) or val_ratio <= 0 or test_ratio <= 0 or val_ratio + test_ratio >= 1.0:
        raise ValueError("val_ratio và test_ratio phải > 0 và có tổng < 1.")
    if not _is_number(max_fpr) or not (0.0 <= max_fpr < 1.0):
        raise ValueError("max_fpr phải nằm trong khoảng [0, 1).")
    if isinstance(iterations, bool) or not isinstance(iterations, int) or iterations < 1:
        raise ValueError("iterations phải là số nguyên ≥ 1.")
    if not _is_number(learning_rate) or learning_rate <= 0:
        raise ValueError("learning_rate phải là số dương hữu hạn.")
    if not _is_number(l2) or l2 < 0:
        raise ValueError("l2 phải là số không âm hữu hạn.")
    human_keys: set[str] = set()
    ai_keys: set[str] = set()
    human_texts, dup_h, _ = _dedupe(_training_texts(human_paths, text_field), human_keys)
    ai_texts, dup_a, _ = _dedupe(_training_texts(ai_paths, text_field), ai_keys)
    both = human_keys & ai_keys
    human = [extract_features(t, story=True) for t in human_texts if _text_key(t) not in both]
    ai = [extract_features(t, story=True) for t in ai_texts if _text_key(t) not in both]
    if len(human) < 8 or len(ai) < 8:
        raise ValueError(f"Cần tối thiểu 8 bài mỗi lớp (đang có {len(human)} bài người thật, {len(ai)} bài AI).")

    rng = random.Random(seed)
    train: list[tuple[list[float], int]] = []
    val: dict[int, list[list[float]]] = {}
    test: dict[int, list[list[float]]] = {}
    for rows, y in ((human, 1), (ai, 0)):
        vecs = [[r[f] for f in HUMANNESS_FEATURES] for r in rows]
        tr_idx, va_idx, te_idx = _split_indices(len(vecs), rng, (val_ratio, test_ratio))
        train += [(vecs[i], y) for i in tr_idx]
        val[y] = [vecs[i] for i in va_idx]
        test[y] = [vecs[i] for i in te_idx]
    n = len(train)
    n_pos = sum(y for _, y in train)
    if n_pos == 0 or n - n_pos == 0 or not val.get(1) or not test.get(1) or not test.get(0):
        raise ValueError("Tập train/val/test rỗng sau khi chia; hãy giảm val_ratio/test_ratio hoặc thêm dữ liệu.")
    w_pos, w_neg = n / (2.0 * n_pos), n / (2.0 * (n - n_pos))
    model: dict[str, Any] = {
        "schema": HUMANNESS_SCHEMA,
        "schema_version": core.VERSION,
        "feature_names": list(HUMANNESS_FEATURES),
        **_fit_logistic(
            [x for x, _ in train], [y for _, y in train], [w_pos if y else w_neg for _, y in train],
            iterations=iterations, learning_rate=learning_rate, l2=l2,
        ),
    }
    val_h = sorted(_predict(model, v) for v in val[1])
    threshold = val_h[min(len(val_h) - 1, int(math.floor(max_fpr * len(val_h))))]
    p_h = [_predict(model, v) for v in test[1]]
    p_ai = [_predict(model, v) for v in test[0]]
    metrics = {
        "auc": round(_auc(p_h, p_ai), 4),
        "fpr": round(sum(1 for p in p_h if p < threshold) / len(p_h), 4),
        "tpr": round(sum(1 for p in p_ai if p < threshold) / len(p_ai), 4),
        "val_fpr": round(sum(1 for p in val_h if p < threshold) / len(val_h), 4),
        "n_human": len(human),
        "n_ai": len(ai),
        "dropped_duplicates": dup_h + dup_a,
        "dropped_cross_class": len(both),
        "n_train": n,
        "n_val_human": len(val[1]),
        "n_val_ai": len(val[0]),
        "n_test_human": len(p_h),
        "n_test_ai": len(p_ai),
    }
    model.update({
        "threshold": threshold,
        "max_fpr": max_fpr,
        "seed": seed,
        "metrics": metrics,
        "trained_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
    })
    path = pathlib.Path(out) if out else _models_dir() / "humanness.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    _atomic_write(path, (json.dumps(model, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode("utf-8"))
    return {"model_path": str(path), "threshold": round(threshold, 6), "metrics": metrics}


def score_humanness(text: str, model_path: str | os.PathLike[str] | None = None) -> dict[str, Any]:
    """Xác suất bản nháp là văn người thật (p_human) theo mô hình đã huấn luyện."""
    path = pathlib.Path(model_path) if model_path else _models_dir() / "humanness.json"
    if not path.is_file():
        which = "tại đường dẫn đã chỉ định" if model_path else "mặc định"
        raise FileNotFoundError(f"Chưa có mô hình humanness {which}. Chạy: unslop corpus train-humanness --human … --ai …")
    try:
        model = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        raise ValueError("Mô hình humanness bị hỏng hoặc không phải JSON hợp lệ; hãy huấn luyện lại.") from None
    _validate_linear_model(model, None, "Mô hình humanness")
    if model.get("schema") != HUMANNESS_SCHEMA or not (_is_number(model.get("threshold")) and 0.0 <= model["threshold"] <= 1.0):
        raise ValueError("Mô hình humanness không hợp lệ hoặc tạo bởi phiên bản khác; hãy huấn luyện lại.")
    feats = extract_features(text, story=not set(model["feature_names"]) <= set(FEATURE_NAMES))
    p = _predict(model, [feats[f] for f in model["feature_names"]])
    return {
        "p_human": round(p, 4),
        "threshold": round(model["threshold"], 4),
        "passed": p >= model["threshold"],
        "model_path": str(path),
    }


def graft_persona_blueprint(label: str, persona_slug: str | None = None) -> dict[str, Any]:
    """Ghép khuôn Format + Nhịp xuống dòng/câu của corpus vào Brand Voice Identity Persona của thương hiệu (0 tên nguồn ngoài)."""
    card = style_card(label)
    bp = dict(card.get("writing_blueprint") or {})
    persona_info = None
    if persona_slug is not None and persona_slug != "":
        safe_slug = sanitize_slug(persona_slug)
        raw_pfile = unslop_home() / "personas" / f"{safe_slug}.json"
        if raw_pfile.is_symlink():
            raise ValueError(f"Hồ sơ persona '{safe_slug}' không hợp lệ (không chấp nhận symlink).")
        pfile = persona_file_path(safe_slug)
        if pfile.is_file():
            try:
                pd = json.loads(pfile.read_text(encoding="utf-8"))
            except (OSError, UnicodeDecodeError, json.JSONDecodeError):
                raise ValueError(f"Hồ sơ persona '{safe_slug}' bị hỏng hoặc không phải JSON hợp lệ.") from None
            if not isinstance(pd, dict):
                raise ValueError(f"Hồ sơ persona '{safe_slug}' phải là đối tượng JSON.")

            def _first_list(*vals: Any, limit: int) -> list[Any]:
                for v in vals:
                    if isinstance(v, list) and v:
                        return v[:limit]
                return []

            raw_slug = pd.get("slug")
            raw_name = pd.get("display_name") or pd.get("name")
            persona_info = {
                "slug": raw_slug.strip() if isinstance(raw_slug, str) and raw_slug.strip() else safe_slug,
                "name": raw_name.strip() if isinstance(raw_name, str) and raw_name.strip() else safe_slug,
                "role": pd.get("role"),
                "pronouns": pd.get("pronouns"),
                "dialect": pd.get("dialect"),
                "audience_icp": pd.get("audience_icp"),
                "common_enemy": pd.get("common_enemy"),
                "tone_energy": pd.get("tone_energy"),
                "primary_goal": pd.get("primary_goal"),
                "contrarian_beliefs": _first_list(pd.get("contrarian_beliefs"), limit=6),
                "personal_red_lines": _first_list(pd.get("personal_red_lines"), limit=8),
                "emoji_budget": pd.get("emoji_budget", 0),
                "protect_list": _first_list(pd.get("protect_list"), limit=12),
                "signature_phrases": _first_list(pd.get("signature_phrases"), pd.get("anchors"), limit=12),
                "never_say": _first_list(pd.get("never_say"), pd.get("forbidden_phrases"), pd.get("never_use"), limit=15),
                "story_proof_bank": _first_list(pd.get("story_proof_bank"), limit=6),
                "voice_metrics": pd.get("voice_metrics"),
            }
    return {
        "corpus_label": card["label"],
        "format_blueprint": bp,
        "brand_persona": persona_info,
        "graft_rule": (
            "GIỮ 100% khung format, số đoạn, nhịp câu/đoạn, cách xuống dòng và hơi thở tự nhiên của `format_blueprint`; "
            "THAY 100% góc nhìn, trải nghiệm, xưng hô, chất liệu thực tế và cá tính bằng `brand_persona` của chúng ta; "
            "CẤM rào đón an toàn 2 chiều, CẤM bịa nhân vật ngôi 3, CẤM chép câu gốc."
        ),
    }
