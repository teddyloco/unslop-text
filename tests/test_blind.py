"""Soát mù, lượt cắt, lời thô, kênh bình luận, cập nhật kho và cách tính tỉ lệ bị nhận ra."""

from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import unslop_blind as blind  # noqa: E402
import unslop_corpus as corpus  # noqa: E402
import unslop_human_voice as human  # noqa: E402
import unslop_mcp as mcp  # noqa: E402
import unslop_voice as voice  # noqa: E402

CLI = str(ROOT / "scripts" / "unslop_cli.py")
BRIEF = {
    "channel": "post",
    "topic": "đổi giờ nhận hàng ở tiệm bánh",
    "facts": ["khách đặt 6 bánh mà quên lấy 2 cái", "thợ phụ xin về lúc 5 giờ"],
    "audience": "chủ tiệm bánh nhỏ, tự nhận đơn",
    "reader_mind": "ngại nói giờ giấc với khách quen, sợ mất lòng",
    "own_view": "khách quen càng phải nói giờ cho rõ",
    "insight": "khách trễ vì mình trả lời 'lúc nào cũng được'",
}
COMMENT = {
    "channel": "comment",
    "topic": "góp ý chuyện khách trễ giờ",
    "parent_post": "Mọi người ơi khách cứ hẹn 3h mà 5h mới tới, em nên làm sao ạ?",
    "own_view": "cứ ghi hẳn giờ đóng cửa vào tin xác nhận đơn",
}
POSTS = [f"Bữa nay tiệm bán được {i} cái bánh bông lan, khách quen ghé hỏi hoài mà hết mất tiêu rồi." for i in range(21, 33)]


class BlindTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = pathlib.Path(tmp.name)
        old = os.environ.get("UNSLOP_HOME")
        os.environ["UNSLOP_HOME"] = str(self.tmp / "home")
        self.addCleanup(lambda: os.environ.pop("UNSLOP_HOME") if old is None else os.environ.__setitem__("UNSLOP_HOME", old))

    def _jsonl(self, name: str, rows: list[dict]) -> str:
        path = self.tmp / name
        path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
        return str(path)

    def _pack(self) -> None:
        corpus.ingest("tiem", [self._jsonl("cu.jsonl", [{"text": t} for t in POSTS])])
        voice.build_voice_pack("tiem")

    def _cli(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run([sys.executable, CLI, *args, "--no-star-prompt"], capture_output=True, text=True, timeout=120)

    def test_lineup_answer_points_at_the_draft_and_moves_around(self) -> None:
        seen = set()
        for seed in range(12):
            out = blind.lineup_prompt("nháp của máy", POSTS, seed=seed)
            block = out["prompt"].split(f"[{out['answer']}]\n", 1)[1].split("\n\n[", 1)[0]
            self.assertEqual(block, "nháp của máy")
            seen.add(out["answer"])
        self.assertGreater(len(seen), 1)

    def test_lineup_needs_three_other_real_posts(self) -> None:
        with self.assertRaisesRegex(ValueError, "ít nhất 3 bài thật"):
            blind.lineup_prompt("nháp", ["nháp", "bài một", "bài một", "bài hai"])

    def test_steps_that_work_on_a_draft_refuse_without_one(self) -> None:
        self._pack()
        for step in ("lineup", "revise", "cut"):
            with self.subTest(step), self.assertRaises(ValueError):
                blind.step_prompt(step, BRIEF, "tiem", None, tells=["cụt"])
        with self.assertRaisesRegex(ValueError, "chỗ lộ"):
            blind.step_prompt("revise", BRIEF, None, None, draft="nháp")

    def test_cut_step_protects_everything_the_author_said(self) -> None:
        brief = {**BRIEF, "raw_words": ["chắc tui bị khùng"], "doubt": "chưa dám nói với khách sỉ"}
        prompt = blind.step_prompt("cut", brief, None, None, draft="Nháp dài.")["prompt"]
        for kept in (*BRIEF["facts"], "chắc tui bị khùng", "chưa dám nói với khách sỉ"):
            self.assertIn(f"- {kept}", prompt.split("## BÀI")[0])

    def test_raw_words_reach_the_prompt_as_a_string_or_a_list(self) -> None:
        for raw in ("chắc tui bị khùng", ["chắc tui bị khùng", " "]):
            with self.subTest(raw):
                self.assertIn("- chắc tui bị khùng\n", voice.build_write_prompt({**BRIEF, "raw_words": raw}))
        self.assertNotIn("LỜI THÔ", voice.build_write_prompt(BRIEF))
        with self.assertRaisesRegex(ValueError, "raw_words"):
            voice.build_write_prompt({**BRIEF, "raw_words": [3]})

    def test_a_comment_needs_the_post_it_answers_not_a_full_brief(self) -> None:
        prompt = voice.build_write_prompt(COMMENT)
        self.assertIn(COMMENT["parent_post"], prompt)
        self.assertNotIn("Trong đầu người đọc", prompt)
        missing = human.prewrite_problems({k: v for k, v in COMMENT.items() if k != "parent_post"})
        self.assertEqual([p["field"] for p in missing], ["parent_post"])
        self.assertEqual({p["field"] for p in human.prewrite_problems({**COMMENT, "channel": "post"})},
                         {"facts", "audience", "reader_mind", "insight"})

    def test_a_long_post_borrows_long_samples_unless_told_otherwise(self) -> None:
        self.assertIn("Định dạng: long", voice.build_write_prompt({**BRIEF, "length_words": 170}))
        self.assertIn("Định dạng: short", voice.build_write_prompt({**BRIEF, "length_words": 150}))
        self.assertIn("Định dạng: short", voice.build_write_prompt({**BRIEF, "length_words": 170}, fmt="short"))
        self.assertIn("Định dạng: micro", voice.build_write_prompt({**COMMENT, "length_words": 170}))

    def test_every_channel_blank_brief_is_refused_until_filled(self) -> None:
        for channel in human.channels():
            with self.subTest(channel):
                self.assertTrue(human.prewrite_problems(human.blank_brief(channel)))

    def test_refresh_adds_new_posts_and_keeps_old_ones(self) -> None:
        self._pack()
        new = self._jsonl("moi.jsonl", [{"text": POSTS[0], "likes": 9}, {"text": "Hôm nay nghỉ bán, tiệm sửa lò nướng tới mai."}, {"text": "  "}])
        run = self._cli("corpus", "refresh", "tiem", new)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("thêm 1 bài mới, tổng 13", run.stdout)
        docs = {d["text"]: d["engagement"] for d in corpus._load_docs("tiem")}
        self.assertEqual(set(docs), {*POSTS, "Hôm nay nghỉ bán, tiệm sửa lò nướng tới mai."})
        self.assertGreater(docs[POSTS[0]], 0)

    def test_refresh_never_stores_contacts_or_keys(self) -> None:
        self._pack()
        secret = ("0912345678", "hoa.banh@example.com", "sk-abcdefghijklmnopqrstuvwxyz123456")
        new = self._jsonl("moi.jsonl", [{"text": f"Đặt bánh thì gọi chị Hoa {secret[0]} hoặc {secret[1]} nha, khoá là {secret[2]}"}])
        self.assertEqual(self._cli("corpus", "refresh", "tiem", new).returncode, 0)
        stored = "".join(p.read_text(encoding="utf-8", errors="ignore") for p in (self.tmp / "home").rglob("*") if p.is_file())
        self.assertIn("gọi chị Hoa", stored)
        for value in secret:
            self.assertNotIn(value, stored)

    def test_refreshing_the_same_raw_file_adds_nothing(self) -> None:
        rows = [{"text": f"Bài số {i} của tiệm:  hôm nay bán {i} ổ.\n\n\nXem https://example.com/{i} nha."} for i in range(1, 10)]
        src = self._jsonl("tho.jsonl", rows)
        corpus.ingest("tho", [src])
        res = corpus.refresh("tho", [src])
        self.assertEqual((res["added"], res["doc_count"], res["duplicates"]), (0, 9, 9))

    def test_refresh_with_a_missing_ai_file_changes_nothing(self) -> None:
        self._pack()
        new = self._jsonl("moi.jsonl", [{"text": "Hôm nay nghỉ bán, tiệm sửa lò nướng tới mai."}])
        self.assertNotEqual(self._cli("corpus", "refresh", "tiem", new, "--ai-samples", str(self.tmp / "khong-co.jsonl")).returncode, 0)
        self.assertEqual(len(corpus._load_docs("tiem")), len(POSTS))

    def test_refresh_without_numbers_keeps_the_known_engagement(self) -> None:
        corpus.ingest("tiem", [self._jsonl("cu.jsonl", [{"text": t, "likes": 10} for t in POSTS])])
        before = {d["text"]: d["engagement"] for d in corpus._load_docs("tiem")}
        corpus.refresh("tiem", [self._jsonl("moi.jsonl", [{"text": POSTS[0]}])])
        self.assertEqual({d["text"]: d["engagement"] for d in corpus._load_docs("tiem")}, before)

    def test_refresh_keeps_pack_size_and_says_when_learned_bans_are_lost(self) -> None:
        corpus.ingest("tiem", [self._jsonl("cu.jsonl", [{"text": t} for t in POSTS])])
        ai = self._jsonl("ai.jsonl", [{"text": f"Trong kỷ nguyên số, tiệm bánh thứ {i} nâng tầm trải nghiệm khách hàng một cách toàn diện."} for i in range(12)])
        voice.build_voice_pack("tiem", ai_samples_path=ai, per_format=6)
        new = self._jsonl("moi.jsonl", [{"text": "Hôm nay nghỉ bán, tiệm sửa lò nướng tới mai."}])
        self.assertNotIn("--ai-samples", self._cli("corpus", "refresh", "tiem", new, "--ai-samples", ai).stdout)
        self.assertEqual(voice.load_voice_pack("tiem")["learned_bans_source"], "log_odds")
        self.assertIn("--ai-samples", self._cli("corpus", "refresh", "tiem", new).stdout)
        self.assertEqual(voice.load_voice_pack("tiem")["per_format"], 6)

    def test_mcp_bounds_every_free_text_field(self) -> None:
        big = "chữ " * 60_000
        for args in (
            {"brief": BRIEF, "step": "revise", "draft": "nháp", "tells": [big]},
            {"brief": BRIEF, "step": "cut", "draft": big},
            {"brief": {**BRIEF, "raw_words": big}},
            {"brief": {**BRIEF, "raw_words": ["chữ"] * 60_000}},
            {"brief": {**COMMENT, "parent_post": big}},
        ):
            with self.subTest(list(args)), self.assertRaisesRegex(ValueError, "vượt giới hạn"):
                mcp.call_tool("write_prompt", args)

    def test_refresh_of_an_unknown_label_fails_and_creates_nothing(self) -> None:
        run = self._cli("corpus", "refresh", "chua-co", self._jsonl("x.jsonl", [{"text": POSTS[0]}]))
        self.assertNotEqual(run.returncode, 0)
        self.assertEqual(corpus.list_corpora(), [])

    def test_score_is_strict_about_the_bar_and_sample_size(self) -> None:
        def rows(caught: int, n: int) -> list[dict]:
            return [{"human": 1, "guess": 1 if i < caught else 2} for i in range(n)]
        self.assertTrue(blind.score_pairs(rows(69, 100))["passed"])
        self.assertFalse(blind.score_pairs(rows(70, 100))["passed"])
        self.assertFalse(blind.score_pairs(rows(10, 49))["passed"])
        lo, hi = blind.score_pairs(rows(50, 100))["ci95"]
        self.assertTrue(lo < 0.5 < hi)
        for bad in ([], [{"human": 1}], [{"human": 1, "guess": 3}]):
            with self.subTest(bad), self.assertRaises(ValueError):
                blind.score_pairs(bad)

    def test_cli_blind_pairs_answer_matches_the_prompt(self) -> None:
        src = self._jsonl("pairs.jsonl", [{"id": str(i), "human": f"người {i}", "ai": f"máy {i}"} for i in range(8)])
        run = self._cli("eval-gen", "--blind-pairs", src)
        self.assertEqual(run.returncode, 0, run.stderr)
        rows = [json.loads(line) for line in run.stdout.splitlines()]
        for i, row in enumerate(rows):
            self.assertIn(f"[{row['human']}]\nngười {i}\n", row["prompt"])
        self.assertEqual({r["human"] for r in rows}, {1, 2})

    def test_mcp_write_prompt_runs_each_step(self) -> None:
        self._pack()
        def call(**extra):
            return mcp.call_tool("write_prompt", {"brief": BRIEF, "label": "tiem", **extra})
        self.assertIn("answer", call(step="lineup", draft="nháp"))
        self.assertIn("- câu cụt", call(step="revise", draft="nháp", tells=["câu cụt"])["prompt"])
        self.assertNotIn("answer", call())

    def test_lean_mode_strips_mechanical_tables_and_keeps_samples_and_raw_words(self) -> None:
        self._pack()
        brief = {**BRIEF, "raw_words": ["khách nhắn nguyên văn: bánh đâu chị"]}
        full_p = voice.build_write_prompt(brief, "tiem", "short", mode="full")
        lean_p = voice.build_write_prompt(brief, "tiem", "short", mode="lean")
        self.assertLess(len(lean_p), len(full_p))
        for omitted in ("## THÓI QUEN VIẾT CẦN BÁM", "## BỐ CỤC THỊ GIÁC", "## DẤU CÂU, VIẾT HOA", "## 5 LUẬT CỨNG"):
            self.assertNotIn(omitted, lean_p)
        for kept in ("## BÀI THẬT MẪU", "khách nhắn nguyên văn: bánh đâu chị", "## KHÔNG THUẬT LẠI PHIẾU", "lời trực tiếp"):
            self.assertIn(kept, lean_p)
        with self.assertRaises(ValueError):
            voice.build_write_prompt(brief, "tiem", "short", mode="unknown")
        # CLI & MCP wiring
        brief_path = self.tmp / "brief.json"
        brief_path.write_text(json.dumps(brief, ensure_ascii=False), encoding="utf-8")
        cli_res = self._cli("write-prompt", "--brief", str(brief_path), "--voice", "tiem", "--mode", "lean")
        self.assertEqual(cli_res.returncode, 0, cli_res.stderr)
        self.assertNotIn("## BỐ CỤC THỊ GIÁC", cli_res.stdout)
        mcp_res = mcp.call_tool("write_prompt", {"brief": brief, "label": "tiem", "mode": "lean"})
        self.assertEqual(mcp_res["mode"], "lean")
        self.assertNotIn("## BỐ CỤC THỊ GIÁC", mcp_res["prompt"])


if __name__ == "__main__":
    unittest.main()
