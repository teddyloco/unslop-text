#!/usr/bin/env python3
"""Đường viết `factory brief` / `factory pack` (docs/project/01-SPEC.md). Mọi câu chữ và số liệu đều là bịa để thử."""
from __future__ import annotations

import copy
import hashlib
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CLI = ROOT / "scripts" / "unslop_cli.py"

PRIVATE = "Khoản vay kín của tiệm là 58 triệu"
REQUEST = {
    "schema": "unslop.factory_request.v1",
    "mix": {
        "title": "Sổ đơn bánh của tiệm nhỏ",
        "post_key": "thu-nghiem-01",
        "icp_id": "icp-gia",
        "pain_id": "pain-gia",
        "hook_angle": "khóa thừa, phải bỏ qua",
        "fact_ids": ["F1"],
        "allowed_facts": [
            {"fact_id": "F1", "value": "Tối thứ Sáu chị chủ tiệm ghi sót 4 đơn bánh trong sổ",
             "public_allowed": True, "scope_note": "cấm dùng con số 93%"},
            {"fact_id": "F2", "value": PRIVATE, "public_allowed": False, "scope_note": "ghi chú riêng của F2"},
        ],
    },
    "brief": {
        "facts": ['Khách nhắn nguyên văn: "chị ơi bánh của em đâu"'],
        "audience": "chị chủ tiệm bánh nhỏ tự ghi đơn bằng sổ",
        "reader_mind": "mình nhớ được hết, ghi thêm chỉ tốn công",
        "own_view": "sổ tay vẫn dùng được nếu tối nào cũng đọc lại",
        "insight": "đơn sót phần lớn nằm ở tin nhắn đến lúc đang đứng lò",
    },
}
DRAFT = (
    "Tối thứ Sáu chị chủ tiệm ghi sót 4 đơn bánh trong sổ.\n"
    'Khách nhắn: "chị ơi bánh của em đâu".\n\n'
    "Mấy đơn đó đều tới lúc chị đang đứng lò, tay dính bột, liếc điện thoại rồi quên.\n"
    "Giờ đóng cửa xong chị mở lại tin nhắn, dò từng cái với sổ.\n"
    "Sổ vẫn là cuốn sổ cũ.\n"
)


def request(**brief) -> dict:
    req = copy.deepcopy(REQUEST)
    req["brief"].update(brief)
    return req


