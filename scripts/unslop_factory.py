#!/usr/bin/env python3
"""
unslop_factory.py — Nối unslop-text với content-factory: nhận nguyên liệu (`build_brief`), trả gói bàn giao (`build_pack`).

Hàm thuần, không gọi model, không mạng, không ghi tệp. Hợp đồng: docs/factory-contract.md, mục "Đường viết".
Lỗi request ném ValueError và chỉ nêu tên khóa, không lặp lại giá trị (có thể là dữ kiện không được công khai).
"""
from __future__ import annotations

import hashlib
import itertools
import re
import unicodedata
from decimal import Decimal
from typing import Any

import unslop_core as core
import unslop_human_voice as human_voice
import unslop_research as research
import unslop_voice as voice_mod

REQUEST_SCHEMA = "unslop.factory_request.v1"
CHANNELS = ("post", "caption", "script")
DIALECTS = ("south", "north", "central", "neutral")
_TEXT_FIELDS = ("topic", "audience", "reader_mind", "own_view", "insight", "doubt", "knowledge", "vision", "goal", "cta")
_BRIEF_FIELDS = ("channel", "facts", "length_words", *_TEXT_FIELDS)
_LIST_MARKER_RE = re.compile(r"(?m)^[ \t]*(\d{1,2})([.)])(?=\s)")
_MULTIPLIERS = {"nghìn": 10**3, "ngàn": 10**3, "k": 10**3, "triệu": 10**6, "tr": 10**6, "tỷ": 10**9, "tỉ": 10**9}
_MULT = rf"(?:{'|'.join(sorted(_MULTIPLIERS, key=len, reverse=True))})(?![^\W\d_])"
_PERCENT = r"(?:%|％|phần[^\S\n]+trăm(?![^\W\d_]))"
_GAP = r"[^\S\n]*"
# số, hệ số nhân, phần lẻ viết tắt ("1tr2"), phần trăm
_QUANTITY_RE = re.compile(
    rf"(\d+(?:[.,]\d+)*)(?:{_GAP}({_MULT})(?:{_GAP}(\d{{1,3}})(?![.,]?\d)(?!{_GAP}(?:{_PERCENT}|{_MULT})))?)?"
    rf"(?:{_GAP}({_PERCENT}))?"
)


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


def _fold(text: str) -> str:
    """NFC, không phân biệt hoa thường, bỏ ký tự định dạng vô hình (nhóm Cf)."""
    folded = unicodedata.normalize("NFC", unicodedata.normalize("NFC", text).casefold())
    return "".join(c for c in folded if unicodedata.category(c) != "Cf")


def _words(text: str) -> str:
    """Chỉ giữ chuỗi từ (chữ/số), có dấu cách hai đầu để so khớp trọn từ. Rỗng nếu không có từ nào."""
    tokens = re.findall(r"[^\W_]+", _fold(text))
    return f" {' '.join(tokens)} " if tokens else ""


def _contains(text: str, values: list[str]) -> bool:
    body = _words(text)
    return any(w and w in body for w in map(_words, values))


def _numerals(num: str) -> list[Decimal]:
    """'.'/',' trước nhóm đúng 3 chữ số là hàng nghìn, còn lại là thập phân; viết lạ thì xét từng nhóm."""
    groups, seps = re.split(r"[.,]", num), re.findall(r"[.,]", num)
    if not seps:
        return [Decimal(num)]
    grouped = groups[0].strip("0") != "" and len(groups[0]) <= 3
    if grouped and len(set(seps)) == 1 and all(len(g) == 3 for g in groups[1:]):
        return [Decimal("".join(groups))]
    head = groups[:-1]
    if len(head) == 1 or (
        grouped and len(set(seps[:-1])) == 1 and seps[-1] != seps[0] and all(len(g) == 3 for g in head[1:])
    ):
        return [Decimal(f"{''.join(head)}.{groups[-1]}")]
    return [Decimal(g) for g in groups]


