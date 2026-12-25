"""Judge calibration and local-only write/fact-check relay; all prose is synthetic."""
from __future__ import annotations

import contextlib
import io
import json
import pathlib
import re
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import unslop_cli as cli
import unslop_core as core
import unslop_human_voice as human_voice
import unslop_judge as judge
import unslop_mcp as mcp
import unslop_voice as voice

BRIEF = {
    "topic": "kiểm số bút trong hộp trước khi giao",
    "facts": ["tôi đếm 17 cây bút trong hộp giấy", "phiếu ghi 19 cây nên tôi bổ sung 2 cây"],
    "audience": "người tự đóng hộp văn phòng phẩm",
    "reader_mind": "ngại đếm lại vì nghĩ nhãn hộp luôn đúng",
    "own_view": "đếm lại trước khi dán hộp ít tốn sức hơn giao bù",
    "insight": "nhãn hộp ghi số dự kiến chứ không xác nhận số đã bỏ vào",
}
TEASER = "Tôi rút ra một điều hơi quê: tôi đã đếm thiếu."
PLAIN_TEASER = "Tôi rút ra một điều. Tôi đã đếm thiếu."  # báo trước mà không tự chê
CASES = json.loads((ROOT / "evals" / "human_voice_cases.json").read_text(encoding="utf-8"))
LONG_POST = CASES["long_human_post"]
PLAIN = "Tôi đếm 17 cây bút trong hộp giấy, phiếu ghi 19 nên tôi bỏ thêm 2 cây rồi dán hộp."


def capture(*args: str) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli.main([*args, "--no-star-prompt"])
    return code, out.getvalue(), err.getvalue()


def long_text(words: int, prefix: str = PLAIN_TEASER) -> str:
    # No external samples: deterministic neutral tokens isolate the exact length boundary.
    count = len(core.WORD_RE.findall(prefix))
    return prefix + "\n" + " ".join("bút" for _ in range(words - count))


