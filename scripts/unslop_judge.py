#!/usr/bin/env python3
"""
unslop_judge.py — Bộ chấm đa chiều 6 trục Craft, Blind Pairwise Judge & bộ điều khiển
vòng lặp viết lại tối đa 3 vòng cho unslop-text v7.2.1 (AgentSea · Apache-2.0 · zero-dependency).

Hoàn thiện Lát cắt 3 của kiến trúc v7 (docs/decisions/2026-12-17-v7-generate-judge-loop.md):
  1. analyze_craft_axes(): chấm tách bạch 6 trục vi mô:
     - word_sentence (từng chữ & từng câu)
     - hook (dòng đầu / trước nút 'Xem thêm' 125 ký tự / 2 câu đầu)
     - bait_cta (2 đoạn cuối, bait ép tương tác, kết bài răn dạy, Vùng Đỏ 1)
     - layout_cadence (nhịp đọc, burstiness, tường chữ mobile, broetry, emoji/bold)
     - anchor_specificity (mật độ mốc cụ thể / 100 từ, số liệu thật vs % rỗng)
     - format_fit (đúng ngân sách & chuẩn của từng thể loại trong 10 genre)
  2. judge_text(): hợp nhất analyze_text (G4 + anchor_density) + 6 trục Craft
     + humanize_line_audit (Gen-5 De-Polish) + tùy chọn corpus fit & humanness
     → xuất judge_score (0–100), grade (S/A/B/C/D), verdict & surgical_rewrite_plan.
  3. blind_pairwise_judge(): so sánh cặp mù 2 chiều (A, B) và (B, A) chống position bias,
     kiểm tra bảo toàn dữ kiện (compare_before_after khi is_before_after=True),
     và xuất sẵn 2 gói prompt chấm chéo mù cho mô hình khác họ.
  4. evaluate_rewrite_loop(): đánh giá tiến trình vòng lặp tối đa 3 vòng (draft_1..draft_3),
     chọn vòng tốt nhất và dừng sớm ngay khi đạt chuẩn hoặc phát hiện tụt/lệch số liệu.
"""
from __future__ import annotations

from collections import Counter
import hashlib
import math
import os
import pathlib
import re
import sys
import tempfile
import unicodedata
from typing import Any

SCRIPT_DIR = pathlib.Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import unslop_core as core  # noqa: E402

CRAFT_AXIS_ORDER: tuple[str, ...] = (
    "word_sentence",
    "hook",
    "bait_cta",
    "layout_cadence",
    "anchor_specificity",
    "format_fit",
)

CRAFT_AXIS_LABELS: dict[str, str] = {
    "word_sentence": "Từng chữ & Từng câu",
    "hook": "Hook & Cửa sổ 3 giây đầu",
    "bait_cta": "Bait, Kết bài & CTA",
    "layout_cadence": "Bố cục & Nhịp đọc",
    "anchor_specificity": "Mốc cụ thể & Dẫn chứng",
    "format_fit": "Chuẩn Format & Kênh",
}

CRAFT_AXIS_WEIGHTS: dict[str, float] = {
    "word_sentence": 0.24,
    "hook": 0.20,
    "bait_cta": 0.14,
    "layout_cadence": 0.16,
    "anchor_specificity": 0.14,
    "format_fit": 0.12,
}

_HOOK_RULE_IDS: frozenset[str] = frozenset({
    "GATE_WEAK_HOOK_3S",
    "A7_DIGITAL_ERA",
    "A7_ERA_40",
    "A7_TODAY_WORLD",
    "A7_MOST_PEOPLE",
    "A7_RHETORICAL_TITLE_HOOK",
    "A7_CLICKBAIT_EMPTY_HOOK",
    "A8_SAVE_BOOKMARK_BAIT_2026",
    "LEX_IMAGINE_OPENER",
    "SCR_OPEN_CLICHE",
    "VIS_HEADLINE_TOO_LONG",
    "G3_FAKE_NOSTALGIA_OPENER",
    "G3_PHANTOM_CROWD_OPENER",
    "G3_VAGUE_PLURAL_OPENER",
    "G3_IMAGINE_SCENE_CUE",
    "G3_SAFE_DIARY_OPENER",
    "G4_REVEAL",
    "G4_SECTOR_OPENER",
    "G4_ABSTRACT_OPENER",
    "G4_SCENE_CLICHE",
    "G4_TROPE_ECHO_AND_SWAP_COMMENT",
    "H4_ASSISTANT_OPENING",
})

_HOOK_OPENING_SCOPED_IDS: frozenset[str] = frozenset({
    "G4_REVEAL",
    "A7_DIGITAL_ERA",
    "A7_ERA_40",
    "A7_TODAY_WORLD",
    "A7_MOST_PEOPLE",
    "A7_RHETORICAL_TITLE_HOOK",
    "A7_CLICKBAIT_EMPTY_HOOK",
    "A8_SAVE_BOOKMARK_BAIT_2026",
    "G3_IMAGINE_SCENE_CUE",
    "LEX_IMAGINE_OPENER",
})

_BAIT_CTA_RULE_IDS: frozenset[str] = frozenset({
    "A8_CLICHE_ENDING",
    "A8_ENGAGEMENT_BAIT",
    "A8_INBOX_URGENCY",
    "A8_COMMENT_KEYWORD_BAIT_VN",
    "A8_SAVE_BOOKMARK_BAIT_2026",
    "EN_REASSURANCE_KICKER",
    "LEX_ENGAGEMENT_HOLLOW_PROMPT",
    "SCR_OUTRO_CLICHE",
    "H4_ASSISTANT_CLOSING",
    "RED1_UNVERIFIED_MONEY_CLAIM",
    "G3_FRAMED_CLOSING_CLICHE",
    "G3_SYMMETRIC_MORAL_CLOSE",
    "G3_SAFE_TIDY_WRAPUP",
    "G4_SENTIMENTAL_PROP_CLOSURE",
    "G4_BALANCED_TWO_CLAUSE_MORAL",
    "G4_TROPE_CROWNING_LINE",
})

_LAYOUT_RULE_IDS: frozenset[str] = frozenset({
    "CAD_UNIFORM_RHYTHM",
    "CAD_BRO_POETRY",
    "CAD_ANAPHORA_OVERLOAD",
    "CAD_UNIFORM_PARAGRAPHS",
    "CAD_MOBILE_LONG_PARA",
    "G4_LINKEDIN_BROETRY_VN",
    "FMT_BOLD_MID_SENTENCE",
    "FMT_BOLD_LABEL_BULLETS",
    "FMT_TITLE_CASE_VI",
    "FMT_EM_DASH",
    "FMT_COLON_OVERUSE_2026",
    "FMT_EMOJI_BULLETS",
    "FMT_HEADING_ALLCAPS_SOCIAL",
    "FMT_RAW_URL_IN_SOCIAL_BODY",
    "VIS_ALL_CAPS_SCREAM",
})

_ANCHOR_RULE_IDS: frozenset[str] = frozenset({
    "G4_NO_ANCHOR",
    "G3_EMPTY_ROUND_PCT",
    "C10_VAGUE_AUTHORITY",
    "LEX_BORROWED_AUTHORITY_2026",
})

_FORMAT_RULE_IDS: frozenset[str] = frozenset({
    "CAD_MICRO_OVERFLOW",
    "CAD_VISUAL_BLOCK_OVERFLOW",
    "VIS_HEADLINE_TOO_LONG",
    "CAD_SPOKEN_UNBREATHABLE",
    "SCR_OPEN_CLICHE",
    "SCR_WRITTEN_CONNECTORS",
    "SCR_OUTRO_CLICHE",
    "IMG_SLASH_FRAME",
    "IMG_MORAL_SLOGAN",
    "VIS_ALL_CAPS_SCREAM",
    "H1_PLACEHOLDER",
    "H3_TOOL_CITATION",
    "H5_AI_SELF_REF",
    "H6_THINK_TAG",
    "H6_FOREIGN_SCRIPT_LEAK",
    "H7_OUTDATED_DISTRICT",
    "H7_OUTDATED_36HD",
    "HTML_PURPLE_GRADIENT",
    "FMT_RAW_URL_IN_SOCIAL_BODY",
    "RED1_UNVERIFIED_MONEY_CLAIM",
    "RED3_SECRET_LEAK",
    "G3_IMAGE_NOTE_LEAK",
    "DIALECT_MIX_CLASH",
    "DIALECT_CARICATURE_OVERLOAD",
})

_CONCRETE_CHANNEL_GENRES: frozenset[str] = frozenset({"social", "sales", "script"})

