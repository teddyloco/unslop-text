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
from typing import Any, NamedTuple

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
_SCALES = {
    "chục": 10, "mươi": 10, "tá": 12, "trăm": 100, "nghìn": 10**3, "ngàn": 10**3, "k": 10**3, "vạn": 10**4,
    "triệu": 10**6, "tr": 10**6, "trđ": 10**6, "củ": 10**6, "tỷ": 10**9, "tỉ": 10**9,
}  # "b" (tỷ) và "M" (triệu) chỉ tính khi viết liền số, xử lý trong _read
_CURRENCY = ("$", "usd", "đô", "tỏi")
_HALF = ("rưỡi", "rưởi")
_TAILS = ("tư", "mốt", "lăm")  # chỉ đứng sau một số khác: "triệu tư", "hai mươi mốt"
_TOKEN_RE = re.compile(r"\d+(?:[.,]\d+)*|[^\W\d_]+|\n|\S")
# phần nằm giữa hai số của một khoảng "2-3 triệu"
_RANGE_RE = re.compile(r"\s*(?:[-–—~]|(?:cho\s+)?(?:đến|tới)|hoặc|hay|lên|xuống)\s*")
# nối lỏng ("2, 3 triệu", "2 và gần 3 triệu"): mọi ký hiệu không ngắt câu, hoặc các từ này
_LOOSE_RE = re.compile(
    r"(?:[^\w.;:!?()\n]|\.{2,}(?!\.)|(?:cho|đến|tới|hoặc|hay|lên|xuống|và|với|còn|rồi|thành|gần|hơn|khoảng|chừng|tầm"
    r"|hoặc là|hay là|có khi|thậm chí|tối đa|tối thiểu)\b)*"
)


class _Qty(NamedTuple):
    kind: str  # "" là số, "%" là phần trăm, "$" là ngoại tệ, "word" là số viết bằng chữ không kèm đơn vị (chỉ ở phiếu)
    value: Decimal | None  # đã nhân đơn vị; None là không hiểu được
    raw: str
    start: int
    end: int
    factor: int = 1
    word: str = ""  # từ đứng ngay sau
    strict: bool = False  # không được miễn dù là 1, 2, 3
    bare: Decimal | None = None  # vế trái của khoảng: con số lúc chưa mượn đơn vị của vế phải
    loose: bool = False  # vế trái của khoảng nối lỏng

    @property
    def plain(self) -> bool:
        return self.kind == "" and self.factor == 1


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


def _read(text: str, *, words: bool = False) -> list[_Qty]:
    """Đọc các số lượng trong chữ; bản nháp và phiếu dùng chung. words=True (phiếu) đọc thêm số viết bằng chữ."""
    visible = "".join(c for c in unicodedata.normalize("NFC", text) if unicodedata.category(c) != "Cf")
    visible = re.sub(r"[*_`]", " ", visible)  # "**3** triệu"
    # "3M" viết liền, M hoa là triệu; "3m" là mét
    folded = _fold(re.sub(r"(?<=\d)M(?![^\W\d_])", "triệu", visible))
    tokens = list(_TOKEN_RE.finditer(folded))
    names = human_voice._NUM_WORDS

    def at(i: int) -> str:
        return tokens[i][0] if 0 <= i < len(tokens) else ""

    def attached(i: int) -> bool:
        return 0 < i < len(tokens) and tokens[i].start() == tokens[i - 1].end()

    out: list[_Qty] = []
    end = 0  # vị trí token ngay sau số lượng gần nhất
    open_unit = 0  # đơn vị của số lượng gần nhất nếu còn nối tiếp được: "1 triệu" rồi "500 nghìn"
    for i, match in enumerate(tokens):
        token = match[0]
        spelled = words and token in names
        if i < end or not (spelled or token[0].isdecimal()):
            continue
        *others, base = [Decimal(names[token])] if spelled else _numerals(token)
        j, factor, unit = i + 1, 1, 0
        while j <= i + 4 and (at(j) in _SCALES or (at(j) == "b" and j == i + 1 and attached(j) and not spelled)):
            unit = _SCALES.get(at(j), 10**9)
            factor, j = factor * unit, j + 1
        value: Decimal | None = base * factor
        whole = unit and base == int(base)
        tail = names.get(at(j), at(j))
        if unit and at(j) in _HALF:
            value, j, whole = value + Decimal(unit) / 2, j + 1, False
        elif unit and tail.isdecimal() and len(tail) <= 3 and at(j + 1) not in _SCALES and (
            # viết tắt "1tr2"; viết rời "1 triệu 2" chỉ tính khi sau đó không còn gì để đếm
            attached(j) or at(j + 1) in ("", "\n") or not (at(j + 1)[0].isalnum() or at(j + 1) in "%％")
        ):
            value = value + Decimal(tail) * unit / 10 ** len(tail) if whole else None
            j, whole = j + 1, False
        after, before = at(j), at(i - 1)
        if spelled:
            # số ghép bằng chữ ("hai mươi lăm", "ba trăm năm mươi nghìn") không được cho phép riêng một phần
            if after in names or after in _TAILS or after in ("linh", "lẻ") or before in names or (
                before in _SCALES and (unit or _SCALES[before] < 1000)
            ):
                continue
            if not unit:
                if token != "tư" and before not in ("thứ", "tháng"):
                    out.append(_Qty("word", base, token, match.start(), match.end(), word=after))
                continue
        elif unit and (after in _TAILS or after in names and (at(j + 1) in _SCALES or at(j + 1) in _TAILS)):
            value, whole = None, False  # "5 triệu hai trăm nghìn"
        kind, start = "", match.start()
        if after in ("%", "％"):
            kind, j = "%", j + 1
        elif (after, at(j + 1)) == ("phần", "trăm"):
            kind, j = "%", j + 2
        elif after in _CURRENCY:
            kind, j = "$", j + 1
        elif before == "$" and i > end and attached(i):
            kind, start = "$", tokens[i - 1].start()
        stop = tokens[j - 1].end()
        after = at(j) if at(j).isalpha() else ""
        if open_unit and i == end and unit >= 1000 and kind != "%" and value is not None and value < open_unit:
            first = out[-1]
            out[-1] = first._replace(
                kind=kind, value=first.value + value, raw=folded[first.start:stop], end=stop, word=after)
        else:
            out.extend(_Qty("", v, str(v), start, stop) for v in others)
            out.append(_Qty(kind, value, folded[start:stop], start, stop, factor, after, not unit and after in _HALF))
        end, open_unit = j, unit if whole and not kind else 0
    return _link(out, folded)