class ContextualGateTests(unittest.TestCase):
    def test_c4_reported_or_criticised_warns_but_endorsement_still_blocks(self):
        cases = (
            ("Cách này đc tung hô như chìa khóa vạn năng.", True),
            ("Người ta hay gọi nó là chìa khóa thành công.", True),
            ("Họ thường gọi đây là bức tranh toàn cảnh.", True),
            ("Cách này được quảng cáo như chiếc cầu nối.", True),
            ("Tôi không phải chìa khóa vạn năng.", True),
            ('Cụm từ “ngọn hải đăng” nghe sáo rỗng.', True),
            ("Đây là chìa khóa vạn năng.", False),
            ("Đây là ngọn hải đăng.", False),
            ("Người ta hay gọi nó là giải pháp. Đây là chìa khóa vạn năng.", False),
            ("Họ thường gọi nó là giải pháp; đây là chìa khóa vạn năng.", False),
            ("Người ta gọi nó là chìa khóa vạn năng, và tôi hoàn toàn đồng ý.", False),
            ("Họ gọi nó là chìa khóa vàng, tôi tán thành.", False),
            ("Người ta gọi nó là chìa khóa vàng, tôi không đồng ý.", True),
            ("Người ta gọi nó là chìa khóa vạn năng, và đúng thế thật.", False),
            ("Họ gọi đây là ngọn hải đăng, tôi tin vậy.", False),
        )
        for text, warning in cases:
            with self.subTest(text=text):
                gate = core.run_publish_gate(PLAIN + "\n" + text, include_custom_tells=False)
                findings = [f for f in gate["report"]["findings"] if f["code"] == "C4"]
                self.assertEqual(len(findings), 1)
                self.assertEqual(findings[0]["severity"], "warn" if warning else "error")
                self.assertEqual(gate["gates"][1]["passed"], warning)

    def test_repeated_reported_c4_does_not_trip_warning_count(self):
        text = PLAIN + "\n" + "\n".join(
            f"Họ hay gọi đây là {phrase}." for phrase in
            ("chìa khóa vạn năng", "chìa khóa vàng", "chiếc cầu nối", "bức tranh toàn cảnh", "ngọn hải đăng")
        )
        gate = core.run_publish_gate(text, include_custom_tells=False)
        self.assertTrue(gate["gates"][1]["passed"])
        self.assertEqual(len([f for f in gate["report"]["findings"] if f.get("gate_warning_only")]), 5)

    def test_hv1_exact_length_boundary_and_repetitions(self):
        for words, count, blocked in ((799, 1, True), (800, 1, True), (801, 1, False), (900, 2, True)):
            with self.subTest(words=words, count=count):
                text = long_text(words, "\n".join([PLAIN_TEASER] * count))
                findings = core.analyze_text(text, genre="social", include_custom_tells=False)["findings"]
                teasers = [f for f in findings if f.get("code") == "HV1"]
                self.assertEqual(len(teasers), count)
                self.assertEqual(any(f.get("blocks_publish") for f in teasers), blocked)
                if not blocked:
                    self.assertEqual(teasers[0]["severity"], "warn")
                    self.assertEqual(teasers[0]["weight"], 0)

    def test_teaser_with_self_mockery_is_blocked_in_long_posts_too(self):
        self.assertGreater(len(core.WORD_RE.findall(LONG_POST)), 800)
        sentences = [c["text"] for c in CASES["must_fail"] if c["code"] == "HV1"]
        self.assertIn("Tui rút ra một điều hơi quê", sentences)
        paragraphs = LONG_POST.split("\n\n")

        def insert(sentence, place):
            return "\n\n".join([*paragraphs[:place], sentence, *paragraphs[place:]])

        places = (0, 8, len(paragraphs))
        for place in places:  # câu thường ở đúng chỗ đó thì bài vẫn đạt, nên trượt là do câu báo trước
            text = insert("Hôm đó trời mưa to.", place)
            self.assertTrue(core.run_publish_gate(text, genre="social")["passed"])
            self.assertTrue(judge.judge_text(text, genre="social")["passed"])
        for sentence in sentences:
            for place in places:
                with self.subTest(sentence=sentence, place=place):
                    text = insert(sentence, place)
                    self.assertFalse(core.run_publish_gate(text, genre="social")["passed"])
                    verdict = judge.judge_text(text, genre="social")
                    self.assertFalse(verdict["passed"])
                    self.assertEqual({f["code"] for f in verdict["ai_sounding"]}, {"HV1"})

    def test_plain_teaser_in_a_long_post_only_warns(self):
        for sentence in (
            "Tôi rút ra một điều.", "Tôi thấm ra một điều.", "Tôi học lại một bài học.", "Tôi cũng nhận ra thêm một điều.",
            "Tôi nhận ra một điều đơn giản.", "Tôi rút ra một bài học xương máu.", "Tôi nhận ra một sự thật phũ phàng.",
            "Tôi rút ra một điều khó nghe.", "Tôi nhận ra hai điều hơi kỳ: thiếu 3 hộp, dư 1 hộp rỗng.",
            "Tôi nhận ra một điều. Kỳ này hàng về trễ 3 ngày.", "Tôi nhận ra một điều. Khó nói: phiếu ghi sai từ đầu.",
            "Tôi nhận ra một điều. Quê là nơi ai cũng muốn về.", "Tôi nhận ra một điều khó nói là quên mất tên khách.",
        ):
            with self.subTest(sentence=sentence):
                text = LONG_POST + "\n\n" + sentence
                self.assertIn("HV1", {f.get("code") for f in core.analyze_text(text, genre="social")["findings"]})
                self.assertTrue(core.run_publish_gate(text, genre="social")["passed"])
                self.assertTrue(judge.judge_text(text, genre="social")["passed"])

    def test_teaser_matching_stays_fast_on_padded_text(self):
        for padding in ("nghe là ", "điều này ", "hơi ", "nghe thì ", "có được ", "vỡ ra ý sến. ", "hơi… ", "khá... ", "nghe thì hơi… "):
            with self.subTest(padding=padding):
                started = time.perf_counter()
                core.analyze_text("Tui rút ra một điều " + (padding * 40_000)[:40_000] + "rất buồn cười.", genre="social")
                self.assertLess(time.perf_counter() - started, 10)

    def test_teaser_patterns_have_no_unbounded_phrase_loop(self):
        # Vòng lặp cụm từ không có trần làm máy chậm theo bình phương độ dài khi gặp văn bản lặp. Chỉ khe dấu câu được lặp tự do.
        rule = next(r for r in human_voice.load_rules()["rules"] if r["code"] == "HV1")
        for pattern in [*rule["patterns"], rule["self_mock"]]:
            expanded = re.sub(r"\(\?:\[\^[^\]]*\]\|_\)\*", "", human_voice._compile(pattern).pattern)
            self.assertNotRegex(expanded, r"\)(?:[*+]|\{\d*,\})")

    def test_hv2_hv3_hv21_each_prevent_hv1_exception(self):
        companions = {
            "HV2": "AI viết giùm được, chứ không thương khách giùm được.",
            "HV3": "AI soạn nháp. Nói chuyện với người thì mình làm.",
        }
        for code, extra in companions.items():
            with self.subTest(code=code):
                report = core.analyze_text(long_text(900, PLAIN_TEASER + "\n" + extra), genre="social")
                self.assertIn(code, {f.get("code") for f in report["findings"]})
                self.assertTrue(next(f for f in report["findings"] if f.get("code") == "HV1")["blocks_publish"])
        # Isolate the downstream whole-post verdict without pinning classifier weights.
        original = core.ai_likeness_mod.apply

        def add_hv21(text, findings, **kwargs):
            result = original(text, findings, **kwargs)
            findings.append({"code": "HV21", "rule_id": "HV_AI_LIKENESS", "dimension": "cadence", "severity": "warn", "weight": 18, "line": 1, "col": 1, "blocks_publish": True})
            return result

        with patch.object(core.ai_likeness_mod, "apply", side_effect=add_hv21):
            report = core.analyze_text(long_text(900), genre="social")
        self.assertTrue(next(f for f in report["findings"] if f.get("code") == "HV1")["blocks_publish"])

    def test_short_rejected_style_stays_blocked_by_gate_and_judge(self):
        text = PLAIN + "\n" + TEASER + "\nAI viết giùm được, chứ không thương khách giùm được."
        self.assertFalse(core.run_publish_gate(text)["passed"])
        self.assertFalse(judge.judge_text(text)["passed"])


