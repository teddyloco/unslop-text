#!/usr/bin/env python3
"""
unslop_persona.py — Living Identity Engine, Adaptive Onboarding Interview,
Protect-List Seam, Edit-Diff Calibration & Living Slop Tell Ingestion cho unslop-text v7.1.0.

Zero-dependency (chỉ dùng thư viện chuẩn Python 3.10+).
Lưu trữ cục bộ an toàn tại $UNSLOP_HOME (mặc định ~/.unslop):
  - ~/.unslop/personas/<slug>.json
  - ~/.unslop/custom_tells.json
"""
from __future__ import annotations

import datetime as dt
import difflib
import hashlib
import json
import math
import os
import pathlib
import re
import tempfile
import unicodedata
from typing import Any

SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,47}$")
WORD_RE = re.compile(r"[^\W_]+(?:['’-][^\W_]+)*", re.UNICODE)
EMOJI_RE = re.compile(r"[\U0001F300-\U0001FAFF\u2600-\u27BF]")
UNBOUNDED_BRACE_RE = re.compile(r"\{\d+,\}")
VALID_DIALECTS = ("north", "central", "south", "neutral")

# Bộ câu hỏi phỏng vấn ngược thích ứng: chia từng lượt 3-4 câu để KHÔNG làm user ngán
INTERVIEW_QUESTIONS: list[dict[str, Any]] = [
    # --- Lượt 1 (Quick & Deep): Khóa nhân dạng, xưng hô, vùng miền & kẻ thù chung ---
    {
        "id": "q1_role_dialect",
        "step": 1,
        "modes": ["quick", "deep"],
        "field": "role_and_dialect",
        "question": "Bạn đang đứng ở vai nào (vd: Founder, Chủ shop TMĐT, Chuyên gia tư vấn) và muốn bài viết mang khẩu khí miền nào (`north` Bắc · `central` Trung · `south` Nam · `neutral` Toàn quốc)?",
        "example": "Founder mảng AI & vận hành SME, giọng Nam tự nhiên, xưng mình / anh em.",
    },
    {
        "id": "q2_audience_enemy",
        "step": 1,
        "modes": ["quick", "deep"],
        "field": "audience_and_enemy",
        "question": "Độc giả bạn muốn nói chuyện trực tiếp là ai, và điều gì trong ngành khiến bạn khó chịu nhất ('kẻ thù chung')?",
        "example": "Chủ shop/SME đang đốt tiền; ghét nhất khóa học lùa gà và tool AI màu mè vô dụng.",
    },
    {
        "id": "q3_signature_never",
        "step": 1,
        "modes": ["quick", "deep"],
        "field": "signature_and_never",
        "question": "Cho 3 từ/cụm cửa miệng bạn hay nói ngoài đời (để giữ làm Protect-List) và 3 từ bạn ghét cay ghét đắng không bao giờ muốn thấy trong bài (`never_say`)?",
        "example": "Hay dùng: 'nói thiệt', 'gọn ơ', 'chốt kèo'. Cấm: 'trong kỷ nguyên số', 'chìa khóa vàng', 'bứt phá'.",
    },
    # --- Lượt 2 (Quick & Deep): Vết sẹo thật, nhịp viết & mục tiêu ---
    {
        "id": "q4_story_proof",
        "step": 2,
        "modes": ["quick", "deep"],
        "field": "story_proof_bank",
        "question": "Kể nhanh 1 trải nghiệm thật, 1 lần vấp/trả học phí thật, hoặc 1 con số thực chiến gần nhất của bạn (để máy dùng làm nguyên liệu thật, không bao giờ tự bịa)?",
        "example": "Từng đốt 80 triệu test ads trong 2 tuần vì tin báo cáo ROAS ảo trước khi siết lại bảng P&L từng SKU.",
    },
    {
        "id": "q5_rhythm_length",
        "step": 2,
        "modes": ["quick", "deep"],
        "field": "rhythm_and_emoji",
        "question": "Bạn thích nhịp viết ra sao: ngắn sắc (1–2 câu status nền màu / caption gọn), trung bình kể chuyện, hay linh hoạt ngắn-dài tùy concept? Dùng emoji không (`0` hay `1–2`)?",
        "example": "Linh hoạt ngắn-dài tùy concept (có lúc chỉ 1 câu nền màu FB, có lúc phân tích sâu), tối đa 0–1 emoji.",
    },
    {
        "id": "q6_primary_goal",
        "step": 2,
        "modes": ["quick", "deep"],
        "field": "primary_goal",
        "question": "Mục tiêu chính khi đăng nội dung trong 30 ngày tới là gì (tăng viral/thảo luận, xây uy tín chuyên môn, kéo cộng đồng, hay chốt đơn/lead tự nhiên)?",
        "example": "Kéo viral tự nhiên từ góc nhìn thật về thị trường, thỉnh thoảng lồng soft-CTA tinh tế không mùi bán hàng.",
    },
    # --- Lượt 3 (Deep only): Lịch sử sống, vết sẹo sâu & Confidence Zone ---
    {
        "id": "q7_turning_points",
        "step": 3,
        "modes": ["deep"],
        "field": "life_milestones",
        "question": "2–3 cột mốc đổi hướng quan trọng nhất trong sự nghiệp/cuộc sống khiến bạn có góc nhìn như hôm nay là gì?",
        "example": "Rời công ty lớn năm 2021 mở xưởng nhỏ; 2024 chuyển sang tự động hóa đội vận hành 4 người bằng AI.",
    },
    {
        "id": "q8_contrarian_beliefs",
        "step": 3,
        "modes": ["deep"],
        "field": "contrarian_beliefs",
        "question": "Nêu 2 quan điểm ngược số đông mà bạn sẵn sàng bảo vệ đến cùng trong ngành của mình?",
        "example": "Không phải cứ viết bài dài 1.000 chữ mới kéo được khách; 1 câu chạm đúng nỗi đau trên nền màu đôi khi ra nhiều khách hơn.",
    },
    {
        "id": "q9_confidence_high",
        "step": 3,
        "modes": ["deep"],
        "field": "confidence_high",
        "question": "Chủ đề nào bạn có trải nghiệm tận tay nên có thể nói khẳng định dứt khoát (`high_conviction`)?",
        "example": "Vận hành shop TMĐT, tối ưu quy trình AI Agent, đọc P&L biên lãi thực.",
    },
    {
        "id": "q10_confidence_cautious",
        "step": 3,
        "modes": ["deep"],
        "field": "confidence_cautious",
        "question": "Chủ đề nào bạn muốn giữ giọng chừng mực, nêu rõ góc nhìn cá nhân/nguồn trích dẫn (`cautious_hedged`) để không thành nói ẩu?",
        "example": "Dự báo tỷ giá/chứng khoán, tư vấn pháp lý thuế chuyên sâu.",
    },
    # --- Lượt 4 (Deep only): Kho chứng cứ, định dạng visual, bài mẫu thật ---
    {
        "id": "q11_proof_numbers",
        "step": 4,
        "modes": ["deep"],
        "field": "proof_metrics",
        "question": "Liệt kê thêm 2–3 con số thật bạn được phép chia sẻ công khai (quy mô khách, thời gian tiết kiệm, doanh thu, chi phí đã cắt)?",
        "example": "Cắt thời gian xử lý báo cáo từ 3 tiếng xuống 12 phút; đội 5 người gánh 400 đơn/ngày.",
    },
    {
        "id": "q12_visual_taste",
        "step": 4,
        "modes": ["deep"],
        "field": "visual_taste",
        "question": "Gu hình ảnh đi kèm bài viết của bạn thuộc kiểu nào (ảnh chụp thật mộc, sơ đồ/infographic tối giản sáng sạch, dark editorial, hay nền màu thuần chữ)?",
        "example": "Ưu tiên infographic/sơ đồ minh họa sạch sáng hoặc ảnh chụp đời thật, ghét ảnh AI bóng nhựa màu tím.",
    },
    {
        "id": "q13_humor_heat",
        "step": 4,
        "modes": ["deep"],
        "field": "humor_and_edge",
        "question": "Độ sắc/hài của giọng bạn ở mức nào (điềm tĩnh ấm áp · hài khô châm biếm nhẹ · thẳng gắt đập tan ảo tưởng)?",
        "example": "Thẳng thắn pha hài khô nhẹ, không chửi đổng, không công kích cá nhân.",
    },
    {
        "id": "q14_red_lines",
        "step": 4,
        "modes": ["deep"],
        "field": "personal_red_lines",
        "question": "Có chủ đề, tên riêng, hoặc kiểu CTA nào tuyệt đối cấm xuất hiện trên kênh của bạn không?",
        "example": "Cấm FOMO giả 'chỉ còn 3 suất', cấm hứa x10 thu nhập, cấm nhắc tên đối thủ trực tiếp.",
    },
    {
        "id": "q15_writing_samples",
        "step": 4,
        "modes": ["deep"],
        "field": "samples",
        "question": "Dán thêm 2–5 bài viết/tin nhắn cũ bạn thấy 'đúng chất mình nhất' (tùy chọn) để hệ thống trích luôn DNA nhịp câu và Protect-List tự động?",
        "example": "(Dán trực tiếp hoặc để trống nếu muốn dựng từ phỏng vấn trước.)",
    },
]

