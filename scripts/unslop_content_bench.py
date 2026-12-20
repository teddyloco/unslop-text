#!/usr/bin/env python3
"""
unslop_content_bench.py — Bộ Benchmark định lượng Micro-Content Craft (6 Tầng × 10 Thể Loại)
cho unslop-text (AgentSea · Apache-2.0 · zero external dependencies).

Đo lường thực tế trên 6 tầng nội dung vi mô:
  1. Tầng 1 — Từng chữ & Từng câu (word_sentence)
  2. Tầng 2 — Từng Hook (hook)
  3. Tầng 3 — Từng Bait & CTA (bait_cta)
  4. Tầng 4 — Từng Bố cục (layout)
  5. Tầng 5 — Từng Format phủ đủ 10 thể loại (format)
  6. Tầng 6 — Edge-case & Chống phạt nhầm (anti_fp)

Dùng:
  python3 scripts/unslop_content_bench.py
  python3 scripts/unslop_content_bench.py --json
  python3 scripts/unslop_content_bench.py --write-md benchmarks/BENCHMARK-REPORT.md
  python3 scripts/unslop_content_bench.py --markdown benchmarks/BENCHMARK-REPORT.md
"""
from __future__ import annotations

import argparse
import json
import math
import pathlib
import platform
import statistics
import sys
import time
from typing import Any

SCRIPT_DIR = pathlib.Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import unslop_core as core  # noqa: E402
import unslop_judge as judge_mod  # noqa: E402
import unslop_voice as voice  # noqa: E402

ROOT = core.ROOT
DEFAULT_CORPUS_PATH = ROOT / "benchmarks" / "content_craft_corpus.json"
DEFAULT_SLOP_THRESHOLD = 6

GENRE_ORDER: tuple[str, ...] = (
    "micro_social",
    "social",
    "visual_text",
    "script",
    "sales",
    "technical",
    "academic",
    "administrative",
    "english",
    "general",
)

TIER_LABELS_FALLBACK: dict[str, str] = {
    "word_sentence": "Tầng 1 — Từng chữ & Từng câu",
    "hook": "Tầng 2 — Từng Hook",
    "bait_cta": "Tầng 3 — Từng Bait & CTA",
    "layout": "Tầng 4 — Từng Bố cục",
    "format": "Tầng 5 — Từng Format (10 thể loại)",
    "anti_fp": "Tầng 6 — Edge-case & Chống phạt nhầm",
}


def load_corpus(path: pathlib.Path | None = None) -> dict[str, Any]:
    corpus_path = path or DEFAULT_CORPUS_PATH
    data = json.loads(corpus_path.read_text(encoding="utf-8"))
    if not isinstance(data.get("cases"), list) or not data["cases"]:
        raise ValueError(f"Corpus rỗng hoặc sai cấu trúc: {corpus_path}")
    return data


def _percentile(sorted_vals: list[float], pct: float) -> float:
    if not sorted_vals:
        return 0.0
    if len(sorted_vals) == 1:
        return sorted_vals[0]
    rank = max(1, math.ceil((pct / 100.0) * len(sorted_vals)))
    return sorted_vals[min(len(sorted_vals) - 1, rank - 1)]