def _quantities(text: str) -> list[tuple[str, Decimal | None, bool, str]]:
    """Mỗi số trong chữ: (loại '' hoặc '%', giá trị, có phải số trần, đoạn gốc). Giá trị None là không hiểu được."""
    out: list[tuple[str, Decimal | None, bool, str]] = []
    for m in _QUANTITY_RE.finditer(_fold(text)):
        num, mult, tail, percent = m.groups()
        *others, value = _numerals(num)
        out.extend(("", v, True, m.group(0)) for v in others)
        final: Decimal | None = value
        if mult:
            factor = Decimal(_MULTIPLIERS[mult])
            final = value * factor
            if tail:
                final = final + Decimal(tail) * factor / 10 ** len(tail) if value == int(value) else None
        out.append(("%" if percent else "", final, not (mult or percent), m.group(0)))
    return out


def _drop_list_markers(text: str) -> str:
    """Chỉ bỏ số đầu dòng khi đúng là danh sách: 1, 2, 3... tăng dần (mục 1 đứng lẻ thì vốn đã được phép)."""
    last: re.Match[str] | None = None
    drop: list[re.Match[str]] = []
    for m in _LIST_MARKER_RE.finditer(text):
        n = int(m.group(1))
        if n == 1 or (last and m.group(2) == last.group(2) and n == int(last.group(1)) + 1):
            last = m
            drop.append(m)
    for m in drop:
        text = text[:m.start(1)] + " " * len(m.group(1)) + text[m.end(1):]
    return text


def _new_numbers(caption: str, brief: dict[str, Any]) -> list[str]:
    """Số viết bằng chữ số trong bài mà phiếu không có."""
    texts = [t for k, v in brief.items() if k not in ("channel", "length_words") for t in (v if k == "facts" else [v])]
    allowed: set[tuple[str, Decimal | None]] = {("", Decimal(n)) for n in (1, 2, 3)}
    for text in texts:
        allowed.update((kind, value) for kind, value, _, _ in _quantities(text))
        allowed.update(
            ("", Decimal(human_voice._NUM_WORDS[t])) for t in _words(text).split() if t in human_voice._NUM_WORDS
        )
    # tổng/hiệu của hai số trần viết bằng chữ số trong cùng một chi tiết (6 bánh, quên 2, còn 4)
    for fact in brief["facts"]:
        plain = [value for _, value, is_plain, _ in _quantities(fact) if is_plain]
        for a, b in itertools.combinations(plain, 2):
            allowed.update({("", a + b), ("", abs(a - b))})
    found = _quantities(_drop_list_markers(caption))
    return list(dict.fromkeys(raw for kind, value, _, raw in found if value is None or (kind, value) not in allowed))