# Các luật mà số liệu nằm BÊN TRONG snippet của chúng là số clickbait/cam kết láo/rác kỹ thuật
# nên việc bản sửa xóa bỏ chúng là hợp lệ, không bị coi là "làm rơi dữ kiện thật".
_STRIPPABLE_SLOP_FACT_RULES: frozenset[str] = frozenset({
    "A7_CLICKBAIT_EMPTY_HOOK",
    "A8_COMMENT_KEYWORD_BAIT_VN",
    "RED1_UNVERIFIED_MONEY_CLAIM",
    "G3_EMPTY_ROUND_PCT",
    "H3_TOOL_CITATION",
    "H7_OUTDATED_DISTRICT",
    "H7_OUTDATED_36HD",
})


_CLICKBAIT_LEAD_PCT_RE = re.compile(r"^\s*(9\d%)")
_RED1_CLAIM_WINDOW_RE = re.compile(
    r"(?:cam\s+kết|đảm\s+bảo|bảo\s+đảm)[^.!?\n,;]{0,40}?(?:trong\s+\d+\s*(?:ngày|tuần|tháng|giờ)|100%|x\d+|gấp\s+\d+\s*lần)(?:\s+trong\s+\d+\s*(?:ngày|tuần|tháng|giờ))?",
    re.IGNORECASE,
)


def write_text_atomic_no_symlink(path: pathlib.Path, content: str) -> None:
    """Ghi tệp nguyên tử, từ chối đích symlink và mọi symlink mới trên đường dẫn tạo ra."""
    p = pathlib.Path(path)
    if p.is_symlink():
        raise ValueError(f"Từ chối ghi đè tệp đích là symlink: {p}")
    parent = p.parent
    # Kiểm tra các thành phần cha hiện hữu không phải symlink dẫn ra ngoài bất ngờ (chỉ chặn symlink trực tiếp ở đích & cha gần nhất)
    if parent.is_symlink():
        raise ValueError(f"Từ chối ghi báo cáo qua thư mục cha symlink: {parent}")
    parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{p.name}.", suffix=".tmp", dir=str(parent))
    tmp_path = pathlib.Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(content)
            fh.flush()
            os.fsync(fh.fileno())
        if p.is_symlink():
            raise ValueError(f"Từ chối ghi đè tệp đích là symlink: {p}")
        os.replace(tmp_path, p)
    except Exception:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def _offset_from_line_col(text: str, line: int, col: int) -> int:
    if line <= 1:
        return max(0, col - 1)
    idx = 0
    for _ in range(line - 1):
        nl = text.find("\n", idx)
        if nl < 0:
            return len(text)
        idx = nl + 1
    return min(len(text), idx + max(0, col - 1))


def _extract_extended_fact_counts(text: str) -> Counter[str]:
    """Trích đầy đủ cả số liệu chuẩn (NUMBER_UNIT_RE/TIME_DATE_RE) lẫn số lượng kinh doanh/kỹ thuật (_FACT_COUNT_NOUN_RE)."""
    import unicodedata
    norm = unicodedata.normalize("NFC", text).lower()
    raw_spans: list[tuple[int, int, str]] = []
    for rx in (core.NUMBER_UNIT_RE, core.TIME_DATE_RE, core._FACT_COUNT_NOUN_RE):
        for m in rx.finditer(norm):
            tok = re.sub(r"\s+", " ", m.group(0).strip())
            if tok:
                raw_spans.append((m.start(), m.end(), tok))
    raw_spans.sort(key=lambda x: (x[0], -(x[1] - x[0])))
    counts: Counter[str] = Counter()
    last_end = -1
    for s, e, tok in raw_spans:
        if s < last_end:
            continue
        counts[tok] += 1
        last_end = e
    return counts


def _extract_exempt_slop_fact_tokens(before_text: str, violations: list[dict[str, Any]]) -> Counter[str]:
    """Chỉ trích chính xác các token số rác nằm đúng trong cụm clickbait/bait/RED1/rác kỹ thuật (không ăn lan sang số thật)."""
    norm_before = unicodedata.normalize("NFC", before_text).replace("\r\n", "\n").replace("\r", "\n")
    counts: Counter[str] = Counter()
    for v in violations:
        rid = v.get("rule_id")
        if rid not in _STRIPPABLE_SLOP_FACT_RULES:
            continue
        snip = str(v.get("snippet") or "")
        if rid == "A7_CLICKBAIT_EMPTY_HOOK":
            m_pct = _CLICKBAIT_LEAD_PCT_RE.search(snip)
            if m_pct:
                counts[m_pct.group(1).lower()] += 1
            continue
        if rid == "RED1_UNVERIFIED_MONEY_CLAIM":
            off = _offset_from_line_col(norm_before, int(v.get("line", 1)), int(v.get("col", 1)))
            window = norm_before[off : off + len(snip) + 28]
            m_red = _RED1_CLAIM_WINDOW_RE.match(window)
            target_seg = m_red.group(0) if m_red else snip
            counts.update(_extract_extended_fact_counts(target_seg))
            continue
        counts.update(_extract_extended_fact_counts(snip))
    return counts


def _evaluate_before_after_facts(
    before_text: str,
    after_text: str,
    *,
    genre: str,
    before_violations: list[dict[str, Any]],
    include_custom_tells: bool = True,
) -> dict[str, Any]:
    """Đánh giá bảo toàn dữ kiện Trước → Sau: chặn rơi, bịa thêm, tráo chủ thể và tụt số lần xuất hiện (gồm cả số lượng kinh doanh)."""
    cmp_res = core.compare_before_after(
        before_text,
        after_text,
        genre=genre,
        include_custom_tells=include_custom_tells,
    )
    fp = cmp_res.get("fact_preservation", {})
    swapped = list(fp.get("swapped_context_facts", []))

    before_counts = _extract_extended_fact_counts(before_text)
    after_counts = _extract_extended_fact_counts(after_text)
    slop_tok_counts = _extract_exempt_slop_fact_tokens(before_text, before_violations)

    raw_dropped = sorted(set(before_counts) - set(after_counts))
    added = sorted(set(after_counts) - set(before_counts))
    common = sorted(set(before_counts) & set(after_counts))

    stripped_slop_tokens: list[str] = []
    dropped: list[str] = []
    for tok in raw_dropped:
        if slop_tok_counts.get(tok, 0) > 0 and slop_tok_counts[tok] >= before_counts.get(tok, 0):
            stripped_slop_tokens.append(tok)
        else:
            dropped.append(tok)

    # P1-03: Kiểm soát cả sai lệch số lần xuất hiện (chỉ miễn phần giảm tương ứng với số lần thuộc slop_tok_counts)
    unresolved_count_mismatches: list[dict[str, Any]] = []
    for tok in common:
        b_cnt = int(before_counts[tok])
        a_cnt = int(after_counts[tok])
        if a_cnt == b_cnt:
            continue
        exempt_n = int(slop_tok_counts.get(tok, 0))
        if a_cnt > b_cnt or a_cnt < (b_cnt - exempt_n):
            unresolved_count_mismatches.append({"fact": tok, "before_count": b_cnt, "after_count": a_cnt})

    fp_safe = not (dropped or added or swapped or unresolved_count_mismatches)
    return {
        "passed": fp_safe,
        "safe": fp_safe,
        "dropped_facts": dropped,
        "added_facts": added,
        "swapped_facts": swapped,
        "count_mismatches": unresolved_count_mismatches,
        "stripped_slop_tokens": stripped_slop_tokens,
        "compare_verdict": cmp_res.get("verdict"),
    }


def _clamp(val: float, lo: float = 0.0, hi: float = 100.0) -> float:
    return max(lo, min(hi, val))


def _penalty_from_findings(findings: list[dict[str, Any]], *, cap: float = 92.0) -> float:
    total = 0.0
    for f in findings:
        w = float(f.get("weight", 5))
        sev = f.get("severity", "warn")
        mult = 3.5 if sev == "error" else (2.8 if sev == "warn" else 1.5)
        total += w * mult
    return min(cap, total)


