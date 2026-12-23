#!/usr/bin/env python3
"""Cảnh báo cho bài ngắn (unslop_short_form). Tên, số, địa chỉ trong tệp này đều là đồ bịa."""

from __future__ import annotations

import contextlib
import io
import json
import pathlib
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import unslop_cli  # noqa: E402
import unslop_core as core  # noqa: E402
import unslop_human_voice as human  # noqa: E402
import unslop_judge as judge  # noqa: E402
import unslop_short_form as short  # noqa: E402
import unslop_voice as voice  # noqa: E402

PII_POST = (
    "Chị Trần Thị Mẫu Thử ở số 12 ngõ 34 đường Ví Dụ còn nợ tiệm 2.350.000 đồng từ hôm 3/11.\n\n"
    "Sáng nay chị ghé, trả được 500 nghìn rồi hẹn cuối tuần.\n"
)
SLOGAN = "Bán cho đúng. Giao cho nhanh. Nói cho thật."
BRIEF = {
    "topic": "khách trả bánh vì ỉu",
    "facts": ["Hôm qua khách trả lại 2 ổ bánh vì ỉu", "Tối đó tui đổi sang túi giấy"],
    "audience": "chủ tiệm bánh nhỏ tự giao hàng",
    "reader_mind": "sợ khách chê mà không nói",
    "own_view": "khách trả bánh còn đỡ hơn khách im luôn",
    "insight": "bánh ỉu do đóng túi lúc còn nóng chứ không do lò",
}


def ids(text: str, **kw) -> set[str]:
    return {a["rule_id"] for a in short.advisories(text, **kw)}


class PrivacyTest(unittest.TestCase):
    def test_full_case_warns_but_does_not_block(self) -> None:
        for genre in ("social", "micro_social"):
            res = core.run_publish_gate(PII_POST, genre=genre)
            self.assertEqual({"PII_ADDRESS", "PII_NAME_SENSITIVE"}, {a["rule_id"] for a in res["advisories"]})
            self.assertTrue(res["passed"], res["verdict"])

    def test_phone(self) -> None:
        for text in ("Gọi 0900 000 123 nha.", "Số chị ấy +84 900.000.123.", "Máy bàn 028 0000 0000.", "Call (555) 010-0199."):
            self.assertIn("PII_PHONE", ids(text), text)
        for text in ("Doanh thu 12.500.000 đồng.", "Hôm 3/11/2026 lúc 09:30.", "Mã đơn 2026000012345.", "https://x.vn/p/0900000123"):
            self.assertNotIn("PII_PHONE", ids(text), text)

    def test_phone_is_masked(self) -> None:
        [item] = [a for a in short.advisories("Gọi 0900000123.") if a["rule_id"] == "PII_PHONE"]
        self.assertNotIn("0900000123", item["snippet"])

    def test_address(self) -> None:
        for text in ("Nhà số 7 hẻm 21 đường Giả.", "Giao tới 45/6/2 đường Giả.", "Phòng P0903 chung cư Giả.", "She lives at 12 Sample Street."):
            self.assertIn("PII_ADDRESS", ids(text), text)
        for text in ("Bán 12 phần một ngày.", "Đường này ngập 2 hôm.", "Tỷ lệ 1/2 đường, 1/2 sữa."):
            self.assertNotIn("PII_ADDRESS", ids(text), text)

    def test_name_needs_sensitive_topic(self) -> None:
        self.assertNotIn("PII_NAME_SENSITIVE", ids("Chị Trần Thị Mẫu Thử ghé mua 2 ổ bánh."))
        self.assertNotIn("PII_NAME_SENSITIVE", ids("Chị khách quen còn nợ 200 nghìn."))
        self.assertNotIn("PII_NAME_SENSITIVE", ids("Tiệm ở đường Nguyễn Văn Ví Dụ, ai nợ cũng ghé trả."))
        self.assertNotIn("PII_NAME_SENSITIVE", ids("Anh Lê Văn Giả Định ghé.\n\nMở cửa lúc 7 giờ.\n\nTrời mưa.\n\nBạn tui mới nhập viện."))
        for text in ("Anh Lê Văn Giả Định khiếu nại vì giao trễ.", "Cô Phạm Thị Thử Nghiệm mới nhập viện.\n\nCả xóm hỏi thăm."):
            self.assertIn("PII_NAME_SENSITIVE", ids(text), text)

    def test_name_stops_at_first_lowercase_word(self) -> None:
        self.assertNotIn("PII_NAME_SENSITIVE", ids("Lý do mà ổng còn nợ là chuyện khác."))
        self.assertNotIn("PII_NAME_SENSITIVE", ids("Mai đi đòi nợ nha."))
        [item] = [a for a in short.advisories("Chị Trần Thị Mẫu Thử ở gần còn nợ.") if a["rule_id"] == "PII_NAME_SENSITIVE"]
        self.assertEqual("Trần Thị Mẫu Thử", item["snippet"])

    def test_common_words_are_not_complaints_or_names(self) -> None:
        for text in ("Anh Lê Văn Giả Định lo sự kiện, đủ điều kiện và phụ kiện.", "Lý Do Cốt Lõi làm tiệm còn nợ.", "Đào Tạo Doanh Nhân giúp hết nợ."):
            self.assertNotIn("PII_NAME_SENSITIVE", ids(text), text)
        self.assertIn("PII_NAME_SENSITIVE", ids("Anh Lê Văn Giả Định đòi kiện tiệm."))

    def test_consent_question(self) -> None:
        [asked] = [a for a in short.advisories("Gọi 0900000123.") if a["rule_id"] == "PII_PHONE"]
        [agreed] = [a for a in short.advisories("Gọi 0900000123.", brief={"consent": "Có, chị ấy đồng ý"}) if a["rule_id"] == "PII_PHONE"]
        self.assertIn("đồng ý lên bài chưa", asked["suggestion"])
        self.assertNotIn("đồng ý lên bài chưa", agreed["suggestion"])


