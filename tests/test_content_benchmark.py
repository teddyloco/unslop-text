#!/usr/bin/env python3
"""Kiểm thử Micro-Content Benchmark Suite (6 tầng × 10 thể loại) và regression cho 2 lỗi phát hiện qua benchmark."""
from __future__ import annotations

import io
import json
import pathlib
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import unslop_content_bench as content_bench  # noqa: E402
import unslop_core as core  # noqa: E402
import unslop_voice as voice  # noqa: E402

REQUIRED_TIERS_MIN: dict[str, int] = {
    "word_sentence": 12,
    "hook": 12,
    "bait_cta": 10,
    "layout": 10,
    "format": 16,
    "anti_fp": 6,
}

REQUIRED_GENRES: tuple[str, ...] = (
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


class TestMicroContentBenchmark(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.corpus = content_bench.load_corpus()
        cls.result = content_bench.run_content_benchmark(latency_rounds=2)

    def test_corpus_size_tier_and_genre_coverage(self) -> None:
        cases = self.corpus["cases"]
        self.assertGreaterEqual(len(cases), 60, f"Corpus phải có ít nhất 60 fixtures, hiện có {len(cases)}")

        ids = [c["id"] for c in cases]
        self.assertEqual(len(ids), len(set(ids)), "ID các fixture trong corpus phải là duy nhất")

        tier_counts: dict[str, dict[str, int]] = {}
        genre_counts: dict[str, dict[str, int]] = {}
        for c in cases:
            self.assertIn(c["label"], {"golden", "adversarial"}, msg=c["id"])
            self.assertTrue(str(c.get("text", "")).strip(), msg=c["id"])
            t = c["tier"]
            g = c["genre"]
            tier_counts.setdefault(t, {"golden": 0, "adversarial": 0})[c["label"]] += 1
            genre_counts.setdefault(g, {"golden": 0, "adversarial": 0})[c["label"]] += 1

        for tid, min_n in REQUIRED_TIERS_MIN.items():
            self.assertIn(tid, tier_counts, msg=f"Thiếu tầng kiểm định {tid}")
            tot = tier_counts[tid]["golden"] + tier_counts[tid]["adversarial"]
            self.assertGreaterEqual(tot, min_n, msg=f"Tầng {tid} cần ≥ {min_n} ca, hiện có {tot}")
            self.assertGreaterEqual(tier_counts[tid]["golden"], 1, msg=f"Tầng {tid} phải có ít nhất 1 ca Golden")
            self.assertGreaterEqual(tier_counts[tid]["adversarial"], 1, msg=f"Tầng {tid} phải có ít nhất 1 ca Adversarial")

        for g in REQUIRED_GENRES:
            self.assertIn(g, genre_counts, msg=f"Thiếu thể loại {g} trong corpus")
            self.assertGreaterEqual(genre_counts[g]["golden"], 1, msg=f"Thể loại {g} phải có ít nhất 1 ca Golden")
            self.assertGreaterEqual(genre_counts[g]["adversarial"], 1, msg=f"Thể loại {g} phải có ít nhất 1 ca Adversarial")

    def test_overall_quality_thresholds_and_separation(self) -> None:
        ov = self.result["overall"]
        self.assertGreaterEqual(ov["f1"], 0.95, msg=f"Overall F1 quá thấp: {ov}")
        self.assertLessEqual(ov["fpr"], 0.05, msg=f"False Positive Rate vượt 5%: {ov}")
        self.assertGreaterEqual(
            ov["separation_margin"],
            20.0,
            msg=f"Separation Margin (Adversarial - Golden) phải ≥ 20 điểm, hiện đạt {ov['separation_margin']}",
        )
        self.assertGreater(
            ov["mean_humanity_golden"],
            ov["mean_humanity_adversarial"],
            msg="Mean HumanityScore của Golden phải cao hơn Adversarial",
        )
        self.assertGreater(
            ov["mean_anchor_density_golden"],
            ov["mean_anchor_density_adversarial"],
            msg="Mean AnchorDensity của Golden phải cao hơn Adversarial",
        )
        self.assertGreaterEqual(ov["contract_rate"], 0.95, msg=f"Craft contract misses: {self.result['misses']}")

    def test_every_tier_meets_minimum_accuracy(self) -> None:
        by_tier = self.result["by_tier"]
        for tid in REQUIRED_TIERS_MIN:
            self.assertIn(tid, by_tier, msg=f"Báo cáo thiếu tầng {tid}")
            acc = by_tier[tid]["accuracy"]
            self.assertGreaterEqual(
                acc,
                0.90,
                msg=f"Tầng {tid} có Accuracy={acc:.4f} < 0.90 (TP/FP/TN/FN={by_tier[tid]['tp']}/{by_tier[tid]['fp']}/{by_tier[tid]['tn']}/{by_tier[tid]['fn']})",
            )

    def test_latency_metrics_measured_and_valid(self) -> None:
        lat = self.result["latency"]
        self.assertGreater(lat["total_timed_runs"], 0)
        self.assertGreater(lat["mean_ms"], 0.0)
        self.assertGreater(lat["p50_ms"], 0.0)
        self.assertGreaterEqual(lat["p95_ms"], lat["p50_ms"])
        self.assertGreater(lat["docs_per_sec"], 0.0)

    def test_anti_fp_key_edge_cases(self) -> None:
        # 1.250.000đ đếm đúng 1 anchor, không đếm đúp
        self.assertEqual(core.compute_anchor_density("Giá 1.250.000đ")["anchor_count"], 1)
        # Câu chuyện cá nhân mua bánh mì không bị xếp nhầm sang sales
        self.assertEqual(voice.classify_format("Hôm qua mình mua ổ bánh mì nóng ở đầu hẻm rồi chạy về nhà."), "micro")
        # Disclaimer phủ định RED1 không bị bắt oan
        rep = core.analyze_text(
            "Chúng tôi không cam kết hoàn vốn trong 7 ngày và không đảm bảo không lỗ.",
            genre="sales",
            include_custom_tells=False,
        )
        self.assertFalse(any(f["rule_id"] == "RED1_UNVERIFIED_MONEY_CLAIM" for f in rep["findings"]))

    def test_regression_carousel_structural_prefix_not_anaphora(self) -> None:
        clean_carousel = (
            "3 bước chốt sổ tối\n\n"
            "Slide 1: Đếm tiền mặt trước 21h.\n\n"
            "Slide 2: Soát chuyển khoản theo từng đơn.\n\n"
            "Slide 3: Ghi rõ khoản chi vặt trên 50.000đ."
        )
        rep_clean = core.analyze_text(clean_carousel, genre="visual_text", include_custom_tells=False)
        self.assertNotIn("CAD_ANAPHORA_OVERLOAD", {f["rule_id"] for f in rep_clean["findings"]})
        self.assertEqual(rep_clean["slop_score"], 0)

        # Lặp thật từ mở nội dung bên trong các slide vẫn phải bị bắt
        bad_carousel = (
            "3 lỗi lặp từ\n\n"
            "Slide 1: Hãy làm từng bước thật chậm.\n\n"
            "Slide 2: Hãy kiểm tra lại bảng tồn.\n\n"
            "Slide 3: Hãy gửi báo cáo trước 18h."
        )
        rep_bad = core.analyze_text(bad_carousel, genre="visual_text", include_custom_tells=False)
        self.assertIn("CAD_ANAPHORA_OVERLOAD", {f["rule_id"] for f in rep_bad["findings"]})

    def test_regression_engagement_bait_chia_se_ben_duoi(self) -> None:
        bait = "Sáng thứ hai lúc 7h mình mở quán ở quận 3. Bạn nghĩ sao? Hãy chia sẻ bên dưới nhé!"
        rep_bait = core.analyze_text(bait, genre="social", include_custom_tells=False)
        self.assertIn("A8_ENGAGEMENT_BAIT", {f["rule_id"] for f in rep_bait["findings"]})

        # Câu bình thường có "chia sẻ" công việc thật không bị bắt oan
        normal = "Sáng nay lúc 9h anh Nam nhắn: hãy chia sẻ bảng giá nhập tháng 12 cho kế toán kiểm trước trưa."
        rep_ok = core.analyze_text(normal, genre="social", include_custom_tells=False)
        self.assertNotIn("A8_ENGAGEMENT_BAIT", {f["rule_id"] for f in rep_ok["findings"]})

    def test_cli_json_and_markdown_export(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            md_path = pathlib.Path(tmpdir) / "report.md"
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = content_bench.main(["--json", "--rounds", "1", "--write-md", str(md_path)])
            self.assertEqual(rc, 0)
            payload = json.loads(buf.getvalue())
            self.assertEqual(payload["overall"]["total"], len(self.corpus["cases"]))
            self.assertTrue(md_path.is_file())
            md_text = md_path.read_text(encoding="utf-8")
            self.assertIn("Báo Cáo Micro-Content Benchmark", md_text)
            for tid in REQUIRED_TIERS_MIN:
                self.assertIn(f"`{tid}`", md_text)
            for g in REQUIRED_GENRES:
                self.assertIn(f"`{g}`", md_text)

        # Kiểm tra alias --markdown và tệp báo cáo đã sinh trên đĩa
        report_file = ROOT / "benchmarks" / "BENCHMARK-REPORT.md"
        self.assertTrue(report_file.is_file(), "Thiếu tệp benchmarks/BENCHMARK-REPORT.md")
        disk_md = report_file.read_text(encoding="utf-8")
        self.assertIn("Separation Margin", disk_md)
        self.assertIn("False Positive Rate", disk_md)


if __name__ == "__main__":
    unittest.main()
