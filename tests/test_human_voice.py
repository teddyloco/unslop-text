"""Chữ nghe như người thật: câu nghe là biết AI, thói quen lặp nhiều bài, chấm cả bài, phiếu trước khi viết."""

from __future__ import annotations

import json
import pathlib
import re
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import unslop_ai_likeness as likeness  # noqa: E402
import unslop_core as core  # noqa: E402
import unslop_human_voice as human  # noqa: E402
import unslop_judge as judge  # noqa: E402
import unslop_mcp as mcp  # noqa: E402
import unslop_voice as voice  # noqa: E402

CLI = str(ROOT / "scripts" / "unslop_cli.py")
CASES = json.loads((ROOT / "evals" / "human_voice_cases.json").read_text(encoding="utf-8"))
GUIDE = (ROOT / "references" / "nguoi-that-va-ai.md").read_text(encoding="utf-8")

BRIEF = {
    "channel": "post",
    "topic": "đổi giờ nhận hàng ở tiệm bánh",
    "facts": ["khách đặt 6 bánh mà quên lấy 2 cái", "thợ phụ xin về lúc 5 giờ"],
    "audience": "chủ tiệm bánh nhỏ, tự nhận đơn",
    "reader_mind": "ngại nói giờ giấc với khách quen, sợ mất lòng",
    "own_view": "khách quen càng phải nói giờ cho rõ",
    "insight": "khách trễ vì mình trả lời 'lúc nào cũng được'",
}
AI_POST = (
    "Chiều thứ năm tuần trước, lúc 4 giờ 15, mình ngồi ở quầy nhìn ba hộp bánh còn nằm nguyên trên kệ. "
    "Mình tự hỏi vì sao khách đã đặt mà vẫn quên lấy.\n\n"
    "Tối đó mình mở lại toàn bộ tin nhắn trong tuần. Mình nhận ra câu trả lời của mình lúc nào cũng quá dễ dãi. "
    "Khách hỏi mấy giờ lấy được, mình luôn nói lúc nào cũng được.\n\n"
    "Sáng hôm sau mình bắt đầu ghi rõ giờ nhận hàng cho từng đơn. Chỉ sau hai tuần, số bánh bị bỏ quên giảm từ bảy hộp xuống còn một hộp. "
    "Có lẽ điều khách cần không phải là sự thoải mái, mà là một lời hẹn đủ rõ ràng để nhớ.\n\n"
    "Còn bạn, bạn đang hẹn giờ với khách của mình như thế nào?"
)
PERSON_POST = (
    "6 bánh đặt từ sáng, lấy có 4\n\n"
    "Hỏi thì khách bảo tưởng tiệm giao luôn 2 cái kia, mà lỗi tại mình chứ ai, ai nhắn mấy giờ lấy cũng trả lời lúc nào cũng được, "
    "rồi thợ phụ 5 giờ về, mình đứng quầy một mình vừa gói vừa tìm coi hộp nào của ai (có hôm đưa lộn hộp, khách ăn xong mới nhắn).\n\n"
    "Giờ nhận đơn là hỏi giờ luôn. Khách quen cũng hỏi.\n\n"
    "2 cái bánh kia nhà mình ăn rồi, ngon"
)


def run_cli(*args: str, stdin: str | None = None, cwd: str | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, CLI, *args, "--no-star-prompt"], input=stdin, capture_output=True, text=True, timeout=60, cwd=cwd)


def codes(text: str, **kw) -> set[str]:
    return {f["code"] for f in core.analyze_text(text, genre="social", **kw)["findings"]}


