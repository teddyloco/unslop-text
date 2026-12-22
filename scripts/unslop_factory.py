#!/usr/bin/env python3
"""
unslop_factory.py — Nối unslop-text với content-factory: nhận nguyên liệu (`build_brief`), trả gói bàn giao (`build_pack`).

Hàm thuần, không gọi model, không mạng, không ghi tệp. Hợp đồng: docs/factory-contract.md, mục "Đường viết".
Lỗi request ném ValueError và chỉ nêu tên khóa, không lặp lại giá trị (có thể là dữ kiện không được công khai).
"""
from __future__ import annotations

import hashlib
import re
import unicodedata
from typing import Any

import unslop_core as core
import unslop_human_voice as human_voice
import unslop_voice as voice_mod

REQUEST_SCHEMA = "unslop.factory_request.v1"
CHANNELS = ("post", "caption", "script")
DIALECTS = ("south", "north", "central", "neutral")
_TEXT_FIELDS = ("topic", "audience", "reader_mind", "own_view", "insight", "doubt", "knowledge", "vision", "goal", "cta")
_BRIEF_FIELDS = ("channel", "facts", "length_words", *_TEXT_FIELDS)
_LIST_MARKER_RE = re.compile(r"(?m)^[ \t]*\d{1,2}[.)][ \t]+")
_DIGITS_RE = re.compile(r"\d+(?:[.,]\d+)*")


def _need(value: Any, kind: type, key: str) -> Any:
    """None là không có; sai kiểu thì báo đúng tên khóa."""
    if value is None:
        return kind()
    if not isinstance(value, kind):
        names = {str: "chuỗi", list: "danh sách", dict: "đối tượng JSON", bool: "true/false"}
        raise ValueError(f"'{key}' phải là {names[kind]}.")
    return value


def _strings(value: Any, key: str) -> list[str]:
    items = _need(value, list, key)
    if not all(isinstance(x, str) for x in items):
        raise ValueError(f"'{key}' phải là danh sách chuỗi.")
    return items


def _clean(text: str) -> str:
    return unicodedata.normalize("NFC", text).strip()


def _parse(request: Any, dialect: str) -> dict[str, Any]:
    if not isinstance(request, dict):
        raise ValueError("request phải là đối tượng JSON.")
    if request.get("schema") != REQUEST_SCHEMA:
        raise ValueError(f"'schema' phải đúng là '{REQUEST_SCHEMA}'.")
    dialect = _need(request.get("dialect"), str, "dialect") or dialect
    if dialect not in DIALECTS:
        raise ValueError(f"'dialect' phải là một trong: {', '.join(DIALECTS)}.")

    mix = _need(request.get("mix"), dict, "mix")
    title = _clean(_need(mix.get("title"), str, "mix.title"))
    source = {k: _need(mix.get(k), str, f"mix.{k}") or None for k in ("post_key", "icp_id", "pain_id")}
    source["fact_ids"] = _strings(mix.get("fact_ids"), "mix.fact_ids")
    combo = _need(mix.get("matrix_combo"), dict, "mix.matrix_combo")
    archetype = _need(combo.get("archetype"), str, "mix.matrix_combo.archetype") or None

    raw = _need(request.get("brief"), dict, "brief")
    unknown = sorted(set(raw) - set(_BRIEF_FIELDS))
    if unknown:
        raise ValueError(f"'brief' có khóa lạ: {', '.join(unknown)}. Khóa được nhận: {', '.join(_BRIEF_FIELDS)}.")
    channel = human_voice.resolve_channel(raw)
    if channel not in CHANNELS:
        raise ValueError(f"'brief.channel' phải là một trong: {', '.join(CHANNELS)}.")
    texts = {k: _clean(_need(raw.get(k), str, f"brief.{k}")) for k in _TEXT_FIELDS}
    facts = [_clean(f) for f in _strings(raw.get("facts"), "brief.facts")]

    notes: dict[str, str] = {}
    private: list[str] = []
    excluded: list[str] = []
    for i, item in enumerate(_need(mix.get("allowed_facts"), list, "mix.allowed_facts")):
        key = f"mix.allowed_facts[{i}]"
        if not isinstance(item, dict):
            raise ValueError(f"'{key}' phải là đối tượng JSON.")
        fact_id = _need(item.get("fact_id"), str, f"{key}.fact_id")
        value = _clean(_need(item.get("value"), str, f"{key}.value"))
        note = _clean(_need(item.get("scope_note"), str, f"{key}.scope_note"))
        if _need(item.get("public_allowed"), bool, f"{key}.public_allowed"):
            facts.append(value)
            if value and note:
                notes[value] = note
        else:
            private.append(value)
            if fact_id:
                excluded.append(fact_id)

    brief: dict[str, Any] = {
        "channel": channel,
        "topic": texts.pop("topic") or title,
        "facts": [f for f in dict.fromkeys(facts) if f],
        **{k: v for k, v in texts.items() if v},
    }
    length = raw.get("length_words")
    if length is not None and length != "":
        if isinstance(length, bool) or not str(length).strip().isdigit() or int(str(length)) <= 0:
            raise ValueError("'brief.length_words' phải là số nguyên dương.")
        brief["length_words"] = int(str(length))

    names = human_voice.load_rules()["prewrite"]["field_names"]
    missing = [
        {"field": p["field"], "label": names[p["field"]], "why": p["why"], "question": p["question"]}
        for p in human_voice.prewrite_problems(brief)
    ]
    return {
        "brief": brief, "missing": missing, "notes": notes, "private": [p for p in private if p],
        "excluded": excluded, "dialect": dialect, "title": title or brief["topic"], "source": source,
        "archetype": archetype,
    }