def _check_request_texts(
    used: list[tuple[str, str]], ids: list[tuple[str, str]], private: list[tuple[str, str]]
) -> None:
    """Chữ sẽ đi vào prompt/handoff không được chứa dữ kiện riêng hay khóa bí mật. Lỗi chỉ nêu tên khóa."""
    for key, text in used:
        for private_key, value in private:
            if _contains(text, [value]):
                raise ValueError(f"dữ kiện {private_key} không được công khai nhưng đang nằm trong {key}")
    red3 = next(r["pattern"] for r in core.load_rules()["rules"] if r["id"] == "RED3_SECRET_LEAK")
    for key, text in used + ids:
        if research.SECRET_REDACT_RE.search(text) or re.search(red3, text):
            raise ValueError(f"'{key}' có vẻ chứa khóa bí mật/API token, hãy gỡ ra.")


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
    archetype = _need(combo.get("archetype"), str, "mix.matrix_combo.archetype").strip().upper() or None
    known_archetypes = [a["id"] for a in core.load_archetypes()["archetypes"]]
    if archetype and archetype not in known_archetypes:
        raise ValueError(f"'mix.matrix_combo.archetype' phải là một trong: {', '.join(known_archetypes)}.")

    raw = _need(request.get("brief"), dict, "brief")
    unknown = sorted(set(raw) - set(_BRIEF_FIELDS))
    if unknown:
        raise ValueError(f"'brief' có khóa lạ: {', '.join(unknown)}. Khóa được nhận: {', '.join(_BRIEF_FIELDS)}.")
    channel = human_voice.resolve_channel(raw)
    if channel not in CHANNELS:
        raise ValueError(f"'brief.channel' phải là một trong: {', '.join(CHANNELS)}.")
    texts = {k: _clean(_need(raw.get(k), str, f"brief.{k}")) for k in _TEXT_FIELDS}
    facts = [_clean(f) for f in _strings(raw.get("facts"), "brief.facts")]

    used = [(f"brief.{k}", v) for k, v in texts.items() if v]
    used += [(f"brief.facts[{i}]", f) for i, f in enumerate(facts)]
    if not texts["topic"]:
        used.append(("mix.title", title))
    ids = [(f"mix.{k}", source[k] or "") for k in ("post_key", "icp_id", "pain_id")]
    ids += [(f"mix.fact_ids[{i}]", v) for i, v in enumerate(source["fact_ids"])]

    notes: dict[str, str] = {}
    private: list[tuple[str, str]] = []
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
            used.append((f"{key}.value", value))
            if value and note:
                notes[value] = note
                used.append((f"{key}.scope_note", note))
        else:
            private.append((key, value))
            if fact_id:
                excluded.append(fact_id)
                ids.append((f"{key}.fact_id", fact_id))
    _check_request_texts(used, ids, private)

    brief: dict[str, Any] = {
        "channel": channel,
        "topic": texts.pop("topic") or title,
        "facts": [f for f in dict.fromkeys(facts) if f],
        **{k: v for k, v in texts.items() if v},
    }
    length = raw.get("length_words")
    if length is not None and length != "":
        if isinstance(length, bool) or not str(length).strip().isdecimal() or int(str(length)) <= 0:
            raise ValueError("'brief.length_words' phải là số nguyên dương.")
        brief["length_words"] = int(str(length))

    names = human_voice.load_rules()["prewrite"]["field_names"]
    missing = [
        {"field": p["field"], "label": names[p["field"]], "why": p["why"], "question": p["question"]}
        for p in human_voice.prewrite_problems(brief)
    ]
    return {
        "brief": brief, "missing": missing, "notes": notes, "private": [value for _, value in private],
        "excluded": excluded, "dialect": dialect, "source": source,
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


def build_pack(draft: str, request: dict[str, Any], *, dialect: str = "south") -> dict[str, Any]:
    req = _parse(request, dialect)
    caption = _clean(draft.replace("\r\n", "\n").replace("\r", "\n"))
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

    brief = req["brief"]
    # Số do _new_numbers soi (chặt hơn HV20 và hiểu "50 nghìn" = "50.000"), nên tắt HV20 của cổng ở đường này
    config = {"disable_rules": ["HV_BRIEF_NEW_NUMBER"]}
    genre = human_voice.channels()[brief["channel"]]["genre"]
    findings: dict[tuple[Any, ...], dict[str, Any]] = {}
    human: dict[str, None] = {}
    passed = bool(caption)
    for g in dict.fromkeys((genre, "social")):
        res = core.run_publish_gate(
            caption, genre=g, dialect=req["dialect"], target_archetype=req["archetype"], brief=brief,
            user_config=config,
        )
        passed = passed and res["passed"]
        out["gates"].append({k: res[k] for k in ("genre", "passed", "verdict", "slop_score")})
        human.update(dict.fromkeys(res["needs_human_read"]))
        for f in res["report"]["findings"]:
            findings.setdefault((f["rule_id"], f["line"], f["col"], f["snippet"]), f)

    extra = _new_numbers(caption, brief)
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
    if _contains(caption, req["private"]):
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
        caption, genre=genre, topic=brief["topic"], dialect=req["dialect"], target_archetype=req["archetype"]
    )
    if not bundle["export_ready"]:
        return out
    out.update(ok=True, status="ready")
    out["handoff"] = {
        "mode": "draft",
        "requires_human_approval": True,
        "title": brief["topic"],
        "caption": caption,
        "genre": genre,
        "dialect": req["dialect"],
        "beats": [line.strip() for line in caption.splitlines() if line.strip()][:4],
        "source": req["source"],
        "unslop_v1": bundle,
    }
    return out
