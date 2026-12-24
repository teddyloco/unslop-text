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
import zipfile
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parent.parent
CLI = ROOT / "scripts" / "unslop_cli.py"
sys.path.insert(0, str(ROOT / "scripts"))

import unslop_factory as factory  # noqa: E402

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


SECRET = "nhà cung cấp bột đang đòi nợ"
BASE = (
    "Chị chủ tiệm ghi sót 4 đơn bánh trong sổ.\n"
    'Khách nhắn: "chị ơi bánh của em đâu".\n\n'
    "Mấy đơn đó đều tới lúc chị đang đứng lò, tay dính bột, liếc điện thoại rồi quên.\n"
    "Giờ đóng cửa xong chị mở lại tin nhắn, dò từng cái với sổ.\n"
    "Sổ vẫn là cuốn sổ cũ, bìa dính bột nên lật hơi khó.\n"
    "Hỏi sao không đổi qua phần mềm thì chị cười, nói tay quen rồi, đổi lại mắc công nhập.\n"
    "Cô phụ việc cũng được chỉ cách dò, bữa nào chị về sớm thì cô làm thay.\n"
)
HARMLESS = "Chị tính tuần sau nhờ cô đọc lại giúp một lượt.\n"


def request(**brief) -> dict:
    req = copy.deepcopy(REQUEST)
    req["brief"].update(brief)
    return req