class LessonAndSloganTest(unittest.TestCase):
    def test_lesson_in_the_middle(self) -> None:
        text = "Khách trả 2 ổ bánh.\n\nBài học ở đây là gói cho kỹ. Điều này cho thấy khách để ý.\n\nTối đó tui đổi túi."
        self.assertIn("LESSON_ANNOUNCE", ids(text))
        self.assertNotIn("LESSON_ANNOUNCE", ids("Con tui học bài. Bài này học cả tối."))

    def test_slogan_in_every_short_genre(self) -> None:
        for genre in ("social", "micro_social", "visual_text"):
            res = core.run_publish_gate(SLOGAN, genre=genre)
            self.assertIn("SLOGAN_TRIPLE", {a["rule_id"] for a in res["advisories"]}, genre)
        self.assertIn("SLOGAN_TRIPLE", ids("Bán cho đúng\nGiao cho nhanh\nNói cho thật"))

    def test_slogan_leaves_plain_talk_alone(self) -> None:
        for text in ("Mệt. Bán hết rồi. Về ngủ.", "Gửi cho anh. Đưa cho chị. Trả cho em.", "Bán cho đúng. Giao cho nhanh. Rồi về."):
            self.assertNotIn("SLOGAN_TRIPLE", ids(text), text)

    def test_long_posts_are_not_covered_yet(self) -> None:
        self.assertNotIn("SLOGAN_TRIPLE", ids(SLOGAN + "\n\n" + "Hôm đó tui đứng bán. " * 40))


class KeepCutTest(unittest.TestCase):
    TEXT = "Khách nói: “bánh này để mai còn giòn không em?”\n\nBài học ở đây là gói cho kỹ.\n\nTui đổi túi."

    def test_exact_sentences(self) -> None:
        res = judge.judge_text(self.TEXT, genre="social")
        kc = res["keep_cut"]
        self.assertEqual("Bài học ở đây là gói cho kỹ.", kc["cut"])
        self.assertIn(kc["keep"], self.TEXT)
        self.assertIn("bánh này để mai", kc["keep"])
        out = judge.format_judge_text(res)
        self.assertIn("GIỮ: ", out)
        self.assertIn("GỌT: Bài học ở đây", out)

    def test_nothing_to_pick(self) -> None:
        self.assertEqual({"keep": None, "cut": None}, short.keep_cut("Mệt. Về ngủ.", []))


