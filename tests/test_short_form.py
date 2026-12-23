#!/usr/bin/env python3
"""Cảnh báo cho bài ngắn (unslop_short_form). Tên, số, địa chỉ trong tệp này đều là đồ bịa."""

from __future__ import annotations

import contextlib
import io
import json
import pathlib
import sys
import tempfile
import time
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import unslop_cli  # noqa: E402
import unslop_core as core  # noqa: E402
import unslop_human_voice as human  # noqa: E402
import unslop_judge as judge  # noqa: E402
import unslop_mcp  # noqa: E402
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


class ReviewRegressionTest(unittest.TestCase):
    """Các ca người duyệt tìm ra ở bản 77ce619."""

    def test_keep_never_praises_an_identifying_sentence(self) -> None:
        text = "Sáng nay mưa.\n\nChị Trần Thị Bịa số 0912345678 còn nợ tiệm 2 triệu.\n\nTui buồn."
        out = judge.format_judge_text(judge.judge_text(text, genre="social"))
        self.assertNotIn("0912345678", out)
        self.assertIsNone(short.keep_cut(text, [])["keep"])
        cut = short.keep_cut("Bài học ở đây là gọi 0912345678 sớm.", [])["cut"]
        self.assertNotIn("0912345678", cut)

    def test_common_address_forms(self) -> None:
        for text in ("Chị ở 123 Nguyễn Trãi, quận 5.", "Nhà chị ở số 12 Lê Lợi, Huế.", "Ghi số nhà 12 Nguyễn Trãi.",
                     "Nhà ở 45 đường Giả Định.", "Tới 12 ngõ 34 Ví Dụ.", "Qua 12/3 Lê Lợi phường 4."):
            self.assertIn("PII_ADDRESS", ids(text), text)
        for text in ("Quán số 1 phố này.", "Tiệm số 1 Việt Nam.", "Tỷ lệ 1/2 đường, 1/2 sữa.",
                     "Luật 80/20 Framework For teams.", "Ngày 9/7/2011, Nam Sudan.", "Mở 24/7 Slack DM."):
            self.assertNotIn("PII_ADDRESS", ids(text), text)

    def test_addresses_without_lead_word_and_never_kept(self) -> None:
        for text in ("Chị Lan, 123 đường Lê Lợi, mua 3 ổ hôm qua.", "Giao cho chị Lan 45 đường Lê Lợi nha.",
                     "Chị Lan số 12 Lê Lợi mua 3 ổ hôm qua.", "Nhà chị Lan số 12 Lê Lợi, phường 4.",
                     "Địa chỉ nhà chị: 12 Lê Lợi, phường 4.", "45 Lê Lợi, phường 4, quận 5", "Chị ở hẻm 45 Lê Lợi.",
                     "Chị ở ngõ 12 Láng Hạ.", "Khách quen số 12 đường lê lợi mua 3 ổ hôm qua.", "Ghé nhà 12 đường lê lợi lúc 3 giờ."):
            self.assertIn("PII_ADDRESS", ids(text), text)
            self.assertIsNone(short.keep_cut(text, [])["keep"], text)
        for text in ("Tại 3 Cửa Hàng bán 2 món.", "Nhà 3 Tầng Mặt Tiền.", "Quán số 1 phố này.", "Bắt đầu từ Số 0 Đến Triệu đô.", "Đầu năm 2011, Đường Sách mở lại."):
            self.assertNotIn("PII_ADDRESS", ids(text), text)

    def test_abbreviated_addresses(self) -> None:
        for text in ("Chị Lan, 45 Lê Lợi, Q1, mua 3 ổ hôm qua.", "Khách quen, đ/c 45/2 Lê Lợi, P4, Q5, mua 3 ổ hôm qua.",
                     "Hôm qua mình ship tới 45 Lê Lợi cho chị Lan 3 ổ.", "Chị Lan, 45 Lê Lợi, Q.1, mua 3 ổ hôm qua.",
                     "Giao 45-47 Lê Lợi, Q1 lúc 3 giờ.", "Chị Lan (45 Lê Lợi) mua 3 ổ.", "Ghé 123/4 đường số 7 lúc 3 giờ."):
            self.assertIn("PII_ADDRESS", ids(text), text)
            self.assertIsNone(short.keep_cut(text, [])["keep"], text)
        # luật cảnh báo sót kiểu này, nhưng GIỮ vẫn không khen
        self.assertIsNone(short.keep_cut("Chị Lan, 45 đường lê lợi, mua 3 ổ hôm qua.", [])["keep"])

    def test_numbers_that_are_not_addresses(self) -> None:
        for text in ("Quán phở số 1 Sài Gòn đó.", "Bánh mì số 1 Đà Nẵng đây.", "Năm 2019 đường Nguyễn Huệ đông nghẹt.",
                     "Tháng 12 đường Lê Lợi ngập.", "Áo số 10 Nguyễn Quang Hải ghi 2 bàn.", "Metro số 1 Bến Thành chạy rồi.", "Two books (4 Focus Habits) here."):
            self.assertNotIn("PII_ADDRESS", ids(text), text)

    def test_keep_skips_debt_sentences_even_when_address_is_missed(self) -> None:
        self.assertIsNone(short.keep_cut("Chị Lan ở lầu 2 cuối chợ còn nợ 200 nghìn.", [])["keep"])

    def test_phone_with_brackets(self) -> None:
        for text in ("(028) 3822 1234", "(0912) 345 678", "+84 (0)912 345 678"):
            self.assertIn("PII_PHONE", ids(text), text)

    def test_long_runs_of_symbols_stay_fast(self) -> None:
        for text in ("Bán" + " " * 50000 + "cho đúng.", "“" * 30000 + " 12 hôm", "địa chỉ a" + " " * 30000,
                     "ở" + " " * 30000, "số 12 " * 5000, "Q." * 20000):
            start = time.perf_counter()
            short.advisories(text)
            short.keep_cut(text, [])
            self.assertLess(time.perf_counter() - start, 5)

    def test_slogan_layouts_and_adjectives(self) -> None:
        for text in ("Ăn cho khỏe. Ngủ cho sớm. Sống cho lành.", "Bán cho đúng. Giao cho lẹ. Nói cho thật.",
                     "- Bán cho đúng\n- Giao cho nhanh\n- Nói cho thật", "1. Bán cho đúng.\n2. Giao cho nhanh.\n3. Nói cho thật.",
                     "**Bán cho đúng.** **Giao cho nhanh.** **Nói cho thật.**", "Bán cho đúng! 🔥 Giao cho nhanh! 🔥 Nói cho thật!"):
            self.assertIn("SLOGAN_TRIPLE", ids(text), text)

    def test_names_and_sensitive_words(self) -> None:
        for text in ("Mai kể Nguyễn Văn Bịa còn nợ 3 triệu.", "Hồ sơ của Nguyễn Văn Bịa ghi còn nợ.",
                     "Hôm qua Hà gặp Nguyễn Văn Bịa đòi nợ.", "Nguyễn Bịa còn nợ.", "NGUYỄN VĂN BỊA còn nợ.", "Chu Văn Bịa còn nợ.",
                     "Nguyễn Văn Bịa nằm viện.", "Nguyễn Văn Bịa bị viêm gan.", "Nguyễn Văn Bịa bị HIV.",
                     "Nguyễn Văn Bịa vay 30 triệu chưa trả.", "Trần Thị Bịa kiện tiệm."):
            self.assertIn("PII_NAME_SENSITIVE", ids(text), text)
        for text in ("TP Hồ Chí Minh nhiều người bệnh.", "Cao Bằng Lạng Sơn mưa, khách bệnh."):
            self.assertNotIn("PII_NAME_SENSITIVE", ids(text), text)

    def test_phone_forms(self) -> None:
        for text in ("(+84) 912 345 678", "0912345678/0987654321", "0912345678,0987654321", "Zalo0912345678",
                     "0912\u00a0345\u00a0678", "0912–345–678"):
            self.assertIn("PII_PHONE", ids(text), repr(text))
        for text in ("Giá 200 300 4000 đồng", "Ngày 02 03 2026 1200 ổ", "Mã vận đơn 0212345678"):
            self.assertNotIn("PII_PHONE", ids(text), text)
        two = short.privacy("Đặt bánh gọi 0900000123. Khách quen số 0911000456 bom hàng.")
        self.assertEqual(2, sum(a["rule_id"] == "PII_PHONE" for a in two))

    def test_consent_refusals_still_ask(self) -> None:
        for consent in ("Có người chưa đồng ý", "có hỏi mà chị từ chối"):
            [item] = short.privacy("Gọi 0900000123.", {"consent": consent})
            self.assertIn("đồng ý lên bài chưa", item["suggestion"], consent)

    def test_more_lesson_openers(self) -> None:
        for text in ("Bài học: gói cho kỹ.", "Và đây là bài học:", "Bài học lớn nhất là kiên nhẫn.", "Bài học mình rút ra là gói kỹ."):
            self.assertIn("LESSON_ANNOUNCE", ids(text), text)

    def test_blank_brief_goes_through_mcp(self) -> None:
        for raw in ([], "", "trời ơi bánh ỉu"):
            unslop_mcp._validate_tool_arguments("write_prompt", {"brief": dict(BRIEF, consent="", raw_words=raw)})

    def test_large_inputs_stay_fast(self) -> None:
        for text in ("Trần Thị Bịa ghé mua hai ổ bánh mì nóng rồi về.\n" * 2000, "Trần Thị Bịa ghé. " * 5555):
            start = time.perf_counter()
            short.advisories(text + " còn nợ")
            short.keep_cut(text, [{"line": 1, "snippet": "ghé", "weight": 1}] * 3000)
            self.assertLess(time.perf_counter() - start, 5)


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
        self.assertEqual(("", []), (blank["consent"], blank["raw_words"]))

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