def analyze_craft_axes(
    text: str,
    *,
    genre: str = "social",
    dialect: str | None = None,
    raw_notes: str | None = None,
    report: dict[str, Any] | None = None,
    line_audit: dict[str, Any] | None = None,
    include_custom_tells: bool = True,
) -> dict[str, Any]:
    """Chấm tách bạch 6 trục nghề viết vi mô (0–100/trục) + chỉ số thực đo cho từng trục."""
    text = unicodedata.normalize("NFC", text).replace("\r\n", "\n").replace("\r", "\n")
    rep = report if report is not None else core.analyze_text(text, genre=genre, dialect=dialect, include_custom_tells=include_custom_tells)
    audit = line_audit if line_audit is not None else core.humanize_line_audit(
        text, genre=genre, dialect=dialect, raw_notes=raw_notes, include_custom_tells=include_custom_tells, report=rep
    )

    findings = list(rep.get("findings", []))
    metrics = rep.get("metrics", {})
    total_words = int(metrics.get("total_words", 0))
    if total_words == 0:
        empty_axes = {
            k: {
                "label": CRAFT_AXIS_LABELS[k],
                "score": 0.0,
                "weight": CRAFT_AXIS_WEIGHTS[k],
                "rule_ids": [],
                "metrics": {"total_words": 0},
            }
            for k in CRAFT_AXIS_ORDER
        }
        return {
            "craft_score": 0.0,
            "weakest_axis": "format_fit",
            "weakest_axis_score": 0.0,
            "axes": empty_axes,
        }
    sentences = core.split_sentences(text)
    paragraphs = core.split_paragraphs(text)
    g5 = audit.get("gen5_depolish", {})
    g5_codes = {str(h.get("code", "")) for h in g5.get("gen5_flags", [])}

    # --- 1. Từng chữ & Từng câu (word_sentence) ---
    ws_findings = [
        f for f in findings
        if f.get("rule_id") not in _LAYOUT_RULE_IDS
        and f.get("rule_id") not in _ANCHOR_RULE_IDS
        and (
            f.get("dimension") in ("lexical", "syntax", "redundancy", "discourse", "artifacts")
            or str(f.get("rule_id", "")).startswith((
                "G3_", "G4_", "EN_", "SYN_",
                "C1_", "C2_", "C3_", "C4_", "C5_", "C6_", "C9_", "C10_",
                "A4_", "H1_", "H3_", "H4_", "H5_", "H6_", "H7_",
            ))
        )
    ]
    ws_errors = [f for f in ws_findings if f.get("severity") == "error"]
    ws_soft = [f for f in ws_findings if f.get("severity") != "error"]
    soft_scale = min(2.5, total_words / 800.0) if total_words > 1000 else 1.0
    ws_penalty = min(85.0, _penalty_from_findings(ws_errors, cap=85.0) + (_penalty_from_findings(ws_soft, cap=85.0) / soft_scale))
    bloat_hits = int(audit.get("bloat_hits", 0))
    ws_penalty += min(15.0, (bloat_hits * 3.0) / soft_scale)
    if "G5D_FAKE_COLLOQUIAL_GRAFTING" in g5_codes:
        ws_penalty += 14.0
    ws_score = round(_clamp(100.0 - ws_penalty), 1)

    # --- 2. Hook & Cửa sổ 3 giây đầu (hook) ---
    first_nonempty = next((ln.strip() for ln in text.splitlines() if ln.strip()), "")
    first_sent = sentences[0]["text"] if sentences else first_nonempty
    hook_window = text.strip()[:140]
    hook_anchors = core._find_concrete_anchors(hook_window) if hook_window else []
    first_para_end_line = (
        paragraphs[0]["line"] + paragraphs[0]["text"].count("\n")
        if paragraphs else 2
    )
    opening_max_line = max(2, first_para_end_line)
    hook_findings = [
        f for f in findings
        if (
            f.get("rule_id") in _HOOK_RULE_IDS
            and (
                f.get("rule_id") not in _HOOK_OPENING_SCOPED_IDS
                or int(f.get("line", 99)) <= opening_max_line
            )
        )
        or (f.get("rule_id") == "FMT_HEADING_ALLCAPS_SOCIAL" and int(f.get("line", 99)) <= opening_max_line)
        or (f.get("rule_id") == "G4_NOT_X_BUT_Y" and int(f.get("line", 99)) <= opening_max_line)
    ]
    hook_penalty = _penalty_from_findings(hook_findings, cap=85.0)
    if "G5_INVENTED_OPENER" in g5_codes:
        hook_penalty += 16.0
    if "G5C_FORMULAIC_THREE_ACT_ARC" in g5_codes:
        hook_penalty += 12.0
    first_line_chars = len(first_nonempty)
    first_sent_words = len(core.WORD_RE.findall(first_sent))
    hook_notes: list[str] = []
    if not hook_findings and genre in _CONCRETE_CHANNEL_GENRES and total_words >= 70 and not hook_anchors:
        # Bài marketing dài nhưng cửa sổ mở bài chưa có mốc cụ thể nào — trừ nhẹ khuyến nghị
        hook_penalty += 6.0
        hook_notes.append("Cửa sổ mở bài (~140 ký tự đầu) chưa có con số, tên người, tên món hoặc sự việc cụ thể.")
    if genre == "script" and first_sent_words > 24:
        hook_penalty += 8.0
        hook_notes.append(f"Câu mở đầu video dài {first_sent_words} từ (> 24 từ), dễ làm rớt nhịp 3 giây đầu.")
    hook_score = round(_clamp(100.0 - hook_penalty), 1)

    # --- 3. Bait, Kết bài & CTA (bait_cta) ---
    tail_text = "\n".join(p["text"] for p in paragraphs[-2:]) if paragraphs else text
    tail_line_start = paragraphs[-2]["line"] if len(paragraphs) >= 2 else (paragraphs[-1]["line"] if paragraphs else 1)
    bait_findings = [
        f for f in findings
        if f.get("rule_id") in _BAIT_CTA_RULE_IDS
        or (int(f.get("line", 0)) >= tail_line_start and f.get("rule_id") in ("G4_TROPE_STAPLED_AFTERTHOUGHT", "G3_CHATBOT_SYCOPHANT_VN"))
    ]
    bait_penalty = _penalty_from_findings(bait_findings, cap=88.0)
    if "G5B_MAXIM_SYMMETRY_LESSON_TAIL" in g5_codes:
        bait_penalty += 18.0
    if "G5_INVENTED_LESSON_TAIL" in g5_codes:
        bait_penalty += 18.0
    if "G5C_FORMULAIC_THREE_ACT_ARC" in g5_codes:
        bait_penalty += 12.0
    bait_score = round(_clamp(100.0 - bait_penalty), 1)

    # --- 4. Bố cục & Nhịp đọc (layout_cadence) ---
    layout_findings = [f for f in findings if f.get("rule_id") in _LAYOUT_RULE_IDS]
    layout_penalty = _penalty_from_findings(layout_findings, cap=85.0)
    if "G5A_UNIFORM_CADENCE_FLATNESS" in g5_codes:
        layout_penalty += 16.0
    layout_score = round(_clamp(100.0 - layout_penalty), 1)

    # --- 5. Mốc cụ thể & Dẫn chứng (anchor_specificity) ---
    anchor_findings = [f for f in findings if f.get("rule_id") in _ANCHOR_RULE_IDS]
    anchor_penalty = _penalty_from_findings(anchor_findings, cap=80.0)
    anchor_count = int(metrics.get("anchor_count", 0))
    anchor_density = float(metrics.get("anchor_density", 0.0))
    if genre in _CONCRETE_CHANNEL_GENRES and total_words >= 50 and anchor_count == 0 and not any(
        f.get("rule_id") == "G4_NO_ANCHOR" for f in anchor_findings
    ):
        anchor_penalty += 14.0
    anchor_score = round(_clamp(100.0 - anchor_penalty), 1)

    # --- 6. Chuẩn Format & Kênh (format_fit) ---
    fmt_findings = [f for f in findings if f.get("rule_id") in _FORMAT_RULE_IDS]
    fmt_penalty = _penalty_from_findings(fmt_findings, cap=88.0)
    if total_words == 0:
        fmt_penalty = 100.0
    raw_grounding = g5.get("raw_note_grounding")
    if isinstance(raw_grounding, dict) and not raw_grounding.get("grounded", True):
        fmt_penalty += 15.0
    fmt_score = round(_clamp(100.0 - fmt_penalty), 1)

    axes: dict[str, dict[str, Any]] = {
        "word_sentence": {
            "label": CRAFT_AXIS_LABELS["word_sentence"],
            "score": ws_score,
            "weight": CRAFT_AXIS_WEIGHTS["word_sentence"],
            "rule_ids": [f["rule_id"] for f in ws_findings],
            "metrics": {
                "bloat_hits": bloat_hits,
                "clean_line_ratio": audit.get("clean_line_ratio", 1.0),
                "finding_count": len(ws_findings),
            },
        },
        "hook": {
            "label": CRAFT_AXIS_LABELS["hook"],
            "score": hook_score,
            "weight": CRAFT_AXIS_WEIGHTS["hook"],
            "rule_ids": [f["rule_id"] for f in hook_findings],
            "metrics": {
                "first_line_chars": first_line_chars,
                "first_sentence_words": first_sent_words,
                "hook_anchor_count": len(hook_anchors),
                "within_fb_see_more_125": first_line_chars <= 125,
                "notes": hook_notes,
            },
        },
        "bait_cta": {
            "label": CRAFT_AXIS_LABELS["bait_cta"],
            "score": bait_score,
            "weight": CRAFT_AXIS_WEIGHTS["bait_cta"],
            "rule_ids": [f["rule_id"] for f in bait_findings],
            "metrics": {
                "tail_preview": tail_text[:120].replace("\n", " "),
                "finding_count": len(bait_findings),
            },
        },
        "layout_cadence": {
            "label": CRAFT_AXIS_LABELS["layout_cadence"],
            "score": layout_score,
            "weight": CRAFT_AXIS_WEIGHTS["layout_cadence"],
            "rule_ids": [f["rule_id"] for f in layout_findings],
            "metrics": {
                "cv_sentence_words": metrics.get("cv_sentence_words", 0.0),
                "long_paragraph_count": metrics.get("long_paragraph_count", 0),
                "emoji_count": metrics.get("emoji_count", 0),
                "emoji_bullet_lines": metrics.get("emoji_bullet_lines", 0),
                "em_dash_count": metrics.get("em_dash_count", 0),
            },
        },
        "anchor_specificity": {
            "label": CRAFT_AXIS_LABELS["anchor_specificity"],
            "score": anchor_score,
            "weight": CRAFT_AXIS_WEIGHTS["anchor_specificity"],
            "rule_ids": [f["rule_id"] for f in anchor_findings],
            "metrics": {
                "anchor_count": anchor_count,
                "anchor_density": anchor_density,
                "total_words": total_words,
            },
        },
        "format_fit": {
            "label": CRAFT_AXIS_LABELS["format_fit"],
            "score": fmt_score,
            "weight": CRAFT_AXIS_WEIGHTS["format_fit"],
            "rule_ids": [f["rule_id"] for f in fmt_findings],
            "metrics": {
                "genre": genre,
                "total_words": total_words,
                "estimated_spoken_seconds": rep.get("estimated_spoken_seconds", 0.0),
                "hard_errors": int(rep.get("hard_errors", 0)),
                "raw_note_grounded": raw_grounding.get("grounded") if isinstance(raw_grounding, dict) else None,
            },
        },
    }

    weighted_craft = sum(axes[k]["score"] * CRAFT_AXIS_WEIGHTS[k] for k in CRAFT_AXIS_ORDER)
    weakest_key = min(CRAFT_AXIS_ORDER, key=lambda k: axes[k]["score"])
    weakest_score = axes[weakest_key]["score"]
    # Công thức bản lề liên tục (0 cliff tại 85.0): kéo điểm tổng mượt khi có trục tụt dưới 85
    overall_craft = round(
        _clamp(weighted_craft - 0.35 * max(0.0, 85.0 - weakest_score)),
        1,
    )
    return {
        "craft_score": overall_craft,
        "weakest_axis": weakest_key,
        "weakest_axis_score": weakest_score,
        "axes": axes,
    }