def _link(out: list[_Qty], text: str) -> list[_Qty]:
    """Xét từng cặp số đứng cạnh nhau, từ phải sang trái: "2-3 triệu" là 2 triệu và 3 triệu, không phải số 2 trần."""
    for n in range(len(out) - 2, -1, -1):
        left, right = out[n], out[n + 1]
        if "word" in (left.kind, right.kind):
            continue
        gap = text[left.end:right.start]
        near = _RANGE_RE.fullmatch(gap)
        if left.plain and right.plain:
            if gap.strip() in ("/", ":"):  # "2/3 số khách", "tỷ lệ 1:3"
                out[n], out[n + 1] = left._replace(strict=True), right._replace(strict=True)
        elif left.plain:
            # "Năm 2024, 3 triệu": nối lỏng mà vế trái lớn hơn thì không phải khoảng
            if near or _LOOSE_RE.fullmatch(gap) and (
                right.value is None or left.value <= max(right.value / right.factor, 3)
            ):
                out[n] = left._replace(
                    kind=right.kind, value=left.value * right.factor, factor=right.factor,
                    bare=left.value, loose=not near)
        elif right.plain and (near and not right.word or gap.isspace() and "\n" not in gap):
            out[n + 1] = right._replace(strict=True)  # "từ 1 triệu lên 3.", "1 triệu 2 mỗi tháng"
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
    allowed: set[tuple[str, Decimal | None]] = set()
    loose: set[tuple[str, Decimal | None]] = set()  # "Thứ 2, 5 triệu" cho chép lại y vậy, không cho "2 triệu"
    spelled: set[tuple[Decimal | None, str]] = set()  # "sáu bánh" chỉ cho phép "6 bánh"
    for q in (q for text in texts for q in _read(text, words=True)):
        if q.kind == "word":
            spelled.add((q.value, q.word))
            continue
        (loose if q.loose else allowed).add((q.kind, q.value))
        if q.bare is not None:
            allowed.add(("", q.bare))
    # tổng/hiệu của hai số trần viết bằng chữ số trong cùng một chi tiết (6 bánh, quên 2, còn 4)
    for fact in brief["facts"]:
        numbers = _read(fact)
        if len(numbers) > 20:
            continue
        for a, b in itertools.combinations([q.value for q in numbers if q.plain], 2):
            allowed.update({("", a + b), ("", abs(a - b))})

    def known(q: _Qty) -> bool:
        if q.value is None:
            return False
        if (q.kind, q.value) in allowed or q.bare is not None and (q.kind, q.value) in loose:
            return True
        # vế trái của khoảng trong bài đã mang đơn vị nên không còn là số trần: không được miễn, không so theo số trần
        return q.plain and (q.value in (1, 2, 3) and not q.strict or bool(q.word) and (q.value, q.word) in spelled)

    return list(dict.fromkeys(q.raw for q in _read(_drop_list_markers(caption)) if not known(q)))


def _check_request_texts(
    used: list[tuple[str, str]], ids: list[tuple[str, str]], private: list[tuple[str, str]]
) -> None:
    """Chữ sẽ đi vào prompt/handoff không được chứa dữ kiện riêng hay khóa bí mật. Lỗi chỉ nêu tên khóa."""
    for key, text in used + ids:
        for private_key, value in private:
            if _contains(text, [value]):
                raise ValueError(f"dữ kiện {private_key} không được công khai nhưng đang nằm trong {key}")
    red3 = next(r["pattern"] for r in core.load_rules()["rules"] if r["id"] == "RED3_SECRET_LEAK")
    for key, text in used + ids:
        visible = "".join(c for c in text if unicodedata.category(c) != "Cf")
        if any(research.SECRET_REDACT_RE.search(t) or re.search(red3, t) for t in (text, visible)):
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
        "advisories": [],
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
    advisories: list[dict[str, Any]] = []
    passed = bool(caption)
    for g in dict.fromkeys((genre, "social")):
        res = core.run_publish_gate(
            caption, genre=g, dialect=req["dialect"], target_archetype=req["archetype"], brief=brief,
            user_config=config,
        )
        passed = passed and res["passed"]
        out["gates"].append({k: res[k] for k in ("genre", "passed", "verdict", "slop_score")})
        human.update(dict.fromkeys(res["needs_human_read"]))
        advisories += [a for a in res["advisories"] if a not in advisories]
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
    out["advisories"] = advisories  # gán sau nhánh dữ kiện riêng: snippet có thể trích đúng dữ kiện đó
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