class ThreadsTest(unittest.TestCase):
    def test_word_and_char_marks(self) -> None:
        self.assertEqual(set(), ids("bánh " * 90, channel="threads"))
        self.assertIn("THREADS_WORD_RANGE", ids("bánh " * 40, channel="threads"))
        self.assertIn("SHORT_OVER_WORDS", ids("a " * 181, channel="threads"))
        self.assertIn("THREADS_OVER_CHARS", ids("bánh " * 101, channel="threads"))
        self.assertNotIn("THREADS_OVER_CHARS", ids("a" * 500, channel="threads"))
        self.assertIn("THREADS_OVER_CHARS", ids("a" * 501, channel="threads"))
        self.assertNotIn("THREADS_WORD_RANGE", ids("bánh " * 40))

    def test_cli_reports_char_count(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "bai.txt"
            path.write_text("Sáng nay bán được 12 ổ bánh.", encoding="utf-8")
            for cmd in ("gate", "judge"):
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    unslop_cli.main([cmd, str(path), "--channel", "threads"])
                self.assertRegex(out.getvalue(), r"Số ký tự\s*: 28", cmd)
                self.assertIn("THREADS_WORD_RANGE", out.getvalue(), cmd)

    def test_threads_brief_channel(self) -> None:
        brief = dict(BRIEF, channel="threads")
        self.assertEqual([], human.prewrite_problems(brief))
        prompt = voice.build_write_prompt(brief, None, None)
        self.assertIn("THREADS (BÀI NGẮN)", prompt)
        self.assertIn("500 ký tự", prompt)
        self.assertIn("Vào chuyện", prompt)


class BriefFieldsTest(unittest.TestCase):
    def test_old_brief_still_works(self) -> None:
        prompt = voice.build_write_prompt(dict(BRIEF), None, None)
        self.assertIn("Đã đồng ý lên bài chưa: chưa trả lời", prompt)
        self.assertNotIn("TỰ GÕ", prompt)
        self.assertNotIn("RAW_WORDS_LOST", ids("Bài gì đó.", brief=dict(BRIEF)))

    def test_blank_brief_keeps_optional_fields_empty(self) -> None:
        blank = human.blank_brief("post")
        self.assertEqual(("", ""), (blank["consent"], blank["raw_words"]))

    def test_raw_words(self) -> None:
        brief = dict(BRIEF, raw_words=["trời ơi bánh ỉu xìu như bánh tráng nhúng"])
        self.assertIn("trời ơi bánh ỉu xìu", voice.build_write_prompt(brief, None, None))
        self.assertNotIn("RAW_WORDS_LOST", ids("Mở túi ra, bánh ỉu xìu. Tui đứng hình.", brief=brief))
        self.assertIn("RAW_WORDS_LOST", ids("Bánh bị mềm do hơi nóng.", brief=brief))
        self.assertNotIn("RAW_WORDS_LOST", ids("Nói thiệt là quê.", brief={"raw_words": "quê"}))
        with self.assertRaises(ValueError):
            voice.build_write_prompt(dict(BRIEF, raw_words=5), None, None)


class NoScoreChangeTest(unittest.TestCase):
    def test_warnings_never_enter_findings_or_score(self) -> None:
        rep = core.analyze_text(PII_POST + SLOGAN, genre="social")
        self.assertTrue(rep["advisories"])
        self.assertFalse({a["rule_id"] for a in rep["advisories"]} & {f["rule_id"] for f in rep["findings"]})
        json.dumps(rep["advisories"], ensure_ascii=False)


if __name__ == "__main__":
    unittest.main()