def _check_contract(
    case: dict[str, Any],
    report: dict[str, Any],
    voice_fmt: str,
) -> tuple[bool, list[str]]:
    exp = case.get("expected") or {}
    failures: list[str] = []
    found_ids = {f["rule_id"] for f in report["findings"]}
    metrics = report["metrics"]

    any_rules = exp.get("expect_any_rules")
    if any_rules:
        if not any(rid in found_ids for rid in any_rules):
            failures.append(f"thiếu ít nhất 1 luật trong {any_rules} (bắt được: {sorted(found_ids)})")

    all_rules = exp.get("expect_all_rules")
    if all_rules:
        missing = [rid for rid in all_rules if rid not in found_ids]
        if missing:
            failures.append(f"thiếu luật bắt buộc {missing}")

    forbid_rules = exp.get("forbid_rules")
    if forbid_rules:
        violated = [rid for rid in forbid_rules if rid in found_ids]
        if violated:
            failures.append(f"bắt oan luật cấm {violated}")

    if "expect_hard_errors" in exp:
        if report["hard_errors"] != int(exp["expect_hard_errors"]):
            failures.append(f"hard_errors={report['hard_errors']} != {exp['expect_hard_errors']}")

    if "expect_hard_errors_min" in exp:
        if report["hard_errors"] < int(exp["expect_hard_errors_min"]):
            failures.append(f"hard_errors={report['hard_errors']} < {exp['expect_hard_errors_min']}")

    anchor_cnt = int(metrics.get("anchor_count", 0))
    if "expect_anchor_count" in exp and anchor_cnt != int(exp["expect_anchor_count"]):
        failures.append(f"anchor_count={anchor_cnt} != {exp['expect_anchor_count']}")
    if "min_anchor_count" in exp and anchor_cnt < int(exp["min_anchor_count"]):
        failures.append(f"anchor_count={anchor_cnt} < {exp['min_anchor_count']}")
    if "max_anchor_count" in exp and anchor_cnt > int(exp["max_anchor_count"]):
        failures.append(f"anchor_count={anchor_cnt} > {exp['max_anchor_count']}")

    if "expect_voice_format" in exp and voice_fmt != exp["expect_voice_format"]:
        failures.append(f"voice_format={voice_fmt!r} != {exp['expect_voice_format']!r}")

    spoken = float(metrics.get("estimated_spoken_seconds", 0.0))
    if "expect_spoken_seconds_min" in exp and spoken < float(exp["expect_spoken_seconds_min"]):
        failures.append(f"estimated_spoken_seconds={spoken} < {exp['expect_spoken_seconds_min']}")
    if "expect_spoken_seconds_max" in exp and spoken > float(exp["expect_spoken_seconds_max"]):
        failures.append(f"estimated_spoken_seconds={spoken} > {exp['expect_spoken_seconds_max']}")

    return len(failures) == 0, failures