def _build_surgical_rewrite_plan(
    report: dict[str, Any],
    craft: dict[str, Any],
    audit: dict[str, Any],
    *,
    voice_fidelity: dict[str, Any] | None = None,
    max_items: int = 8,
) -> list[dict[str, Any]]:
    plan: list[dict[str, Any]] = []
    seen: set[str] = set()

    def _add(priority: str, target: str, issue: str, action: str, line: int | None = None) -> None:
        key = f"{target}|{issue[:50]}"
        if key in seen or len(plan) >= max_items:
            return
        seen.add(key)
        item: dict[str, Any] = {
            "priority": priority,
            "target": target,
            "issue": issue,
            "action": action,
        }
        if line is not None:
            item["line"] = line
        plan.append(item)

    # 1. Hard errors & Red Zones (RED1..3 / RED-1..3) first — never confuse redundancy RED_TRIGRAM_REPEAT with Red Zones
    for f in report.get("findings", []):
        rid = str(f.get("rule_id", ""))
        is_red_zone = bool(re.match(r"^RED(?:-|[123](?:_|$))", rid))
        if f.get("severity") == "error" or is_red_zone:
            _add(
                "P0",
                f.get("rule_id", "ERROR"),
                f.get("label", "Lỗi cứng cần gỡ ngay"),
                f.get("suggestion") or "Gỡ bỏ hoặc kiểm chứng lại câu chứa lỗi cứng.",
                line=int(f.get("line", 1)),
            )

    # 1b. Voice fidelity P0 blockers (copy risk, edit_bans, unapplied edit_replacements)
    if isinstance(voice_fidelity, dict):
        if voice_fidelity.get("copy_flagged"):
            cg = voice_fidelity.get("copy_guard") or {}
            share_pct = float(cg.get("copy_share") or 0.0)
            _add(
                "P0",
                "voice:copy_risk",
                f"Trùng cụm từ nguyên văn với bài mẫu của tác giả ({share_pct:.0%})",
                "Viết lại câu trùng bằng dữ kiện mới; chỉ giữ nhịp ngắt dòng & giọng, tuyệt đối không chép bài mẫu.",
            )
        for eb in (voice_fidelity.get("edit_ban_hits") or []):
            _add(
                "P0",
                "voice:edit_ban",
                f"Dính cụm tác giả từng xóa tay: '{eb}'",
                f"Xóa bỏ '{eb}' theo lịch sử sửa tay của tác giả.",
            )
        for rep_it in (voice_fidelity.get("unapplied_replacements") or []):
            if isinstance(rep_it, dict) and rep_it.get("before") and rep_it.get("after"):
                _add(
                    "P0",
                    "voice:edit_replacement",
                    f"Còn dùng '{rep_it['before']}' thay vì '{rep_it['after']}'",
                    f"Đổi '{rep_it['before']}' -> '{rep_it['after']}' đúng giọng tác giả.",
                )

    # 2. Gen-5 global flags
    for gf in audit.get("gen5_depolish", {}).get("gen5_flags", []):
        _add("P1", gf.get("code", "GEN5"), gf.get("detail", ""), gf.get("cut_action", ""))

    # 2b. Voice fidelity P1/P2 (learned bans & weak voice sub-axes)
    if isinstance(voice_fidelity, dict) and not voice_fidelity.get("error"):
        for lb in (voice_fidelity.get("learned_ban_hits") or [])[:3]:
            _add("P1", "voice:learned_ban", f"Dính cụm cấm của Voice Pack: '{lb}'", f"Cắt bỏ '{lb}' khỏi bài viết.")
        vf_axes = voice_fidelity.get("axes") or {}
        for ax_k, ax_v in sorted(vf_axes.items(), key=lambda kv: float((kv[1] or {}).get("score", 100.0))):
            sc = float((ax_v or {}).get("score", 100.0))
            if sc >= 85.0:
                continue
            matching_sugs = [s for g, s in zip(voice_fidelity.get("gaps") or [], voice_fidelity.get("suggestions") or []) if g.startswith(ax_k)]
            _add(
                "P1" if sc < 75.0 else "P2",
                f"voice:{ax_k}",
                f"Độ khớp giọng '{ax_k}' đạt {sc:.1f}/100",
                matching_sugs[0] if matching_sugs else f"Điều chỉnh trục {ax_k} sát hơn với Voice Pack mục tiêu.",
            )

    # 3. Weakest craft axes (< 85)
    for key in sorted(CRAFT_AXIS_ORDER, key=lambda k: craft["axes"][k]["score"]):
        ax = craft["axes"][key]
        if ax["score"] >= 85.0:
            continue
        rids = ", ".join(dict.fromkeys(ax["rule_ids"])) if ax["rule_ids"] else "chưa đủ lực/mốc"
        _add(
            "P1" if ax["score"] < 70.0 else "P2",
            f"axis:{key}",
            f"Trục '{ax['label']}' mới đạt {ax['score']}/100 ({rids})",
            f"Ưu tiên cắt sạch dấu AI và tăng chi tiết thật ở trục {ax['label']}.",
        )

    # 4. Line-level surgical cuts
    for li in audit.get("line_audit", []):
        cuts = li.get("surgical_cuts") or []
        flags = li.get("flags") or []
        if cuts or flags:
            _add(
                "P2",
                f"line:{li['line']}",
                "; ".join(flags[:2]),
                "; ".join(cuts[:2]) if cuts else "Rút gọn 20–30% chữ thừa trên dòng này.",
                line=int(li["line"]),
            )

    return plan