_STOPWORDS_DIFF = frozenset({
    "và", "là", "của", "các", "những", "một", "được", "đã", "đang", "sẽ", "với", "cho",
    "từ", "đến", "về", "tại", "ở", "trong", "khi", "thì", "nhưng", "nên", "mà", "còn",
    "này", "đó", "kia", "có", "không", "rất", "quá", "cũng", "vẫn", "như", "để", "hay",
    "the", "and", "of", "to", "in", "for", "with", "is", "are", "was", "that", "this",
})


def get_unslop_home() -> pathlib.Path:
    raw = os.environ.get("UNSLOP_HOME", "").strip()
    if raw:
        return pathlib.Path(raw).expanduser().resolve()
    return (pathlib.Path.home() / ".unslop").resolve()


def get_personas_dir() -> pathlib.Path:
    return get_unslop_home() / "personas"


def get_custom_tells_path() -> pathlib.Path:
    return get_unslop_home() / "custom_tells.json"


def sanitize_slug(slug: str) -> str:
    cleaned = unicodedata.normalize("NFKC", str(slug or "")).strip().lower()
    if not SLUG_RE.match(cleaned):
        raise ValueError(
            f"Slug persona không hợp lệ: {slug!r}. Chỉ dùng chữ thường a-z, số 0-9, '-' hoặc '_', dài 1–48 ký tự."
        )
    return cleaned