def _aggregate_group(items: list[dict[str, Any]], *, name: str = "") -> dict[str, Any]:
    tp = fp = tn = fn = 0
    golden_slop: list[int] = []
    adv_slop: list[int] = []
    golden_hum: list[int] = []
    adv_hum: list[int] = []
    golden_ad: list[float] = []
    adv_ad: list[float] = []
    golden_craft: list[float] = []
    adv_craft: list[float] = []
    contract_ok_n = 0

    for it in items:
        outcome = it["outcome"]
        if outcome == "TP":
            tp += 1
        elif outcome == "FP":
            fp += 1
        elif outcome == "TN":
            tn += 1
        else:
            fn += 1

        if it["label"] == "golden":
            golden_slop.append(it["slop_score"])
            golden_hum.append(it["humanity_score"])
            golden_ad.append(it["anchor_density"])
            golden_craft.append(float(it.get("craft_score", 100.0)))
        else:
            adv_slop.append(it["slop_score"])
            adv_hum.append(it["humanity_score"])
            adv_ad.append(it["anchor_density"])
            adv_craft.append(float(it.get("craft_score", 0.0)))

        if it["contract_ok"]:
            contract_ok_n += 1

    total = len(items)
    acc = (tp + tn) / max(1, total)
    prec = tp / max(1, tp + fp) if (tp + fp) > 0 else 1.0
    rec = tp / max(1, tp + fn) if (tp + fn) > 0 else 1.0
    f1 = (2.0 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0
    fpr = fp / max(1, fp + tn)

    mean_slop_g = round(statistics.mean(golden_slop), 2) if golden_slop else 0.0
    mean_slop_a = round(statistics.mean(adv_slop), 2) if adv_slop else 0.0
    mean_hum_g = round(statistics.mean(golden_hum), 2) if golden_hum else 0.0
    mean_hum_a = round(statistics.mean(adv_hum), 2) if adv_hum else 0.0
    mean_ad_g = round(statistics.mean(golden_ad), 2) if golden_ad else 0.0
    mean_ad_a = round(statistics.mean(adv_ad), 2) if adv_ad else 0.0
    mean_craft_g = round(statistics.mean(golden_craft), 2) if golden_craft else 0.0
    mean_craft_a = round(statistics.mean(adv_craft), 2) if adv_craft else 0.0
    sep = round(mean_slop_a - mean_slop_g, 2) if (golden_slop and adv_slop) else 0.0
    craft_sep = round(mean_craft_g - mean_craft_a, 2) if (golden_craft and adv_craft) else 0.0

    return {
        "name": name,
        "total": total,
        "golden_count": len(golden_slop),
        "adversarial_count": len(adv_slop),
        "tp": tp,
        "fp": fp,
        "tn": tn,
        "fn": fn,
        "accuracy": round(acc, 4),
        "precision": round(prec, 4),
        "recall": round(rec, 4),
        "f1": round(f1, 4),
        "fpr": round(fpr, 4),
        "mean_slop_golden": mean_slop_g,
        "mean_slop_adversarial": mean_slop_a,
        "mean_humanity_golden": mean_hum_g,
        "mean_humanity_adversarial": mean_hum_a,
        "mean_anchor_density_golden": mean_ad_g,
        "mean_anchor_density_adversarial": mean_ad_a,
        "mean_craft_golden": mean_craft_g,
        "mean_craft_adversarial": mean_craft_a,
        "craft_separation_margin": craft_sep,
        "separation_margin": sep,
        "contract_passed": contract_ok_n,
        "contract_rate": round(contract_ok_n / max(1, total), 4),
    }


def run_content_benchmark(
    corpus_path: pathlib.Path | None = None,
    *,
    slop_threshold: int = DEFAULT_SLOP_THRESHOLD,
    latency_rounds: int = 5,
) -> dict[str, Any]:
    """Chạy toàn bộ Micro-Content Benchmark Suite và trả về báo cáo định lượng đầy đủ."""
    cpath = corpus_path or DEFAULT_CORPUS_PATH
    corpus = load_corpus(cpath)
    cases: list[dict[str, Any]] = corpus["cases"]
    tier_meta = {t["id"]: t["name"] for t in corpus.get("tiers", [])}
    rules = core.load_rules()

    # 1. Warmup để rule plan & compiled regex ổn định trước khi bấm giờ
    for c in cases:
        core.analyze_text(
            c["text"],
            label=c["id"],
            genre=c["genre"],
            dialect=c.get("dialect"),
            rules_data=rules,
            include_custom_tells=False,
        )

    # 2. Chấm điểm & kiểm chứng hợp đồng từng ca (1 lượt chuẩn)
    item_results: list[dict[str, Any]] = []
    for c in cases:
        rep = core.analyze_text(
            c["text"],
            label=c["id"],
            genre=c["genre"],
            dialect=c.get("dialect"),
            rules_data=rules,
            include_custom_tells=False,
        )
        vfmt = voice.classify_format(c["text"])
        label = c["label"]
        if label not in {"golden", "adversarial"}:
            raise ValueError(f"Nhãn label không hợp lệ ở {c['id']}: {label!r}")

        predicted_slop = (rep["slop_score"] >= slop_threshold) or (rep["hard_errors"] > 0)
        if label == "adversarial":
            outcome = "TP" if predicted_slop else "FN"
        else:
            outcome = "FP" if predicted_slop else "TN"

        contract_ok, contract_failures = _check_contract(c, rep, vfmt)
        craft_res = judge_mod.analyze_craft_axes(
            c["text"],
            genre=c["genre"],
            dialect=c.get("dialect"),
            report=rep,
        )
        metrics = rep["metrics"]
        item_results.append({
            "id": c["id"],
            "tier": c["tier"],
            "sub_category": c.get("sub_category", ""),
            "label": label,
            "genre": c["genre"],
            "dialect": c.get("dialect"),
            "title": c.get("title", c["id"]),
            "slop_score": rep["slop_score"],
            "humanity_score": rep["humanity_score"],
            "craft_score": craft_res["craft_score"],
            "weakest_axis": craft_res["weakest_axis"],
            "hard_errors": rep["hard_errors"],
            "anchor_count": int(metrics.get("anchor_count", 0)),
            "anchor_density": float(metrics.get("anchor_density", 0.0)),
            "total_words": int(metrics.get("total_words", 0)),
            "estimated_spoken_seconds": float(metrics.get("estimated_spoken_seconds", 0.0)),
            "voice_format": vfmt,
            "predicted_slop": predicted_slop,
            "outcome": outcome,
            "classified_ok": outcome in {"TP", "TN"},
            "contract_ok": contract_ok,
            "contract_failures": contract_failures,
            "rule_ids": [f["rule_id"] for f in rep["findings"]],
        })

    # 3. Đo độ trễ thực tế (ms/item, p50, p95) với time.perf_counter()
    rounds = max(1, int(latency_rounds))
    sample_latencies_ms: list[float] = []
    t_total_0 = time.perf_counter()
    for _ in range(rounds):
        for c in cases:
            t0 = time.perf_counter()
            core.analyze_text(
                c["text"],
                label=c["id"],
                genre=c["genre"],
                dialect=c.get("dialect"),
                rules_data=rules,
                include_custom_tells=False,
            )
            sample_latencies_ms.append((time.perf_counter() - t0) * 1000.0)
    total_elapsed_s = max(1e-9, time.perf_counter() - t_total_0)
    sorted_lat = sorted(sample_latencies_ms)
    mean_ms = statistics.mean(sorted_lat) if sorted_lat else 0.0
    p50_ms = _percentile(sorted_lat, 50.0)
    p95_ms = _percentile(sorted_lat, 95.0)

    latency = {
        "rounds": rounds,
        "total_timed_runs": len(sorted_lat),
        "mean_ms": round(mean_ms, 3),
        "p50_ms": round(p50_ms, 3),
        "p95_ms": round(p95_ms, 3),
        "min_ms": round(sorted_lat[0], 3) if sorted_lat else 0.0,
        "max_ms": round(sorted_lat[-1], 3) if sorted_lat else 0.0,
        "docs_per_sec": round(len(sorted_lat) / total_elapsed_s, 1),
    }

    # 4. Tổng hợp toàn cục, theo 6 tầng và theo 10 thể loại
    overall = _aggregate_group(item_results, name="Toàn bộ bộ chuẩn")

    tier_order = [t["id"] for t in corpus.get("tiers", [])] or list(TIER_LABELS_FALLBACK.keys())
    for it in item_results:
        if it["tier"] not in tier_order:
            tier_order.append(it["tier"])

    by_tier: dict[str, dict[str, Any]] = {}
    for tid in tier_order:
        sub = [it for it in item_results if it["tier"] == tid]
        if sub:
            tname = tier_meta.get(tid, TIER_LABELS_FALLBACK.get(tid, tid))
            by_tier[tid] = _aggregate_group(sub, name=tname)

    by_genre: dict[str, dict[str, Any]] = {}
    for g in GENRE_ORDER:
        sub = [it for it in item_results if it["genre"] == g]
        if sub:
            by_genre[g] = _aggregate_group(sub, name=g)

    misses = [it for it in item_results if (not it["classified_ok"]) or (not it["contract_ok"])]

    try:
        rel_corpus = cpath.resolve().relative_to(ROOT.resolve()).as_posix()
    except ValueError:
        rel_corpus = cpath.name

    return {
        "schema_version": corpus.get("schema_version", "1.0.0"),
        "engine_version": core.VERSION,
        "corpus_path": rel_corpus,
        "environment": {
            "python": platform.python_version(),
            "platform": f"{platform.system()} {platform.machine()}",
            "dependencies": "0 external dependencies (Python stdlib)",
        },
        "config": {
            "slop_threshold": slop_threshold,
            "decision_rule": f"predicted_slop = (slop_score >= {slop_threshold}) or (hard_errors > 0)",
        },
        "overall": overall,
        "latency": latency,
        "by_tier": by_tier,
        "by_genre": by_genre,
        "misses": misses,
        "cases": item_results,
    }


def _pct(val: float) -> str:
    return f"{val * 100:.1f}%"


def render_markdown_report(res: dict[str, Any]) -> str:
    ov = res["overall"]
    lat = res["latency"]
    env = res["environment"]
    cfg = res["config"]

    lines: list[str] = [
        f"# Báo Cáo Micro-Content Benchmark — `unslop-text v{res['engine_version']}`",
        "",
        f"> Tự động sinh từ phép đo thật bởi `python3 scripts/unslop_content_bench.py --write-md benchmarks/BENCHMARK-REPORT.md` (không hardcode số liệu).",
        f"> **Môi trường đo (`FACT`):** Python `{env['python']}` · `{env['platform']}` · `{env['dependencies']}` · Corpus: `{res['corpus_path']}` (`{ov['total']}` ca = `{ov['golden_count']}` Golden Human + `{ov['adversarial_count']}` Adversarial).",
        f"> **Quy tắc phân loại đồng nhất:** `{cfg['decision_rule']}` (`include_custom_tells=False`).",
        "",
        "## 1. Tổng Quan Chỉ Số Toàn Cục (`FACT`)",
        "",
        "| Chỉ số | Giá trị đo thật |",
        "|---|---:|",
        f"| Tổng số ca kiểm thử | **{ov['total']}** ({ov['golden_count']} Golden / {ov['adversarial_count']} Adversarial) |",
        f"| Ma trận nhầm lẫn (TP / FP / TN / FN) | **{ov['tp']} / {ov['fp']} / {ov['tn']} / {ov['fn']}** |",
        f"| Accuracy toàn cục | **{_pct(ov['accuracy'])}** |",
        f"| Precision / Recall | {_pct(ov['precision'])} / {_pct(ov['recall'])} |",
        f"| **F1 Score** | **{_pct(ov['f1'])}** |",
        f"| **False Positive Rate (FPR)** | **{_pct(ov['fpr'])}** |",
        f"| Mean SlopScore (Golden vs Adversarial) | **{ov['mean_slop_golden']:.2f}** vs **{ov['mean_slop_adversarial']:.2f}** |",
        f"| Mean HumanityScore (Golden vs Adversarial) | **{ov['mean_humanity_golden']:.2f}** vs **{ov['mean_humanity_adversarial']:.2f}** |",
        f"| Mean CraftScore 6 trục (Golden vs Adversarial) | **{ov['mean_craft_golden']:.2f}** vs **{ov['mean_craft_adversarial']:.2f}** (**+{ov['craft_separation_margin']:.2f} điểm**) |",
        f"| Mean AnchorDensity / 100 từ (Golden vs Adversarial) | **{ov['mean_anchor_density_golden']:.2f}** vs **{ov['mean_anchor_density_adversarial']:.2f}** |",
        f"| **Separation Margin (Adversarial − Golden)** | **+{ov['separation_margin']:.2f} điểm** |",
        f"| Craft Contract Pass Rate (đúng luật/neo/format) | **{ov['contract_passed']}/{ov['total']} ({_pct(ov['contract_rate'])})** |",
        f"| Độ trễ phân tích (Mean / p50 / p95) | **{lat['mean_ms']:.3f} ms** / **{lat['p50_ms']:.3f} ms** / **{lat['p95_ms']:.3f} ms** ({lat['docs_per_sec']:.1f} docs/s trên {lat['total_timed_runs']} lượt) |",
        "",
        "## 2. Kết Quả Chi Tiết Theo 6 Tầng Kiểm Định Vi Mô",
        "",
        "| Tầng kiểm định | Ca (G/A) | TP/FP/TN/FN | Accuracy | Precision | Recall | **F1** | **FPR** | Slop (G vs A) | Humanity (G vs A) | Anchor/100w (G vs A) | **Tách biệt** | Contract |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]

    for tid, st in res["by_tier"].items():
        lines.append(
            f"| {st['name']} (`{tid}`) | {st['total']} ({st['golden_count']}/{st['adversarial_count']}) "
            f"| {st['tp']}/{st['fp']}/{st['tn']}/{st['fn']} "
            f"| {_pct(st['accuracy'])} | {_pct(st['precision'])} | {_pct(st['recall'])} "
            f"| **{_pct(st['f1'])}** | {_pct(st['fpr'])} "
            f"| {st['mean_slop_golden']:.1f} vs {st['mean_slop_adversarial']:.1f} "
            f"| {st['mean_humanity_golden']:.1f} vs {st['mean_humanity_adversarial']:.1f} "
            f"| {st['mean_anchor_density_golden']:.2f} vs {st['mean_anchor_density_adversarial']:.2f} "
            f"| **+{st['separation_margin']:.1f}** "
            f"| {st['contract_passed']}/{st['total']} |"
        )

    lines.extend([
        "",
        "## 3. Độ Phủ & Hiệu Năng Trên Đủ 10 Thể Loại (`genre`)",
        "",
        "| Thể loại (`genre`) | Ca (G/A) | TP/FP/TN/FN | Accuracy | **F1** | **FPR** | Slop (G vs A) | Humanity (G vs A) | Anchor/100w (G vs A) | **Tách biệt** | Contract |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ])

    for g, st in res["by_genre"].items():
        lines.append(
            f"| `{g}` | {st['total']} ({st['golden_count']}/{st['adversarial_count']}) "
            f"| {st['tp']}/{st['fp']}/{st['tn']}/{st['fn']} "
            f"| {_pct(st['accuracy'])} | **{_pct(st['f1'])}** | {_pct(st['fpr'])} "
            f"| {st['mean_slop_golden']:.1f} vs {st['mean_slop_adversarial']:.1f} "
            f"| {st['mean_humanity_golden']:.1f} vs {st['mean_humanity_adversarial']:.1f} "
            f"| {st['mean_anchor_density_golden']:.2f} vs {st['mean_anchor_density_adversarial']:.2f} "
            f"| **+{st['separation_margin']:.1f}** "
            f"| {st['contract_passed']}/{st['total']} |"
        )

    lines.extend([
        "",
        "## 4. Kiểm Chứng Edge-Case & Chống Phạt Nhầm (`anti_fp`)",
        "",
        "| Mã ca | Nhãn | Genre | Slop | Humanity | Anchor | Voice Format | Kết quả | Luật kích hoạt |",
        "|---|---|---|---:|---:|---:|---|---|---|",
    ])

    for it in res["cases"]:
        if it["tier"] != "anti_fp":
            continue
        status = "ĐẠT" if (it["classified_ok"] and it["contract_ok"]) else "LỆCH"
        rstr = ", ".join(it["rule_ids"]) if it["rule_ids"] else "—"
        lines.append(
            f"| `{it['id']}` | {it['label']} | `{it['genre']}` | {it['slop_score']} | {it['humanity_score']} "
            f"| {it['anchor_count']} ({it['anchor_density']:.1f}/100w) | `{it['voice_format']}` | **{status}** ({it['outcome']}) | {rstr} |"
        )

    lines.extend([
        "",
        "## 5. Nhật Ký Sai Lệch (False Positive / False Negative / Lệch Contract)",
        "",
    ])

    if not res["misses"]:
        lines.append("- **0 ca sai lệch**: toàn bộ phân loại nhị phân (TP/TN) và hợp đồng luật vi mô (rule/anchor/voice_format/spoken_seconds) đều đạt 100%.")
    else:
        lines.append("| Mã ca | Tầng | Nhãn | Genre | Outcome | Slop | Luật bắt được | Lý do lệch contract |")
        lines.append("|---|---|---|---|---|---:|---|---|")
        for m in res["misses"]:
            rstr = ", ".join(m["rule_ids"]) if m["rule_ids"] else "—"
            fstr = "; ".join(m["contract_failures"]) if m["contract_failures"] else "—"
            lines.append(
                f"| `{m['id']}` | `{m['tier']}` | {m['label']} | `{m['genre']}` | **{m['outcome']}** "
                f"| {m['slop_score']} | {rstr} | {fstr} |"
            )

    lines.extend([
        "",
        "## 6. Tái Lập Phép Đo Trên Mọi Máy",
        "",
        "```bash",
        "python3 scripts/unslop_content_bench.py --write-md benchmarks/BENCHMARK-REPORT.md",
        "python3 scripts/unslop_content_bench.py --json",
        "python3 -m unittest tests/test_content_benchmark.py -v",
        "```",
        "",
    ])
    return "\n".join(lines)


def _print_console_summary(res: dict[str, Any]) -> None:
    ov = res["overall"]
    lat = res["latency"]
    print(f"=== MICRO-CONTENT BENCHMARK · unslop-text v{res['engine_version']} ===")
    print(
        f"Tổng: {ov['total']} ca ({ov['golden_count']} Golden / {ov['adversarial_count']} Adversarial) | "
        f"TP={ov['tp']} FP={ov['fp']} TN={ov['tn']} FN={ov['fn']}"
    )
    print(
        f"Accuracy={_pct(ov['accuracy'])} | Precision={_pct(ov['precision'])} | Recall={_pct(ov['recall'])} | "
        f"F1={_pct(ov['f1'])} | FPR={_pct(ov['fpr'])}"
    )
    print(
        f"SlopScore (G vs A): {ov['mean_slop_golden']:.2f} vs {ov['mean_slop_adversarial']:.2f} "
        f"(Margin: +{ov['separation_margin']:.2f}) | "
        f"HumanityScore (G vs A): {ov['mean_humanity_golden']:.2f} vs {ov['mean_humanity_adversarial']:.2f}"
    )
    print(
        f"AnchorDensity (G vs A): {ov['mean_anchor_density_golden']:.2f} vs {ov['mean_anchor_density_adversarial']:.2f} / 100 từ | "
        f"Contract: {ov['contract_passed']}/{ov['total']} ({_pct(ov['contract_rate'])})"
    )
    print(
        f"Latency ({lat['total_timed_runs']} runs): mean={lat['mean_ms']:.3f} ms | "
        f"p50={lat['p50_ms']:.3f} ms | p95={lat['p95_ms']:.3f} ms | {lat['docs_per_sec']:.1f} docs/s"
    )
    print("\n--- Theo 6 Tầng ---")
    for tid, st in res["by_tier"].items():
        print(
            f"  {tid:14s} | n={st['total']:2d} | Acc={_pct(st['accuracy']):>6s} | F1={_pct(st['f1']):>6s} | "
            f"FPR={_pct(st['fpr']):>5s} | Slop {st['mean_slop_golden']:4.1f} vs {st['mean_slop_adversarial']:4.1f} "
            f"(+{st['separation_margin']:4.1f}) | Contract {st['contract_passed']}/{st['total']}"
        )
    if res["misses"]:
        print(f"\n--- Phát hiện {len(res['misses'])} ca sai lệch ---")
        for m in res["misses"]:
            print(
                f"  [MISS] {m['id']} ({m['tier']}/{m['label']}/{m['genre']}) -> "
                f"outcome={m['outcome']} slop={m['slop_score']} rules={m['rule_ids']} fail={m['contract_failures']}"
            )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Chạy Micro-Content Benchmark Suite (6 tầng × 10 thể loại) cho unslop-text."
    )
    parser.add_argument("--corpus", type=pathlib.Path, default=DEFAULT_CORPUS_PATH, help="Đường dẫn tệp corpus JSON.")
    parser.add_argument("--threshold", type=int, default=DEFAULT_SLOP_THRESHOLD, help="Ngưỡng SlopScore phân loại đồng nhất (mặc định: 6).")
    parser.add_argument("--rounds", type=int, default=5, help="Số vòng lặp đo độ trễ p50/p95 (mặc định: 5).")
    parser.add_argument("--json", action="store_true", help="Xuất toàn bộ kết quả dưới dạng JSON ra stdout.")
    parser.add_argument(
        "--write-md",
        "--markdown",
        dest="markdown_path",
        type=pathlib.Path,
        default=None,
        help="Ghi báo cáo Markdown ra tệp chỉ định (ví dụ benchmarks/BENCHMARK-REPORT.md).",
    )
    parser.add_argument("--fail-on-miss", action="store_true", help="Trả mã thoát khác 0 nếu có ca sai lệch.")
    args = parser.parse_args(argv)

    res = run_content_benchmark(
        args.corpus,
        slop_threshold=args.threshold,
        latency_rounds=args.rounds,
    )

    if args.markdown_path is not None:
        md = render_markdown_report(res)
        judge_mod.write_text_atomic_no_symlink(args.markdown_path, md)

    try:
        if args.json:
            print(json.dumps(res, ensure_ascii=False, indent=2))
        else:
            _print_console_summary(res)
            if args.markdown_path is not None:
                print(f"\nĐã xuất báo cáo Markdown: {args.markdown_path}")
        sys.stdout.flush()
    except BrokenPipeError:
        import os as _os
        devnull = _os.open(_os.devnull, _os.O_WRONLY)
        try:
            _os.dup2(devnull, sys.stdout.fileno())
        finally:
            _os.close(devnull)
        return 141

    if args.fail_on_miss and res["misses"]:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