def build_brief(request: dict[str, Any], *, voice: str | None = None) -> dict[str, Any]:
    req = _parse(request, "south")
    prompt = None
    if not req["missing"]:
        prompt = voice_mod.build_write_prompt(req["brief"], voice, None)
        if req["notes"]:
            prompt += "\n\n## PHẠM VI DÙNG SỐ LIỆU\n" + "\n".join(f"- {v}: {n}" for v, n in req["notes"].items())
    ok = not req["missing"]
    return {
        "schema": "unslop.factory_brief.v1",
        "ok": ok,
        "status": "ready" if ok else "needs_input",
        "missing": req["missing"],
        "brief": req["brief"],
        "prompt": prompt,
        "excluded_fact_ids": req["excluded"],
    }


def _finding(rule_id: str, code: str, label: str, snippet: str, suggestion: str) -> dict[str, Any]:
    return {
        "rule_id": rule_id, "code": code, "dimension": "discourse", "severity": "error", "weight": 8,
        "label": label, "snippet": snippet, "line": 1, "col": 1, "suggestion": suggestion, "blocks_publish": True,
    }


def _leaks(caption: str, private: list[str], brief: dict[str, Any]) -> bool:
    """Bản nháp chép nguyên văn một dữ kiện không được công khai (mà người viết không tự ghi vào phiếu)."""
    def flat(text: str) -> str:
        return " ".join(unicodedata.normalize("NFC", text).casefold().split())

    body = flat(caption)
    own = flat(" ".join([*brief["facts"], *(str(v) for k, v in brief.items() if k != "facts")]))
    return any(
        re.search(rf"(?<!\w){re.escape(flat(value))}(?!\w)", body) and flat(value) not in own for value in private
    )


def build_pack(draft: str, request: dict[str, Any], *, dialect: str = "south") -> dict[str, Any]:
    req = _parse(request, dialect)
    caption = _clean(draft)
    out: dict[str, Any] = {
        "schema": "unslop.factory_output.v1",
        "ok": False,
        "status": "needs_input" if req["missing"] else "needs_revision",
        "missing": req["missing"],
        "gates": [],
        "violations": [],
        "red_zones": [],
        "needs_human_read": [],
        "content_sha256": hashlib.sha256(caption.encode("utf-8")).hexdigest(),
        "handoff": None,
    }
    if req["missing"]:
        return out

    from unslop_cli import _extract_red_zones  # nạp muộn: unslop_cli nạp module này

    # length_words là độ dài mong muốn, không phải số được phép viết vào bài
    brief = {k: v for k, v in req["brief"].items() if k != "length_words"}
    genre = human_voice.channels()[brief["channel"]]["genre"]
    findings: dict[tuple[Any, ...], dict[str, Any]] = {}
    human: dict[str, None] = {}
    passed = bool(caption)
    for g in dict.fromkeys((genre, "social")):
        res = core.run_publish_gate(
            caption, genre=g, dialect=req["dialect"], target_archetype=req["archetype"], brief=brief
        )
        passed = passed and res["passed"]
        out["gates"].append({k: res[k] for k in ("genre", "passed", "verdict", "slop_score")})
        human.update(dict.fromkeys(res["needs_human_read"]))
        for f in res["report"]["findings"]:
            findings.setdefault((f["rule_id"], f["line"], f["col"], f["snippet"]), f)

    # Cổng chỉ soi số đi kèm đơn vị; ở đường này số trần không có trong phiếu cũng chặn
    if not any(f["rule_id"] == "HV_BRIEF_NEW_NUMBER" for f in findings.values()):
        known = human_voice.known_numbers(brief) | {"1", "2", "3"}
        extra = [
            n for n in dict.fromkeys(_DIGITS_RE.findall(_LIST_MARKER_RE.sub("", caption)))
            if (re.sub(r"[.,]", "", n).lstrip("0") or "0") not in known | {"0"}
        ]
        if extra:
            passed = False
            nums = ", ".join(extra[:5])
            findings[("HV_BRIEF_NEW_NUMBER",)] = _finding(
                "HV_BRIEF_NEW_NUMBER", "HV20", f"Bài có số không nằm trong phiếu: {nums}", nums,
                "Bỏ số đó, hoặc hỏi lại người đứng tên bài. Đúng thì ghi vào phiếu trước rồi mới viết.",
            )

    out["violations"] = list(findings.values())
    out["red_zones"] = _extract_red_zones(out["violations"])
    out["needs_human_read"] = list(human)
    if _leaks(caption, req["private"], brief):
        # không trả lại đoạn trích nào để dữ kiện riêng không lọt ra qua phần báo lỗi
        out["violations"] = [_finding(
            "FACTORY_PRIVATE_FACT", "FAC1", "Bài chép một dữ kiện không được công khai (public_allowed khác true).",
            "", "Bỏ dữ kiện đó khỏi bài.",
        )]
        out["red_zones"] = []
        return out
    if not passed:
        return out

    bundle = core.export_content_bundle(
        caption, genre=genre, topic=req["title"], dialect=req["dialect"], target_archetype=req["archetype"]
    )
    if not bundle["export_ready"]:
        return out
    out.update(ok=True, status="ready")
    out["handoff"] = {
        "mode": "draft",
        "requires_human_approval": True,
        "title": req["title"],
        "caption": caption,
        "genre": genre,
        "dialect": req["dialect"],
        "beats": [line.strip() for line in caption.splitlines() if line.strip()][:4],
        "source": req["source"],
        "unslop_v1": bundle,
    }
    return out