def judge_text(
    text: str,
    *,
    genre: str = "social",
    dialect: str | None = None,
    raw_notes: str | None = None,
    corpus_label: str | None = None,
    humanness_model: str | bool | None = None,
    voice_pack: dict[str, Any] | None = None,
    voice_label: str | None = None,
    voice_fmt: str | None = None,
    redact_voice_private: bool = False,
    rewrite_voice_pack: dict[str, Any] | None = None,
    target_archetype: str | None = None,
    label: str = "<input>",
    include_rewrite_prompt: bool = False,
    include_custom_tells: bool = True,
    recent_texts: list[str] | None = None,
    brief: dict[str, Any] | None = None,
    user_config: dict[str, Any] | None = None,
    channel: str | None = None,
) -> dict[str, Any]:
    """Chấm hợp nhất một bài viết theo kiến trúc v7.1 (Linter G4 + 6 trục Craft + Gen-5 + Corpus/Humanness + Voice Fidelity)."""
    norm_text = unicodedata.normalize("NFC", text).replace("\r\n", "\n").replace("\r", "\n")
    rules = core.load_rules()

    # Nạp Voice Pack nếu truyền voice_label (fail-closed nếu không tồn tại/hỏng)
    resolved_vp: dict[str, Any] | None = voice_pack
    voice_load_error: str | None = None
    if resolved_vp is None and voice_label:
        try:
            import unslop_voice as voice_mod
            resolved_vp = voice_mod.load_voice_pack(voice_label)
        except Exception as exc:
            voice_load_error = str(exc)

    vp_for_linter: dict[str, Any] | None = None
    if resolved_vp is not None:
        try:
            import unslop_voice as voice_mod
            vp_for_linter = voice_mod.extract_voice_profile_for_linter(resolved_vp, fmt=voice_fmt)
        except Exception:
            vp_for_linter = None

    rep = core.analyze_text(
        norm_text,
        label=label,
        genre=genre,
        dialect=dialect,
        rules_data=rules,
        user_config=user_config,
        voice_profile=vp_for_linter,
        target_archetype=target_archetype,
        include_custom_tells=include_custom_tells,
        recent_texts=recent_texts,
        brief=brief,
        channel=channel,
    )
    ai_sounding = core.human_voice_mod.blocking_findings(rep["findings"])
    audit = core.humanize_line_audit(
        norm_text,
        genre=genre,
        corpus_label=corpus_label,
        raw_notes=raw_notes,
        target_archetype=target_archetype,
        dialect=dialect,
        report=rep,
        include_custom_tells=include_custom_tells,
    )
    craft = analyze_craft_axes(
        norm_text,
        genre=genre,
        dialect=dialect,
        raw_notes=raw_notes,
        report=rep,
        line_audit=audit,
        include_custom_tells=include_custom_tells,
    )

    total_words = int(rep.get("metrics", {}).get("total_words", 0))
    slop_score = int(rep.get("slop_score", 0))
    humanity_score = 0 if total_words == 0 else int(rep.get("humanity_score", 100 - slop_score))
    hard_errors = int(rep.get("hard_errors", 0))
    readiness = 0 if total_words == 0 else int(audit.get("humanizer_readiness", 100))
    g5_flags = audit.get("gen5_depolish", {}).get("gen5_flags", [])

    # Composite Judge Score (0..100) — văn bản rỗng luôn 0.0
    if total_words == 0:
        raw_judge = 0.0
    else:
        raw_judge = (
            craft["craft_score"] * 0.60
            + float(humanity_score) * 0.25
            + float(readiness) * 0.15
        )

    # Voice Fidelity integration (chỉ kích hoạt khi có voice_label hoặc voice_pack; 0 breaking changes khi None)
    voice_fidelity: dict[str, Any] | None = None
    voice_ok = True
    voice_active = (resolved_vp is not None) or bool(voice_label)
    if voice_active:
        if voice_load_error is not None:
            voice_ok = False
            voice_fidelity = {
                "label": voice_label,
                "passed": False,
                "fidelity_score": 0.0,
                "error": voice_load_error,
                "copy_flagged": False,
                "edit_ban_hits": [],
                "unapplied_replacements": [],
                "learned_ban_hits": [],
            }
            if total_words > 0:
                raw_judge -= 12.0
        elif resolved_vp is not None:
            import unslop_voice as voice_mod
            voice_fidelity = voice_mod.score_voice_fidelity(
                norm_text,
                resolved_vp,
                fmt=voice_fmt,
                redact_private=redact_voice_private,
            )
            voice_ok = bool(voice_fidelity.get("passed", False))
            if total_words > 0:
                raw_judge = 0.80 * raw_judge + 0.20 * float(voice_fidelity.get("fidelity_score", 0.0))
                if voice_fidelity.get("copy_flagged") or voice_fidelity.get("edit_ban_hits"):
                    raw_judge = min(raw_judge, 62.0)

    corpus_info: dict[str, Any] | None = None
    corpus_ok = True
    same_corpus_and_voice = bool(corpus_label and voice_active and corpus_label == (voice_label or (resolved_vp or {}).get("label")))
    if corpus_label or humanness_model:
        corpus_info = {}
        if corpus_label:
            fit = audit.get("corpus_fit")
            if fit is None:
                try:
                    import unslop_corpus as corpus_mod
                    fit = corpus_mod.corpus_fit(norm_text, corpus_label)
                except Exception as exc:
                    fit = {"label": corpus_label, "passed": False, "error": str(exc)}
            corpus_info["fit"] = fit
            if "error" in fit or not fit.get("passed", False):
                corpus_ok = False
                pen_scale = 0.5 if same_corpus_and_voice else 1.0
                raw_judge -= (10.0 if "error" in fit else min(8.0, max(0.0, (60.0 - float(fit.get("fit_score", 0))) * 0.25))) * pen_scale
            else:
                fit_s = float(fit.get("fit_score", 70))
                if fit_s >= 80.0 and total_words > 0:
                    raw_judge += (1.0 if same_corpus_and_voice else 2.0)
        if humanness_model:
            try:
                import unslop_corpus as corpus_mod
                model_path = None if humanness_model is True else humanness_model
                hum = corpus_mod.score_humanness(norm_text, model_path=model_path)
                corpus_info["humanness"] = hum
                if not hum.get("passed", False):
                    corpus_ok = False
                    raw_judge -= 6.0
            except Exception as exc:
                corpus_info["humanness"] = {"passed": False, "error": str(exc)}
                corpus_ok = False
                raw_judge -= 10.0

    if total_words > 0:
        if hard_errors > 0:
            raw_judge = min(raw_judge, max(10.0, 58.0 - hard_errors * 12.0))
        if g5_flags:
            raw_judge -= min(15.0, len(g5_flags) * 6.0)
        if ai_sounding:
            raw_judge = min(raw_judge, 69.0)  # một câu nghe AI là người đọc dừng: không cho quá Hạng C

    judge_score = 0.0 if total_words == 0 else round(_clamp(raw_judge), 1)

    max_slop = int(
        rules.get("genres", {}).get(genre, {}).get(
            "max_slop_score",
            8 if genre in ("administrative", "technical", "academic") else 5,
        )
    )

    passed = (
        total_words > 0
        and hard_errors == 0
        and slop_score <= max_slop
        and judge_score >= 82.0
        and craft["weakest_axis_score"] >= 75.0
        and len(g5_flags) == 0
        and not ai_sounding
        and corpus_ok
        and voice_ok
    )

    if passed and judge_score >= 92.0 and slop_score <= 3:
        grade = "S"
    elif passed:
        grade = "A"
    elif total_words > 0 and hard_errors == 0 and judge_score >= 70.0:
        grade = "B"
    elif total_words > 0 and judge_score >= 55.0:
        grade = "C"
    else:
        grade = "D"

    if passed:
        verdict = "PASS"
    elif hard_errors > 0 or judge_score < 50.0 or total_words == 0:
        verdict = "REJECT"
    else:
        verdict = "REWRITE"

    plan = _build_surgical_rewrite_plan(rep, craft, audit, voice_fidelity=voice_fidelity)
    archetype_match = core.match_archetype(norm_text, target_id=target_archetype, include_custom_tells=include_custom_tells) if target_archetype else None

    out: dict[str, Any] = {
        "schema_version": core.VERSION,
        "label": label,
        "genre": genre,
        "dialect": dialect,
        "total_words": total_words,
        "passed": passed,
        "verdict": verdict,
        "grade": grade,
        "judge_score": judge_score,
        "craft_score": craft["craft_score"],
        "slop_score": slop_score,
        "humanity_score": humanity_score,
        "humanizer_readiness": readiness,
        "hard_errors": hard_errors,
        "anchor_count": rep.get("metrics", {}).get("anchor_count", 0),
        "anchor_density": rep.get("metrics", {}).get("anchor_density", 0.0),
        "weakest_axis": craft["weakest_axis"],
        "craft_axes": craft["axes"],
        "gen5_flags": g5_flags,
        "findings_count": len(rep.get("findings", [])),
        "violations": rep.get("findings", []),
        "ai_sounding": ai_sounding,
        "ai_likeness": rep.get("ai_likeness"),
        "needs_human_read": core.human_voice_mod.needs_human_read(norm_text, recent_texts),
        "advisories": rep.get("advisories", []),
        "char_count": rep.get("char_count", 0),
        "keep_cut": core.short_form_mod.keep_cut(norm_text, rep["findings"]),
        "surgical_rewrite_plan": plan,
        "corpus_style": corpus_info,
        "voice_fidelity": voice_fidelity,
        "archetype_match": archetype_match,
    }
    if include_rewrite_prompt:
        prompt_vp = rewrite_voice_pack if rewrite_voice_pack is not None else resolved_vp
        out["rewrite_prompt"] = core.build_rewrite_prompt(
            norm_text,
            rep,
            voice_pack=prompt_vp,
        )
    return out