class RelayCLITests(unittest.TestCase):
    def test_bai_hoc_with_local_samples_does_not_persist_them(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as folder:
            p = pathlib.Path(folder)
            (p / "brief.json").write_text(json.dumps(BRIEF), encoding="utf-8")
            (p / "good.txt").write_text("Một đoạn mẫu tự đặt có nhịp dài rồi ngắn. Hết.", encoding="utf-8")
            (p / "bad.txt").write_text("Đoạn cần tránh tự đặt, tuyệt diệu vô cùng.", encoding="utf-8")
            before = {f.name: f.read_bytes() for f in p.iterdir()}
            code, output, error = capture("write-prompt", "--brief", str(p / "brief.json"), "--format", "bai-hoc", "--khen", str(p / "good.txt"), "--che", str(p / "bad.txt"))
            self.assertEqual((code, error), (0, ""))
            for phrase in ("2–4 câu", "đứng riêng vẫn đáng đọc", "chuyện thật có số", "HOẶC hệ quả", "bớt mục", "đúng một câu hỏi cụ thể", "Cấm mượn ý, hình ảnh", "Một đoạn mẫu tự đặt", "Đoạn cần tránh tự đặt"):
                self.assertIn(phrase, output)
            self.assertNotIn("Câu cuối: bỏ đi", output)
            self.assertEqual(before, {f.name: f.read_bytes() for f in p.iterdir()})

    def test_bai_hoc_refuses_missing_facts_and_invalid_samples(self):
        with self.assertRaises(ValueError):
            voice.build_write_prompt({**BRIEF, "facts": []}, fmt="bai-hoc")
        with self.assertRaises(ValueError):
            voice.build_write_prompt(BRIEF, fmt="bai-hoc", khen=" ")
        with tempfile.TemporaryDirectory(dir=ROOT) as folder:
            p = pathlib.Path(folder) / "brief.json"
            p.write_text(json.dumps(BRIEF), encoding="utf-8")
            self.assertEqual(capture("write-prompt", "--brief", str(p), "--khen", str(p.parent / "missing"))[0], 2)

    def test_mcp_existing_write_prompt_accepts_only_format_extension(self):
        tools = mcp.TOOLS
        tool = next(t for t in tools if t["name"] == "write_prompt")
        self.assertIn("bai-hoc", tool["inputSchema"]["properties"]["format"]["enum"])
        result = mcp.call_tool("write_prompt", {"brief": BRIEF, "format": "bai-hoc"})
        self.assertIn("2–4 câu", result["prompt"])

    def test_fact_check_two_parts_preserve_source_and_restrict_edits(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as folder:
            p = pathlib.Path(folder)
            facts, draft = "Tôi đếm 17 cây bút.\n", 'Tôi đếm 17 cây bút.\nKhách nói “nhanh quá”.\n'
            (p / "facts").write_text(facts, encoding="utf-8")
            (p / "draft").write_text(draft, encoding="utf-8")
            with patch.object(cli.subprocess, "run", side_effect=AssertionError("must not call model/network")):
                code, output, error = capture("fact-check-prompt", "--facts", str(p / "facts"), "--draft", str(p / "draft"))
            self.assertEqual((code, error), (0, ""))
            self.assertIn(json.dumps(facts, ensure_ascii=False), output)
            self.assertIn(json.dumps(draft, ensure_ascii=False), output)
            part1, part2 = output.split("## ĐỀ 2", 1)
            for part in (part1, part2):
                self.assertIn(json.dumps(facts, ensure_ascii=False), part)
                self.assertIn(json.dumps(draft, ensure_ascii=False), part)
            self.assertIn("KẾT QUẢ ĐỀ 1:", part2)
            for phrase in ("MODEL KHÁC", "trích nguyên văn cụm nhỏ nhất", "unsupported_quotes", "Giữ nguyên mọi câu khác", "Danh sách rỗng", "Không làm mượt"):
                self.assertIn(phrase, output)
            self.assertEqual((p / "draft").read_text(encoding="utf-8"), draft)
            (p / "facts").write_text(" ", encoding="utf-8")
            self.assertEqual(capture("fact-check-prompt", "--facts", str(p / "facts"), "--draft", str(p / "draft"))[0], 2)
            self.assertEqual(capture("fact-check-prompt", "--facts", str(p / "missing"), "--draft", str(p / "draft"))[0], 2)

    def test_judged_matches_both_labels_and_detects_each_mismatch(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as folder:
            p = pathlib.Path(folder) / "labels.jsonl"
            rows = [{"id": "invented-good", "text": PLAIN, "verdict": "khen"}, {"id": "invented-bad", "text": TEASER, "verdict": "che"}]
            def save(data):
                p.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in data), encoding="utf-8")
            save(rows)
            code, output, error = capture("judged", str(p))
            self.assertEqual((code, error), (0, ""))
            self.assertIn("Khớp: 2/2", output)
            self.assertNotIn(PLAIN, output)
            for i in (0, 1):
                bad = [dict(r) for r in rows]
                bad[i]["verdict"] = "che" if i == 0 else "khen"
                save(bad)
                self.assertEqual(capture("judged", str(p))[0], 1)

    def test_judged_rejects_invalid_input_before_partial_table(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as folder:
            p = pathlib.Path(folder) / "labels.jsonl"
            good = {"id": "x", "text": PLAIN, "verdict": "khen"}
            for raw in ("", "{", "[]", json.dumps({**good, "verdict": "maybe"}), json.dumps({**good, "text": " "}), json.dumps(good) + "\n" + json.dumps(good), json.dumps(good) + "\n42"):
                with self.subTest(raw=raw):
                    p.write_text(raw, encoding="utf-8")
                    code, output, _ = capture("judged", str(p))
                    self.assertEqual(code, 2)
                    self.assertEqual(output, "")
            self.assertEqual(capture("judged", str(p.parent / "missing"))[0], 2)


if __name__ == "__main__":
    unittest.main()