def atomic_write_bytes(path: pathlib.Path, data: bytes) -> None:
    """Ghi tệp nguyên tử với tên tạm ngẫu nhiên (O_EXCL, quyền 0600 ngay từ lúc tạo)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    tmp = pathlib.Path(tmp_name)
    closed = False
    try:
        with os.fdopen(fd, "wb") as fh:
            closed = True
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        os.chmod(tmp, 0o600)
        os.replace(tmp, path)
    except BaseException:
        if not closed:
            try:
                os.close(fd)
            except OSError:
                pass
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def _persona_file_path(slug: str) -> pathlib.Path:
    safe_slug = sanitize_slug(slug)
    base_raw = get_personas_dir()
    if base_raw.is_symlink():
        raise ValueError("Thư mục personas không hợp lệ (không chấp nhận symlink).")
    raw_target = base_raw / f"{safe_slug}.json"
    if raw_target.is_symlink():
        raise ValueError(f"Hồ sơ persona '{safe_slug}' không hợp lệ (không chấp nhận symlink).")
    base = base_raw.resolve()
    target = raw_target.resolve()
    if target == base or not target.is_relative_to(base):
        raise ValueError("Đường dẫn persona nằm ngoài thư mục hợp lệ.")
    return target


def _dedup_list(items: list[str], *, limit: int = 80) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for raw in items:
        s = unicodedata.normalize("NFC", re.sub(r"\s+", " ", str(raw or "").strip()))
        if not s:
            continue
        k = s.lower()
        if k not in seen:
            seen.add(k)
            out.append(s)
            if len(out) >= limit:
                break
    return out


def _as_list(val: Any) -> list[str]:
    if val is None:
        return []
    if isinstance(val, list):
        return _dedup_list([str(x) for x in val])
    if isinstance(val, str):
        parts = re.split(r"[,;\n|]+", val)
        return _dedup_list(parts)
    return _dedup_list([str(val)])


def _safe_finite_float(val: Any, default: float) -> float:
    if val is None or isinstance(val, bool):
        return default
    try:
        num = float(val)
    except (TypeError, ValueError, OverflowError):
        return default
    return num if math.isfinite(num) else default


def _safe_nonneg_float(val: Any) -> float:
    return max(0.0, _safe_finite_float(val, 0.0))


def _safe_nonneg_int(val: Any) -> int:
    return int(_safe_nonneg_float(val))


def _record_raw_text(rec: Any) -> str | None:
    if isinstance(rec, str):
        return rec
    if isinstance(rec, dict):
        for k in ("text", "content", "body"):
            v = rec.get(k)
            if isinstance(v, str) and v.strip():
                return v
    return None


def _record_engagement(rec: dict[str, Any]) -> tuple[int, int, int, float]:
    raw_react = rec.get("reactions") if rec.get("reactions") not in (None, "") else rec.get("likes")
    r = _safe_nonneg_int(raw_react)
    c = _safe_nonneg_int(rec.get("comments"))
    s = _safe_nonneg_int(rec.get("shares"))
    raw_eng = rec.get("engagement")
    eng_val = _safe_nonneg_float(raw_eng) if raw_eng not in (None, "") else 0.0
    eng = eng_val if eng_val > 0 else float(r + c * 2 + s * 3)
    return r, c, s, eng


def _is_secret_like_token(word: str) -> bool:
    if len(word) >= 24:
        return True
    if word.startswith(("AKIA", "ASIA", "REDACTED")) and len(word) >= 8:
        return True
    return len(word) >= 12 and any(ch.isdigit() for ch in word) and any(ch.isalpha() for ch in word)


def normalize_persona(data: dict[str, Any], *, slug: str | None = None) -> dict[str, Any]:
    """Chuẩn hóa đối tượng Persona v6.4.0 với các giá trị mặc định sạch và an toàn."""
    if not isinstance(data, dict):
        raise ValueError("Dữ liệu persona phải là đối tượng JSON.")
    raw_data_slug = data.get("slug") if isinstance(data.get("slug"), str) else None
    resolved_slug = sanitize_slug(slug or raw_data_slug or "default-author")
    dialect = str(data.get("dialect") or "neutral").strip().lower()
    if dialect not in VALID_DIALECTS:
        dialect = "neutral"

    pronouns_raw = data.get("pronouns") or {}
    if isinstance(pronouns_raw, str) and "/" in pronouns_raw:
        p_self, p_aud = [x.strip() for x in pronouns_raw.split("/", 1)]
        pronouns = {"self": p_self or "mình", "audience": p_aud or "bạn"}
    elif isinstance(pronouns_raw, dict):
        pronouns = {
            "self": str(pronouns_raw.get("self") or "mình").strip(),
            "audience": str(pronouns_raw.get("audience") or "bạn").strip(),
        }
    else:
        pronouns = {"self": "mình", "audience": "bạn"}

    sp_bank_val = data.get("story_proof_bank")
    sp_bank_raw = sp_bank_val if isinstance(sp_bank_val, list) else []
    story_proof_bank: list[dict[str, Any]] = []
    for idx, item in enumerate(sp_bank_raw, 1):
        if isinstance(item, str) and item.strip():
            story_proof_bank.append({"id": f"SP-{idx:02d}", "topic": "trải nghiệm thật", "fact": item.strip(), "lesson": ""})
        elif isinstance(item, dict) and str(item.get("fact") or item.get("story") or "").strip():
            story_proof_bank.append({
                "id": str(item.get("id") or f"SP-{idx:02d}"),
                "topic": str(item.get("topic") or "trải nghiệm thật").strip(),
                "fact": str(item.get("fact") or item.get("story") or "").strip(),
                "lesson": str(item.get("lesson") or "").strip(),
            })

    cz_raw = data.get("confidence_zones") or {}
    confidence_zones = {
        "high_conviction": _as_list(cz_raw.get("high_conviction") if isinstance(cz_raw, dict) else []),
        "cautious_hedged": _as_list(cz_raw.get("cautious_hedged") if isinstance(cz_raw, dict) else []),
    }

    vm_val = data.get("voice_metrics")
    vm_raw = vm_val if isinstance(vm_val, dict) else {}
    eb_raw = data.get("emoji_budget")
    if eb_raw is None:
        eb_raw = vm_raw.get("max_emoji_total", 1)
    emoji_budget = max(0, min(6, int(round(_safe_finite_float(eb_raw, 1.0)))))
    voice_metrics = {
        "avg_sentence_words": round(max(0.0, min(300.0, _safe_finite_float(vm_raw.get("avg_sentence_words", 15.0), 15.0))), 2),
        "max_para_words": max(15, min(140, int(round(_safe_finite_float(vm_raw.get("max_para_words", 45), 45.0))))),
        "min_cv_cadence": round(max(0.12, min(0.65, _safe_finite_float(vm_raw.get("min_cv_cadence", 0.28), 0.28))), 3),
        "max_emoji_total": emoji_budget,
    }

    protect_list = _dedup_list(_as_list(data.get("protect_list")) + _as_list(data.get("signature_phrases")))
    signature_phrases = _as_list(data.get("signature_phrases"))
    never_say = _as_list(data.get("never_say"))
    # Nếu một cụm có trong never_say thì loại khỏi protect_list để tránh mâu thuẫn
    never_low = {x.lower() for x in never_say}
    protect_list = [x for x in protect_list if x.lower() not in never_low]

    now_iso = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    return {
        "schema_version": "6.4.0",
        "slug": resolved_slug,
        "display_name": str(data.get("display_name") or resolved_slug).strip(),
        "role": str(data.get("role") or "").strip(),
        "dialect": dialect,
        "pronouns": pronouns,
        "audience_icp": str(data.get("audience_icp") or "").strip(),
        "common_enemy": str(data.get("common_enemy") or "").strip(),
        "tone_energy": str(data.get("tone_energy") or "thẳng thắn, gần gũi, có dẫn chứng thật").strip(),
        "primary_goal": str(data.get("primary_goal") or "").strip(),
        "length_preference": str(data.get("length_preference") or "linh hoạt ngắn-dài tùy concept").strip(),
        "visual_taste": str(data.get("visual_taste") or "ảnh chụp thật hoặc sơ đồ/infographic sạch tối giản >65% khoảng trắng").strip(),
        "contrarian_beliefs": _as_list(data.get("contrarian_beliefs")),
        "personal_red_lines": _as_list(data.get("personal_red_lines")),
        "emoji_budget": emoji_budget,
        "protect_list": protect_list,
        "signature_phrases": signature_phrases,
        "never_say": never_say,
        "story_proof_bank": story_proof_bank[:40],
        "confidence_zones": confidence_zones,
        "voice_metrics": voice_metrics,
        "stylometry_blueprint": dict(data["stylometry_blueprint"]) if isinstance(data.get("stylometry_blueprint"), dict) else {},
        "calibration_history": list(data["calibration_history"])[-30:] if isinstance(data.get("calibration_history"), list) else [],
        "updated_at": str(data.get("updated_at") or now_iso),
    }


def save_persona(persona_data: dict[str, Any], *, slug: str | None = None) -> tuple[dict[str, Any], pathlib.Path]:
    norm = normalize_persona(persona_data, slug=slug)
    norm["updated_at"] = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    base_raw = get_personas_dir()
    if base_raw.is_symlink():
        raise ValueError("Thư mục personas không hợp lệ (không chấp nhận symlink).")
    fpath = _persona_file_path(norm["slug"])
    base_raw.mkdir(mode=0o700, parents=True, exist_ok=True)
    if base_raw.is_symlink():
        raise ValueError("Thư mục personas không hợp lệ (không chấp nhận symlink).")
    os.chmod(base_raw, 0o700)
    payload = (json.dumps(norm, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode("utf-8")
    atomic_write_bytes(fpath, payload)
    return norm, fpath


def load_persona(slug_or_path: str) -> dict[str, Any]:
    raw = str(slug_or_path or "").strip()
    if not raw:
        raise ValueError("Thiếu slug hoặc đường dẫn persona.")
    candidate = pathlib.Path(raw)
    if candidate.suffix.lower() == ".json" and candidate.is_file():
        try:
            data = json.loads(candidate.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError):
            raise ValueError("Tệp persona không đọc được hoặc không phải JSON hợp lệ.") from None
        return normalize_persona(data)
    fpath = _persona_file_path(raw)
    safe_slug = sanitize_slug(raw)
    if not fpath.is_file():
        raise FileNotFoundError(f"Chưa tìm thấy hồ sơ persona '{safe_slug}'.")
    try:
        data = json.loads(fpath.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        raise ValueError(f"Hồ sơ persona '{safe_slug}' bị hỏng hoặc không phải JSON hợp lệ.") from None
    return normalize_persona(data, slug=safe_slug)


def list_personas() -> list[dict[str, Any]]:
    pdir = get_personas_dir()
    if not pdir.exists():
        return []
    items: list[dict[str, Any]] = []
    for f in sorted(pdir.glob("*.json")):
        if f.is_symlink():
            continue
        try:
            d = normalize_persona(json.loads(f.read_text(encoding="utf-8")), slug=f.stem)
            items.append({
                "slug": d["slug"],
                "display_name": d["display_name"],
                "role": d["role"],
                "dialect": d["dialect"],
                "pronouns": f"{d['pronouns']['self']}/{d['pronouns']['audience']}",
                "protect_count": len(d["protect_list"]),
                "never_say_count": len(d["never_say"]),
                "story_proof_count": len(d["story_proof_bank"]),
                "calibrations": len(d["calibration_history"]),
                "updated_at": d["updated_at"],
                "path": str(f),
            })
        except Exception:
            continue
    return items


def _is_question_already_filled(qid: str, existing: dict[str, Any]) -> bool:
    if not existing:
        return False
    checks = {
        "q1_role_dialect": bool(existing.get("role")) and bool(existing.get("dialect")),
        "q2_audience_enemy": bool(existing.get("audience_icp")) and bool(existing.get("common_enemy")),
        "q3_signature_never": bool(existing.get("protect_list") or existing.get("signature_phrases")) and bool(existing.get("never_say")),
        "q4_story_proof": bool(existing.get("story_proof_bank")),
        "q5_rhythm_length": bool(existing.get("length_preference")) and ("emoji_budget" in existing),
        "q6_primary_goal": bool(existing.get("primary_goal")),
        "q8_contrarian_beliefs": bool(existing.get("contrarian_beliefs")),
        "q9_confidence_high": bool((existing.get("confidence_zones") or {}).get("high_conviction")),
        "q10_confidence_cautious": bool((existing.get("confidence_zones") or {}).get("cautious_hedged")),
        "q12_visual_taste": bool(existing.get("visual_taste")),
        "q14_red_lines": bool(existing.get("personal_red_lines")),
    }
    return checks.get(qid, False)


def get_interview_step(
    *,
    mode: str = "quick",
    step: int | None = None,
    existing_persona: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """
    Trả bộ câu hỏi phỏng vấn ngược thích ứng theo nhịp 3–4 câu/lượt.
    Tự động lược bỏ câu đã có thông tin trong existing_persona để không hỏi lặp.
    """
    m = mode.strip().lower() if mode else "quick"
    if m not in {"quick", "deep"}:
        raise ValueError("mode phỏng vấn chỉ nhận 'quick' (6 câu · 2 lượt) hoặc 'deep' (15 câu · 4 lượt).")
    existing = existing_persona or {}
    eligible = [q for q in INTERVIEW_QUESTIONS if m in q["modes"]]
    total_steps = max(q["step"] for q in eligible)

    unanswered = [q for q in eligible if not _is_question_already_filled(q["id"], existing)]
    skipped = [q["id"] for q in eligible if _is_question_already_filled(q["id"], existing)]
    completion_pct = round(((len(eligible) - len(unanswered)) / max(1, len(eligible))) * 100)

    if step is not None:
        selected = [q for q in unanswered if q["step"] == int(step)]
        active_step = int(step)
    elif unanswered:
        active_step = min(q["step"] for q in unanswered)
        selected = [q for q in unanswered if q["step"] == active_step]
    else:
        active_step = total_steps
        selected = []

    return {
        "schema_version": "6.4.0",
        "mode": m,
        "total_questions": len(eligible),
        "total_steps": total_steps,
        "current_step": active_step,
        "completion_pct": completion_pct,
        "skipped_already_known": skipped,
        "questions": selected,
        "ux_rule": "Chỉ hỏi tối đa 3–4 câu trong lượt này; sau khi người dùng trả lời thì lưu qua unslop_persona_save và sang lượt kế tiếp (nếu chưa đủ 100%).",
        "ready_to_write": completion_pct >= 65 or not unanswered,
    }


def _extract_phrases(text: str, min_n: int = 2, max_n: int = 4) -> list[str]:
    norm = unicodedata.normalize("NFC", text).lower()
    clauses = re.split(r"[.!?\n;:,()\[\]\"“”]+", norm)
    phrases: list[str] = []
    for cl in clauses:
        ws = WORD_RE.findall(cl)
        for n in range(min_n, max_n + 1):
            for i in range(0, max(0, len(ws) - n + 1)):
                gram = ws[i:i + n]
                if all(w in _STOPWORDS_DIFF for w in gram):
                    continue
                if gram[0] in _STOPWORDS_DIFF and gram[-1] in _STOPWORDS_DIFF:
                    continue
                phrases.append(" ".join(gram))
    return phrases


def calibrate_persona_from_edit(
    ai_draft: str,
    user_edited: str,
    persona: dict[str, Any],
    *,
    save: bool = False,
) -> dict[str, Any]:
    """
    Edit-Diff Calibration: so sánh bản AI viết và bản người dùng tự tay sửa để cập nhật
    never_say (cụm user xóa), signature_phrases & protect_list (cụm user thêm) và nhịp câu/đoạn/emoji.
    """
    norm_p = normalize_persona(persona)
    # Khử PII & secret trước khi chạy diff để không bao giờ học nhầm SĐT/email/URL/token vào never_say hay protect_list
    try:
        import unslop_core as _core_mod
        ai_clean, _ = _core_mod.sanitize_for_learning(ai_draft)
        ed_clean, _ = _core_mod.sanitize_for_learning(user_edited)
    except Exception:
        ai_clean = unicodedata.normalize("NFC", ai_draft).strip()
        ed_clean = unicodedata.normalize("NFC", user_edited).strip()
    if not ai_clean or not ed_clean:
        raise ValueError("Cần cả ai_draft và user_edited không rỗng để hiệu chỉnh persona.")

    ai_words = WORD_RE.findall(ai_clean.lower())
    ed_words = WORD_RE.findall(ed_clean.lower())
    seq = difflib.SequenceMatcher(None, ai_words, ed_words, autojunk=False)

    def _has_digit_token(toks: list[str]) -> bool:
        return any(any(ch.isdigit() for ch in t) for t in toks)

    removed_chunks: list[str] = []
    added_chunks: list[str] = []
    for tag, i1, i2, j1, j2 in seq.get_opcodes():
        if tag in {"delete", "replace"} and (i2 - i1) >= 2:
            span = ai_words[i1:min(i2, i1 + 5)]
            chunk = " ".join(span).strip()
            if chunk and len(chunk) >= 6 and (not _has_digit_token(span)) and not all(w in _STOPWORDS_DIFF for w in span):
                removed_chunks.append(chunk)
        if tag in {"insert", "replace"} and (j2 - j1) >= 2:
            span = ed_words[j1:min(j2, j1 + 4)]
            chunk = " ".join(span).strip()
            if chunk and len(chunk) >= 5 and (not _has_digit_token(span)) and not all(w in _STOPWORDS_DIFF for w in span):
                added_chunks.append(chunk)

    # Bắt thêm từ/tiểu từ đơn đặc trưng miền/khẩu ngữ user cố ý thêm vào hoặc xóa đi
    ai_word_set = set(ai_words)
    ed_word_set = set(ed_words)
    marker_vocab = {
        "nha", "nè", "hen", "hén", "nghen", "hông", "hổng", "nhé", "đấy", "nhỉ",
        "chớ", "nghe", "nhen", "hỉ", "rứa", "chả", "thiệt", "tụi", "bọn", "dạ",
    }
    added_markers = sorted((ed_word_set - ai_word_set) & marker_vocab)
    removed_markers = sorted((ai_word_set - ed_word_set) & marker_vocab)

    learned_never = _dedup_list(removed_chunks[:6], limit=6)
    learned_protect = _dedup_list(added_chunks[:6] + added_markers, limit=8)

    # Đo nhịp thật của bản người dùng đã sửa
    ed_paras = [p.strip() for p in re.split(r"\n+", ed_clean) if p.strip()]
    ed_sents = [s.strip() for s in re.split(r"(?<=[.!?…])\s+", ed_clean) if s.strip()]
    sent_lens = [len(WORD_RE.findall(s)) for s in ed_sents if WORD_RE.findall(s)]
    para_lens = [len(WORD_RE.findall(p)) for p in ed_paras if WORD_RE.findall(p)]
    ed_avg_sent = (sum(sent_lens) / len(sent_lens)) if sent_lens else norm_p["voice_metrics"]["avg_sentence_words"]
    ed_max_para = max(para_lens) if para_lens else norm_p["voice_metrics"]["max_para_words"]
    ai_emojis = len(EMOJI_RE.findall(ai_clean))
    ed_emojis = len(EMOJI_RE.findall(ed_clean))

    # Cập nhật trung bình động EMA (70% cũ + 30% mới); nếu user xóa sạch emoji từ bản AI thì hạ ngay về 0, vẫn hồi lại được nếu sau này user thêm emoji
    vm = dict(norm_p["voice_metrics"])
    vm["avg_sentence_words"] = round(vm["avg_sentence_words"] * 0.7 + ed_avg_sent * 0.3, 2)
    vm["max_para_words"] = max(18, min(90, int(round(vm["max_para_words"] * 0.7 + max(20, ed_max_para) * 0.3))))
    prev_emoji = int(vm.get("max_emoji_total", 2))
    if ed_emojis == 0 and ai_emojis > 0:
        vm["max_emoji_total"] = 0
    elif ed_emojis != prev_emoji:
        vm["max_emoji_total"] = max(0, min(10, int(round(prev_emoji * 0.65 + ed_emojis * 0.35))))
        if ed_emojis > 0 and prev_emoji == 0:
            vm["max_emoji_total"] = max(1, vm["max_emoji_total"])

    updated = dict(norm_p)
    updated["never_say"] = _dedup_list(norm_p["never_say"] + learned_never, limit=80)
    updated["signature_phrases"] = _dedup_list(norm_p["signature_phrases"] + learned_protect, limit=80)
    updated["protect_list"] = _dedup_list(norm_p["protect_list"] + learned_protect, limit=80)
    updated["voice_metrics"] = vm
    updated["emoji_budget"] = vm["max_emoji_total"]
    updated["calibration_history"] = list(norm_p["calibration_history"]) + [{
        "at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "similarity_ratio": round(seq.ratio(), 3),
        "added_never_say": learned_never,
        "added_protect_phrases": learned_protect,
        "removed_markers": removed_markers,
        "edited_avg_sentence_words": round(ed_avg_sent, 2),
        "edited_max_para_words": ed_max_para,
        "edited_emoji_count": ed_emojis,
    }]
    updated = normalize_persona(updated, slug=norm_p["slug"])

    saved_path: str | None = None
    if save:
        updated, p = save_persona(updated, slug=norm_p["slug"])
        saved_path = str(p)

    return {
        "schema_version": "6.4.0",
        "slug": updated["slug"],
        "similarity_ratio": round(seq.ratio(), 3),
        "learned": {
            "added_never_say": learned_never,
            "added_protect_phrases": learned_protect,
            "removed_markers": removed_markers,
            "updated_voice_metrics": updated["voice_metrics"],
        },
        "saved": bool(save),
        "saved_path": saved_path,
        "persona": updated,
    }


def has_unbounded_nested_quant(pattern: str) -> bool:
    """True nếu nhóm chứa lượng từ không cận trên (`+`, `*`, `{n,}`) lại bị lượng từ không cận trên bọc ngoài (nguy cơ ReDoS).
    Lượng từ có cận trên như `(?:\\w+ ){2,3}` được phép. Dùng chung cho `add_custom_tell` và bộ quét luật tùy biến."""
    n = len(pattern)

    def unbounded_at(j: int) -> bool:
        if j >= n:
            return False
        c = pattern[j]
        return c in "+*" or (c == "{" and UNBOUNDED_BRACE_RE.match(pattern, j) is not None)

    stack: list[bool] = []
    in_class = False
    i = 0
    while i < n:
        c = pattern[i]
        if c == "\\":
            i += 2
            continue
        if in_class:
            if c == "]":
                in_class = False
            i += 1
            continue
        if c == "[":
            in_class = True
            i += 1
            if i < n and pattern[i] == "^":
                i += 1
            if i < n and pattern[i] == "]":
                i += 1
            continue
        if c == "(":
            stack.append(False)
        elif c == ")":
            if stack:
                inner = stack.pop()
                outer = unbounded_at(i + 1)
                if inner and outer:
                    return True
                if stack and (inner or outer):
                    stack[-1] = True
        elif stack and unbounded_at(i):
            stack[-1] = True
        i += 1
    return False


def _validate_tell_pattern(pattern: str) -> None:
    if not pattern or not pattern.strip():
        raise ValueError("Pattern không được để trống.")
    if len(pattern) > 240:
        raise ValueError("Pattern quá dài (tối đa 240 ký tự).")
    if has_unbounded_nested_quant(pattern):
        raise ValueError("Pattern chứa bộ lặp lồng nhau dễ gây chậm ReDoS — hãy viết regex phẳng hơn.")
    try:
        re.compile(pattern, re.IGNORECASE | re.UNICODE)
    except re.error as exc:
        raise ValueError(f"Regex không hợp lệ: {exc}") from exc


def _load_custom_tells_strict() -> list[dict[str, Any]]:
    path = get_custom_tells_path()
    if path.is_symlink():
        raise ValueError("Tệp custom_tells.json không hợp lệ (không chấp nhận symlink).")
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        raise ValueError("Tệp custom_tells.json bị hỏng hoặc không phải JSON hợp lệ; từ chối ghi đè.") from None
    if not isinstance(data, dict) or not isinstance(data.get("tells", []), list):
        raise ValueError("Cấu trúc custom_tells.json không hợp lệ; từ chối ghi đè.")
    valid: list[dict[str, Any]] = []
    for t in data.get("tells", []):
        if not isinstance(t, dict) or not isinstance(t.get("id"), str) or not t["id"].strip():
            continue
        if not isinstance(t.get("pattern"), str) or not t["pattern"].strip():
            continue
        try:
            _validate_tell_pattern(t["pattern"])
            valid.append(t)
        except ValueError:
            continue
    return valid


def load_custom_tells() -> list[dict[str, Any]]:
    try:
        return _load_custom_tells_strict()
    except ValueError:
        return []


def add_custom_tell(
    *,
    pattern: str,
    label: str,
    dimension: str = "lexical",
    severity: str = "warn",
    weight: int = 6,
    suggestion: str = "Viết lại cụ thể bằng lời nói tự nhiên thay vì khuôn AI mới ghi nhận.",
    note: str = "",
    tell_id: str | None = None,
    genres_only: list[str] | None = None,
) -> dict[str, Any]:
    _validate_tell_pattern(pattern)
    if dimension not in {"artifacts", "lexical", "syntax", "cadence", "redundancy", "formatting", "discourse"}:
        raise ValueError(f"dimension không hợp lệ: {dimension}")
    if severity not in {"error", "warn", "info"}:
        raise ValueError(f"severity không hợp lệ: {severity}")
    weight = max(1, min(20, int(weight)))

    tells = _load_custom_tells_strict()
    existing_ids = {t["id"] for t in tells}
    if tell_id:
        tid = re.sub(r"[^A-Z0-9_]", "_", tell_id.strip().upper())
        if not tid.startswith("TELL_"):
            tid = f"TELL_{tid}"
    else:
        idx = len(tells) + 1
        while f"TELL_{idx:03d}" in existing_ids:
            idx += 1
        tid = f"TELL_{idx:03d}"

    entry: dict[str, Any] = {
        "id": tid,
        "code": tid,
        "dimension": dimension,
        "severity": severity,
        "weight": weight,
        "lang": "any",
        "label": label.strip(),
        "pattern": pattern,
        "suggestion": suggestion.strip(),
        "note": note.strip(),
        "added_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
    }
    if genres_only:
        entry["genres_only"] = list(genres_only)

    tells = [t for t in tells if t["id"] != tid] + [entry]
    path = get_custom_tells_path()
    payload = (json.dumps({"schema_version": "6.4.0", "tells": tells}, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode("utf-8")
    atomic_write_bytes(path, payload)
    return {"added": entry, "total_custom_tells": len(tells), "path": str(path)}


def remove_custom_tell(tell_id: str) -> dict[str, Any]:
    tells = _load_custom_tells_strict()
    target = tell_id.strip().upper()
    kept = [t for t in tells if t["id"].upper() != target]
    removed = len(kept) != len(tells)
    path = get_custom_tells_path()
    if removed:
        payload = (json.dumps({"schema_version": "6.4.0", "tells": kept}, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode("utf-8")
        atomic_write_bytes(path, payload)
    return {"removed": removed, "tell_id": target, "total_custom_tells": len(kept), "path": str(path)}


_CLONE_COMPLEX_MARKERS = (
    "thì", "khi", "mà", "nhưng", "nếu", "vì", "nên", "chứ", "dù", "tuy", "càng", "mặc dù", "bởi vì",
)
_CLONE_PRONOUNS = (
    "bạn", "mình", "tui", "tôi", "anh em", "mọi người", "các bạn", "ta", "chúng ta", "em", "anh", "chị",
)
_CLONE_DIALECT_SIGNALS = {
    "south": ("tui", "nha", "nè", "hen", "hén", "nghen", "hông", "hổng", "thiệt", "tụi mình", "quá trời", "luôn á"),
    "north": ("nhé", "đấy", "nhỉ", "chả", "hẳn", "bọn mình", "các bác", "cơ mà", "khéo lại"),
    "central": ("rứa", "răng", "nhen", "hỉ", "chớ", "thiệt tình"),
}
_TEXT_EMOTICON_RE = re.compile(r"(?::\)+|=\)+|:\(+|;\)+|:D|:P|:3|<3|\^\^)", re.IGNORECASE)
_LAUGH_WORD_RE = re.compile(r"(?<!\w)(?:hihi+|hehe+|haha+|kkk+)(?!\w)", re.IGNORECASE)


def clone_persona_from_records(
    records: list[dict[str, Any] | str],
    *,
    slug: str,
    display_name: str | None = None,
    role: str = "",
    dialect_override: str | None = None,
    formal_spelling: bool = False,
    sanitize_fn: Any = None,
    save: bool = False,
) -> dict[str, Any]:
    """
    Học & Clone toàn diện DNA ngôn ngữ học vi mô từ bất kỳ tập bài mẫu nào (1..500+ bài)
    thành 1 Living Persona hoàn chỉnh sẵn sàng dùng ngay cho bất kỳ người dùng/thương hiệu nào:
      - Phân bổ độ dài (siêu ngắn 1-30w, ngắn, vừa, dài), dòng/đoạn, CV nhịp câu, bSD
      - Viết thường/viết hoa (tỷ lệ ALL CAPS, từ viết hoa nhấn trọng âm, dòng mở thường)
      - Icon / Emoji / Cười chữ (hihi, kkk, :)))
      - Dấu câu vi mô (. , ... ? ! () "" : — #) & kiểu kết bài
      - Tỷ lệ câu đơn/vừa/phức & liên từ cốt lõi
      - Đại từ xưng hô, tiểu từ, tự nhận diện vùng miền Bắc/Trung/Nam/Trung tính
      - Khử PII ẩn danh trước khi thống kê (0 lưu nguyên văn nhạy cảm vào hồ sơ)
    """
    from collections import Counter
    import statistics as _stats

    safe_slug = sanitize_slug(slug)
    cleaned_texts: list[str] = []
    engagements: list[tuple[float, str]] = []
    pii_redacted = 0
    duplicates_skipped = 0
    seen_keys: set[str] = set()

    for rec in records:
        raw_txt = _record_raw_text(rec)
        if raw_txt is None:
            continue
        eng = _record_engagement(rec)[3] if isinstance(rec, dict) else 0.0
        raw_txt = unicodedata.normalize("NFC", raw_txt).replace("\r\n", "\n").replace("\r", "\n").strip()
        if not raw_txt:
            continue
        dedup_key = hashlib.sha256(raw_txt.encode("utf-8")).hexdigest()
        if dedup_key in seen_keys:
            duplicates_skipped += 1
            continue
        seen_keys.add(dedup_key)
        if sanitize_fn is not None:
            raw_txt, r_cnt = sanitize_fn(raw_txt)
            pii_redacted += int(r_cnt)
        if len(WORD_RE.findall(raw_txt)) < 4:
            continue
        cleaned_texts.append(raw_txt)
        engagements.append((eng, raw_txt))

    if not cleaned_texts:
        raise ValueError("Cần ít nhất 1 bài mẫu hợp lệ (≥ 4 từ) để học và tạo Living Persona.")

    n = len(cleaned_texts)
    word_counts: list[int] = []
    para_word_avgs: list[float] = []
    sent_lens_all: list[int] = []
    cvs: list[float] = []
    emoji_counts: list[int] = []
    laugh_posts = 0
    emoticon_posts = 0
    allcaps_full_lines = 0
    lowercase_start_lines = 0
    total_lines = 0
    double_nl_posts = 0
    complex_sents = 0
    total_sents = 0

    punct_totals: Counter[str] = Counter()
    ending_styles: Counter[str] = Counter()
    pronoun_counts: Counter[str] = Counter()
    connector_counts: Counter[str] = Counter()
    dialect_hits: Counter[str] = Counter()
    particle_hits: Counter[str] = Counter()
    emphasis_caps: Counter[str] = Counter()
    buckets: Counter[str] = Counter()

    for txt in cleaned_texts:
        words = WORD_RE.findall(txt)
        wc = len(words)
        word_counts.append(wc)
        if wc <= 30:
            buckets["micro_1_30w"] += 1
        elif wc <= 100:
            buckets["short_31_100w"] += 1
        elif wc <= 250:
            buckets["medium_101_250w"] += 1
        else:
            buckets["long_251plus_w"] += 1

        lines = [ln.strip() for ln in txt.splitlines() if ln.strip()]
        has_dbl = bool(re.search(r"\n\s*\n", txt))
        if has_dbl:
            double_nl_posts += 1
        blocks = [b.strip() for b in re.split(r"\n\s*\n", txt) if b.strip()] if has_dbl else lines
        para_word_avgs.append(wc / max(1, len(blocks)))

        for ln in lines:
            total_lines += 1
            letters = [ch for ch in ln if ch.isalpha()]
            if not letters:
                continue
            if letters[0].islower():
                lowercase_start_lines += 1
            if len(letters) >= 12 and len(WORD_RE.findall(ln)) >= 4 and all(ch.isupper() for ch in letters):
                allcaps_full_lines += 1
            for w in WORD_RE.findall(ln):
                if len(w) >= 2 and w.isupper() and any(ch.isalpha() for ch in w) and not _is_secret_like_token(w):
                    emphasis_caps[w] += 1

        ems = EMOJI_RE.findall(txt)
        emoji_counts.append(len(ems))
        if _LAUGH_WORD_RE.search(txt):
            laugh_posts += 1
        if _TEXT_EMOTICON_RE.search(txt):
            emoticon_posts += 1

        ellip = len(re.findall(r"\.{3,}|…", txt))
        no_ellip = re.sub(r"\.{3,}|…", "", txt)
        punct_totals["period"] += no_ellip.count(".")
        punct_totals["comma"] += txt.count(",")
        punct_totals["ellipsis"] += ellip
        punct_totals["question"] += txt.count("?")
        punct_totals["exclamation"] += txt.count("!")
        punct_totals["parentheses"] += txt.count("(")
        punct_totals["colon"] += txt.count(":")
        punct_totals["dash"] += len(re.findall(r"\s[-–—]\s", txt))
        punct_totals["hashtag"] += len(re.findall(r"#[^\s#]+", txt))

        tail = txt.rstrip()
        if re.search(r"(?:\.{3,}|…)$", tail):
            ending_styles["ellipsis"] += 1
        elif tail.endswith("?"):
            ending_styles["question"] += 1
        elif tail.endswith("!"):
            ending_styles["exclamation"] += 1
        elif tail.endswith("."):
            ending_styles["period"] += 1
        else:
            ending_styles["no_punctuation"] += 1

        sents = [s.strip() for s in re.split(r"(?<=[.!?…])\s+|\n+", txt) if WORD_RE.findall(s)]
        s_lens = [len(WORD_RE.findall(s)) for s in sents]
        sent_lens_all.extend(s_lens)
        if len(s_lens) >= 3:
            ms = _stats.mean(s_lens)
            if ms > 0:
                cvs.append(_stats.pstdev(s_lens) / ms)
        for s, sl in zip(sents, s_lens):
            total_sents += 1
            sl_low = s.lower()
            is_c = False
            for cm in _CLONE_COMPLEX_MARKERS:
                c_hit = len(re.findall(rf"(?<!\w){re.escape(cm)}(?!\w)", sl_low))
                if c_hit:
                    connector_counts[cm] += c_hit
                    is_c = True
            if is_c or s.count(",") >= 2 or sl >= 20:
                complex_sents += 1

        low = txt.lower()
        for pr in _CLONE_PRONOUNS:
            cnt = len(re.findall(rf"(?<!\w){re.escape(pr)}(?!\w)", low))
            if cnt:
                pronoun_counts[pr] += cnt
        for d_name, markers in _CLONE_DIALECT_SIGNALS.items():
            for mk in markers:
                cnt = len(re.findall(rf"(?<!\w){re.escape(mk)}(?!\w)", low))
                if cnt:
                    dialect_hits[d_name] += cnt
                    particle_hits[mk] += cnt

    total_words_all = max(1, sum(word_counts))
    med_words = round(_stats.median(word_counts), 1)
    med_para = round(_stats.median(para_word_avgs), 1)
    med_sent = round(_stats.median(sent_lens_all), 1) if sent_lens_all else 14.0
    med_cv = round(_stats.median(cvs), 3) if cvs else 0.35
    med_emoji = int(round(_stats.median(emoji_counts)))

    # Suy luận vùng miền tự động nếu user không chỉ định
    if dialect_override and dialect_override.strip().lower() in VALID_DIALECTS:
        detected_dialect = dialect_override.strip().lower()
    elif dialect_hits:
        top_d, top_c = dialect_hits.most_common(1)[0]
        detected_dialect = top_d if top_c >= max(2, n // 12) else "neutral"
    else:
        detected_dialect = "neutral"

    # Suy luận cặp xưng hô chủ đạo
    self_candidates = [p for p in ("tui", "mình", "tôi", "em") if pronoun_counts[p] > 0]
    aud_candidates = [p for p in ("bạn", "anh em", "mọi người", "các bạn", "anh", "chị") if pronoun_counts[p] > 0]
    best_self = max(self_candidates, key=lambda k: pronoun_counts[k]) if self_candidates else "mình"
    best_aud = max(aud_candidates, key=lambda k: pronoun_counts[k]) if aud_candidates else "bạn"
    if formal_spelling and best_self == "tui":
        best_self = "mình"

    # Protect-list: giữ lại các tiểu từ / dấu hiệu khẩu khí đặc trưng tự nhiên xuất hiện thường xuyên
    top_particles = [k for k, c in particle_hits.most_common(8) if c >= max(2, n // 20)]
    if formal_spelling:
        top_particles = [k for k in top_particles if k not in {"tui", "hông", "hổng"}]
    protect_seed = _dedup_list(top_particles + ([best_self] if best_self == "tui" and not formal_spelling else []))

    # Tóm tắt stylometry blueprint để gắn thẳng vào hồ sơ Living Persona
    per_100 = {k: round((v / total_words_all) * 100.0, 2) for k, v in punct_totals.items()}
    blueprint = {
        "sample_count": n,
        "duplicates_skipped": duplicates_skipped,
        "pii_tokens_redacted": pii_redacted,
        "length_profile": {
            "median_words": med_words,
            "avg_para_words": med_para,
            "median_sentence_words": med_sent,
            "cv_median": med_cv,
            "double_newline_pct": round((double_nl_posts / n) * 100.0, 1),
            "buckets_pct": {k: round((v / n) * 100.0, 1) for k, v in buckets.items()},
        },
        "casing_profile": {
            "allcaps_full_lines": allcaps_full_lines,
            "lowercase_start_lines_pct": round((lowercase_start_lines / max(1, total_lines)) * 100.0, 1),
            "emphasis_caps_style": "chỉ nhấn 1–2 từ khóa trọng âm trong câu, 0 dòng ALL CAPS" if allcaps_full_lines == 0 else "có tiêu đề nhấn hoa",
            "top_emphasis_words": [w for w, _ in emphasis_caps.most_common(8)],
        },
        "icon_and_humor_profile": {
            "emoji_median": med_emoji,
            "laugh_word_posts_pct": round((laugh_posts / n) * 100.0, 1),
            "text_emoticon_posts_pct": round((emoticon_posts / n) * 100.0, 1),
        },
        "punctuation_per_100_words": per_100,
        "ending_style_pct": {k: round((v / n) * 100.0, 1) for k, v in ending_styles.most_common()},
        "syntax_profile": {
            "complex_sentence_pct": round((complex_sents / max(1, total_sents)) * 100.0, 1),
            "top_connectors": [k for k, _ in connector_counts.most_common(8)],
        },
        "dialect_signals_observed": dict(dialect_hits),
        "formal_spelling_mode": bool(formal_spelling),
    }

    tone_parts = [
        f"đoạn ngắn trung bình ~{med_para:.0f} từ",
        f"nhịp câu biến thiên tự nhiên (CV ~{med_cv:.2f})",
        "0 hashtag" if punct_totals["hashtag"] == 0 else "hashtag tiết chế",
        "cực ít dấu chấm than (!)" if per_100.get("exclamation", 0) < 0.2 else "giàu cảm thán",
        "0 dòng ALL CAPS" if allcaps_full_lines == 0 else "có tiêu đề nhấn mạnh",
    ]
    if laugh_posts / n >= 0.12 and not formal_spelling:
        tone_parts.append("hạ tông bằng nụ cười chữ nhẹ (hihi/kkk) tránh giọng dạy đời")

    persona_payload: dict[str, Any] = {
        "slug": safe_slug,
        "display_name": display_name or safe_slug,
        "role": role,
        "dialect": detected_dialect,
        "pronouns": {"self": best_self, "audience": best_aud},
        "tone_energy": "; ".join(tone_parts),
        "length_preference": (
            f"đa độ dài linh hoạt (trung vị {med_words:.0f} từ · siêu ngắn ≤30 từ chiếm {blueprint['length_profile']['buckets_pct'].get('micro_1_30w', 0)}%)"
        ),
        "emoji_budget": max(0, min(3, med_emoji)),
        "protect_list": protect_seed,
        "signature_phrases": protect_seed,
        "never_say": [
            "trong kỷ nguyên số",
            "chìa khóa vàng",
            "hành trình chinh phục",
            "bước nhảy vọt mang tính cách mạng",
            "trải nghiệm liền mạch",
        ],
        "voice_metrics": {
            "avg_sentence_words": med_sent,
            "max_para_words": max(24, min(60, int(round(med_para * 1.9)))),
            "min_cv_cadence": round(max(0.22, min(0.45, med_cv * 0.75)), 3),
            "max_emoji_total": max(0, min(3, med_emoji)),
        },
        "stylometry_blueprint": blueprint,
    }

    norm = normalize_persona(persona_payload, slug=safe_slug)
    saved_path: str | None = None
    if save:
        norm, fp = save_persona(norm, slug=safe_slug)
        saved_path = str(fp)

    return {
        "schema_version": "6.4.0",
        "slug": norm["slug"],
        "saved": bool(save),
        "saved_path": saved_path,
        "privacy": {"anonymized": sanitize_fn is not None, "pii_tokens_redacted": pii_redacted, "raw_quotes_stored": 0},
        "persona": norm,
        "stylometry_blueprint": blueprint,
    }


_APIFY_MAX_RESPONSE_BYTES = 20 * 1024 * 1024


def fetch_public_apify_facebook(
    page_url: str,
    *,
    apify_token: str,
    max_posts: int = 60,
    timeout: int = 180,
) -> list[dict[str, Any]]:
    """Thu thập bài viết công khai từ 1 trang Facebook bằng Apify REST API (thuần urllib stdlib, 0 dependency)."""
    import urllib.error
    import urllib.parse
    import urllib.request

    token = str(apify_token or "").strip()
    if not token:
        raise ValueError("Thiếu APIFY_TOKEN để gọi Apify facebook-posts-scraper.")
    if any(ord(ch) < 32 or ch == "\x7f" for ch in token):
        raise ValueError("APIFY_TOKEN chứa ký tự điều khiển không hợp lệ.")
    url_str = str(page_url or "").strip()
    parsed = urllib.parse.urlsplit(url_str)
    if parsed.scheme.lower() not in {"http", "https"} or not parsed.netloc or any(c.isspace() or ord(c) < 32 for c in url_str):
        raise ValueError("page_url phải là URL http/https hợp lệ.")

    quoted_token = urllib.parse.quote(token, safe="")

    def _scrub(msg: str) -> str:
        out_msg = msg.replace(token, "[REDACTED]")
        if quoted_token and quoted_token != token:
            out_msg = out_msg.replace(quoted_token, "[REDACTED]")
        return out_msg

    actor = "apify~facebook-posts-scraper"
    endpoint = (
        f"https://api.apify.com/v2/acts/{actor}/run-sync-get-dataset-items?"
        + urllib.parse.urlencode({"clean": "true", "format": "json"})
    )
    limit_val = 60 if max_posts is None else _safe_nonneg_int(max_posts)
    payload = json.dumps({
        "startUrls": [{"url": url_str}],
        "resultsLimit": max(5, min(500, limit_val)),
    }).encode("utf-8")
    req = urllib.request.Request(
        endpoint,
        data=payload,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {token}",
            "User-Agent": "unslop-text/7.1.0",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw_bytes = resp.read(_APIFY_MAX_RESPONSE_BYTES + 1)
    except urllib.error.HTTPError as exc:
        try:
            body = exc.read(4096).decode("utf-8", errors="replace")[:200]
        finally:
            exc.close()
        raise RuntimeError(f"Apify HTTP {exc.code}: {_scrub(body)}") from None
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise RuntimeError(f"Lỗi kết nối Apify: {_scrub(str(exc))}") from None
    if len(raw_bytes) > _APIFY_MAX_RESPONSE_BYTES:
        raise RuntimeError("Phản hồi Apify vượt quá giới hạn kích thước an toàn (20 MB).")
    try:
        data = json.loads(raw_bytes.decode("utf-8", errors="replace"))
    except (json.JSONDecodeError, ValueError):
        raise RuntimeError("Phản hồi Apify không phải JSON hợp lệ.") from None
    if not isinstance(data, list):
        return []
    out: list[dict[str, Any]] = []
    for it in data:
        if not isinstance(it, dict):
            continue
        raw_text = it.get("text")
        if not isinstance(raw_text, str):
            continue
        txt = raw_text.strip()
        if not txt:
            continue
        raw_react = it.get("likes") if it.get("likes") not in (None, "") else it.get("reactions")
        raw_time = it.get("time")
        created = str(raw_time) if isinstance(raw_time, (str, int, float)) and not isinstance(raw_time, bool) else ""
        out.append({
            "text": txt,
            "reactions": _safe_nonneg_int(raw_react),
            "comments": _safe_nonneg_int(it.get("comments")),
            "shares": _safe_nonneg_int(it.get("shares")),
            "has_image": bool(it.get("media")),
            "created_at": created,
        })
    return out


def spy_analyze_records(
    records: list[dict[str, Any] | str],
    *,
    slug: str,
    display_name: str | None = None,
    role: str = "",
    dialect_override: str | None = None,
    formal_spelling: bool = False,
    sanitize_fn: Any = None,
    save_persona_flag: bool = False,
) -> dict[str, Any]:
    """
    Competitor / Creator Teardown & Voice Clone (`unslop spy` / `unslop_spy_analyze`):
    Giải phẫu 8 lớp ngôn ngữ vi mô + phân tầng TOP 20% vs BOTTOM 50% + gợi ý Counter-Positioning
    (học trọn nhịp mượt không sao chép nguyên văn) + đóng gói Living Persona sẵn sàng nạp dùng ngay.
    """
    import statistics as _stats

    cloned = clone_persona_from_records(
        records,
        slug=slug,
        display_name=display_name,
        role=role,
        dialect_override=dialect_override,
        formal_spelling=formal_spelling,
        sanitize_fn=sanitize_fn,
        save=save_persona_flag,
    )

    # Phân tầng tương tác TOP 20% vs BOTTOM 50% (nếu tập bài có số liệu tương tác)
    scored_rows: list[dict[str, Any]] = []
    seen_spy: set[str] = set()
    for rec in records:
        if not isinstance(rec, dict):
            continue
        raw_txt = _record_raw_text(rec)
        if raw_txt is None:
            continue
        txt = unicodedata.normalize("NFC", raw_txt).replace("\r\n", "\n").replace("\r", "\n").strip()
        if not txt:
            continue
        dedup_key = hashlib.sha256(txt.encode("utf-8")).hexdigest()
        if dedup_key in seen_spy:
            continue
        seen_spy.add(dedup_key)
        if sanitize_fn is not None:
            txt, _ = sanitize_fn(txt)
        ws = WORD_RE.findall(txt)
        if len(ws) < 4:
            continue
        r, c, s, eng = _record_engagement(rec)
        if eng > 0:
            lines = [ln for ln in txt.splitlines() if ln.strip()]
            scored_rows.append({
                "words": len(ws),
                "lines": len(lines),
                "avg_para_words": round(len(ws) / max(1, len(lines)), 1),
                "has_image": bool(rec.get("has_image") or rec.get("media")),
                "reactions": r,
                "comments": c,
                "shares": s,
                "engagement": eng,
            })

    viral_stratification: dict[str, Any] | None = None
    if len(scored_rows) >= 6:
        ordered = sorted(scored_rows, key=lambda x: -x["engagement"])
        tn = max(2, int(round(len(ordered) * 0.20)))
        bn = len(ordered) // 2
        top_g, bot_g = ordered[:tn], ordered[-bn:]
        t_med = _stats.median([x["engagement"] for x in top_g])
        b_med = max(1.0, _stats.median([x["engagement"] for x in bot_g]))
        viral_stratification = {
            "sample_with_engagement": len(scored_rows),
            "engagement_multiplier": round(t_med / b_med, 2),
            "top_20_pct": {
                "count": len(top_g),
                "median_words": round(_stats.median([x["words"] for x in top_g]), 1),
                "median_lines": round(_stats.median([x["lines"] for x in top_g]), 1),
                "median_para_words": round(_stats.median([x["avg_para_words"] for x in top_g]), 1),
                "median_reactions": round(_stats.median([x["reactions"] for x in top_g]), 1),
                "median_shares": round(_stats.median([x["shares"] for x in top_g]), 1),
                "has_image_pct": round((sum(1 for x in top_g if x["has_image"]) / len(top_g)) * 100.0, 1),
            },
            "bottom_50_pct": {
                "count": len(bot_g),
                "median_words": round(_stats.median([x["words"] for x in bot_g]), 1),
                "median_lines": round(_stats.median([x["lines"] for x in bot_g]), 1),
                "median_para_words": round(_stats.median([x["avg_para_words"] for x in bot_g]), 1),
                "median_reactions": round(_stats.median([x["reactions"] for x in bot_g]), 1),
                "median_shares": round(_stats.median([x["shares"] for x in bot_g]), 1),
                "has_image_pct": round((sum(1 for x in bot_g if x["has_image"]) / len(bot_g)) * 100.0, 1),
            },
        }

    bp = cloned["stylometry_blueprint"]
    lp = bp["length_profile"]
    p100 = bp["punctuation_per_100_words"]
    counter_playbook = [
        f"Học đúng nhịp thở: giữ đoạn ngắn ~{lp['avg_para_words']:.0f} từ, câu trung vị ~{lp['median_sentence_words']:.0f} từ, CV biến thiên ~{lp['cv_median']:.2f}.",
        f"Áp kỷ luật dấu câu & viết hoa: {bp['casing_profile']['emphasis_caps_style']}; dấu '!' ({p100.get('exclamation', 0)}/100 từ) và hashtag ({p100.get('hashtag', 0)}/100 từ).",
        f"Đa dạng hóa toàn phổ độ dài: kết hợp bài siêu ngắn ≤30 từ ({lp['buckets_pct'].get('micro_1_30w', 0)}% nguồn mẫu) với bài trung bình & ảnh Visualize + caption để đánh phủ cả Reach lẫn Save/Share.",
        "Nguyên tắc clean-room: chỉ học cấu trúc nhịp, xưng hô và tâm lý dẫn dắt — TUYỆT ĐỐI thay 100% bằng trải nghiệm thật, số liệu thật từ Story & Proof Bank của chính bạn (không sao chép câu chữ gốc).",
    ]

    return {
        "schema": "unslop.spy_report.v1",
        "schema_version": "6.4.0",
        "slug": cloned["slug"],
        "privacy": cloned["privacy"],
        "stylometry_blueprint": bp,
        "viral_stratification": viral_stratification,
        "counter_positioning_playbook": counter_playbook,
        "persona_saved": cloned["saved"],
        "persona_saved_path": cloned["saved_path"],
        "persona": cloned["persona"],
    }


def format_spy_report_markdown(res: dict[str, Any]) -> str:
    bp = res["stylometry_blueprint"]
    lp = bp["length_profile"]
    p = res["persona"]
    p100 = bp["punctuation_per_100_words"]
    lines = [
        f"# Báo Cáo Spy & Giải Phẫu Văn Phong — `{res['slug']}`",
        "",
        f"- **Số bài sạch đã giải phẫu:** `{bp['sample_count']}` (đã khử `{res['privacy']['pii_tokens_redacted']}` token PII · 0 trích dẫn thô)",
        f"- **Vùng miền nhận diện:** `{p['dialect']}` · **Xưng hô chủ đạo:** `{p['pronouns']['self']} / {p['pronouns']['audience']}` · **Emoji trung vị:** `{p['emoji_budget']}`",
        f"- **Nhịp & Độ dài:** trung vị `{lp['median_words']}` từ/bài · đoạn TB `{lp['avg_para_words']}` từ · câu TB `{lp['median_sentence_words']}` từ · CV `{lp['cv_median']}`",
        f"- **Phân bổ độ dài:** Siêu ngắn ≤30w `{lp['buckets_pct'].get('micro_1_30w', 0)}%` · Ngắn 31–100w `{lp['buckets_pct'].get('short_31_100w', 0)}%` · Vừa 101–250w `{lp['buckets_pct'].get('medium_101_250w', 0)}%` · Dài 251+w `{lp['buckets_pct'].get('long_251plus_w', 0)}%`",
        f"- **Viết hoa & Icon:** `{bp['casing_profile']['allcaps_full_lines']}` dòng ALL CAPS · cười chữ `{bp['icon_and_humor_profile']['laugh_word_posts_pct']}%` bài · từ nhấn hoa: `{', '.join(bp['casing_profile']['top_emphasis_words'][:6]) or 'không'}`",
        f"- **Dấu câu / 100 từ:** `.` `{p100.get('period')}` · `,` `{p100.get('comma')}` · `...` `{p100.get('ellipsis')}` · `?` `{p100.get('question')}` · `!` `{p100.get('exclamation')}` · `()` `{p100.get('parentheses')}` · `#` `{p100.get('hashtag')}`",
        f"- **Câu phức:** `{bp['syntax_profile']['complex_sentence_pct']}%` · **Liên từ chủ đạo:** `{', '.join(bp['syntax_profile']['top_connectors'][:8])}`",
        "",
    ]
    vs = res.get("viral_stratification")
    if vs:
        t20, b50 = vs["top_20_pct"], vs["bottom_50_pct"]
        lines += [
            f"## Phân tầng TOP 20% Viral vs BOTTOM 50% (gấp `{vs['engagement_multiplier']}×` tương tác)",
            "",
            "| Chỉ số | TOP 20% Viral | BOTTOM 50% |",
            "|---|---:|---:|",
            f"| Trung vị số từ | {t20['median_words']} | {b50['median_words']} |",
            f"| Trung vị số dòng | {t20['median_lines']} | {b50['median_lines']} |",
            f"| Từ/đoạn | {t20['median_para_words']} | {b50['median_para_words']} |",
            f"| Trung vị Reactions | {t20['median_reactions']} | {b50['median_reactions']} |",
            f"| Trung vị Shares | {t20['median_shares']} | {b50['median_shares']} |",
            f"| Tỷ lệ kèm ảnh | {t20['has_image_pct']}% | {b50['has_image_pct']}% |",
            "",
        ]
    lines += ["## Playbook Áp Dụng & Đánh Bật Đối Thủ (Clean-Room)", ""]
    for step in res["counter_positioning_playbook"]:
        lines.append(f"- {step}")
    lines.append("")
    return "\n".join(lines)