def _decide_pair(
    first: dict[str, Any],
    second: dict[str, Any],
    *,
    tie_margin: float = 1.5,
) -> tuple[str, float, str]:
    """Quyết định thắng-thua tất định giữa 2 bản (hoàn toàn đối xứng; 0% Position Bias)."""
    if not isinstance(tie_margin, (int, float)) or isinstance(tie_margin, bool) or not math.isfinite(tie_margin) or tie_margin < 0:
        raise ValueError(f"tie_margin phải là số không âm hữu hạn, nhận được: {tie_margin!r}")

    w1 = int(first.get("total_words", 0))
    w2 = int(second.get("total_words", 0))
    if w1 == 0 and w2 == 0:
        return ("tie", 0.0, "both_empty")
    if w1 == 0:
        return ("second", float(second["judge_score"]), "first_empty_disqualified")
    if w2 == 0:
        return ("first", float(first["judge_score"]), "second_empty_disqualified")

    # Chốt đối xứng: bản chép nguyên văn bài mẫu / phạm cụm user xóa tay không bao giờ thắng bản sạch
    vf1 = first.get("voice_fidelity") if isinstance(first.get("voice_fidelity"), dict) else None
    vf2 = second.get("voice_fidelity") if isinstance(second.get("voice_fidelity"), dict) else None
    disq1 = bool(vf1 and (vf1.get("copy_flagged") or vf1.get("edit_ban_hits")))
    disq2 = bool(vf2 and (vf2.get("copy_flagged") or vf2.get("edit_ban_hits")))
    if disq1 != disq2:
        diff_d = abs(round(float(first["judge_score"]) - float(second["judge_score"]), 2))
        return ("second" if disq1 else "first", diff_d, "voice_compliance_disqualified")

    # Chốt đối xứng: bản PASS cổng luôn thắng bản FAIL cổng (đồng bộ bất biến với evaluate_rewrite_loop)
    p1 = bool(first.get("passed", False))
    p2 = bool(second.get("passed", False))
    if p1 != p2:
        diff_p = abs(round(float(first["judge_score"]) - float(second["judge_score"]), 2))
        return ("first" if p1 else "second", diff_p, "passed_gate_advantage")

    diff = round(float(first["judge_score"]) - float(second["judge_score"]), 2)
    if diff != 0.0 and abs(diff) >= tie_margin:
        return ("first" if diff > 0 else "second", abs(diff), "judge_score_margin")
    # Tie-breaker 1: fewer hard errors
    if first["hard_errors"] != second["hard_errors"]:
        return ("first" if first["hard_errors"] < second["hard_errors"] else "second", abs(diff), "fewer_hard_errors")
    # Tie-breaker 2: lower slop score
    if first["slop_score"] != second["slop_score"]:
        return ("first" if first["slop_score"] < second["slop_score"] else "second", abs(diff), "lower_slop_score")
    # Tie-breaker 3: higher craft score (chênh >= 0.5)
    craft_diff = round(float(first["craft_score"]) - float(second["craft_score"]), 2)
    if craft_diff != 0.0 and abs(craft_diff) >= 0.5:
        return ("first" if craft_diff > 0 else "second", abs(craft_diff), "higher_craft_score")
    # Tie-breaker 4: higher voice fidelity (chênh >= 1.0)
    if vf1 and vf2 and ("fidelity_score" in vf1) and ("fidelity_score" in vf2):
        vf_diff = round(float(vf1["fidelity_score"]) - float(vf2["fidelity_score"]), 2)
        if abs(vf_diff) >= 1.0:
            return ("first" if vf_diff > 0 else "second", abs(vf_diff), "higher_voice_fidelity")
    return ("tie", abs(diff), "within_tie_band")


def _build_blind_llm_prompts(
    text_a: str,
    text_b: str,
    *,
    genre: str,
    is_before_after: bool = False,
    voice_bullets: list[str] | None = None,
) -> dict[str, Any]:
    """Tạo 2 gói prompt chấm cặp mù đảo chiều để đẩy cho mô hình khác họ (loại trừ thiên kiến vị trí)."""
    extra_criteria = ""
    if voice_bullets:
        vb = "; ".join(voice_bullets[:5])
        extra_criteria += f" (7) Khớp giọng & spacing mục tiêu: {vb}."
    if is_before_after:
        extra_criteria += " Kiểm tra chặt: phương án nào làm rơi hoặc bịa số liệu/tên riêng thật sẽ bị loại."
    rubric = (
        f"Bạn là giám khảo biên tập độc lập cho kênh '{genre}'. "
        "So sánh 2 phương án ẩn danh (Phương án 1 và Phương án 2) trên 6 tiêu chí: "
        "(1) Từng chữ & từng câu tự nhiên, không mùi AI; "
        "(2) Hook & 3 giây đầu có lực dừng mắt; "
        "(3) Kết bài/CTA tự nhiên không bait ép tương tác; "
        "(4) Bố cục & nhịp đọc có nhịp dài-ngắn thật; "
        "(5) Mốc cụ thể/dẫn chứng thật; "
        "(6) Đúng format kênh."
        f"{extra_criteria} "
        "Chỉ trả về JSON: {\"winner\": \"1\"|\"2\"|\"tie\", \"reason\": \"...\", \"axis_winner\": {...}}."
    )
    pair_id = hashlib.sha256("\n---\n".join(sorted((text_a, text_b))).encode("utf-8")).hexdigest()[:12]
    return {
        "pair_id": pair_id,
        "protocol": "dual_order_blind_v1",
        "order_ab": {
            "mapping": {"1": "A", "2": "B"},
            "prompt": f"{rubric}\n\n=== PHƯƠNG ÁN 1 ===\n{text_a}\n\n=== PHƯƠNG ÁN 2 ===\n{text_b}\n",
        },
        "order_ba": {
            "mapping": {"1": "B", "2": "A"},
            "prompt": f"{rubric}\n\n=== PHƯƠNG ÁN 1 ===\n{text_b}\n\n=== PHƯƠNG ÁN 2 ===\n{text_a}\n",
        },
    }


