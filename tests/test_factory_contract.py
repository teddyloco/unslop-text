"""Hợp đồng tích hợp CLI JSON cho content-factory (plugins/unslop-text).

Khoá 4 trường JSON top-level (`verdict`, `slop_score`, `violations`, `red_zones`)
và mã thoát của lệnh `lint` / `gate --format json` trên 4 thể loại:
`social`, `sales`, `script`, `visual_text`.
"""
from __future__ import annotations

import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import unittest
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
CLI = str(ROOT / "scripts" / "unslop_cli.py")
LINT_COMPAT = str(ROOT / "scripts" / "unslop_lint.py")
BIN_UNSLOP = str(ROOT / "bin" / "unslop")

FACTORY_GENRES = ("social", "sales", "script", "visual_text")
CONTRACT_FIELDS = {"verdict", "slop_score", "violations", "red_zones"}
FINDING_FIELDS = {
    "rule_id",
    "code",
    "dimension",
    "severity",
    "weight",
    "label",
    "snippet",
    "line",
    "col",
    "suggestion",
}
RED_ZONE_IDS = {"RED-1", "RED-2", "RED-3"}
SYNTHETIC_TOKEN = "sk-" + "EXAMPLE" + "0" * 17

FIXTURES: dict[str, dict[str, str]] = {
    "social": {
        "clean": (
            "Tuần trước mình rút thời gian đối chiếu sổ quỹ từ 4 tiếng xuống 18 phút.\n\n"
            "Mình bỏ 3 cột trùng trong bảng Excel cũ.\n\n"
            "Xưởng 5 đến 20 người cứ thử bỏ đúng 3 cột này trước đã."
        ),
        "slop": "Trong kỷ nguyên số, giải pháp tối ưu hóa toàn diện là chìa khóa vàng giúp nâng tầm vị thế.",
        "warn": "Chào các bạn, tuần trước mình giảm lỗi từ 12% xuống 3% nhờ bỏ 2 bước nhập tay.",
    },
    "sales": {
        "clean": (
            "Gói kiểm kho giúp xưởng 12 người rút thời gian đối chiếu từ 4 tiếng xuống 18 phút.\n\n"
            "Bạn bỏ được 3 cột nhập tay trùng lặp ngay trong tuần đầu.\n\n"
            "Giá niêm yết 1,2 triệu/tháng, hoàn tiền trong 14 ngày nếu chưa giảm ít nhất 1 giờ mỗi ngày."
        ),
        "slop": "Chào các bạn, giải pháp toàn diện [Tên sản phẩm] là chìa khóa vàng trong kỷ nguyên số.",
        "warn": "Chào các bạn, gói kiểm kho giá 1,2 triệu/tháng giúp xưởng 12 người tiết kiệm 2 giờ mỗi ngày.",
    },
    "script": {
        "clean": (
            "Mình vừa đốt 18 triệu trong 4 ngày vì sai đúng 1 dòng tiêu đề.\n\n"
            "Lúc đầu mình cứ nghĩ do nhóm khách chưa chuẩn. Đổi 3 tệp mà giá tin vẫn 140 nghìn.\n\n"
            "Tối thứ Năm mở ảnh bìa mới thấy chữ quá nhỏ. Cắt còn 6 chữ, sáng sau giá tụt xuống 34 nghìn."
        ),
        "slop": (
            "Xin chào các bạn đã quay trở lại với kênh! Tuy nhiên giải pháp toàn diện này rất dài "
            "và nhiều chữ khiến người đọc hụt hơi. Đừng quên nhấn like, share và subscribe!"
        ),
        "warn": "Hôm nay nhóm 12 người chốt sổ lúc 17h30. Tuy nhiên vẫn còn 2 đơn chờ đối chiếu.",
    },
    "visual_text": {
        "clean": (
            "4 tiếng đối chiếu sao kê còn 18 phút\n\n"
            "Thẻ 1: Bỏ 3 cột trùng trong bảng Excel cũ.\n\n"
            "Thẻ 2: Chốt sổ lúc 17h30 mỗi ngày."
        ),
        "slop": (
            "BẢY BÍ QUYẾT GIÚP BẠN BÁN HÀNG TỐT HƠN MỖI NGÀY KHÔNG BAO GIỜ MẤT KHÁCH\n\n"
            "/ Tư duy đột phá /\n\n"
            "Đây là chìa khóa vàng [Tên]."
        ),
        "warn": "4 tiếng đối chiếu sao kê còn 18 phút\n\n/ Tư duy thực chiến /",
    },
}


