"""Loại bài theo độ dài: cực ngắn, ngắn, dài, cực dài.

Chỉ chạy khi người dùng chọn (`--length`, tham số `length`, hoặc ô `length` trong phiếu); không chọn thì mọi thứ như cũ.
Kịch bản, chữ trên ảnh, bình luận, tin nhắn, email có thể loại và kênh riêng nên không xếp theo bốn loại này.
"""
from __future__ import annotations

import functools
import json
import pathlib
from typing import Any

from unslop_short_form import word_count

PATH = pathlib.Path(__file__).resolve().parent.parent / "rules" / "length_types.json"
IDS: tuple[str, ...] = ("cuc_ngan", "ngan", "dai", "cuc_dai")
CHOICES: tuple[str, ...] = ("auto", *IDS)


@functools.lru_cache(maxsize=1)
def load() -> dict[str, Any]:
    return json.loads(PATH.read_text(encoding="utf-8"))


def classify(words: int) -> str:
    for type_id in IDS[:-1]:
        if words <= load()["types"][type_id]["max_words"]:
            return type_id
    return IDS[-1]


def _range(spec: dict[str, Any]) -> str:
    if spec["max_words"] is None:
        return f"từ {spec['min_words']} chữ"
    return f"{spec['min_words']}–{spec['max_words']} chữ"


def choose(length: str | None, brief: dict[str, Any] | None) -> str | None:
    """Loại dùng để chấm: tham số thắng, không có thì lấy ô `length` của phiếu. Ô trong phiếu luôn được kiểm."""
    if not brief or brief.get("length") in (None, ""):
        return length
    import unslop_human_voice as human_voice

    from_brief = brief_type(brief, human_voice.resolve_channel(brief))
    return length or from_brief


def resolve(text: str, length: str, genre: str, *, regrade: bool = True) -> tuple[str, dict[str, Any]]:
    """(thể loại để chấm, thông tin loại).

    Chỉ `gate` đổi thể loại (`regrade`), và chỉ khi đang là `social`. `judge` chấm cực ngắn theo `micro_social`
    thì trượt nhiều hơn trên bài người thật, nên giữ nguyên.
    """
    if length not in CHOICES:
        raise ValueError(f"length phải là một trong: {', '.join(CHOICES)}.")
    words = word_count(text)
    type_id = classify(words) if length == "auto" else length
    spec = load()["types"][type_id]
    used = spec["genre"] if regrade and genre == "social" else genre
    note = None
    if classify(words) != type_id:
        note = f"Bài {words} chữ, ngoài mốc {_range(spec)} của loại {spec['label'].lower()}."
    return used, {"id": type_id, "label": spec["label"], "words": words, "range": _range(spec), "genre": used, "note": note}


def format_line(info: dict[str, Any]) -> str:
    line = f"Loại bài: {info['label']} ({info['words']} chữ, mốc {info['range']}, chấm theo {info['genre']})"
    return line + (f"\nLƯU Ý: {info['note']}" if info["note"] else "")


def templates_for(type_id: str) -> list[str]:
    """Khuôn đã có trong kho (bài đăng) mà độ dài khuyến nghị nằm giữa mốc của loại này."""
    import unslop_core as core

    return [
        t["id"] for t in core.list_templates()
        if t.get("genre") in {"social", "micro_social"} and classify(sum(t["target_words"]) // 2) == type_id
    ]


def brief_type(brief: dict[str, Any], channel: str) -> str | None:
    """Ô `length` của phiếu, đã kiểm hợp với kênh. None khi phiếu không chọn."""
    raw = brief.get("length")
    if raw is None or raw == "":
        return None
    allowed = load()["channels"].get(channel)
    if allowed is None:
        raise ValueError(f"Kênh '{channel}' có mốc độ dài riêng, không dùng ô length.")
    if not isinstance(raw, str) or raw not in allowed:
        raise ValueError(f"brief['length'] của kênh '{channel}' phải là một trong: {', '.join(allowed)}.")
    target = str(brief.get("length_words") or "").strip()
    if target.isdigit() and int(target) > 0 and classify(int(target)) != raw:
        raise ValueError(f"brief['length_words']={target} không nằm trong mốc {_range(load()['types'][raw])} của length='{raw}'.")
    return raw


def prompt_lines(type_id: str) -> list[str]:
    spec = load()["types"][type_id]
    shape = spec["shape"]
    lines = [
        "",
        f"## LOẠI BÀI: {spec['label'].upper()} ({_range(spec)})",
        f"- {spec['guide']}",
        "- Mốc chữ ở phần này thay cho mốc chữ ghi ở định dạng và kênh.",
        f"- Người thật viết loại này (trung vị, để tham khảo, đừng ép cho đúng): khoảng {shape['words']} chữ, "
        f"{shape['paragraphs']} đoạn, câu {shape['words_per_sentence']} chữ, dòng đầu {shape['first_line_words']} chữ.",
    ]
    ids = templates_for(type_id)
    if ids:
        lines.append(f"- Khuôn trong kho hợp cỡ này (unslop template show <mã>): {', '.join(ids)}.")
    return lines