def blind_pairwise_judge(
    text_a: str,
    text_b: str,
    *,
    genre: str = "social",
    dialect: str | None = None,
    raw_notes: str | None = None,
    corpus_label: str | None = None,
    humanness_model: str | bool | None = None,
    voice_pack: dict[str, Any] | None = None,
    voice_label: str | None = None,
    voice_fmt: str | None = None,
    redact_voice_private: bool = False,
    target_archetype: str | None = None,
    is_before_after: bool = False,
    label_a: str = "A",
    label_b: str = "B",
    tie_margin: float = 1.5,
    include_blind_prompt: bool = False,
    include_custom_tells: bool = True,
) -> dict[str, Any]:
    """So sánh cặp mù 2 chiều (A vs B) chống position bias, hỗ trợ Voice Fidelity & bảo toàn dữ kiện Trước → Sau."""
    # Nạp pack 1 lần nếu chỉ truyền voice_label để tránh đọc đĩa 2 lần
    loaded_vp = voice_pack
    if loaded_vp is None and voice_label:
        try:
            import unslop_voice as voice_mod
            loaded_vp = voice_mod.load_voice_pack(voice_label)
        except Exception:
            loaded_vp = None

    ja = judge_text(
        text_a,
        genre=genre,
        dialect=dialect,
        raw_notes=raw_notes,
        corpus_label=corpus_label,
        humanness_model=humanness_model,
        voice_pack=loaded_vp,
        voice_label=voice_label,
        voice_fmt=voice_fmt,
        redact_voice_private=redact_voice_private,
        target_archetype=target_archetype,
        label=label_a,
        include_custom_tells=include_custom_tells,
    )
    jb = judge_text(
        text_b,
        genre=genre,
        dialect=dialect,
        raw_notes=raw_notes,
        corpus_label=corpus_label,
        humanness_model=humanness_model,
        voice_pack=loaded_vp,
        voice_label=voice_label,
        voice_fmt=voice_fmt,
        redact_voice_private=redact_voice_private,
        target_archetype=target_archetype,
        label=label_b,
        include_custom_tells=include_custom_tells,
    )

    fwd_raw, fwd_margin, fwd_reason = _decide_pair(ja, jb, tie_margin=tie_margin)
    rev_raw, _, _ = _decide_pair(jb, ja, tie_margin=tie_margin)

    map_fwd = {"first": "A", "second": "B", "tie": "tie"}
    map_rev = {"first": "B", "second": "A", "tie": "tie"}
    winner_fwd = map_fwd[fwd_raw]
    winner_rev = map_rev[rev_raw]
    position_consistent = (winner_fwd == winner_rev)
    winner = winner_fwd if position_consistent else "tie"
    decision_reason = fwd_reason if position_consistent else "position_inconsistent_tie"
    out_margin = round(fwd_margin, 2)

    axis_comparison: dict[str, dict[str, Any]] = {}
    for ax in CRAFT_AXIS_ORDER:
        sa = float(ja["craft_axes"][ax]["score"])
        sb = float(jb["craft_axes"][ax]["score"])
        ax_diff = round(sb - sa, 1)
        ax_win = "B" if ax_diff >= 1.0 else ("A" if ax_diff <= -1.0 else "tie")
        axis_comparison[ax] = {
            "label": CRAFT_AXIS_LABELS[ax],
            "score_a": sa,
            "score_b": sb,
            "delta_b_minus_a": ax_diff,
            "winner": ax_win,
        }

    voice_summary: dict[str, Any] | None = None
    if isinstance(ja.get("voice_fidelity"), dict) and isinstance(jb.get("voice_fidelity"), dict):
        vfa = ja["voice_fidelity"]
        vfb = jb["voice_fidelity"]
        sa_v = float(vfa.get("fidelity_score", 0.0))
        sb_v = float(vfb.get("fidelity_score", 0.0))
        dv = round(sb_v - sa_v, 1)
        voice_summary = {
            "label": voice_label or (loaded_vp or {}).get("label"),
            "score_a": sa_v,
            "score_b": sb_v,
            "delta_b_minus_a": dv,
            "winner": "B" if dv >= 1.0 else ("A" if dv <= -1.0 else "tie"),
        }

    fact_check: dict[str, Any] | None = None
    fact_regression = False
    if is_before_after:
        fact_check = _evaluate_before_after_facts(
            text_a,
            text_b,
            genre=genre,
            before_violations=ja.get("violations", []),
            include_custom_tells=include_custom_tells,
        )
        if not fact_check["passed"]:
            fact_regression = True
            if winner in ("B", "tie"):
                winner = "A"
                decision_reason = "fact_regression_blocked_b"
                out_margin = 0.0

    result: dict[str, Any] = {
        "schema_version": core.VERSION,
        "genre": genre,
        "label_a": label_a,
        "label_b": label_b,
        "winner": winner,
        "winner_label": label_a if winner == "A" else (label_b if winner == "B" else "tie"),
        "decision_reason": decision_reason,
        "margin": out_margin,
        "position_consistent": position_consistent,
        "score_a": ja["judge_score"],
        "score_b": jb["judge_score"],
        "delta_judge_b_minus_a": round(jb["judge_score"] - ja["judge_score"], 1),
        "slop_a": ja["slop_score"],
        "slop_b": jb["slop_score"],
        "delta_slop_b_minus_a": jb["slop_score"] - ja["slop_score"],
        "craft_a": ja["craft_score"],
        "craft_b": jb["craft_score"],
        "axis_comparison": axis_comparison,
        "voice_fidelity": voice_summary,
        "fact_preservation": fact_check,
        "fact_regression": fact_regression,
        "judge_a": ja,
        "judge_b": jb,
    }
    if include_blind_prompt:
        v_bullets: list[str] | None = None
        if isinstance(loaded_vp, dict):
            raw_b = (loaded_vp.get("moves") or {}).get("bullets") or []
            v_bullets = [str(b) for b in raw_b if not str(b).startswith("Kiểu câu kết / CTA:")]
        result["blind_llm_prompts"] = _build_blind_llm_prompts(
            text_a,
            text_b,
            genre=genre,
            is_before_after=is_before_after,
            voice_bullets=v_bullets,
        )
    return result


def evaluate_rewrite_loop(
    drafts: list[str],
    *,
    genre: str = "social",
    dialect: str | None = None,
    raw_notes: str | None = None,
    corpus_label: str | None = None,
    voice_pack: dict[str, Any] | None = None,
    voice_label: str | None = None,
    voice_fmt: str | None = None,
    redact_voice_private: bool = False,
    max_rounds: int = 3,
    enforce_fact_preservation: bool = True,
    include_custom_tells: bool = True,
) -> dict[str, Any]:
    """Đánh giá chuỗi vòng lặp viết lại (tối đa max_rounds vòng, mặc định 3) theo lộ trình v7.1."""
    if not drafts:
        raise ValueError("Cần ít nhất 1 bản nháp trong drafts.")
    cap = max(1, min(int(max_rounds), 5))
    clipped = list(drafts[:cap])

    loaded_vp = voice_pack
    if loaded_vp is None and voice_label:
        try:
            import unslop_voice as voice_mod
            loaded_vp = voice_mod.load_voice_pack(voice_label)
        except Exception:
            loaded_vp = None

    rounds_out: list[dict[str, Any]] = []
    best_idx = 0
    best_rank: tuple[int, int, int, float, float, int] = (-1, -1, -1, -1.0, -1.0, -999)
    stop_reason = "max_rounds_reached"
    baseline = clipped[0]
    baseline_violations: list[dict[str, Any]] = []

    for idx, txt in enumerate(clipped, 1):
        j = judge_text(
            txt,
            genre=genre,
            dialect=dialect,
            raw_notes=raw_notes,
            corpus_label=corpus_label,
            voice_pack=loaded_vp,
            voice_label=voice_label,
            voice_fmt=voice_fmt,
            redact_voice_private=redact_voice_private,
            label=f"round-{idx}",
            include_custom_tells=include_custom_tells,
        )
        if idx == 1:
            baseline_violations = list(j.get("violations", []))
        fact_ok = True
        dropped: list[str] = []
        added: list[str] = []
        swapped: list[Any] = []
        count_mismatches: list[Any] = []
        if idx > 1 and enforce_fact_preservation:
            fc = _evaluate_before_after_facts(
                baseline,
                txt,
                genre=genre,
                before_violations=baseline_violations,
                include_custom_tells=include_custom_tells,
            )
            fact_ok = bool(fc["passed"])
            dropped = list(fc["dropped_facts"])
            added = list(fc["added_facts"])
            swapped = list(fc["swapped_facts"])
            count_mismatches = list(fc["count_mismatches"])

        vf_obj = j.get("voice_fidelity") if isinstance(j.get("voice_fidelity"), dict) else None
        copy_flagged = (not redact_voice_private) and bool(vf_obj and vf_obj.get("copy_flagged"))
        has_voice_ban = bool(vf_obj and (vf_obj.get("edit_ban_hits") or vf_obj.get("unapplied_replacements")))
        vf_score = float(vf_obj.get("fidelity_score", 0.0)) if vf_obj else 0.0

        prev_score = rounds_out[-1]["judge_score"] if rounds_out else None
        delta_prev = round(j["judge_score"] - prev_score, 1) if prev_score is not None else 0.0

        round_passed = bool(j["passed"] and fact_ok and not copy_flagged and not has_voice_ban)
        eligible = (fact_ok and not copy_flagged) or (idx == 1)
        rank = (
            1 if round_passed else 0,
            0 if copy_flagged else 1,
            0 if has_voice_ban else 1,
            float(j["judge_score"]),
            vf_score,
            -int(j["slop_score"]),
        )
        if eligible and rank > best_rank:
            best_rank = rank
            best_idx = idx - 1

        verdict_r = j["verdict"]
        if not fact_ok:
            verdict_r = "REJECT_FACT_DRIFT"
        elif copy_flagged:
            verdict_r = "REJECT_COPY_RISK"

        r_entry: dict[str, Any] = {
            "round": idx,
            "passed": round_passed,
            "verdict": verdict_r,
            "grade": j["grade"],
            "judge_score": j["judge_score"],
            "craft_score": j["craft_score"],
            "slop_score": j["slop_score"],
            "hard_errors": j["hard_errors"],
            "weakest_axis": j["weakest_axis"],
            "delta_from_prev": delta_prev,
            "fact_preserved": fact_ok,
            "dropped_facts": dropped,
            "added_facts": added,
            "swapped_facts": swapped,
            "count_mismatches": count_mismatches,
            "surgical_rewrite_plan": j["surgical_rewrite_plan"],
        }
        if vf_obj is not None:
            r_entry["voice_fidelity_score"] = vf_score
            if not redact_voice_private:
                r_entry["voice_copy_flagged"] = copy_flagged
        rounds_out.append(r_entry)

        if round_passed:
            stop_reason = "passed_round_1" if idx == 1 else "passed_early"
            break
        if idx > 1 and not fact_ok:
            stop_reason = "fact_regression_halt"
            break
        if idx > 1 and copy_flagged:
            stop_reason = "voice_copy_risk_halt"
            break

    if stop_reason == "max_rounds_reached" and len(rounds_out) < cap:
        stop_reason = "needs_next_round"

    best_round = rounds_out[best_idx]
    out: dict[str, Any] = {
        "schema_version": core.VERSION,
        "genre": genre,
        "max_rounds": cap,
        "rounds_evaluated": len(rounds_out),
        "best_round": best_round["round"],
        "best_passed": best_round["passed"],
        "best_judge_score": best_round["judge_score"],
        "total_judge_gain": round(best_round["judge_score"] - rounds_out[0]["judge_score"], 1),
        "total_slop_drop": rounds_out[0]["slop_score"] - best_round["slop_score"],
        "stop_reason": stop_reason,
        "next_rewrite_plan": [] if best_round["passed"] else best_round["surgical_rewrite_plan"],
        "rounds": rounds_out,
    }
    if "voice_fidelity_score" in rounds_out[0]:
        out["total_voice_gain"] = round(float(best_round.get("voice_fidelity_score", 0.0)) - float(rounds_out[0].get("voice_fidelity_score", 0.0)), 1)
    return out