class TestFactoryContract(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = pathlib.Path(self._tmp.name)
        self.env = {
            k: v
            for k, v in os.environ.items()
            if k not in {"CI", "UNSLOP_NO_STAR_PROMPT"}
        }
        self.env["HOME"] = str(self.tmp / "home")
        self.env["UNSLOP_HOME"] = str(self.tmp / "unslop")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _run_cli(
        self,
        args: list[str],
        *,
        stdin_text: str | None = None,
        script: str = CLI,
    ) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, script, *args],
            input=stdin_text,
            capture_output=True,
            text=True,
            cwd=str(self.tmp),
            env=self.env,
            timeout=30,
        )

    def _parse_clean_json(self, proc: subprocess.CompletedProcess[str], ctx: str) -> dict[str, Any]:
        self.assertEqual(proc.stderr, "", msg=f"{ctx}: JSON mode không được ghi stderr: {proc.stderr!r}")
        data = json.loads(proc.stdout)
        self.assertIsInstance(data, dict, msg=f"{ctx}: JSON gốc phải là object")
        return data

    def _assert_contract_shape(self, payload: dict[str, Any], *, expected_genre: str, ctx: str) -> None:
        missing = CONTRACT_FIELDS - set(payload)
        self.assertFalse(missing, msg=f"{ctx}: thiếu trường hợp đồng {sorted(missing)}")
        self.assertEqual(payload.get("genre"), expected_genre, msg=ctx)
        self.assertIsInstance(payload["verdict"], str, msg=ctx)
        self.assertTrue(payload["verdict"].strip(), msg=f"{ctx}: verdict không được rỗng")

        score = payload["slop_score"]
        self.assertIsInstance(score, int, msg=ctx)
        self.assertNotIsInstance(score, bool, msg=ctx)
        self.assertGreaterEqual(score, 0, msg=ctx)
        self.assertLessEqual(score, 100, msg=ctx)

        violations = payload["violations"]
        self.assertIsInstance(violations, list, msg=ctx)
        for item in violations:
            self.assertIsInstance(item, dict, msg=ctx)
            self.assertTrue(FINDING_FIELDS <= set(item), msg=f"{ctx}: thiếu khóa violation: {item}")
            self.assertIsInstance(item["line"], int, msg=ctx)
            self.assertIsInstance(item["col"], int, msg=ctx)

        red_zones = payload["red_zones"]
        self.assertIsInstance(red_zones, list, msg=ctx)
        for rz in red_zones:
            self.assertIsInstance(rz, dict, msg=ctx)
            self.assertTrue((FINDING_FIELDS | {"zone"}) <= set(rz), msg=f"{ctx}: thiếu khóa red_zone: {rz}")
            self.assertIn(rz["zone"], RED_ZONE_IDS, msg=f"{ctx}: mã vùng đỏ lạ: {rz['zone']!r}")

    def test_lint_json_contract_all_genres(self) -> None:
        for genre in FACTORY_GENRES:
            with self.subTest(genre=genre):
                r_clean = self._run_cli(
                    ["lint", "-", "--genre", genre, "--format", "json"],
                    stdin_text=FIXTURES[genre]["clean"],
                )
                self.assertEqual(r_clean.returncode, 0, msg=r_clean.stdout + r_clean.stderr)
                d_clean = self._parse_clean_json(r_clean, f"lint/{genre}/clean")
                self._assert_contract_shape(d_clean, expected_genre=genre, ctx=f"lint/{genre}/clean")
                self.assertEqual(d_clean["verdict"], "PASS")
                self.assertTrue(d_clean["passed"])
                self.assertEqual(d_clean["violations"], [])
                self.assertEqual(d_clean["violations"], d_clean["findings"])
                self.assertEqual(d_clean["red_zones"], [])

                r_slop = self._run_cli(
                    ["lint", "-", "--genre", genre, "--format", "json"],
                    stdin_text=FIXTURES[genre]["slop"],
                )
                self.assertEqual(r_slop.returncode, 1, msg=r_slop.stdout + r_slop.stderr)
                d_slop = self._parse_clean_json(r_slop, f"lint/{genre}/slop")
                self._assert_contract_shape(d_slop, expected_genre=genre, ctx=f"lint/{genre}/slop")
                self.assertEqual(d_slop["verdict"], "FAIL")
                self.assertFalse(d_slop["passed"])
                self.assertGreater(len(d_slop["violations"]), 0)
                self.assertEqual(d_slop["violations"], d_slop["findings"])
                self.assertEqual(d_slop["red_zones"], [])

                r_warn = self._run_cli(
                    ["lint", "-", "--genre", genre, "--format", "json"],
                    stdin_text=FIXTURES[genre]["warn"],
                )
                self.assertEqual(r_warn.returncode, 0, msg=r_warn.stdout + r_warn.stderr)
                d_warn = self._parse_clean_json(r_warn, f"lint/{genre}/warn")
                self._assert_contract_shape(d_warn, expected_genre=genre, ctx=f"lint/{genre}/warn")
                self.assertEqual(d_warn["verdict"], "PASS")
                self.assertGreaterEqual(len(d_warn["violations"]), 1)

                r_strict = self._run_cli(
                    ["lint", "-", "--genre", genre, "--format", "json", "--strict"],
                    stdin_text=FIXTURES[genre]["warn"],
                )
                self.assertEqual(r_strict.returncode, 1, msg=r_strict.stdout + r_strict.stderr)
                d_strict = self._parse_clean_json(r_strict, f"lint/{genre}/strict")
                self._assert_contract_shape(d_strict, expected_genre=genre, ctx=f"lint/{genre}/strict")
                self.assertEqual(d_strict["verdict"], "FAIL")

                r_empty = self._run_cli(
                    ["lint", "-", "--genre", genre, "--format", "json"],
                    stdin_text="",
                )
                self.assertEqual(r_empty.returncode, 0, msg=r_empty.stdout + r_empty.stderr)
                d_empty = self._parse_clean_json(r_empty, f"lint/{genre}/empty")
                self._assert_contract_shape(d_empty, expected_genre=genre, ctx=f"lint/{genre}/empty")
                self.assertEqual(d_empty["verdict"], "PASS")
                self.assertEqual(d_empty["slop_score"], 0)
                self.assertEqual(d_empty["violations"], [])
                self.assertEqual(d_empty["red_zones"], [])

    def test_lint_json_red_zones_and_no_redundancy_false_positive(self) -> None:
        red_text = f"Khóa {SYNTHETIC_TOKEN} và gói cam kết ra đơn 100% trong 7 ngày."
        for genre in FACTORY_GENRES:
            with self.subTest(genre=genre):
                proc = self._run_cli(
                    ["lint", "-", "--genre", genre, "--format", "json"],
                    stdin_text=red_text,
                )
                self.assertEqual(proc.returncode, 1, msg=proc.stdout + proc.stderr)
                data = self._parse_clean_json(proc, f"lint/{genre}/red")
                self._assert_contract_shape(data, expected_genre=genre, ctx=f"lint/{genre}/red")
                self.assertEqual(data["verdict"], "FAIL")
                self.assertEqual({rz["zone"] for rz in data["red_zones"]}, {"RED-1", "RED-3"})
                self.assertEqual(
                    {rz["rule_id"] for rz in data["red_zones"]},
                    {"RED1_UNVERIFIED_MONEY_CLAIM", "RED3_SECRET_LEAK"},
                )

        # RED_LOW_ENTROPY_COMPRESS có code="RED2" nhưng thuộc dimension="redundancy", KHÔNG phải Vùng Đỏ
        rep_text = "Kho còn 5 thùng chưa dán mã, ai rảnh dán giùm\n" * 20
        proc_rep = self._run_cli(
            ["lint", "-", "--genre", "social", "--format", "json"],
            stdin_text=rep_text,
        )
        self.assertEqual(proc_rep.returncode, 0, msg=proc_rep.stdout + proc_rep.stderr)
        d_rep = self._parse_clean_json(proc_rep, "lint/social/redundancy")
        self._assert_contract_shape(d_rep, expected_genre="social", ctx="lint/social/redundancy")
        self.assertIn("RED_LOW_ENTROPY_COMPRESS", {v["rule_id"] for v in d_rep["violations"]})
        self.assertEqual(d_rep["red_zones"], [])

    def test_lint_json_multi_file_prompt_and_compat_entrypoints(self) -> None:
        ok_file = self.tmp / "ok.md"
        bad_file = self.tmp / "bad.md"
        ok_file.write_text(FIXTURES["social"]["clean"], encoding="utf-8")
        bad_file.write_text(FIXTURES["social"]["slop"], encoding="utf-8")

        r_batch = self._run_cli(["lint", str(ok_file), str(bad_file), "--genre", "social", "--format", "json"])
        self.assertEqual(r_batch.returncode, 1, msg=r_batch.stdout + r_batch.stderr)
        d_batch = self._parse_clean_json(r_batch, "lint/batch")
        self.assertEqual(d_batch["count"], 2)
        self.assertEqual(len(d_batch["reports"]), 2)
        for rep, expected_verdict in zip(d_batch["reports"], ("PASS", "FAIL")):
            self._assert_contract_shape(rep, expected_genre="social", ctx=f"lint/batch/{expected_verdict}")
            self.assertEqual(rep["verdict"], expected_verdict)

        r_prompt = self._run_cli(["lint", str(bad_file), "--genre", "social", "--format", "json", "--prompt"])
        self.assertEqual(r_prompt.returncode, 1)
        d_prompt = self._parse_clean_json(r_prompt, "lint/prompt")
        self._assert_contract_shape(d_prompt, expected_genre="social", ctx="lint/prompt")
        self.assertIn("rewrite_prompt", d_prompt)

        vis_file = self.tmp / "card.md"
        vis_file.write_text(FIXTURES["visual_text"]["clean"], encoding="utf-8")
        for script, argv in (
            (BIN_UNSLOP, ["lint", str(vis_file), "--genre", "visual_text", "--format", "json"]),
            (LINT_COMPAT, [str(vis_file), "--genre", "visual_text", "--format", "json"]),
        ):
            r = self._run_cli(argv, script=script)
            self.assertEqual(r.returncode, 0, msg=r.stdout + r.stderr)
            d = self._parse_clean_json(r, script)
            self._assert_contract_shape(d, expected_genre="visual_text", ctx=script)
            self.assertEqual(d["verdict"], "PASS")

    def test_gate_json_contract_all_genres(self) -> None:
        for genre in FACTORY_GENRES:
            with self.subTest(genre=genre):
                r_clean = self._run_cli(
                    ["gate", "-", "--genre", genre, "--format", "json"],
                    stdin_text=FIXTURES[genre]["clean"],
                )
                self.assertEqual(r_clean.returncode, 0, msg=r_clean.stdout + r_clean.stderr)
                d_clean = self._parse_clean_json(r_clean, f"gate/{genre}/clean")
                self._assert_contract_shape(d_clean, expected_genre=genre, ctx=f"gate/{genre}/clean")
                self.assertTrue(d_clean["passed"])
                self.assertEqual(d_clean["verdict"], "XUẤT BẢN (PASS 5/5)")
                self.assertEqual(len(d_clean["gates"]), 5)
                self.assertTrue(all(g["passed"] for g in d_clean["gates"]))
                self.assertEqual(d_clean["violations"], [])
                self.assertEqual(d_clean["violations"], d_clean["report"]["findings"])
                self.assertEqual(d_clean["red_zones"], [])

                r_slop = self._run_cli(
                    ["gate", "-", "--genre", genre, "--format", "json"],
                    stdin_text=FIXTURES[genre]["slop"],
                )
                self.assertEqual(r_slop.returncode, 1, msg=r_slop.stdout + r_slop.stderr)
                d_slop = self._parse_clean_json(r_slop, f"gate/{genre}/slop")
                self._assert_contract_shape(d_slop, expected_genre=genre, ctx=f"gate/{genre}/slop")
                self.assertFalse(d_slop["passed"])
                self.assertTrue(d_slop["verdict"].startswith("SỬA TIẾP"), msg=d_slop["verdict"])
                self.assertGreater(len(d_slop["violations"]), 0)
                self.assertEqual(d_slop["violations"], d_slop["report"]["findings"])
                self.assertEqual(d_slop["red_zones"], [])

                r_empty = self._run_cli(
                    ["gate", "-", "--genre", genre, "--format", "json"],
                    stdin_text="   \n",
                )
                self.assertEqual(r_empty.returncode, 1, msg=r_empty.stdout + r_empty.stderr)
                d_empty = self._parse_clean_json(r_empty, f"gate/{genre}/empty")
                self._assert_contract_shape(d_empty, expected_genre=genre, ctx=f"gate/{genre}/empty")
                self.assertFalse(d_empty["passed"])
                self.assertTrue(d_empty["verdict"].startswith("EMPTY_CONTENT"), msg=d_empty["verdict"])
                self.assertEqual(d_empty["slop_score"], 0)
                self.assertEqual(d_empty["violations"], [])
                self.assertEqual(d_empty["red_zones"], [])

        post_file = self.tmp / "post.md"
        post_file.write_text(FIXTURES["sales"]["clean"], encoding="utf-8")
        r_bin = self._run_cli(
            ["gate", str(post_file), "--genre", "sales", "--format", "json"],
            script=BIN_UNSLOP,
        )
        self.assertEqual(r_bin.returncode, 0, msg=r_bin.stdout + r_bin.stderr)
        d_bin = self._parse_clean_json(r_bin, "bin/gate/sales")
        self._assert_contract_shape(d_bin, expected_genre="sales", ctx="bin/gate/sales")

    def test_gate_json_red_zones_and_no_redundancy_false_positive(self) -> None:
        red_text = f"Khóa {SYNTHETIC_TOKEN} và gói cam kết ra đơn 100% trong 7 ngày."
        for genre in FACTORY_GENRES:
            with self.subTest(genre=genre):
                proc = self._run_cli(
                    ["gate", "-", "--genre", genre, "--format", "json"],
                    stdin_text=red_text,
                )
                self.assertEqual(proc.returncode, 1, msg=proc.stdout + proc.stderr)
                data = self._parse_clean_json(proc, f"gate/{genre}/red")
                self._assert_contract_shape(data, expected_genre=genre, ctx=f"gate/{genre}/red")
                self.assertFalse(data["passed"])
                self.assertFalse(data["gates"][3]["passed"])
                self.assertEqual({rz["zone"] for rz in data["red_zones"]}, {"RED-1", "RED-3"})
                self.assertEqual(
                    {rz["rule_id"] for rz in data["red_zones"]},
                    {"RED1_UNVERIFIED_MONEY_CLAIM", "RED3_SECRET_LEAK"},
                )
                for rz in data["red_zones"]:
                    stripped = {k: v for k, v in rz.items() if k != "zone"}
                    self.assertIn(stripped, data["violations"])

        rep_text = "Kho còn 5 thùng chưa dán mã, ai rảnh dán giùm\n" * 20
        proc_rep = self._run_cli(
            ["gate", "-", "--genre", "social", "--format", "json"],
            stdin_text=rep_text,
        )
        self.assertEqual(proc_rep.returncode, 0, msg=proc_rep.stdout + proc_rep.stderr)
        d_rep = self._parse_clean_json(proc_rep, "gate/social/redundancy")
        self._assert_contract_shape(d_rep, expected_genre="social", ctx="gate/social/redundancy")
        self.assertIn("RED_LOW_ENTROPY_COMPRESS", {v["rule_id"] for v in d_rep["violations"]})
        self.assertEqual(d_rep["red_zones"], [])

    def test_exit_code_2_on_invalid_input_and_genre(self) -> None:
        missing = str(self.tmp / "does-not-exist.md")
        empty_dir = self.tmp / "empty-dir"
        empty_dir.mkdir()
        cases = [
            (["lint", missing, "--genre", "social", "--format", "json"], None),
            (["gate", missing, "--genre", "social", "--format", "json"], None),
            (["lint", "-", "--genre", "unknown_genre", "--format", "json"], "abc"),
            (["gate", "-", "--genre", "unknown_genre", "--format", "json"], "abc"),
            (["lint", str(empty_dir), "--genre", "social", "--format", "json"], None),
            (["gate", str(empty_dir), "--genre", "social", "--format", "json"], None),
        ]
        for argv, stdin_text in cases:
            with self.subTest(argv=argv):
                proc = self._run_cli(argv, stdin_text=stdin_text)
                self.assertEqual(proc.returncode, 2, msg=proc.stdout + proc.stderr)
                self.assertTrue(proc.stderr.strip(), msg=f"{argv}: thiếu thông báo lỗi stderr")

    def test_factory_contract_doc_exists_and_matches_real_output(self) -> None:
        doc_path = ROOT / "docs" / "factory-contract.md"
        self.assertTrue(doc_path.exists(), msg="Thiếu docs/factory-contract.md")
        text = doc_path.read_text(encoding="utf-8")
        lines = text.splitlines()
        # Phần lint/gate giữ trần 60 dòng; mục "Đường viết" (docs/project/01-SPEC.md) có trần riêng.
        core_part, _, writing_part = text.partition("\n## Đường viết")
        self.assertLessEqual(len(core_part.splitlines()), 60, msg="docs/factory-contract.md: phần lint/gate vượt 60 dòng")
        self.assertLessEqual(len(writing_part.splitlines()), 60, msg="docs/factory-contract.md: mục Đường viết vượt 60 dòng")
        for token in (*FACTORY_GENRES, *CONTRACT_FIELDS, "`0`", "`1`", "`2`"):
            self.assertIn(token, text, msg=f"docs/factory-contract.md thiếu mục {token!r}")

        json_blocks = [json.loads(m.group(1)) for m in re.finditer(r"```json\n(.*?)\n```", text, re.S)]
        self.assertGreaterEqual(len(json_blocks), 2, msg="Cần ít nhất 2 ví dụ JSON thật trong docs/factory-contract.md")
        keys = ("genre", "passed", "verdict", "slop_score", "violations", "red_zones")
        expected_runs = [
            (
                ["gate", "-", "--genre", "social", "--format", "json"],
                "Tuần trước mình rút thời gian đối chiếu sổ quỹ từ 4 tiếng xuống 18 phút.\n",
                0,
            ),
            (
                ["lint", "-", "--genre", "sales", "--format", "json"],
                "Gói học cam kết ra đơn 100% trong 7 ngày.\n",
                1,
            ),
        ]
        for block, (argv, stdin_text, expected_rc) in zip(json_blocks, expected_runs):
            proc = self._run_cli(argv, stdin_text=stdin_text)
            self.assertEqual(proc.returncode, expected_rc, msg=proc.stdout + proc.stderr)
            real = self._parse_clean_json(proc, f"doc/{argv[0]}")
            self._assert_contract_shape(block, expected_genre=argv[3], ctx=f"doc/{argv[0]}")
            self.assertEqual(block, {k: real[k] for k in keys}, msg=f"Ví dụ JSON {argv[0]} lệch kết quả chạy thật")


if __name__ == "__main__":
    unittest.main()