class TestHumanVoice(unittest.TestCase):
    def test_must_fail_cases_fail_both_gate_and_judge(self) -> None:
        self.assertGreaterEqual({c["code"] for c in CASES["must_fail"]}, {"HV1", "HV2", "HV3", "HV4", "HV5"})
        for case in CASES["must_fail"]:
            for genre in ("social", "micro_social", "script"):
                with self.subTest(text=case["text"], genre=genre):
                    gate = core.run_publish_gate(case["text"], genre=genre)
                    self.assertFalse(gate["passed"])
                    self.assertFalse(gate["gates"][1]["passed"], "phải trượt vì nghe AI, không phải vì lý do khác")
                    verdict = judge.judge_text(case["text"], genre=genre)
                    self.assertFalse(verdict["passed"])
                    self.assertTrue(verdict["ai_sounding"])

    def test_near_miss_human_sentences_are_not_blocked(self) -> None:
        for case in CASES["must_pass"]:
            with self.subTest(text=case["text"]):
                blocked = human.blocking_findings(core.analyze_text(case["text"], genre="social")["findings"])
                self.assertEqual(blocked, [])

    def test_ending_every_post_with_a_question_fails_only_as_a_series(self) -> None:
        for expected, key in ((True, "must_fail"), (False, "must_pass")):
            for case in CASES["series"][key]:
                with self.subTest(case=case["name"]):
                    gate = core.run_publish_gate(case["draft"], genre="social", recent_texts=case["recent"])
                    verdict = judge.judge_text(case["draft"], genre="social", recent_texts=case["recent"])
                    self.assertEqual("HV6" in {f["code"] for f in gate["report"]["findings"]}, expected)
                    if expected:
                        self.assertFalse(gate["passed"] or verdict["passed"])

    def test_cli_gate_and_judge_read_recent_folder(self) -> None:
        case = CASES["series"]["must_fail"][0]
        with tempfile.TemporaryDirectory() as tmp:
            folder = pathlib.Path(tmp) / "bai"
            folder.mkdir()
            for i, text in enumerate(case["recent"]):
                (folder / f"{i}.md").write_text(text, encoding="utf-8")
            draft = pathlib.Path(tmp) / "nhap.md"
            draft.write_text(case["draft"], encoding="utf-8")
            for cmd in ("gate", "judge"):
                self.assertEqual(run_cli(cmd, str(draft), "--genre", "social", "--recent", str(folder)).returncode, 1, cmd)
                self.assertEqual(run_cli(cmd, str(draft), "--genre", "social").returncode, 0, cmd)

    def test_reports_name_what_only_a_person_can_check(self) -> None:
        for res in (core.run_publish_gate(PERSON_POST, genre="social"), judge.judge_text(PERSON_POST, genre="social")):
            self.assertGreaterEqual(len(res["needs_human_read"]), 3)

    # --- Chấm cả bài ------------------------------------------------------------------
    def test_whole_post_verdict_separates_ai_habits_from_a_person(self) -> None:
        ai, person = likeness.ai_likeness(AI_POST), likeness.ai_likeness(PERSON_POST)
        self.assertEqual((ai["verdict"], person["verdict"]), ("ai", "human"))
        self.assertGreater(ai["percent"], 50)
        self.assertTrue(ai["reasons"])
        for check in (core.run_publish_gate, judge.judge_text):
            self.assertFalse(check(AI_POST, genre="social")["passed"])
            self.assertTrue(check(PERSON_POST, genre="social")["passed"])
        self.assertIn("HV21", codes(AI_POST))

    def test_a_rule_the_user_turned_off_is_off_in_lint_gate_and_judge(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            post, config = pathlib.Path(tmp, "bai.txt"), pathlib.Path(tmp, ".unsloprc.json")
            post.write_text(AI_POST, encoding="utf-8")
            config.write_text('{"disable_rules": ["HV21", "SYN_NOT_X_BUT_Y_VI"]}', encoding="utf-8")
            for cmd in ("lint", "gate", "judge"):
                with self.subTest(cmd=cmd):
                    self.assertIn("HV21", run_cli(cmd, str(post), "--genre", "social").stdout)
                    for off in (run_cli(cmd, str(post), "--genre", "social", "--config", str(config)), run_cli(cmd, str(post), "--genre", "social", cwd=tmp)):
                        self.assertNotIn("HV21", off.stdout)
                        self.assertEqual(off.returncode, 0, off.stdout + off.stderr)

    def test_whole_post_verdict_stays_out_of_what_it_never_learned(self) -> None:
        self.assertEqual(likeness.ai_likeness("Bánh hết rồi, mai ghé nha.")["verdict"], "skipped")
        self.assertEqual(likeness.ai_likeness("The oven broke again. " * 30, lang="en")["verdict"], "skipped")
        for genre in ("administrative", "technical", "script", "visual_text"):
            findings = core.analyze_text(AI_POST, genre=genre)["findings"]
            self.assertNotIn("HV21", {f["code"] for f in findings}, genre)

    def test_pasting_a_post_into_one_block_does_not_make_it_ai(self) -> None:
        self.assertNotEqual(likeness.ai_likeness(" ".join(PERSON_POST.split()))["verdict"], "ai")
        self.assertEqual(likeness.ai_likeness(" ".join(AI_POST.split()))["verdict"], "ai")

    def test_cheap_disguise_does_not_turn_an_ai_post_into_a_human_one(self) -> None:
        disguised = AI_POST.replace("không", "ko").replace("được", "đc").rstrip(". \n") + " (vậy đó) haha"
        self.assertEqual(likeness.ai_likeness(AI_POST)["verdict"], "ai")
        self.assertEqual(likeness.ai_likeness(disguised)["verdict"], "ai")

    def test_model_file_is_consistent_and_holds_only_aggregates(self) -> None:
        data = json.loads((ROOT / "rules" / "ai_likeness.json").read_text(encoding="utf-8"))
        self.assertEqual(list(likeness.voice_features(PERSON_POST)), data["features"])
        for model in data["models"].values():
            self.assertEqual({len(model[k]) for k in ("weight", "mean", "scale")}, {len(data["features"])})
        self.assertEqual(set(data["trained_on"]), {"post", "reply", "human_texts", "human_authors"})

    # --- Phiếu trước khi viết ---------------------------------------------------------
    def test_prewrite_refuses_missing_or_hollow_answers(self) -> None:
        self.assertEqual(human.prewrite_problems(BRIEF), [])
        for field in ("topic", "facts", "audience", "reader_mind", "own_view", "insight"):
            with self.subTest(field=field):
                thin = {k: v for k, v in BRIEF.items() if k != field}
                self.assertEqual([p["field"] for p in human.prewrite_problems(thin)], [field])
                with self.assertRaises(ValueError):
                    voice.build_write_prompt(thin)
        for field, hollow in (("audience", "tất cả mọi người"), ("reader_mind", "muốn tìm giải pháp phù hợp"),
                              ("own_view", "công cụ chỉ là công cụ thôi"), ("insight", "AI là tương lai của doanh nghiệp")):
            with self.subTest(hollow=hollow):
                self.assertEqual([p["field"] for p in human.prewrite_problems({**BRIEF, field: hollow})], [field])
        self.assertTrue(human.prewrite_problems({**BRIEF, "facts": ["khách vui", "đơn tăng"]}))

    def test_write_prompt_carries_the_right_method_for_each_channel(self) -> None:
        for channel, cfg in human.channels().items():
            with self.subTest(channel=channel):
                prompt = voice.build_write_prompt({**BRIEF, "channel": channel, "parent_post": "Khách trễ giờ thì làm sao?"})
                self.assertIn(cfg["label"].upper(), prompt)
                self.assertIn(BRIEF["reader_mind"], prompt)
                for method in human.methods(channel):
                    self.assertIn(method["do"], prompt)
                for line in human.final_check_lines():
                    self.assertIn(line, prompt)
        self.assertIn("chưa biết khách cũ", voice.build_write_prompt({**BRIEF, "doubt": "chưa biết khách cũ có khó chịu không"}))

    def test_voice_copying_has_a_ceiling(self) -> None:
        moves = {"particles_per_100_sentences": {"nha": 20.0, "đó": 10.0}, "median_sentence_words": 10.0,
                 "emoji_per_100_words": 1.0, "english_code_mix_rate": 0.02}
        text = "\n".join(voice._voice_ceiling_lines(moves, 100))
        self.assertRegex(text, r"tiếng đệm[^\n]*tối đa 3")
        self.assertRegex(text, r"emoji: tối đa 1")
        self.assertRegex(text, r"tiếng Anh[^\n]*tối đa 2")

    def test_draft_is_checked_against_its_brief(self) -> None:
        gate = core.run_publish_gate(PERSON_POST, genre="social", brief=BRIEF)
        self.assertTrue(gate["passed"], gate["gates"])
        for draft, code in (
            (PERSON_POST.replace("6 bánh đặt từ sáng, lấy có 4", "46 bánh đặt từ sáng, lấy có 44"), "HV20"),
            (PERSON_POST.replace("6 bánh đặt từ sáng, lấy có 4", "6 bánh đặt từ sáng, tiệm mở 11 năm"), "HV20"),
            ("Khách quen thì càng phải nói cho rõ, nói rồi khỏi ai buồn ai.", "HV19"),
        ):
            with self.subTest(code=code):
                res = core.run_publish_gate(draft, genre="social", brief=BRIEF)
                self.assertFalse(res["passed"])
                self.assertIn(code, {f["code"] for f in res["report"]["findings"]})
        thin = core.run_publish_gate(PERSON_POST, genre="social", brief={"topic": "tiệm bánh"})
        self.assertIn("HV18", {f["code"] for f in thin["report"]["findings"]})

    def test_mcp_write_prompt_needs_the_brief_but_not_a_voice(self) -> None:
        def call(args: dict) -> dict:
            req = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "write_prompt", "arguments": args}}
            return mcp.handle_request(req, public_safe=False)["result"]

        self.assertFalse(call({"brief": BRIEF})["isError"])
        self.assertTrue(call({"brief": {"topic": "tiệm bánh"}})["isError"])

    # --- Bớt bắt oan ------------------------------------------------------------------
    def test_counted_things_are_real_detail_but_listicle_counts_are_not(self) -> None:
        def gate1(text: str) -> bool:
            return core.run_publish_gate(text, genre="social")["gates"][0]["passed"]

        self.assertTrue(gate1("Mẻ này ra 24 ổ, ổ nào cũng méo."))
        self.assertFalse(gate1("Có 5 cách để giữ khách, cách nào cũng cần kiên nhẫn."))

    def test_english_name_dropping_is_not_real_detail(self) -> None:
        def gate1(text: str) -> bool:
            return core.run_publish_gate(text, genre="english")["gates"][0]["passed"]

        self.assertFalse(gate1("Content creation has never been easier, thanks to AI and LinkedIn. Ten minutes a day is all it takes."))
        self.assertTrue(gate1("We spent three hours on hold with the bank."))
        self.assertFalse(gate1("Our five pillars of growth will change how you think."))
        self.assertTrue(gate1("The oven died yesterday and Marisol drove the dough across town."))

    def test_rules_can_be_turned_off_by_id_or_code(self) -> None:
        text = "Tui rút ra một điều hơi quê"
        for off in ("HV1", "HV_LESSON_TEASER"):
            found = human.scan_text(text, core.split_sentences(text), genre="social", lang="vi", disabled={off})
            self.assertEqual(found, [], off)

    def test_huge_or_odd_input_stays_bounded(self) -> None:
        flood = core.analyze_text("Khoan. " * 10_000, genre="social")["findings"]
        self.assertLessEqual(sum(f["code"] == "HV4" for f in flood), human.MAX_HITS_PER_RULE)
        with self.assertRaises(ValueError):
            mcp._human_voice_args({"recent_texts": ["Bánh hết rồi."] * 51})
        missing = run_cli("gate", "-", "--genre", "social", "--recent", "/khong/co/that", stdin="Bánh hết rồi.")
        self.assertEqual(missing.returncode, 2)
        self.assertIn("/khong/co/that", missing.stdout + missing.stderr)

    def test_long_input_stays_fast(self) -> None:
        quoted = '"Chị ơi cái này còn hàng không vậy chị"\n'
        for unit, size in (("máy viết ", 100_000), ("AI máy viết bài. ", 100_000), ("Khoan.\n", 100_000), (quoted, 30_000), ("\n", 30_000), (" ", 30_000)):
            for check in (core.run_publish_gate, judge.judge_text):
                started = time.perf_counter()
                check("Quán mở lại rồi, 14 thùng.\n" + (unit * size)[:size] + "\nhết", genre="social")
                self.assertLess(time.perf_counter() - started, 10, (check.__name__, unit))

    def test_one_long_paragraph_among_short_ones_is_not_a_fault(self) -> None:
        long_para = "Khách bảo tưởng tiệm giao luôn, " + ", ".join(["mình thì cứ gói hết hộp này tới hộp kia"] * 6)
        lone = [f for f in core.analyze_text(f"Lấy có 4 cái\n\n{long_para}\n\nThôi ăn luôn", genre="social")["findings"] if f["code"] == "MOB1"]
        self.assertEqual({(f["severity"], f["weight"]) for f in lone}, {("info", 0)})
        many = [f for f in core.analyze_text(f"{long_para}\n\n{long_para}\n\n{long_para}", genre="social")["findings"] if f["code"] == "MOB1"]
        self.assertTrue(many and all(f["severity"] == "warn" for f in many))

    # --- Tài liệu và mẫu khớp với luật -------------------------------------------------
    def test_every_method_shows_evidence_counter_case_and_certainty(self) -> None:
        methods = human.load_rules()["prewrite"]["methods"]
        self.assertGreaterEqual(len(methods), 15)
        for m in methods:
            with self.subTest(method=m["id"]):
                self.assertTrue(m["do"] and m["evidence"] and m["counter"])
                self.assertIn(m["status"], {"có số", "giả thuyết"})
                self.assertLessEqual(set(m["channels"]), set(human.channels()))
                row = f"| **{m['name']}** | {m['do']} | {m['evidence']} | {m['counter']} | {m['status']} |"
                self.assertTrue(row in GUIDE, "bảng cách viết trong tài liệu lệch với rules/human_voice.json")
        for code in [r["code"] for r in human.load_rules()["rules"]] + ["HV21"]:
            self.assertIn(f"| `{code}` |", GUIDE)

    def test_brief_examples_in_docs_are_accepted(self) -> None:
        for name in ("references/nguoi-that-va-ai.md", "docs/corpus-style-engine/voice-pack.md"):
            blocks = re.findall(r"```json\n(\{\n  \"channel\".*?\n\})\n```", (ROOT / name).read_text(encoding="utf-8"), re.S)
            self.assertEqual(len(blocks), 1, name)
            self.assertEqual(human.prewrite_problems(json.loads(blocks[0])), [], name)

    def test_social_examples_in_the_repo_do_not_read_as_ai(self) -> None:
        texts = {t["id"]: t["agentsea_sample"] for t in core.list_templates() if t.get("agentsea_sample")}
        gen = json.loads((ROOT / "benchmarks" / "gen_eval_prompts.json").read_text(encoding="utf-8"))
        texts.update({c["id"]: c["refined_human"] for c in gen["cases"] if c["genre"] in {"social", "micro_social", "sales"}})
        for name, text in texts.items():
            with self.subTest(sample=name):
                self.assertNotEqual(likeness.ai_likeness(text)["verdict"], "ai")


if __name__ == "__main__":
    unittest.main()
