"""Kiểm thử toàn bộ lệnh CLI, bộ dọn rác an toàn và khả năng tương thích ngược."""
from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CLI = str(ROOT / "scripts" / "unslop_cli.py")
LINT = str(ROOT / "scripts" / "unslop_lint.py")


def run_py(script: str, args: list[str], stdin_text: str | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, script, *args],
        input=stdin_text,
        capture_output=True,
        text=True,
        cwd=str(ROOT),
        timeout=30,
    )


class TestCLIAndClean(unittest.TestCase):
    def test_doctor_and_eval_pass(self) -> None:
        r_doc = run_py(CLI, ["doctor", "--json"])
        self.assertEqual(r_doc.returncode, 0, msg=r_doc.stdout + r_doc.stderr)
        d = json.loads(r_doc.stdout)
        self.assertTrue(d["passed"])

        r_eval = run_py(CLI, ["eval", "--json"])
        self.assertEqual(r_eval.returncode, 0, msg=r_eval.stdout + r_eval.stderr)
        ev = json.loads(r_eval.stdout)
        self.assertEqual(ev["passed"], ev["total"])
        self.assertGreaterEqual(ev["total"], 44)
        self.assertEqual(r_eval.stderr.strip(), "", msg="JSON mode phải không in dòng nhắc thả sao vào stderr")

        r_bm = run_py(CLI, ["benchmark", "--json"])
        self.assertEqual(r_bm.returncode, 0, msg=r_bm.stdout + r_bm.stderr)
        bm = json.loads(r_bm.stdout)
        self.assertTrue(bm["passed"])
        self.assertEqual(bm["f1"], 1.0)

    def test_lint_demo_json_sarif_and_stdin(self) -> None:
        r_demo = run_py(CLI, ["lint", "--demo", "--format", "json"])
        self.assertEqual(r_demo.returncode, 1)
        data = json.loads(r_demo.stdout)
        self.assertGreaterEqual(data["slop_score"], 60)

        r_sarif = run_py(CLI, ["lint", "--demo", "--format", "sarif"])
        self.assertEqual(r_sarif.returncode, 1)
        sarif = json.loads(r_sarif.stdout)
        self.assertEqual(sarif["version"], "2.1.0")

        clean_input = "Sáng nay 7h15 mình sửa xong lỗi bảng lương, tiết kiệm 35 phút nhập tay mỗi tuần đấy."
        r_stdin = run_py(CLI, ["lint", "-", "--genre", "social", "--format", "json"], stdin_text=clean_input)
        self.assertEqual(r_stdin.returncode, 0, msg=r_stdin.stdout)

    def test_clean_safe_artifacts(self) -> None:
        dirty = (
            "<think>Internal reasoning here.</think>\n"
            "Chắc chắn rồi! Dưới đây là bản tóm tắt dành cho bạn:\n\n"
            "Doanh thu tháng 11 đạt 420 triệu đồng 【2†source】, tăng 12% so với tháng 10 citeturn0search3.\n\n"
            "Nếu bạn muốn, mình có thể viết thêm bản ngắn hơn!"
        )
        r = run_py(CLI, ["clean", "-"], stdin_text=dirty)
        self.assertEqual(r.returncode, 0)
        self.assertNotIn("<think>", r.stdout)
        self.assertNotIn("Chắc chắn rồi!", r.stdout)
        self.assertNotIn("【2†source】", r.stdout)
        self.assertNotIn("citeturn0search3", r.stdout)
        self.assertNotIn("Nếu bạn muốn", r.stdout)
        self.assertIn("420 triệu đồng", r.stdout)
        self.assertIn("12%", r.stdout)

    def test_voice_archetype_platform_prompt_rules(self) -> None:
        r_vlist = run_py(CLI, ["voice", "list", "--json"])
        self.assertEqual(r_vlist.returncode, 0)
        self.assertGreaterEqual(len(json.loads(r_vlist.stdout)), 82)

        r_vshow = run_py(CLI, ["voice", "show", "CN-11", "--json"])
        self.assertEqual(r_vshow.returncode, 0)
        self.assertEqual(json.loads(r_vshow.stdout)[0]["code"], "CN-11")

        r_alist = run_py(CLI, ["archetype", "list", "--json"])
        self.assertEqual(r_alist.returncode, 0)
        self.assertEqual(len(json.loads(r_alist.stdout)), 14)

        r_amatch = run_py(CLI, ["archetype", "match", "-", "--target-id", "AR-01", "--json"], stdin_text="\"Cloudflare $5/tháng.\"\n\nTới lúc nhận bill $730 vì quên 1 cái index.")
        self.assertEqual(r_amatch.returncode, 0)
        self.assertEqual(json.loads(r_amatch.stdout)["selected"]["id"], "AR-01")

        r_plat = run_py(CLI, ["platform", "-", "--json"], stdin_text="Chắc chắn rồi! Dưới đây là bài viết không chỉ hay mà còn đẹp. Nếu bạn muốn, mình có thể sửa tiếp!")
        self.assertEqual(r_plat.returncode, 0)
        self.assertEqual(json.loads(r_plat.stdout)["platform_hint"]["leaning"], "N1")

        r_prompt = run_py(CLI, ["prompt", "-"], stdin_text="Trong kỷ nguyên số, đây là chìa khóa vàng.")
        self.assertEqual(r_prompt.returncode, 0)
        self.assertIn("LƯỢT 1", r_prompt.stdout)
        self.assertIn("LƯỢT 2", r_prompt.stdout)

        r_rules = run_py(CLI, ["rules", "--json"])
        self.assertEqual(r_rules.returncode, 0)
        self.assertGreaterEqual(len(json.loads(r_rules.stdout)), 45)

    def test_backward_compat_lint_and_voice_extract_file(self) -> None:
        r_compat = run_py(LINT, ["--demo"])
        self.assertEqual(r_compat.returncode, 1)
        self.assertIn("SlopScore", r_compat.stdout)

        with tempfile.TemporaryDirectory() as tmp:
            sample = pathlib.Path(tmp) / "s1.txt"
            out_fp = pathlib.Path(tmp) / "voice.json"
            sample.write_text("Sáng nay mình ngồi sửa lại 3 bảng số liệu, gọn được nửa tiếng đấy.\n\nLàm gọn vậy thấy nhẹ đầu hơn hẳn.", encoding="utf-8")
            r_ext = run_py(CLI, ["voice", "extract", str(sample), "--name", "test-v", "--out", str(out_fp)])
            self.assertEqual(r_ext.returncode, 0)
            self.assertTrue(out_fp.exists())
            self.assertEqual(json.loads(out_fp.read_text(encoding="utf-8"))["name"], "test-v")

    def test_compare_learn_gate_markdown_and_star_cli(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tdir = pathlib.Path(tmp)
            b_file = tdir / "before.md"
            a_file = tdir / "after.md"
            b_file.write_text("Trong kỷ nguyên số, giải pháp toàn diện giảm lỗi từ 12% xuống 3% trong 2 tuần.", encoding="utf-8")
            a_file.write_text("Nhóm vận hành vừa giảm lỗi từ 12% xuống 3% trong 2 tuần nhờ bỏ 1 bước nhập tay.", encoding="utf-8")
            r_cmp = run_py(CLI, ["compare", str(b_file), str(a_file), "--genre", "social", "--format", "json"])
            self.assertEqual(r_cmp.returncode, 0, msg=r_cmp.stdout + r_cmp.stderr)
            self.assertEqual(json.loads(r_cmp.stdout)["verdict"], "IMPROVED")

            r_gmd = run_py(CLI, ["gate", str(a_file), "--genre", "social", "--archetype", "AR-01", "--format", "markdown", "--no-star-prompt"])
            self.assertEqual(r_gmd.returncode, 0, msg=r_gmd.stdout)
            self.assertIn("5 Cổng Xuất Bản", r_gmd.stdout)
            self.assertIn("AgentSea", r_gmd.stdout)

            corpus = tdir / "posts.jsonl"
            lines = [
                json.dumps({
                    "text": f"Sáng nay lúc 7h{10+i} mình dọn xong {i*5} đơn hàng và cắt được 20 phút nhập tay đấy.",
                    "reactions": 300 if i < 2 else 30,
                    "shares": 40 if i < 2 else 2,
                }, ensure_ascii=False)
                for i in range(8)
            ]
            corpus.write_text("\n".join(lines) + "\n", encoding="utf-8")
            out_v = tdir / "learned-voice.json"
            out_a = tdir / "learned-ar.json"
            r_learn = run_py(CLI, ["learn", str(corpus), "--name", "cli-test", "--out-voice", str(out_v), "--out-archetype", str(out_a), "--json"])
            self.assertEqual(r_learn.returncode, 0, msg=r_learn.stdout + r_learn.stderr)
            self.assertTrue(out_v.exists() and out_a.exists())

            r_star = run_py(CLI, ["star", "--status", "--json"])
            self.assertEqual(r_star.returncode, 0)
            st = json.loads(r_star.stdout)
            self.assertEqual(st["repo"], "teddyloco/unslop-text")
            self.assertEqual(st["license"], "Apache-2.0")

            r_tlist = run_py(CLI, ["template", "list", "--json"])
            self.assertEqual(r_tlist.returncode, 0)
            self.assertEqual(json.loads(r_tlist.stdout)["count"], 27)

            r_tcmp = run_py(CLI, ["template", "compose", "--topic", "Kiểm sổ quỹ 18 phút", "--facts", "12 người;4 tiếng xuống 18 phút", "--json"])
            self.assertEqual(r_tcmp.returncode, 0)
            self.assertEqual(json.loads(r_tcmp.stdout)["angle_count"], 5)

            r_bm = run_py(CLI, ["benchmark"])
            self.assertEqual(r_bm.returncode, 0, msg=r_bm.stderr)
            self.assertIn("KET LUAN BENCHMARK: PASS", r_bm.stdout)

    def test_utf8_invalid_oversized_and_empty_inputs(self) -> None:
        def run_bytes(args: list[str], stdin_bytes: bytes | None = None) -> subprocess.CompletedProcess[bytes]:
            return subprocess.run(
                [sys.executable, CLI, *args],
                input=stdin_bytes,
                capture_output=True,
                cwd=str(ROOT),
                timeout=30,
            )

        with tempfile.TemporaryDirectory() as tmp:
            tdir = pathlib.Path(tmp)
            bad_utf8 = tdir / "bad.txt"
            bad_bytes = b"Xin chao \xff\xfe the gioi"
            bad_utf8.write_bytes(bad_bytes)

            # Tệp và stdin UTF-8 lỗi phải đều trả mã thoát 2, không traceback
            for cmd in ("lint", "gate", "clean"):
                r_file = run_bytes([cmd, str(bad_utf8), "--no-star-prompt"])
                self.assertEqual(r_file.returncode, 2, msg=f"{cmd} file: {r_file.stderr}")
                self.assertNotIn(b"Traceback", r_file.stderr)
                r_stdin = run_bytes([cmd, "-", "--no-star-prompt"], stdin_bytes=bad_bytes)
                self.assertEqual(r_stdin.returncode, 2, msg=f"{cmd} stdin: {r_stdin.stderr}")
                self.assertNotIn(b"Traceback", r_stdin.stderr)

            # Đầu vào vượt MAX_TEXT_CHARS (120_000 ký tự) bị chặn ở cả tệp và stdin (gồm cả clean)
            big_bytes = ("a " * 65_000).encode("ascii")  # 130_000 chars
            big_file = tdir / "big.txt"
            big_file.write_bytes(big_bytes)
            for cmd in ("lint", "gate", "clean"):
                r_file = run_bytes([cmd, str(big_file), "--no-star-prompt"])
                self.assertEqual(r_file.returncode, 2, msg=f"{cmd} big file: {r_file.stderr}")
                self.assertNotIn(b"Traceback", r_file.stderr)
                r_stdin = run_bytes([cmd, "-", "--no-star-prompt"], stdin_bytes=big_bytes)
                self.assertEqual(r_stdin.returncode, 2, msg=f"{cmd} big stdin: {r_stdin.stderr}")
                self.assertNotIn(b"Traceback", r_stdin.stderr)

            # HTML có raw > 120_000 ký tự nhưng text thuần ngắn (<= 2 MB) vẫn đọc được; > 2 MB bị chặn
            pad_comment = "<!-- " + ("x" * 130_000) + " -->"
            html_ok = tdir / "page.html"
            html_ok.write_text(f"<html><body>{pad_comment}<p>Hôm nay chốt 3 đơn, tiết kiệm 20 phút.</p></body></html>", encoding="utf-8")
            r_html_ok = run_bytes(["lint", str(html_ok), "--format", "json"])
            self.assertEqual(r_html_ok.returncode, 0, msg=r_html_ok.stderr.decode("utf-8", "replace"))
            html_huge = tdir / "huge.html"
            html_huge.write_bytes(b"<html><!-- " + (b"x" * (2 * 1024 * 1024 + 64)) + b" --></html>")
            r_html_huge = run_bytes(["lint", str(html_huge), "--no-star-prompt"])
            self.assertEqual(r_html_huge.returncode, 2, msg=r_html_huge.stderr)

            # Đầu vào rỗng / chỉ khoảng trắng
            empty_file = tdir / "empty.txt"
            empty_file.write_text("", encoding="utf-8")
            for target_args, inp in (([str(empty_file)], None), (["-"], b""), (["-"], b"  \n\t ")):
                r_lint = run_bytes(["lint", *target_args, "--format", "json"], stdin_bytes=inp)
                self.assertEqual(r_lint.returncode, 0, msg=r_lint.stderr)
                self.assertEqual(json.loads(r_lint.stdout.decode("utf-8"))["metrics"]["total_words"], 0)
                r_gate = run_bytes(["gate", *target_args, "--format", "json"], stdin_bytes=inp)
                self.assertEqual(r_gate.returncode, 1, msg=r_gate.stderr)
                self.assertIn("EMPTY_CONTENT", json.loads(r_gate.stdout.decode("utf-8"))["verdict"])
            r_clean_empty = run_bytes(["clean", "-"], stdin_bytes=b"")
            self.assertEqual(r_clean_empty.returncode, 0)
            self.assertEqual(r_clean_empty.stdout, b"")

    def test_exit_code_2_without_traceback_or_star_nudge(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tdir = pathlib.Path(tmp)
            good = tdir / "good.txt"
            good.write_text("Sáng nay mình chốt 3 đơn, tiết kiệm 20 phút nhập tay đấy.", encoding="utf-8")
            bad_docx = tdir / "broken.docx"
            bad_docx.write_bytes(b"not a zip archive")
            arr_json = tdir / "arr.json"
            arr_json.write_text('["not", "an", "object"]', encoding="utf-8")
            empty_dir = tdir / "empty_dir"
            empty_dir.mkdir()
            out_file = tdir / "cleaned.txt"

            env = {k: v for k, v in os.environ.items() if k not in {"CI", "UNSLOP_NO_STAR_PROMPT"}}
            env["HOME"] = str(tdir / "fakehome")
            env["UNSLOP_HOME"] = str(tdir / "unslop_home")

            def run_env(args: list[str], stdin_text: str | None = None) -> subprocess.CompletedProcess[str]:
                return subprocess.run(
                    [sys.executable, CLI, *args],
                    input=stdin_text,
                    capture_output=True,
                    text=True,
                    cwd=str(ROOT),
                    env=env,
                    timeout=30,
                )

            error_cases = [
                (["lint", str(bad_docx)], None),
                (["gate", str(bad_docx)], None),
                (["lint", str(good), "--config", str(arr_json)], None),
                (["gate", str(good), "--config", str(arr_json)], None),
                (["lint", str(good), "--voice", str(arr_json)], None),
                (["lint", str(good), "--persona", str(arr_json)], None),
                (["lint", str(good), "--fail-above", "-1"], None),
                (["lint", str(good), "--fail-above", "101"], None),
                (["lint", "-", "-"], "abc"),
                (["compare", "-", "-"], "abc"),
                (["clean", "-", "--in-place"], "abc"),
                (["clean", str(good), "--in-place", "--out", str(out_file)], None),
                (["lint", str(empty_dir)], None),
                (["lint", str(tdir / "missing.txt")], None),
                (["clean", str(tdir / "missing.txt")], None),
            ]
            for args, inp in error_cases:
                r = run_env(args, inp)
                self.assertEqual(r.returncode, 2, msg=f"{args} -> rc={r.returncode} stderr={r.stderr!r}")
                self.assertNotIn("Traceback", r.stderr, msg=f"{args} printed traceback")
                self.assertNotIn("★", r.stderr, msg=f"{args} leaked star nudge on error")

            # clean - --out phải ghi ra tệp đích thay vì âm thầm in stdout
            r_out = run_env(["clean", "-", "--out", str(out_file)], stdin_text="<think>x</think>\nChào bạn.\n")
            self.assertEqual(r_out.returncode, 0, msg=r_out.stderr)
            self.assertEqual(out_file.read_text(encoding="utf-8"), "Chào bạn.\n")

    def test_format_json_stable_contract_and_error_envelope(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tdir = pathlib.Path(tmp)
            empty = tdir / "empty.txt"
            empty.write_text("", encoding="utf-8")
            good = tdir / "good.txt"
            good.write_text("Sáng nay mình chốt 3 đơn, tiết kiệm 20 phút nhập tay đấy.", encoding="utf-8")
            slop = tdir / "slop.txt"
            slop.write_text("Trong kỷ nguyên số, đây là chìa khóa vàng mở khóa tiềm năng.", encoding="utf-8")
            bad_utf8 = tdir / "bad.txt"
            bad_utf8.write_bytes(b"abc \xff")
            big = tdir / "big.txt"
            big.write_text("a" * 125_000, encoding="utf-8")
            bad_docx = tdir / "bad.docx"
            bad_docx.write_bytes(b"not-zip")

            # lint --format json: tất định từng byte, khóa đã sắp xếp, và report rỗng đủ khóa như report có chữ
            r_e1 = run_py(CLI, ["lint", str(empty), "--format", "json"])
            r_e2 = run_py(CLI, ["lint", str(empty), "--format", "json"])
            self.assertEqual(r_e1.returncode, 0)
            self.assertEqual(r_e1.stderr.strip(), "")
            self.assertEqual(r_e1.stdout, r_e2.stdout)
            d_empty = json.loads(r_e1.stdout)
            self.assertEqual(list(d_empty.keys()), sorted(d_empty.keys()))

            r_g1 = run_py(CLI, ["lint", str(good), "--format", "json"])
            r_g2 = run_py(CLI, ["lint", str(good), "--format", "json"])
            self.assertEqual(r_g1.returncode, 0)
            self.assertEqual(r_g1.stdout, r_g2.stdout)
            d_good = json.loads(r_g1.stdout)
            self.assertEqual(list(d_good.keys()), sorted(d_good.keys()))
            self.assertEqual(set(d_empty.keys()), set(d_good.keys()))
            self.assertIn("score_breakdown", d_empty)
            self.assertEqual(d_empty["metrics"]["estimated_spoken_seconds"], 0.0)

            # gate & compare --format json: khóa sắp xếp, report rỗng của gate đủ score_breakdown
            r_ge = run_py(CLI, ["gate", str(empty), "--format", "json"])
            self.assertEqual(r_ge.returncode, 1)
            self.assertEqual(r_ge.stderr.strip(), "")
            d_ge = json.loads(r_ge.stdout)
            self.assertEqual(list(d_ge.keys()), sorted(d_ge.keys()))
            self.assertIn("score_breakdown", d_ge["report"])

            r_c1 = run_py(CLI, ["compare", str(slop), str(good), "--format", "json"])
            r_c2 = run_py(CLI, ["compare", str(slop), str(good), "--format", "json"])
            self.assertEqual(r_c1.stdout, r_c2.stdout)
            d_cmp = json.loads(r_c1.stdout)
            self.assertEqual(list(d_cmp.keys()), sorted(d_cmp.keys()))

            # Khi gặp lỗi mã thoát 2 ở chế độ JSON, stdout phải là JSON lỗi hợp lệ có mã ổn định
            err_expectations = [
                (["lint", str(tdir / "missing.txt"), "--format", "json"], "not_found"),
                (["gate", str(bad_utf8), "--format", "json"], "invalid_utf8"),
                (["lint", str(big), "--format", "json"], "input_too_large"),
                (["lint", str(bad_docx), "--format", "json"], "invalid_input"),
                (["compare", "-", "-", "--format", "json"], "invalid_input"),
            ]
            for args, expected_code in err_expectations:
                r = run_py(CLI, args, stdin_text="abc" if "-" in args else None)
                self.assertEqual(r.returncode, 2, msg=f"{args} -> {r.returncode} {r.stderr}")
                self.assertIn("Lỗi:", r.stderr)
                self.assertNotIn("Traceback", r.stderr)
                err_obj = json.loads(r.stdout)
                self.assertEqual(list(err_obj.keys()), sorted(err_obj.keys()))
                self.assertFalse(err_obj["ok"])
                self.assertEqual(err_obj["exit_code"], 2)
                self.assertEqual(err_obj["error"]["code"], expected_code)
                self.assertTrue(err_obj["error"]["message"])
                self.assertTrue(err_obj["version"])


if __name__ == "__main__":
    unittest.main()