class FactoryBridgeTests(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = pathlib.Path(tmp.name)

    def run_cli(self, *args: str, stdin: str = "") -> tuple[int, dict]:
        env = {k: v for k, v in os.environ.items() if k not in {"CI", "UNSLOP_NO_STAR_PROMPT"}}
        env.update(HOME=str(self.tmp), UNSLOP_HOME=str(self.tmp / "home"), PYTHONIOENCODING="utf-8")
        proc = subprocess.run(
            [sys.executable, str(CLI), "factory", *args], input=stdin, capture_output=True,
            text=True, encoding="utf-8", env=env, cwd=self.tmp, timeout=120,
        )
        self.assertEqual(proc.stderr, "")
        return proc.returncode, json.loads(proc.stdout)

    def write(self, name: str, content) -> str:
        path = self.tmp / name
        path.write_text(content if isinstance(content, str) else json.dumps(content, ensure_ascii=False), encoding="utf-8")
        return str(path)

    def pack(self, draft: str, req: dict | None = None) -> tuple[int, dict]:
        return self.run_cli("pack", "-", "--request", self.write("req.json", req or REQUEST), stdin=draft)

    def test_each_missing_slot_needs_input(self) -> None:
        for field in ("topic", "facts", "audience", "reader_mind", "own_view", "insight"):
            with self.subTest(field=field):
                req = request()
                if field == "topic":
                    del req["mix"]["title"]
                elif field == "facts":
                    del req["mix"]["allowed_facts"]
                    del req["brief"]["facts"]
                else:
                    del req["brief"][field]
                rc, out = self.run_cli("brief", "-", stdin=json.dumps(req))
                self.assertEqual((rc, out["status"], out["prompt"]), (1, "needs_input", None))
                self.assertEqual([m["field"] for m in out["missing"]], [field])
                self.assertTrue(out["missing"][0]["question"] and out["missing"][0]["label"])
                rc, out = self.pack(DRAFT, req)
                self.assertEqual((rc, out["status"], out["handoff"], out["gates"]), (1, "needs_input", None, []))

    def test_all_missing_reported_together(self) -> None:
        rc, out = self.run_cli("brief", "-", stdin=json.dumps({"schema": "unslop.factory_request.v1"}))
        self.assertEqual(rc, 1)
        self.assertEqual({m["field"] for m in out["missing"]},
                         {"topic", "facts", "audience", "reader_mind", "own_view", "insight"})

    def test_full_brief_prompt_and_private_fact_hidden(self) -> None:
        rc, out = self.run_cli("brief", self.write("req.json", REQUEST))
        self.assertEqual((rc, out["status"], out["ok"]), (0, "ready", True))
        self.assertEqual(out["excluded_fact_ids"], ["F2"])
        self.assertEqual(out["brief"]["topic"], REQUEST["mix"]["title"])
        self.assertEqual(out["brief"]["facts"][0], REQUEST["brief"]["facts"][0])
        self.assertIn("## PHẠM VI DÙNG SỐ LIỆU", out["prompt"])
        self.assertIn("cấm dùng con số 93%", out["prompt"].split("## PHẠM VI DÙNG SỐ LIỆU")[1])
        self.assertNotIn("93", json.dumps(out["brief"], ensure_ascii=False))
        text = json.dumps(out, ensure_ascii=False)
        self.assertNotIn(PRIVATE, text)
        self.assertNotIn("ghi chú riêng của F2", text)

    def test_end_to_end_brief_draft_pack(self) -> None:
        rc, brief = self.run_cli("brief", self.write("req.json", REQUEST))
        self.assertEqual(rc, 0)
        self.assertIn(REQUEST["brief"]["facts"][0], brief["prompt"])
        rc, out = self.run_cli("pack", self.write("draft.md", DRAFT), "--request", self.write("req.json", REQUEST))
        self.assertEqual((rc, out["status"]), (0, "ready"), out)
        self.assertEqual([g["genre"] for g in out["gates"]], ["social"])
        handoff = out["handoff"]
        self.assertEqual(set(handoff), {"mode", "requires_human_approval", "title", "caption", "genre", "dialect",
                                        "beats", "source", "unslop_v1"})
        self.assertEqual((handoff["mode"], handoff["requires_human_approval"]), ("draft", True))
        self.assertEqual(handoff["caption"], DRAFT.strip())
        self.assertEqual(handoff["beats"], [line for line in DRAFT.splitlines() if line][:4])
        self.assertEqual(handoff["source"], {"post_key": "thu-nghiem-01", "icp_id": "icp-gia",
                                             "pain_id": "pain-gia", "fact_ids": ["F1"]})
        self.assertEqual(handoff["unslop_v1"]["schema"], "unslop.content_bundle.v1")
        self.assertEqual(out["content_sha256"], hashlib.sha256(DRAFT.strip().encode()).hexdigest())
        self.assertNotIn(PRIVATE, json.dumps(out, ensure_ascii=False))

    def test_script_channel_checks_both_genres_and_missing_source(self) -> None:
        req = request(channel="script")
        for key in ("post_key", "icp_id", "pain_id", "fact_ids"):
            del req["mix"][key]
        rc, out = self.pack(DRAFT, req)
        self.assertEqual(rc, 0, out)
        self.assertEqual([g["genre"] for g in out["gates"]], ["script", "social"])
        self.assertEqual(out["handoff"]["source"], {"post_key": None, "icp_id": None, "pain_id": None, "fact_ids": []})

    def test_invented_numbers_blocked(self) -> None:
        for extra in ("Tỷ lệ đúng là 93%.", "Con số chị nhắc là 93.", "Chị mất 250 nghìn tiền bột."):
            with self.subTest(extra=extra):
                rc, out = self.pack(DRAFT + extra)
                self.assertEqual((rc, out["status"], out["handoff"]), (1, "needs_revision", None))
                self.assertIn("HV20", [v["code"] for v in out["violations"]])

    def test_length_words_is_not_an_allowed_number(self) -> None:
        rc, out = self.pack(DRAFT + "Tiệm có 150 khách quen.", request(length_words=150))
        self.assertEqual((rc, out["handoff"]), (1, None))

    def test_private_fact_in_draft_blocked_without_echo(self) -> None:
        req = request()
        req["mix"]["allowed_facts"][1]["value"] = "nhà cung cấp bột đang đòi nợ"
        rc, out = self.pack(DRAFT + "Chưa kể nhà cung cấp bột đang đòi nợ.", req)
        self.assertEqual((rc, out["status"], out["handoff"]), (1, "needs_revision", None))
        self.assertNotIn("đòi nợ", json.dumps(out, ensure_ascii=False))

    def test_empty_draft(self) -> None:
        rc, out = self.pack("  \n")
        self.assertEqual((rc, out["status"], out["handoff"]), (1, "needs_revision", None))

    def test_invalid_requests(self) -> None:
        def mixed(key, value):
            req = request()
            req["mix"][key] = value
            return req

        bad_fact = request()
        bad_fact["mix"]["allowed_facts"][1]["public_allowed"] = "yes"
        cases = {
            "broken": "{",
            "not_object": "[]",
            "schema": {**request(), "schema": "v0"},
            "channel": request(channel="message"),
            "typo": request(insights="gõ nhầm tên khóa"),
            "type": request(audience=5),
            "facts": request(facts="một chuỗi"),
            "length": request(length_words=-1),
            "dialect": {**request(), "dialect": "west"},
            "title": mixed("title", 1),
            "fact_ids": mixed("fact_ids", "F1"),
            "public_allowed": bad_fact,
        }
        for name, content in cases.items():
            with self.subTest(name=name):
                rc, out = self.run_cli("brief", self.write("bad.json", content))
                self.assertEqual((rc, out["status"], out["schema"]), (2, "invalid_request", "unslop.factory_error.v1"))
                self.assertTrue(out["error"])
                self.assertNotIn(PRIVATE, json.dumps(out, ensure_ascii=False))

    def test_invalid_usage(self) -> None:
        req = self.write("req.json", REQUEST)
        for args in (("pack", "-", "--request", "-"), ("pack", "-"), ("brief", str(self.tmp / "khong-co.json")),
                     ("brief", req, "--la"), ()):
            with self.subTest(args=args):
                rc, out = self.run_cli(*args)
                self.assertEqual((rc, out["status"]), (2, "invalid_request"))


if __name__ == "__main__":
    unittest.main()
