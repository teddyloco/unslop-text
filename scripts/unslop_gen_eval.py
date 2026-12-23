#!/usr/bin/env python3
"""
unslop_gen_eval.py — Bộ đánh giá sinh bài cố định (Fixed Generation & Blind Pairwise Before/After Eval)
cho unslop-text v7.2.0 (AgentSea · Apache-2.0 · zero-dependency).

Hoàn thiện Lát cắt 4 của kiến trúc v7 (docs/decisions/2026-12-17-v7-generate-judge-loop.md):
  - Giữ một tập đề cố định (benchmarks/gen_eval_prompts.json — 18 cặp Trước/Sau phủ 6 kênh)
    để đo định lượng mỗi khi đổi prompt, luật hoặc Voice Pack.
  - Chạy blind_pairwise_judge(baseline_ai, refined_human, is_before_after=True) hai chiều A↔B:
    đo win_rate, position_consistency (100% không thiên kiến vị trí), fact_preservation_rate,
    required_facts_retention, mean_judge_gain, mean_slop_drop và delta từng trục trong 6 trục Craft.

Dùng:
  python3 scripts/unslop_gen_eval.py
  python3 scripts/unslop_gen_eval.py --write-md benchmarks/GEN-EVAL-REPORT.md --fail-on-miss
  python3 scripts/unslop_gen_eval.py --json
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import platform
import re
import statistics
import sys
import unicodedata
from typing import Any

SCRIPT_DIR = pathlib.Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import unslop_core as core  # noqa: E402
import unslop_judge as judge_mod  # noqa: E402

ROOT = core.ROOT
DEFAULT_GEN_EVAL_PATH = ROOT / "benchmarks" / "gen_eval_prompts.json"


_VALID_DIALECTS = frozenset({"north", "central", "south", "neutral"})


def load_gen_eval_suite(path: pathlib.Path | None = None) -> dict[str, Any]:
    p = path or DEFAULT_GEN_EVAL_PATH
    data = json.loads(p.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("cases"), list) or len(data["cases"]) == 0:
        raise ValueError(f"Tệp gen_eval_prompts phải là JSON object có mảng 'cases' không rỗng: {p}")
    valid_genres = set(core.load_rules().get("genres", {}).keys())
    seen_ids: set[str] = set()
    for idx, c in enumerate(data["cases"]):
        if not isinstance(c, dict):
            raise ValueError(f"cases[{idx}] phải là JSON object ({p})")
        for req_k in ("id", "genre", "topic", "baseline_ai", "refined_human"):
            val = c.get(req_k)
            if not isinstance(val, str) or not val.strip():
                raise ValueError(f"cases[{idx}].{req_k} phải là chuỗi không rỗng ({p})")
        cid = c["id"].strip()
        if cid in seen_ids:
            raise ValueError(f"Trùng mã case '{cid}' trong {p}")
        seen_ids.add(cid)
        if c["genre"] not in valid_genres:
            raise ValueError(f"cases[{idx}].genre '{c['genre']}' không thuộc {sorted(valid_genres)} ({p})")
        dia = c.get("dialect")
        if dia is not None and (not isinstance(dia, str) or dia not in _VALID_DIALECTS):
            raise ValueError(f"cases[{idx}].dialect '{dia}' không hợp lệ ({p})")
        if "required_facts" in c and c["required_facts"] is not None:
            rf = c["required_facts"]
            if not isinstance(rf, list) or any((not isinstance(x, str) or not x.strip()) for x in rf):
                raise ValueError(f"cases[{idx}].required_facts phải là mảng chuỗi không rỗng ({p})")
    return data


def _check_required_facts(text: str, required_facts: list[str]) -> list[str]:
    norm = re.sub(r"\s+", " ", unicodedata.normalize("NFC", text).lower())
    missing: list[str] = []
    for fact in required_facts:
        f_norm = re.sub(r"\s+", " ", unicodedata.normalize("NFC", fact).strip().lower())
        if not f_norm:
            continue
        pat = rf"(?<![0-9A-Za-zÀ-ỹ]){re.escape(f_norm)}(?![0-9A-Za-zÀ-ỹ])"
        if not re.search(pat, norm, re.IGNORECASE):
            missing.append(fact)
    return missing


def run_gen_eval(suite_path: pathlib.Path | None = None) -> dict[str, Any]:
    """Chạy toàn bộ bộ đánh giá sinh bài cố định (Pairwise Trước → Sau + Bảo toàn dữ kiện)."""
    spath = suite_path or DEFAULT_GEN_EVAL_PATH
    suite = load_gen_eval_suite(spath)
    cases: list[dict[str, Any]] = suite["cases"]

    items: list[dict[str, Any]] = []
    by_genre: dict[str, list[dict[str, Any]]] = {}
    axis_gains: dict[str, list[float]] = {k: [] for k in judge_mod.CRAFT_AXIS_ORDER}

    for c in cases:
        genre = c["genre"]
        dialect = c.get("dialect")
        req_facts = list(c.get("required_facts", []))
        pw = judge_mod.blind_pairwise_judge(
            c["baseline_ai"],
            c["refined_human"],
            genre=genre,
            dialect=dialect,
            is_before_after=True,
            label_a="baseline_ai",
            label_b="refined_human",
        )
        missing_facts_b = _check_required_facts(c["refined_human"], req_facts)
        fact_ok = bool(pw["fact_preservation"]["passed"]) and (len(missing_facts_b) == 0)
        passed_case = (
            pw["winner"] == "B"
            and pw["position_consistent"]
            and fact_ok
            and pw["judge_b"]["passed"]
            and (not pw["judge_a"]["passed"])
        )

        for ax in judge_mod.CRAFT_AXIS_ORDER:
            axis_gains[ax].append(float(pw["axis_comparison"][ax]["delta_b_minus_a"]))

        item = {
            "id": c["id"],
            "genre": genre,
            "dialect": dialect,
            "topic": c["topic"],
            "winner": pw["winner"],
            "position_consistent": pw["position_consistent"],
            "baseline_judge": pw["score_a"],
            "refined_judge": pw["score_b"],
            "judge_gain": pw["delta_judge_b_minus_a"],
            "baseline_slop": pw["slop_a"],
            "refined_slop": pw["slop_b"],
            "slop_drop": pw["slop_a"] - pw["slop_b"],
            "baseline_passed": pw["judge_a"]["passed"],
            "refined_passed": pw["judge_b"]["passed"],
            "fact_preserved": fact_ok,
            "missing_required_facts": missing_facts_b,
            "case_passed": passed_case,
            "axis_deltas": {k: pw["axis_comparison"][k]["delta_b_minus_a"] for k in judge_mod.CRAFT_AXIS_ORDER},
        }
        items.append(item)
        by_genre.setdefault(genre, []).append(item)

    total = len(items)
    wins = sum(1 for x in items if x["winner"] == "B")
    consistent = sum(1 for x in items if x["position_consistent"])
    facts_ok = sum(1 for x in items if x["fact_preserved"])
    cases_ok = sum(1 for x in items if x["case_passed"])
    misses = [x for x in items if not x["case_passed"]]

    genre_summary: dict[str, dict[str, Any]] = {}
    for g, g_items in by_genre.items():
        genre_summary[g] = {
            "count": len(g_items),
            "wins": sum(1 for x in g_items if x["winner"] == "B"),
            "cases_passed": sum(1 for x in g_items if x["case_passed"]),
            "mean_baseline_judge": round(statistics.mean(x["baseline_judge"] for x in g_items), 2),
            "mean_refined_judge": round(statistics.mean(x["refined_judge"] for x in g_items), 2),
            "mean_judge_gain": round(statistics.mean(x["judge_gain"] for x in g_items), 2),
            "mean_slop_drop": round(statistics.mean(x["slop_drop"] for x in g_items), 2),
        }

    try:
        rel_path = str(spath.resolve().relative_to(ROOT.resolve()))
    except ValueError:
        rel_path = str(spath)

    return {
        "schema_version": "1.0.0",
        "engine_version": core.VERSION,
        "suite_path": rel_path,
        "environment": {
            "python": platform.python_version(),
            "platform": f"{platform.system()} {platform.machine()}",
            "dependencies": "0 external dependencies (Python stdlib)",
        },
        "overall": {
            "total_pairs": total,
            "refined_wins": wins,
            "win_rate": round(wins / max(1, total), 4),
            "position_consistent_count": consistent,
            "position_consistency_rate": round(consistent / max(1, total), 4),
            "fact_preserved_count": facts_ok,
            "fact_preservation_rate": round(facts_ok / max(1, total), 4),
            "cases_passed": cases_ok,
            "pass_rate": round(cases_ok / max(1, total), 4),
            "mean_baseline_judge": round(statistics.mean(x["baseline_judge"] for x in items), 2) if items else 0.0,
            "mean_refined_judge": round(statistics.mean(x["refined_judge"] for x in items), 2) if items else 0.0,
            "mean_judge_gain": round(statistics.mean(x["judge_gain"] for x in items), 2) if items else 0.0,
            "mean_baseline_slop": round(statistics.mean(x["baseline_slop"] for x in items), 2) if items else 0.0,
            "mean_refined_slop": round(statistics.mean(x["refined_slop"] for x in items), 2) if items else 0.0,
            "mean_slop_drop": round(statistics.mean(x["slop_drop"] for x in items), 2) if items else 0.0,
            "passed": len(misses) == 0,
        },
        "axis_mean_gains": {
            k: {
                "label": judge_mod.CRAFT_AXIS_LABELS[k],
                "mean_gain": round(statistics.mean(axis_gains[k]), 2) if axis_gains[k] else 0.0,
            }
            for k in judge_mod.CRAFT_AXIS_ORDER
        },
        "by_genre": genre_summary,
        "misses": misses,
        "cases": items,
    }


def render_gen_eval_markdown(res: dict[str, Any]) -> str:
    ov = res["overall"]
    env = res["environment"]
    lines = [
        f"# Báo Cáo Bộ Đánh Giá Sinh Bài Cố Định (Fixed Generation & Pairwise Eval) — `unslop-text v{res['engine_version']}`",
        "",
        "> Tự động sinh từ phép đo thật bởi `python3 scripts/unslop_gen_eval.py --write-md benchmarks/GEN-EVAL-REPORT.md`.",
        f"> **Môi trường đo (`FACT`):** Python `{env['python']}` · `{env['platform']}` · `{env['dependencies']}` · Tập đề: `{res['suite_path']}` (`{ov['total_pairs']}` cặp Trước/Sau).",
        "",
        "## 1. Tổng Quan Pairwise Trước → Sau (`FACT`)",
        "",
        "| Chỉ số | Giá trị đo thật |",
        "|---|---:|",
        f"| Tổng số cặp đề cố định | **{ov['total_pairs']}** (6 kênh: social, micro_social, visual_text, script, sales, english) |",
        f"| Tỷ lệ bản sạch thắng mù 2 chiều (`win_rate`) | **{ov['refined_wins']}/{ov['total_pairs']} ({ov['win_rate']*100:.1f}%)** |",
        f"| Nhất quán đảo chiều A↔B (0% Position Bias) | **{ov['position_consistent_count']}/{ov['total_pairs']} ({ov['position_consistency_rate']*100:.1f}%)** |",
        f"| Bảo toàn số liệu & dữ kiện bắt buộc | **{ov['fact_preserved_count']}/{ov['total_pairs']} ({ov['fact_preservation_rate']*100:.1f}%)** |",
        f"| Mean JudgeScore (AI thô → Bản sạch) | **{ov['mean_baseline_judge']:.2f}** → **{ov['mean_refined_judge']:.2f}** (**+{ov['mean_judge_gain']:.2f} điểm**) |",
        f"| Mean SlopScore (AI thô → Bản sạch) | **{ov['mean_baseline_slop']:.2f}** → **{ov['mean_refined_slop']:.2f}** (**−{ov['mean_slop_drop']:.2f} điểm**) |",
        f"| Cổng nghiệm thu toàn diện (`cases_passed`) | **{ov['cases_passed']}/{ov['total_pairs']} ({ov['pass_rate']*100:.1f}%)** |",
        "",
        "## 2. Mức Tăng Điểm Trung Bình Theo 6 Trục Nghề Viết",
        "",
        "| Trục Craft | Tăng điểm TB (Bản sạch − AI thô) |",
        "|---|---:|",
    ]
    for k in judge_mod.CRAFT_AXIS_ORDER:
        ag = res["axis_mean_gains"][k]
        lines.append(f"| {ag['label']} (`{k}`) | **+{ag['mean_gain']:.2f}** |")

    lines.extend([
        "",
        "## 3. Phân Rã Theo 6 Kênh Nội Dung",
        "",
        "| Kênh (`genre`) | Số cặp | Thắng | Judge (AI → Sạch) | Tăng Judge | Giảm Slop | Đạt cổng |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ])
    for g, st in res["by_genre"].items():
        lines.append(
            f"| `{g}` | {st['count']} | {st['wins']}/{st['count']} | {st['mean_baseline_judge']:.1f} → {st['mean_refined_judge']:.1f} | **+{st['mean_judge_gain']:.1f}** | **−{st['mean_slop_drop']:.1f}** | {st['cases_passed']}/{st['count']} |"
        )

    lines.extend([
        "",
        "## 4. Chi Tiết Từng Cặp Đề",
        "",
        "| Mã đề | Kênh | Thắng | Đảo chiều | Judge (AI → Sạch) | Slop (AI → Sạch) | Giữ số liệu | Kết quả |",
        "|---|---|---:|---:|---:|---:|---:|---|",
    ])
    for c in res["cases"]:
        lines.append(
            f"| `{c['id']}` | `{c['genre']}` | {c['winner']} | {'OK' if c['position_consistent'] else 'LỆCH'} | "
            f"{c['baseline_judge']:.1f} → {c['refined_judge']:.1f} | {c['baseline_slop']} → {c['refined_slop']} | "
            f"{'ĐẠT' if c['fact_preserved'] else 'RƠI'} | {'**ĐẠT**' if c['case_passed'] else 'TRƯỢT'} |"
        )

    lines.extend([
        "",
        "## 5. Tái Lập Phép Đo",
        "",
        "```bash",
        "python3 scripts/unslop_gen_eval.py --write-md benchmarks/GEN-EVAL-REPORT.md --fail-on-miss",
        "python3 scripts/unslop_cli.py eval-gen --json",
        "```",
    ])
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Chạy Fixed Generation & Blind Pairwise Eval cho unslop-text v7.")
    parser.add_argument("--suite", type=pathlib.Path, default=None, help="Đường dẫn tệp gen_eval_prompts.json.")
    parser.add_argument("--json", action="store_true", help="Xuất JSON ra stdout.")
    parser.add_argument("--write-md", dest="markdown_path", type=pathlib.Path, default=None, help="Ghi báo cáo Markdown.")
    parser.add_argument("--fail-on-miss", action="store_true", help="Trả mã thoát 1 nếu có cặp nào không đạt.")
    args = parser.parse_args(argv)

    res = run_gen_eval(args.suite)
    if args.markdown_path is not None:
        judge_mod.write_text_atomic_no_symlink(args.markdown_path, render_gen_eval_markdown(res))

    try:
        if args.json:
            print(json.dumps(res, ensure_ascii=False, indent=2))
        else:
            ov = res["overall"]
            print(f"=== FIXED GEN-EVAL PAIRWISE · unslop-text v{res['engine_version']} ===")
            print(
                f"Tổng: {ov['total_pairs']} cặp | Win={ov['refined_wins']}/{ov['total_pairs']} ({ov['win_rate']*100:.1f}%) "
                f"| Đảo chiều A↔B={ov['position_consistency_rate']*100:.1f}% | Giữ dữ kiện={ov['fact_preservation_rate']*100:.1f}%"
            )
            print(
                f"JudgeScore: {ov['mean_baseline_judge']:.2f} → {ov['mean_refined_judge']:.2f} (+{ov['mean_judge_gain']:.2f}) "
                f"| SlopScore: {ov['mean_baseline_slop']:.2f} → {ov['mean_refined_slop']:.2f} (−{ov['mean_slop_drop']:.2f})"
            )
            print(f"KET LUAN GEN-EVAL: {'PASS' if ov['passed'] else 'FAIL'} ({ov['cases_passed']}/{ov['total_pairs']})")
            if res["misses"]:
                for m in res["misses"]:
                    print(
                        f"  [MISS] {m['id']} winner={m['winner']} base_pass={m['baseline_passed']} "
                        f"ref_pass={m['refined_passed']} fact={m['fact_preserved']} missing={m['missing_required_facts']}"
                    )
        sys.stdout.flush()
    except BrokenPipeError:
        devnull = os.open(os.devnull, os.O_WRONLY)
        try:
            os.dup2(devnull, sys.stdout.fileno())
        finally:
            os.close(devnull)
        return 141

    if args.fail_on_miss and not res["overall"]["passed"]:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