class FactoryBridgeTests(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = pathlib.Path(tmp.name)

    def run_cli(self, *args: str, stdin: str = "", timeout: float = 120) -> tuple[int, dict]:
        env = {k: v for k, v in os.environ.items() if k not in {"CI", "UNSLOP_NO_STAR_PROMPT"}}
        env.update(HOME=str(self.tmp), UNSLOP_HOME=str(self.tmp / "home"), PYTHONIOENCODING="utf-8")
        proc = subprocess.run(
            [sys.executable, str(CLI), "factory", *args], input=stdin, capture_output=True,
            text=True, encoding="utf-8", env=env, cwd=self.tmp, timeout=timeout,
        )
        self.assertEqual(proc.stderr, "")
        return proc.returncode, json.loads(proc.stdout)

    def write(self, name: str, content) -> str:
        path = self.tmp / name
        path.write_text(content if isinstance(content, str) else json.dumps(content, ensure_ascii=False), encoding="utf-8")
        return str(path)

    def write_bytes(self, name: str, content: bytes) -> str:
        path = self.tmp / name
        path.write_bytes(content)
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

    def rules(self, draft: str, req: dict | None = None) -> tuple[str, list[str]]:
        rc, out = self.pack(draft, req)
        self.assertEqual(rc, 0 if out["status"] == "ready" else 1, out)
        return out["status"], sorted({v["rule_id"] for v in out["violations"]})

    def test_base_draft_stays_ready_with_a_harmless_sentence(self) -> None:
        for draft in (BASE, BASE + HARMLESS):
            self.assertEqual(self.rules(draft), ("ready", []))

    def test_pack_passes_advisories_through(self) -> None:
        name = "Nguyễn Thị Giả Định"
        for line in (f"Chị {name} còn nợ tiệm tiền bánh.", f"Chị {name} đang bệnh nên đặt bánh ít ngọt.",
                     f"Chị {name} khiếu nại bánh giao trễ."):
            with self.subTest(line=line):
                rc, out = self.pack(BASE + line, request(channel="script"))  # kênh này chấm hai genre
                self.assertEqual((rc, out["ok"], out["status"], len(out["gates"])), (0, True, "ready", 2), out)
                self.assertEqual([(a["rule_id"], a["snippet"]) for a in out["advisories"]],
                                 [("PII_NAME_SENSITIVE", name)])
                self.assertEqual(set(out["advisories"][0]), {"rule_id", "line", "snippet", "label", "suggestion"})
        self.assertEqual(self.pack(BASE)[1]["advisories"], [])
        rc, out = self.pack(BASE + f"Chị {name} còn nợ 93 nghìn.")
        self.assertEqual((rc, out["status"]), (1, "needs_revision"))
        self.assertEqual([a["rule_id"] for a in out["advisories"]], ["PII_NAME_SENSITIVE"])

    def test_advisories_empty_when_private_fact_or_missing_input(self) -> None:
        secret = "Chị Nguyễn Thị Giả Định còn nợ tiệm tiền bánh"
        req = request()
        req["mix"]["allowed_facts"][1]["value"] = secret
        rc, out = self.pack(f"{BASE}{secret}.", req)
        self.assertEqual(([v["rule_id"] for v in out["violations"]], out["advisories"]), (["FACTORY_PRIVATE_FACT"], []))
        self.assertNotIn("Giả Định", json.dumps(out, ensure_ascii=False))
        req = request()
        del req["brief"]["insight"]
        rc, out = self.pack(f"{BASE}{secret}.", req)
        self.assertEqual((out["status"], out["advisories"]), ("needs_input", []))

    def test_private_fact_in_draft_blocked_without_echo(self) -> None:
        cases = {
            "plain": (SECRET, f"Chưa kể {SECRET}."),
            "trailing_dot": (SECRET + ".", f"Chưa kể {SECRET}, chị rầu."),
            "quotes": (SECRET, 'Chưa kể nhà cung cấp bột "đang đòi nợ".'),
            "zero_width": (SECRET, "Chưa kể nhà cung cấp bột đang đ\u200bòi nợ."),
            "comma": (SECRET, "Chưa kể nhà cung cấp bột, ĐANG đòi_nợ."),
        }
        for name, (value, line) in cases.items():
            with self.subTest(name=name):
                req = request()
                req["mix"]["allowed_facts"][1]["value"] = value
                rc, out = self.pack(BASE + line, req)
                self.assertEqual((rc, out["status"], out["handoff"]), (1, "needs_revision", None))
                self.assertEqual([v["rule_id"] for v in out["violations"]], ["FACTORY_PRIVATE_FACT"])
                self.assertNotIn("đòi", json.dumps(out, ensure_ascii=False))

    def test_private_fact_in_request_text_is_an_error_naming_keys(self) -> None:
        def public(key: str) -> dict:
            req = request()
            req["mix"]["allowed_facts"][0][key] = f"Chuyện {SECRET} hôm qua"
            return req

        def titled() -> dict:
            req = request()
            req["mix"]["title"] = f"Chuyện {SECRET}"
            return req

        cases = {
            "brief.topic": request(topic=f"Chuyện {SECRET}"),
            "brief.insight": request(insight=f"tiệm bị {SECRET} mà không ai hay"),
            "brief.facts[0]": request(facts=[f'"{SECRET}"']),
            "mix.allowed_facts[0].value": public("value"),
            "mix.allowed_facts[0].scope_note": public("scope_note"),
            "mix.title": titled(),
        }
        for key, req in cases.items():
            with self.subTest(key=key):
                req["mix"]["allowed_facts"][1]["value"] = SECRET + "."
                for rc, out in (self.run_cli("brief", "-", stdin=json.dumps(req)), self.pack(BASE, req)):
                    self.assertEqual((rc, out["status"]), (2, "invalid_request"), out)
                    self.assertIn("mix.allowed_facts[1]", out["error"])
                    self.assertIn(key, out["error"])
                    self.assertNotIn("đòi", out["error"])

    def test_title_is_brief_topic_and_unused_mix_title_is_ignored(self) -> None:
        req = request(topic="Dò đơn bánh buổi tối")
        req["mix"]["title"] = f"Chuyện {SECRET}"
        req["mix"]["allowed_facts"][1]["value"] = SECRET
        rc, out = self.pack(BASE, req)
        self.assertEqual(rc, 0, out)
        self.assertEqual(out["handoff"]["title"], "Dò đơn bánh buổi tối")
        self.assertIn("Dò đơn bánh buổi tối", json.dumps(out["handoff"]["unslop_v1"], ensure_ascii=False))
        self.assertNotIn("đòi", json.dumps(out, ensure_ascii=False))

    def test_new_numbers_blocked(self) -> None:
        one_and_a_half = request(facts=[*REQUEST["brief"]["facts"], "tuần đó tiệm thu 1,5 triệu đồng tiền bánh"])
        cases = {
            "ty": ("Tháng đó tiệm lãi 3 tỷ.", None),
            "percent": ("Đơn tăng 0,4%.", None),
            "kind": ("Đơn tăng 4 phần trăm.", None),
            "lone_marker": ("Con số chị nhắc là\n93. Chị nhớ rõ.", None),
            "marker_gap": ("1. Dò sổ.\n93. Chị nhớ rõ.", None),
            "decimal": ("Tuần đó tiệm thu 15 triệu đồng.", one_and_a_half),
            "shorthand": ("Tuần đó tiệm thu 1tr2.", one_and_a_half),
            "weekday_sum": ("Tiệm có 10 triệu tiền lời.", None),
            "weekday_word_sum": ("Tiệm có 10 khách quen.", None),
            "zero_width": ("Tiệm có 9\u200b3 khách quen.", None),
            "scaled_sum": ("Tuần đó tiệm thu 2.500.000.", request(facts=[*REQUEST["brief"]["facts"], "tiệm thu 2 triệu, thêm 500 nghìn"])),
            "length_words": ("Tiệm có 150 khách quen.", request(length_words=150)),
        }
        for name, (line, req) in cases.items():
            with self.subTest(name=name):
                self.assertEqual(self.rules(BASE + line, req), ("needs_revision", ["HV_BRIEF_NEW_NUMBER"]))

    def test_known_numbers_allowed(self) -> None:
        cases = {
            "nghin": ("tiền bột hết 50 nghìn", "Tiền bột hết 50.000 đồng, tức 50k."),
            "trieu": ("tuần đó tiệm thu 1,5 triệu", "Tuần đó tiệm thu 1.500.000 đồng, là 1tr5."),
            "spaced": ("tuần đó tiệm thu 1.200.000 đồng", "Tuần đó tiệm thu 1 triệu 2."),
            "difference": ("chị làm 12 bánh, giao trước 5 cái", "Còn lại 7 cái."),
            "words": ("tiệm có bảy bàn nhỏ", "Tiệm kê 7 bàn nhỏ."),
            "percent": ("đơn online chiếm 40% số đơn", "Đơn online là 40 phần trăm."),
            "list": ("chị làm theo mấy bước", "1. Chị mở lại tin nhắn trong điện thoại.\n2. Chị dò từng đơn với cuốn sổ.\n3. Đơn nào thiếu thì chị ghi bù vào.\n4. Đơn nào giao rồi thì chị gạch đi.\n5. Xong chị đọc lại cả trang một lượt."),
        }
        for name, (fact, line) in cases.items():
            with self.subTest(name=name):
                req = request(facts=[*REQUEST["brief"]["facts"], fact])
                status, rules = self.rules(BASE + line, req)  # danh sách có thể kèm cảnh báo nhịp câu
                self.assertEqual((status, "HV_BRIEF_NEW_NUMBER" in rules), ("ready", False), rules)

    def test_archetype_reaches_the_gate_and_is_validated(self) -> None:
        long = " ".join(["Giờ đóng cửa xong chị mở lại tin nhắn rồi dò từng cái với sổ."] * 4)
        req = request()
        req["mix"]["matrix_combo"] = {"archetype": "AR-14"}
        self.assertNotEqual(self.pack(BASE + long)[1]["violations"], self.pack(BASE + long, req)[1]["violations"])
        req["mix"]["matrix_combo"] = {"archetype": "AR-99"}
        for rc, out in (self.run_cli("brief", "-", stdin=json.dumps(req)), self.pack(BASE, req)):
            self.assertEqual((rc, out["status"]), (2, "invalid_request"))
            self.assertIn("mix.matrix_combo.archetype", out["error"])

    def test_secret_in_request_names_only_the_key(self) -> None:
        token = "ghp_" + "a1B2" * 6
        source = request()
        source["mix"]["post_key"] = token
        for key, req in (("brief.cta", request(cta=f"nhắn {token}")), ("mix.post_key", source)):
            with self.subTest(key=key):
                rc, out = self.run_cli("brief", "-", stdin=json.dumps(req))
                self.assertEqual((rc, out["status"]), (2, "invalid_request"))
                self.assertIn(key, out["error"])
                self.assertNotIn(token, json.dumps(out))

    def test_crlf_normalised_and_corrupt_docx(self) -> None:
        rc, out = self.run_cli("pack", self.write_bytes("d.md", BASE.replace("\n", "\r\n").encode()),
                               "--request", self.write("req.json", REQUEST))
        self.assertEqual((rc, out["handoff"]["caption"]), (0, BASE.strip()))
        good = self.tmp / "tot.docx"
        with zipfile.ZipFile(good, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("word/document.xml", "<w:document>" + "chữ " * 200 + "</w:document>")
        data = bytearray(good.read_bytes())
        start = 30 + len("word/document.xml")
        data[start:start + 8] = b"\xff" * 8
        for content in (b"khong phai zip", bytes(data)):
            rc, out = self.run_cli("pack", self.write_bytes("hong.docx", content),
                                   "--request", self.write("req.json", REQUEST))
            self.assertEqual((rc, out["status"]), (2, "invalid_request"))

    def new_numbers(self, fact: str, line: str) -> list[str]:
        return factory._new_numbers(line, {"facts": [fact]})

    def test_number_reader_blocks(self) -> None:
        shop = "tiệm bán bánh"
        cases = [
            (shop, "Chị nợ 2 trăm triệu."),
            (shop, "Tháng đó tiệm lỗ 3 trăm triệu."),
            (shop, "Khoá học chị mua giá 3 trăm nghìn."),
            (shop, "Khách đặt 3 chục bánh."),
            (shop, "Tiệm lỗ 2 chục triệu."),
            (shop, "Tiệm lãi 2 mươi triệu."),
            (shop, "Chị nợ 3 vạn."),
            (shop, "Tiệm lãi 3 củ."),
            (shop, "Tiệm lãi 3M."),
            (shop, "Tiệm lãi 3b."),
            ("chị mượn 5 triệu 3 tháng chưa trả", "Chị mượn 5,3 triệu chưa trả."),
            ("chị mượn 5,3 triệu", "Chị mượn 5 triệu 3 tháng."  ),
            (REQUEST["mix"]["allowed_facts"][0]["value"], "Chị mất 6 khách quen vì chuyện đó."),
            ("năm ngoái tiệm dời qua đường khác", "Tháng đó tiệm mất 5 khách quen."),
            ("tiệm lãi 1 triệu", "Tiệm lãi 1 triệu rưỡi."),
            ("tiệm lãi mười hai triệu", "Tiệm lãi 2 triệu."),
            ("giá từ 5-7 triệu", "Giá 6 triệu."),
            (shop, "Tiệm lãi **3** triệu."),
            (shop, "Đơn giảm 3%."),
            (shop, "Khách đặt 3 tá bánh."),
            (shop, "Có 2/3 số khách quay lại."),
            (shop, "Tỷ lệ là 1:3."),
            (shop, "Tiệm lãi 3 rưỡi."),
            ("tiệm lãi 1,5 triệu", "Tiệm lãi 1,5 triệu 2."),
            ("tiệm lãi 1,7 triệu", "Tiệm lãi 1,5 triệu 2."),
            ("tiệm lãi 1,5 triệu", "Tiệm lãi 1tr50k."),
            ("tiệm lãi 1 triệu", "Tiệm lãi 1 triệu tư."),
            ("tiệm lãi 1 triệu", "Tiệm lãi 1 triệu 2 mỗi tháng."),
            ("tiệm lãi 1 triệu", "Tiền lãi từ 1 triệu lên 3."),
            ("tiệm lãi 5 triệu", "Tiệm lãi 5 triệu hai trăm nghìn."),
        ]
        for fact, line in cases:
            with self.subTest(line=line, fact=fact):
                self.assertTrue(self.new_numbers(fact, line))

    def test_number_reader_allows(self) -> None:
        cases = [
            ("bánh su 50k một cái", "Bánh su 50k 1 cái."),
            ("chị trả tiền nhà 5 triệu một tháng", "Chị trả tiền nhà 5 triệu 1 tháng."),
            ("phụ việc lãnh 200 nghìn 1 ngày", "Phụ việc lãnh 200 nghìn mỗi ngày."),
            ("bánh su 100k 2 cái", "Bánh su giá 100k."),
            ("chị làm sáu bánh", "Chị làm 6 bánh."),
            ("tiệm thu 1tr2", "Tiệm thu 1,2 triệu."),
            ("tiệm thu 1,2 triệu", "Tiệm thu 1tr2."),
            ("tiệm thu 2 trăm nghìn", "Tiệm thu 200k."),
            ("tiệm thu 200k", "Tiệm thu 2 trăm nghìn."),
            ("tiệm thu 1 triệu rưỡi", "Tiệm thu 1,5 triệu."),
            ("tiệm thu 1,5 triệu", "Tiệm thu 1 triệu rưởi."),
            ("tiệm thu hai triệu", "Tiệm thu 2 triệu."),
            ("giá từ 5-7 triệu", "Giá 5 triệu."),
            ("giá từ 5 đến 7 triệu", "Giá 5 - 7 triệu."),
            ("giá 5 triệu tới 7 triệu", "Giá 5-7 triệu."),
            ("tiệm lãi 1,4 triệu", "Tiệm lãi 1 triệu tư."),
            ("chị bán lúc ba rưỡi chiều", "Chị bán lúc 3 rưỡi chiều."),
            ("tiệm lãi 5 triệu", "Tiệm lãi 5 triệu\n2 khách khen."),
        ]
        for fact, line in cases:
            with self.subTest(line=line, fact=fact):
                self.assertEqual(self.new_numbers(fact, line), [])

    def check(self, blocked: list[tuple[str, str]], allowed: list[tuple[str, str]]) -> None:
        for want, cases in ((True, blocked), (False, allowed)):
            for fact, line in cases:
                with self.subTest(blocked=want, fact=fact, line=line):
                    self.assertEqual(bool(self.new_numbers(fact, line)), want)

    def test_range_left_side_takes_the_unit(self) -> None:
        three, five = "Mỗi tháng tiệm lãi 3 triệu", "Mỗi tháng tiệm lãi 5 triệu"
        self.check([
            (three, "Mỗi tháng tiệm lãi 2-3 triệu."),
            ("đơn tăng 5%", "Đơn tăng 2-5%."),
            ("bánh su 30k", "Bánh su 2-30k."),
            ("tiệm lãi 2-3 triệu", "Tiệm lãi 1, 2, 3 triệu."),
            ("tiệm lãi 2 triệu", "Tiệm lãi 3, 2 triệu."),
            ("4 đơn, 5 triệu", "Tiệm lãi 4-5 triệu."),
            ("Thứ 2, 5 triệu tiền bột", "Tiệm lãi 2 triệu."),
            *((five, f"Tiệm lãi {left} triệu.") for left in (
                "3 đến 5", "4-5", "3 tới 5", "3 — 5", "3 – 5", "3~5", "3 hoặc 5", "3 hay 5", "3 cho đến 5", "3 lên 5",
                "3 và 5", "3, 5", "3 5", "3/5", "3...5", "3 đến gần 5", "3, có khi 5", "3 hoặc là 5",
            )),
        ], [
            ("giá 5-7 triệu", "Giá 5-7 triệu."),
            ("giá 5 triệu tới 7 triệu", "Giá 5-7 triệu."),
            ("giá từ 5 tới 7 triệu", "Giá 5 triệu."),
            (five, "Có 2-3 khách, tiệm lãi 5 triệu."),
            (five, "Có 3 khách hoặc 5 triệu."),
            (five, "Có 3 khách đến 5 triệu."),
            (five, "Lãi 5 triệu và 3 khách mới."),
            (five, "Lãi 5 triệu hoặc 3 khách mới."),
            ("tiệm lãi 2, 3 triệu", "Tiệm lãi 2, 3 triệu."),
            ("Thứ 2, 5 triệu tiền bột", "Thứ 2, 5 triệu tiền bột."),
            ("Năm 2024 lãi 3 triệu", "Năm 2024, hơn 3 triệu."),
        ])

    def test_spelled_compounds_and_ordinals_in_the_brief(self) -> None:
        self.check([
            ("có hai mươi lăm khách", "Có 20 khách."),
            ("có hai mươi hai khách", "Có 20 khách."),
            ("có mười lăm khách", "Có 10 khách."),
            ("có mười sáu khách", "Có 6 khách."),
            ("có một trăm linh năm khách", "Có 100 khách."),
            ("có hai trăm sáu khách", "Có 6 khách."),
            ("giá ba trăm năm mươi nghìn", "Giá 300."),
            ("giá ba trăm năm mươi nghìn", "Giá 50 nghìn."),
            ("giá hai triệu năm trăm nghìn", "Giá 500 nghìn."),
            ("tối thứ sáu khách đông", "Có 6 khách."),
            ("tháng mười khách đông", "Có 10 khách."),
            ("chị đầu tư bánh mới", "Có 4 bánh."),
        ], [
            ("có hai mươi khách", "Có 20 khách."),
            ("giá ba trăm nghìn", "Giá 300 nghìn."),
            ("mỗi tháng năm triệu", "Mỗi tháng 5 triệu."),
        ])

    def test_joined_units_are_one_quantity(self) -> None:
        self.check([
            ("tiệm thu 1 triệu 500 nghìn", "Tiệm thu 500 nghìn."),
            ("tiệm thu 1 triệu 500 nghìn", "Tiệm thu 1 triệu."),
            ("tiệm thu 1 triệu, trả 500 nghìn", "Tiệm thu 1 triệu 500 nghìn."),
        ], [
            ("tiệm thu 1 triệu 500 nghìn", "Tiệm thu 1,5 triệu."),
            ("tiệm thu 1.500.000 đồng", "Tiệm thu 1 triệu 500 nghìn."),
            ("tiệm thu 1 tỷ 200 triệu 500 nghìn", "Tiệm thu 1.200.500.000 đồng."),
            ("tiệm thu 1 triệu\n500 nghìn tiền bột", "Tiền bột 500 nghìn."),
        ])

    def test_currency_and_short_units(self) -> None:
        shop = "tiệm có 3 khách, lãi 5 triệu"
        self.check(
            [(shop, f"Giá {n}.") for n in ("3 đô", "3 usd", "3$", "$3", "3 tỏi", "5 triệu đô", "3trđ", "2-3 đô")],
            [("giá 3 đô", "Giá $3."), ("giá $3", "Giá 3 USD."), ("giá 3 triệu", "Giá 3trđ.")],
        )

    def test_long_number_lists(self) -> None:
        many = " ".join(str(n) for n in range(100, 121))
        self.assertEqual(self.new_numbers(many, "Có 201."), ["201"])
        self.assertEqual(self.new_numbers("100 101", "Có 201."), [])
        text = "9." * 2000 + "9,9"  # mỗi nhóm không được giữ lại cả đoạn khớp
        self.assertLess(sum(len(q.raw) for q in factory._read(text)), 3 * len(text))

    def test_new_scaled_numbers_blocked_through_cli(self) -> None:
        profit = request(facts=[*REQUEST["brief"]["facts"], "Mỗi tháng tiệm lãi 3 triệu"])
        self.assertEqual(self.rules(BASE + "Mỗi tháng tiệm lãi 3 triệu.", profit)[0], "ready")
        for line, req in (("Chị nợ 2 trăm triệu.", None), ("Chị mất 6 khách quen vì chuyện đó.", None),
                          ("Mỗi tháng tiệm lãi 2-3 triệu.", profit), ("Mỗi tháng tiệm lãi 2 đến 3 triệu.", profit)):
            with self.subTest(line=line):
                self.assertEqual(self.rules(BASE + line, req), ("needs_revision", ["HV_BRIEF_NEW_NUMBER"]))

    def test_long_dot_run_does_not_hang(self) -> None:
        draft = self.write("cham.txt", BASE + "Giá 2" + "." * 2000 + " abc 3 triệu.")
        _, out = self.run_cli("pack", draft, "--request", self.write("req.json", REQUEST), timeout=20)
        self.assertEqual(out["status"], "needs_revision")

    def test_gate_verdict_alone_blocks(self) -> None:
        slop = "Trong thời đại công nghệ số hiện nay, việc quản lý đơn hàng đóng vai trò vô cùng quan trọng."
        # ép gói xuất "đạt" để chỉ còn lời phán của cổng chặn bài
        with mock.patch.object(factory.core, "export_content_bundle", return_value={"export_ready": True}):
            out = factory.build_pack(BASE + slop, REQUEST)
        self.assertEqual((out["status"], out["handoff"]), ("needs_revision", None))
        self.assertNotIn("HV_BRIEF_NEW_NUMBER", [v["rule_id"] for v in out["violations"]])

    def test_gate_receives_the_brief(self) -> None:
        _, rules = self.rules("Sổ vẫn là cuốn sổ cũ, bìa dính bột nên lật hơi khó.\n")
        self.assertIn("HV_BRIEF_DETAIL_UNUSED", rules)

    def test_export_not_ready_gives_no_handoff(self) -> None:
        self.assertEqual(factory.build_pack(BASE, REQUEST)["status"], "ready")
        with mock.patch.object(factory.core, "export_content_bundle", return_value={"export_ready": False}):
            out = factory.build_pack(BASE, REQUEST)
        self.assertEqual((out["status"], out["handoff"]), ("needs_revision", None))

    def test_private_text_in_id_field(self) -> None:
        for key in ("post_key", "fact_ids"):
            with self.subTest(key=key):
                req = request()
                req["mix"]["allowed_facts"][1]["value"] = SECRET
                req["mix"][key] = [SECRET] if key == "fact_ids" else SECRET.replace(" ", "-")
                rc, out = self.run_cli("brief", "-", stdin=json.dumps(req))
                self.assertEqual((rc, out["status"]), (2, "invalid_request"))
                self.assertIn(f"mix.{key}", out["error"])
                self.assertNotIn("đòi", out["error"])

    def test_secret_split_by_invisible_character(self) -> None:
        rc, out = self.run_cli("brief", "-", stdin=json.dumps(request(cta="nhắn ghp_\u200b" + "a1B2" * 6)))
        self.assertEqual((rc, out["status"]), (2, "invalid_request"))
        self.assertIn("brief.cta", out["error"])

    def test_unsupported_and_encrypted_docx(self) -> None:
        good = self.tmp / "tot.docx"
        with zipfile.ZipFile(good, "w") as z:
            z.writestr("word/document.xml", "<w:document>chữ</w:document>")
        for name, offset, value in (("nen_la", 10, 99), ("ma_hoa", 8, 1)):
            with self.subTest(name=name):
                data = bytearray(good.read_bytes())
                central = data.index(b"PK\x01\x02")
                data[central + offset] = value  # phương thức nén / cờ mã hoá trong mục lục zip
                data[offset - 2] = value
                rc, out = self.run_cli("pack", self.write_bytes(f"{name}.docx", bytes(data)),
                                       "--request", self.write("req.json", REQUEST))
                self.assertEqual((rc, out["status"]), (2, "invalid_request"))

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

    def test_length_words_superscript_names_the_key(self) -> None:
        rc, out = self.run_cli("brief", "-", stdin=json.dumps(request(length_words="²")))
        self.assertEqual(rc, 2)
        self.assertIn("brief.length_words", out["error"])

    def test_invalid_usage(self) -> None:
        req = self.write("req.json", REQUEST)
        for args in (("pack", "-", "--request", "-"), ("pack", "-"), ("brief", str(self.tmp / "khong-co.json")),
                     ("brief", req, "--la"), ()):
            with self.subTest(args=args):
                rc, out = self.run_cli(*args)
                self.assertEqual((rc, out["status"]), (2, "invalid_request"))


if __name__ == "__main__":
    unittest.main()