def format_judge_text(res: dict[str, Any]) -> str:
    lines = [
        f"=== UNSLOP JUDGE v{res['schema_version']} · {res['label']} (genre={res['genre']}) ===",
        f"Kết luận      : {res['verdict']} (Hạng {res['grade']}) | Judge={res['judge_score']}/100 | Craft={res['craft_score']}/100",
        f"Slop/Humanity : Slop={res['slop_score']}/100 | Humanity={res['humanity_score']}/100 | Readiness={res['humanizer_readiness']}/100 | Lỗi cứng={res['hard_errors']}",
        f"Mốc cụ thể    : {res['anchor_count']} mốc ({res['anchor_density']}/100 từ) | Trục yếu nhất: {CRAFT_AXIS_LABELS.get(res['weakest_axis'], res['weakest_axis'])}",
        "--- 6 Trục Nghề Viết ---",
    ]
    for k in CRAFT_AXIS_ORDER:
        ax = res["craft_axes"][k]
        rids = ", ".join(dict.fromkeys(ax["rule_ids"])) if ax["rule_ids"] else "sạch"
        lines.append(f"  - {ax['label']:26s}: {ax['score']:5.1f}/100  [{rids}]")
    vf = res.get("voice_fidelity")
    if isinstance(vf, dict):
        if vf.get("error"):
            lines.append(f"--- Độ Khớp Giọng ({vf.get('label')}) : LỖI — {vf['error']} ---")
        else:
            lines.append(f"--- Độ Khớp Giọng ({vf.get('label')} · {vf.get('format')}) : {vf.get('fidelity_score')}/100 ({'ĐẠT' if vf.get('passed') else 'LỆCH'}) ---")
            for ax_k, ax_v in (vf.get("axes") or {}).items():
                lines.append(f"  - {ax_k:26s}: {float(ax_v.get('score', 0)):5.1f}/100")
    likeness = res.get("ai_likeness") or {}
    if likeness.get("percent") is not None:
        lines.append(f"Cả bài giống AI: {likeness['percent']:.0f}/100 (từ 50 là trượt)")
    if res.get("ai_sounding"):
        lines.append("--- Đọc Là Biết AI (phải viết lại mới qua) ---")
        lines.extend(f"  - dòng {f['line']}: {f['snippet']!r} [{f['code']}] -> {f['suggestion']}" for f in res["ai_sounding"])
    kc = res.get("keep_cut")
    if kc:
        lines.append(f"Số ký tự      : {res.get('char_count', 0)}")
        lines.append(f"GIỮ: {kc['keep'] or '(máy chưa chọn được, người đọc tự chọn)'}")
        lines.append(f"GỌT: {kc['cut'] or '(máy không thấy câu nào phải bỏ)'}")
    lines.extend(core.short_form_mod.format_advisories(res.get("advisories") or []))
    if res.get("needs_human_read"):
        lines.append("--- Còn Phải Người Đọc ---")
        lines.extend(f"  - {item}" for item in res["needs_human_read"])
    if res.get("surgical_rewrite_plan"):
        lines.append("--- Phẫu Thuật Sửa Đích Danh ---")
        for i, item in enumerate(res["surgical_rewrite_plan"], 1):
            ln = f" (dòng {item['line']})" if item.get("line") else ""
            lines.append(f"  {i}. [{item['priority']}] {item['target']}{ln}: {item['issue']} -> {item['action']}")
    return "\n".join(lines)


def format_pairwise_text(res: dict[str, Any]) -> str:
    lines = [
        f"=== BLIND PAIRWISE JUDGE v{res['schema_version']} (genre={res['genre']}) ===",
        f"Thắng cuộc : {res['winner']} ({res['winner_label']}) | Chênh: {res['margin']} điểm | Lý do: {res['decision_reason']}",
        f"Bất biến   : Đảo chiều A↔B nhất quán = {res['position_consistent']}",
        f"Điểm tổng  : {res['label_a']}={res['score_a']}/100 (Slop {res['slop_a']}) vs {res['label_b']}={res['score_b']}/100 (Slop {res['slop_b']}) | Delta={res['delta_judge_b_minus_a']:+.1f}",
        "--- So Sánh Từng Trục (6 Trục) ---",
    ]
    for k in CRAFT_AXIS_ORDER:
        ac = res["axis_comparison"][k]
        lines.append(
            f"  - {ac['label']:26s}: A={ac['score_a']:5.1f} vs B={ac['score_b']:5.1f} ({ac['delta_b_minus_a']:+5.1f}) -> {ac['winner']}"
        )
    vf = res.get("voice_fidelity")
    if isinstance(vf, dict):
        lines.append(
            f"Độ khớp giọng ({vf.get('label')}): A={vf['score_a']:5.1f} vs B={vf['score_b']:5.1f} ({vf['delta_b_minus_a']:+5.1f}) -> {vf['winner']}"
        )
    if res.get("fact_preservation") is not None:
        fp = res["fact_preservation"]
        lines.append(
            f"Bảo toàn dữ kiện: {'ĐẠT' if fp['passed'] else 'TRƯỢT'} "
            f"(rơi={len(fp['dropped_facts'])}, thêm={len(fp['added_facts'])}, tráo={len(fp['swapped_facts'])}, lệch_số_lần={len(fp.get('count_mismatches', []))})"
        )
    if res.get("blind_llm_prompts"):
        bp = res["blind_llm_prompts"]
        lines.append(f"\n--- BLIND LLM PROMPT (pair_id={bp['pair_id']} · ORDER A→B) ---")
        lines.append(bp["order_ab"]["prompt"].rstrip())
        lines.append(f"\n--- BLIND LLM PROMPT (pair_id={bp['pair_id']} · ORDER B→A) ---")
        lines.append(bp["order_ba"]["prompt"].rstrip())
    return "\n".join(lines)
