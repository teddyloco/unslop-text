"""Kiểm thử Corpus Style Engine v6.3.0 (dữ liệu mẫu tự viết, không lấy từ kênh thật nào)."""
from __future__ import annotations

import json
import os
import pathlib
import random
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import unslop_core as core  # noqa: E402
import unslop_corpus as corpus  # noqa: E402
import unslop_mcp as mcp  # noqa: E402
import unslop_persona as persona_mod  # noqa: E402

CLI = str(ROOT / "scripts" / "unslop_cli.py")

CASUAL_FRAGMENTS = [
    "sáng nay tui ra quán cà phê đầu hẻm ngồi gõ bài nè",
    "trời mưa lâm râm... mà ly bạc xỉu vẫn ngon như mọi bữa",
    "hôm qua đứa em hỏi tui sao không chạy quảng cáo nữa",
    "tui nói thiệt, tháng rồi đốt 3 triệu mà ra đúng 2 đơn á",
    "thôi thì quay lại bán kiểu cũ, nhắn tin từng người một",
    "chậm mà chắc nha mọi người",
    "có khách quen nhắn hỏi mẫu mới, tui gửi hình liền trong 5 phút",
    "nói chung làm nhỏ thì cứ làm cho tới, đừng ngại gì hết",
    "mấy bữa nay bận quá ko kịp trả lời tin nhắn, mn thông cảm nha",
    "chiều nay đóng xong 14 đơn, mỏi tay muốn rớt luôn hihi",
    "ai ở gần quận 8 ghé chơi, tui pha trà mời nè",
    "cái gì làm được hôm nay thì làm luôn, để mai là quên á",
    "con mèo nhà tui nằm ngủ ngay trên đống thùng hàng... chịu luôn",
    "bữa giờ học thêm cách chụp hình sản phẩm bằng điện thoại, thấy cũng dễ hen",
    "tối về mệt mà đọc tin nhắn khách khen là vui cả buổi",
    "tuần sau tui nghỉ 2 bữa về quê thăm má nha cả nhà",
    "hồi đó mới mở shop, cả tuần không ai hỏi, buồn thiệt chứ",
    "giờ thì có mấy chị khách quen, tháng nào cũng ghé lấy hàng",
    "ủa sao trưa nay nóng dữ vậy trời",
    "bạn nào hỏi giá thì cứ nhắn tui nha, không ngại đâu",
    "mới nhập lô vải mới về, sờ mát tay lắm",
    "tui hay ghi chú lại mấy câu khách hỏi nhiều nhất, để lần sau trả lời cho lẹ",
    "có bữa bán ế quá, ngồi nhìn điện thoại cả buổi... kệ, mai bán tiếp",
    "nhà tui ba đứa nhỏ, sáng nào cũng như cái chợ á haha",
    "đơn đầu tiên trong ngày là của một cô giáo ở Cần Thơ, dễ thương ghê",
    "tui không giỏi viết, cứ nghĩ sao nói vậy thôi",
    "thứ bảy này tui livestream lúc 8h tối, ghé coi cho vui nha",
    "hàng đổi trả thì cứ gửi lại, tui lo phí ship luôn",
    "ngồi đếm lại thì năm nay bán được hơn 600 đơn, ko tin nổi",
    "mấy đứa bạn cũ hỏi sao không đi làm công ty nữa, tui cười trừ",
    "cuối tuần dọn kho mới phát hiện còn nguyên thùng áo size nhỏ",
    "ai có kinh nghiệm đóng gói hàng dễ vỡ chỉ tui với",
]

AI_FRAGMENTS = [
    "Trong bối cảnh thị trường ngày càng cạnh tranh, việc xây dựng thương hiệu cá nhân đóng vai trò vô cùng quan trọng.",
    "Bên cạnh đó, doanh nghiệp cần tối ưu hóa quy trình vận hành một cách toàn diện và bền vững.",
    "Tuy nhiên, không chỉ là chiến lược mà còn là tư duy dài hạn giúp tạo ra giá trị vượt trội.",
    "Do đó, hãy cùng khám phá những giải pháp hiệu quả nhất để nâng cao trải nghiệm khách hàng.",
    "Ngoài ra, việc ứng dụng công nghệ số góp phần thúc đẩy tăng trưởng doanh thu một cách rõ rệt.",
    "Tóm lại, thành công đến từ sự kiên trì, sáng tạo và khả năng thích ứng linh hoạt với thay đổi.",
    "**Điểm mấu chốt:** Khách hàng luôn là trung tâm của mọi quyết định kinh doanh.",
    "- Xây dựng nội dung chất lượng cao và nhất quán trên mọi nền tảng truyền thông.",
    "- Đo lường hiệu quả chiến dịch bằng các chỉ số cụ thể, minh bạch và có thể kiểm chứng.",
    "Điều này giúp doanh nghiệp tạo dựng niềm tin vững chắc với nhóm khách hàng mục tiêu.",
    "Hơn nữa, nhìn chung các thương hiệu thành công đều sở hữu tầm nhìn rõ ràng và chiến lược bài bản.",
    "Mặt khác, đội ngũ nhân sự chuyên nghiệp đóng vai trò then chốt trong việc hiện thực hóa mục tiêu.",
]

OTHER_AUTHOR_FRAGMENTS = [
    "Mình vừa hoàn thành dự án sửa căn bếp cho gia đình sau ba tuần làm việc buổi tối.",
    "Điều mình học được là nên đo đạc kỹ trước khi đặt mua bất cứ thứ gì.",
    "Tổng chi phí hết khoảng mười hai triệu, cao hơn dự tính ban đầu một chút.",
    "Nếu bạn định tự làm, hãy chuẩn bị tinh thần là sẽ mất nhiều thời gian hơn bạn nghĩ nhé.",
    "Mình sẽ viết tiếp phần hai về cách chọn vật liệu chống ẩm vào cuối tuần.",
    "Cảm ơn mọi người đã theo dõi và góp ý cho mình trong suốt thời gian qua.",
    "Hôm trước có bạn hỏi mình dùng loại keo nào, mình sẽ trả lời chi tiết ở bài sau.",
    "Thật ra phần khó nhất không phải tay nghề mà là sự kiên nhẫn.",
    "Mình chụp lại toàn bộ quá trình, ai cần xem thì để lại bình luận nhé.",
    "Ban đầu mình định thuê thợ, nhưng sau khi tính toán thì quyết định tự làm.",
    "Gia đình mình khá hài lòng với kết quả, dù vẫn còn vài chỗ chưa thật hoàn hảo.",
    "Mình nghĩ ai cũng có thể làm được nếu chịu khó tìm hiểu từ những việc nhỏ.",
]

# Bản trước mở bằng "sáng nay tui ngồi tính… mới thấy tháng rồi…" nên HV21 chấm 90% giống AI và chặn (bài mẫu này do AI
# viết). Bài này để thử Cổng 6, nên câu mở được viết lại, thêm một câu cho đủ 60 chữ để HV21 vẫn chấm.
IN_STYLE_DRAFT = (
    "ngồi tính lại sổ sách, lời được chút xíu\n\n"
    "bán online gần 2 năm mà giờ mới chịu ghi chép đàng hoàng... nói ra cũng hơi quê á\n"
    "mấy chị khách quen cứ hỏi sao dạo này nhắn lại chậm, tui cười trừ thôi\n\n"
    "tiền ship với tiền hộp trước giờ tui có ghi đâu (bởi vậy cứ tưởng lời nhiều), cộng vô mới té ngửa\n\n"
    "ai đang bán nhỏ như tui thì ghi từ sớm nha, đỡ rối lắm"
)
AI_DRAFT = (
    "Trong kỷ nguyên chuyển đổi số, quản trị tài chính đóng vai trò nền tảng đối với mọi doanh nghiệp nhỏ và vừa. "
    "Bên cạnh đó, việc ghi chép sổ sách một cách khoa học không chỉ giúp minh bạch dòng tiền mà còn nâng cao hiệu quả ra quyết định.\n\n"
    "**Lợi ích nổi bật:**\n"
    "- Kiểm soát chi phí vận hành một cách chặt chẽ và toàn diện.\n"
    "- Tối ưu hóa lợi nhuận dựa trên dữ liệu chính xác và đáng tin cậy.\n\n"
    "Tóm lại, hãy cùng bắt đầu hành trình quản trị tài chính chuyên nghiệp ngay hôm nay."
)


_LONG_PARA = (
    "Hồi đó tui mở shop ở quận 8 với 3 triệu vốn, sáng đi lấy hàng ở chợ Bình Tây, trưa về chụp hình bằng cái điện thoại cũ, "
    "chiều ngồi trả lời tin nhắn tới tối mịt, có bữa bán được 2 đơn, có bữa không đơn nào, mà tui vẫn cứ làm vì thấy vui, "
    "rồi tới tháng thứ 4 thì có mấy chị khách quen giới thiệu thêm bạn bè, tháng thứ 6 thì tui thuê thêm một bạn phụ gói hàng, "
    "tới cuối năm thì đếm lại được hơn 600 đơn, ko tin nổi luôn á."
)
_NEUTRAL = (
    "hôm qua chị Ba ở Cần Thơ đặt 4 cái áo size M, tui gửi xe khách lúc 5h chiều, tối 9h chị nhắn đã nhận rồi\n\n"
    "tuần này mưa quá nên đơn giảm còn 7 đơn/ngày, bù lại khách hỏi nhiều về mẫu len mới về hôm thứ 3"
)
# Bài người viết: 6 cảnh báo, 0 lỗi cứng, SlopScore ≤ 25 → chế độ thường trượt Cổng 2 vì "≥ 5 cảnh báo"
WARN_HEAVY_HUMAN = (
    _LONG_PARA + "\n\n"
    "Tui gói hàng.\nTui ship hàng.\nTui trả lời khách.\nTui ghi sổ.\nTui nghỉ trưa.\n\n"
    "Bán hàng không phải chuyện một ngày mà là chuyện cả năm. Không phải tui giỏi, mà là tui lì.\n\n"
    "bán hàng online cực mà vui, bán hàng online cực mà vui thiệt, bán hàng online cực mà vui lắm — vậy đó — mai bán tiếp — mỏi tay ghê.\n\n"
    + _LONG_PARA.replace("Hồi đó", "Năm nay") + "\n\n" + _NEUTRAL + "\n\n" + _NEUTRAL
)


def _compose(rng: random.Random, frags: list[str], lo: int, hi: int, seps: list[str]) -> str:
    picks = rng.sample(frags, rng.randint(lo, hi))
    out = picks[0]
    for p in picks[1:]:
        out += rng.choice(seps) + p
    return out


def _human_posts(seed: int, n: int) -> list[str]:
    rng = random.Random(seed)
    return [_compose(rng, CASUAL_FRAGMENTS, 3, 6, ["\n\n", "\n"]) for _ in range(n)]


def _other_author_posts(seed: int, n: int) -> list[str]:
    rng = random.Random(seed)
    return [_compose(rng, OTHER_AUTHOR_FRAGMENTS, 3, 5, [" ", "\n\n"]) for _ in range(n)]


def _ai_posts(seed: int, n: int) -> list[str]:
    rng = random.Random(seed)
    return [_compose(rng, AI_FRAGMENTS, 4, 7, [" ", "\n\n", "\n"]) for _ in range(n)]


def _write_jsonl(path: pathlib.Path, rows: list[dict]) -> pathlib.Path:
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    return path


class TestCorpusStyleEngine(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._tmp = tempfile.TemporaryDirectory()
        cls.tmp = pathlib.Path(cls._tmp.name)
        cls._old_home = os.environ.get("UNSLOP_HOME")
        os.environ["UNSLOP_HOME"] = str(cls.tmp / "home")
        rng = random.Random(3)
        cls.posts = _human_posts(5, 40)
        rows = [
            {"text": t, "likes": rng.randint(5, 600), "comments": rng.randint(0, 40), "shares": rng.randint(0, 10)}
            for t in cls.posts
        ]
        cls.corpus_file = _write_jsonl(cls.tmp / "posts.jsonl", rows)
        cls.ingest_res = corpus.ingest("mau", [cls.corpus_file])
        cls.human_file = _write_jsonl(cls.tmp / "human.jsonl", [{"text": t} for t in _human_posts(11, 200)])
        cls.ai_file = _write_jsonl(cls.tmp / "ai.jsonl", [{"text": t} for t in _ai_posts(13, 200)])
        cls.model_path = cls.tmp / "humanness.json"
        cls.train_res = corpus.train_humanness([cls.human_file], [cls.ai_file], out=cls.model_path)

    @classmethod
    def tearDownClass(cls) -> None:
        if cls._old_home is None:
            os.environ.pop("UNSLOP_HOME", None)
        else:
            os.environ["UNSLOP_HOME"] = cls._old_home
        cls._tmp.cleanup()

    def test_features_deterministic_and_known_values(self) -> None:
        text = "tui đi chợ nha.\n\nmua 2 ký cam!"
        feats = corpus.extract_features(text)
        self.assertEqual(feats, corpus.extract_features(text))
        self.assertEqual(list(feats), list(corpus.FEATURE_NAMES))
        self.assertGreaterEqual(len(feats), 40)
        self.assertEqual(feats["lines"], 2.0)
        self.assertEqual(feats["one_line_para_ratio"], 1.0)
        self.assertEqual(feats["lowercase_start_ratio"], 1.0)
        self.assertEqual(feats["pron_tui_p100"], 12.5)
        self.assertEqual(feats["particle_south_p100"], 12.5)
        self.assertEqual(feats["exclaim_p100"], 12.5)
        self.assertEqual(corpus.extract_features(AI_DRAFT)["lowercase_start_ratio"], 0.0)
        self.assertGreater(corpus.extract_features(AI_DRAFT)["ai_connector_p100"], 0.0)

    def test_story_features_flag_soft_ai_storytelling(self) -> None:
        soft = (
            "Có những người nằm im trong danh bạ lâu tới mức mình quên mất. Họ từng giúp mình nhiều lần. Mình nhớ họ.\n\n"
            "Hình dung một buổi sáng, mình mở lại danh bạ cũ.\n\n"
            "Dọn danh bạ giống như sắp lại một kệ hàng.\n\n"
            "Một danh bạ gọn giúp mình nhẹ đầu hơn. Còn mối nào quay lại, hãy để họ tự quyết."
        )
        feats = corpus.extract_features(soft, story=True)
        self.assertEqual(list(feats), list(corpus.HUMANNESS_FEATURES))
        self.assertEqual(
            {k: feats[k] for k in ("multi_sent_para_ratio", "vague_opener", "two_sided_close")},
            {"multi_sent_para_ratio": 0.25, "vague_opener": 1.0, "two_sided_close": 1.0},
        )
        self.assertGreater(feats["simile_p100"], 0.0)
        self.assertGreater(feats["imagine_p100"], 0.0)
        plain = corpus.extract_features(IN_STYLE_DRAFT, story=True)
        self.assertEqual(
            [plain[k] for k in ("simile_p100", "imagine_p100", "vague_opener", "two_sided_close")], [0.0] * 4
        )
        # Hồ sơ corpus/calibrate không đổi bộ đặc trưng (kho đã nạp ở bản trước vẫn dùng được)
        self.assertEqual(list(corpus.extract_features(soft)), list(corpus.FEATURE_NAMES))

    def test_profile_has_no_raw_text_and_label_is_validated(self) -> None:
        cdir = pathlib.Path(self.ingest_res["path"])
        raw_profile = (cdir / "profile.json").read_text(encoding="utf-8")
        for frag in CASUAL_FRAGMENTS:
            self.assertNotIn(frag, raw_profile)
        profile = json.loads(raw_profile)
        self.assertEqual(profile["doc_count"], 40)
        self.assertEqual(profile["top_count"], 8)
        self.assertEqual(profile["reference"], "top")
        self.assertEqual(len(profile["quantiles"]["top"]["sent_len_mean"]), 5)
        self.assertTrue((cdir / "docs.jsonl").is_file())
        self.assertTrue((cdir / "shingles.bin").is_file())
        self.assertEqual([c["label"] for c in corpus.list_corpora()], ["mau"])
        for bad in ("../etc", "Mau", "a/b", "", "x" * 41):
            with self.assertRaises(ValueError):
                corpus.validate_label(bad)

    def test_in_style_draft_fits_better_than_ai_draft(self) -> None:
        good = corpus.corpus_fit(IN_STYLE_DRAFT, "mau")
        bad = corpus.corpus_fit(AI_DRAFT, "mau")
        self.assertGreater(good["fit_score"], bad["fit_score"] + 20)
        self.assertTrue(good["passed"])
        self.assertFalse(bad["passed"])
        self.assertTrue(bad["suggestions"])

    def test_exemplars_rank_by_topic_then_engagement(self) -> None:
        rows = [
            {"text": "cách pha cà phê muối tại nhà cho ngon", "likes": 5},
            {"text": "cách pha cà phê muối tại nhà cho thơm", "likes": 900},
            {"text": "hôm nay dọn kho hàng tới tối mịt luôn", "likes": 2000},
        ]
        corpus.ingest("ex", [_write_jsonl(self.tmp / "ex.jsonl", rows)])
        res = corpus.retrieve_exemplars("cà phê muối", "ex", k=3)
        self.assertEqual([e["text"] for e in res["exemplars"]], [rows[1]["text"], rows[0]["text"]])
        self.assertTrue(corpus.remove("ex")["removed"])
        self.assertFalse(corpus.remove("ex")["removed"])

    def test_numbers_handled_as_strings_and_markdown_links_are_not_placeholders(self) -> None:
        huge = corpus.extract_features("mã đơn " + "7" * 5000 + " đã giao")
        self.assertEqual(huge["round_number_ratio"], 0.0)
        self.assertEqual(corpus.extract_features("bán 15 cái, 07 cái lỗi, 1.000 đơn")["round_number_ratio"], 1.0)
        self.assertEqual(corpus.extract_features("còn 12 cái và 05 cái")["round_number_ratio"], 0.0)
        self.assertEqual(corpus.extract_features("8" * 5000 + "0")["round_number_ratio"], 1.0)
        self.assertIsNone(core.PLACEHOLDER_SLOT_RE.search("[Đọc thêm…](https://example.com/bai) nha"))
        self.assertIsNone(core.PLACEHOLDER_SLOT_RE.search("[thêm ảnh](https://example.com/anh)"))
        self.assertIsNotNone(core.PLACEHOLDER_SLOT_RE.search("Chào [Tên…], mình gửi nha"))

    def test_mcp_list_marks_stale_corpus_instead_of_failing(self) -> None:
        corpus.ingest("cu", [self.corpus_file])
        try:
            prof_path = pathlib.Path(self.ingest_res["path"]).parent / "cu" / "profile.json"
            prof = json.loads(prof_path.read_text(encoding="utf-8"))
            prof["feature_names"] = prof["feature_names"][:-7]
            prof_path.write_text(json.dumps(prof), encoding="utf-8")
            res = mcp.handle_request(
                {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "unslop_corpus_list", "arguments": {}}},
                public_safe=False,
            )["result"]
            self.assertFalse(res["isError"])
            by_label = {c["label"]: c for c in json.loads(res["content"][0]["text"])["corpora"]}
            self.assertEqual((by_label["cu"]["style_card"], by_label["cu"]["stale"]), (None, True))
            self.assertFalse(by_label["mau"]["stale"])
            self.assertIsNotNone(by_label["mau"]["style_card"])
        finally:
            corpus.remove("cu")

    def test_ingest_private_permissions_and_non_finite_engagement(self) -> None:
        src = self.tmp / "nan.jsonl"
        src.write_text(
            '{"text": "cách pha cà phê muối tại nhà cho ngon", "likes": NaN}\n'
            '{"text": "cách pha cà phê muối tại nhà cho thơm", "likes": Infinity}\n'
            '{"text": "hôm nay dọn kho hàng tới tối mịt luôn", "likes": -5}\n',
            encoding="utf-8",
        )
        res = corpus.ingest("nan", [src])
        try:
            cdir = pathlib.Path(res["path"])
            self.assertEqual(stat.S_IMODE(cdir.stat().st_mode), 0o700)
            for name in ("docs.jsonl", "profile.json", "shingles.bin"):
                self.assertEqual(stat.S_IMODE((cdir / name).stat().st_mode), 0o600, msg=name)
            ex = corpus.retrieve_exemplars("cà phê muối", "nan", k=3)
            json.dumps(ex, allow_nan=False)
            self.assertEqual([e["engagement"] for e in ex["exemplars"]], [0.0, 0.0])
            json.dumps(corpus.load_profile("nan"), allow_nan=False)
        finally:
            corpus.remove("nan")

    def test_copy_risk_flags_copied_passage(self) -> None:
        copied = self.posts[0] + "\nhết rồi nha"
        risk = corpus.copy_risk(copied, "mau")
        self.assertTrue(risk["flagged"])
        self.assertGreaterEqual(risk["longest_copied_words"], 15)
        fresh = corpus.copy_risk(IN_STYLE_DRAFT, "mau")
        self.assertFalse(fresh["flagged"])
        self.assertLess(fresh["share"], 0.05)

    def test_humanness_train_and_score(self) -> None:
        m = self.train_res["metrics"]
        self.assertLessEqual(m["val_fpr"], 0.05)
        self.assertLessEqual(m["fpr"], 0.05)
        self.assertGreaterEqual(m["auc"], 0.95)
        self.assertGreaterEqual(m["tpr"], 0.8)
        self.assertEqual((m["n_val_human"], m["n_test_human"], m["n_val_ai"], m["n_test_ai"]), (40, 40, 40, 40))
        self.assertEqual(m["n_train"], 240)
        self.assertTrue(self.model_path.is_file())
        self.assertTrue(corpus.score_humanness(IN_STYLE_DRAFT, model_path=self.model_path)["passed"])
        ai = corpus.score_humanness(AI_DRAFT, model_path=self.model_path)
        self.assertFalse(ai["passed"])
        self.assertLess(ai["p_human"], ai["threshold"])
        model = json.loads(self.model_path.read_text(encoding="utf-8"))
        self.assertEqual(model["feature_names"], list(corpus.HUMANNESS_FEATURES))

    def test_humanness_model_without_story_features_still_scores(self) -> None:
        # Mô hình huấn luyện ở v6.3.0 chỉ có FEATURE_NAMES: phải chấm được, không bắt huấn luyện lại
        model = json.loads(self.model_path.read_text(encoding="utf-8"))
        keep = len(corpus.FEATURE_NAMES)
        for key in ("feature_names", "mean", "std", "weights"):
            model[key] = model[key][:keep]
        legacy = self.tmp / "legacy_humanness.json"
        legacy.write_text(json.dumps(model), encoding="utf-8")
        res = corpus.score_humanness(IN_STYLE_DRAFT, model_path=legacy)
        self.assertEqual(res["passed"], res["p_human"] >= res["threshold"])
        self.assertTrue(res["passed"])

    def test_humanness_drops_duplicates_and_cross_class_texts(self) -> None:
        humans = _human_posts(31, 30)
        ais = _ai_posts(32, 30)
        shared = "bài này lỡ nằm ở cả hai tệp nên phải bị loại khỏi cả hai lớp"
        h_file = _write_jsonl(self.tmp / "h_dup.jsonl", [{"text": t} for t in humans + [humans[0]] * 5 + [shared]])
        a_file = _write_jsonl(self.tmp / "a_dup.jsonl", [{"text": t} for t in ais + [shared]])
        m = corpus.train_humanness([h_file], [a_file], out=self.tmp / "dup_model.json")["metrics"]
        own_dups = (len(humans) - len(set(humans))) + (len(ais) - len(set(ais)))
        self.assertEqual((m["dropped_duplicates"], m["dropped_cross_class"]), (5 + own_dups, 1))
        self.assertEqual((m["n_human"], m["n_ai"]), (len(set(humans)), len(set(ais))))

    def test_broken_models_raise_value_error(self) -> None:
        broken = self.tmp / "broken.json"
        broken.write_text('{"schema": "khac", "weights": [1]}', encoding="utf-8")
        with self.assertRaises(ValueError):
            corpus.score_humanness(IN_STYLE_DRAFT, model_path=broken)
        r = subprocess.run(
            [sys.executable, CLI, "corpus", "score-humanness", "--model", str(broken), "--no-star-prompt"],
            input=IN_STYLE_DRAFT, capture_output=True, text=True, timeout=60,
        )
        self.assertEqual(r.returncode, 2)
        self.assertNotIn("Traceback", r.stderr)
        corpus.ingest("hong", [self.corpus_file])
        try:
            prof_path = pathlib.Path(self.ingest_res["path"]).parent / "hong" / "profile.json"
            prof = json.loads(prof_path.read_text(encoding="utf-8"))
            prof["classifier"] = {"feature_names": ["x"], "weights": [1.0]}
            prof_path.write_text(json.dumps(prof), encoding="utf-8")
            with self.assertRaises(ValueError):
                corpus.corpus_fit(IN_STYLE_DRAFT, "hong")
            corpus.calibrate("hong", [self.ai_file], [])
            self.assertEqual(corpus.corpus_fit(IN_STYLE_DRAFT, "hong")["method"], "classifier")
        finally:
            corpus.remove("hong")

    def test_calibrate_separates_author_from_ai_and_other_authors(self) -> None:
        corpus.ingest("khac", [_write_jsonl(self.tmp / "khac.jsonl", [{"text": t} for t in _other_author_posts(21, 40)])])
        corpus.ingest("cal", [self.corpus_file])
        (self.tmp / "sub").mkdir(exist_ok=True)
        ai_same_stem = _write_jsonl(self.tmp / "sub" / "ai.jsonl", [{"text": t} for t in _ai_posts(14, 30)])
        try:
            res = corpus.calibrate("cal", [self.ai_file, ai_same_stem, self.corpus_file], ["khac"])
            m = res["metrics"]
            self.assertGreaterEqual(m["auc"], 0.95)
            self.assertGreaterEqual(m["self"]["share_fit_ge_60"], 0.75)
            self.assertEqual(m["self"]["n_test"], 8)
            self.assertEqual(set(m["sources"]), {"ai", "ai#2", "corpus:khac"})
            self.assertEqual(m["dropped_overlap_with_label"], 40)
            n_neg = sum(s["n_test"] for s in m["sources"].values())
            self.assertEqual(n_neg, 200 + 30 + 40 - m["dropped_duplicates"])
            raw_profile = (pathlib.Path(self.ingest_res["path"]).parent / "cal" / "profile.json").read_text(encoding="utf-8")
            for frag in CASUAL_FRAGMENTS + AI_FRAGMENTS + OTHER_AUTHOR_FRAGMENTS:
                self.assertNotIn(frag, raw_profile)
            good = corpus.corpus_fit(IN_STYLE_DRAFT, "cal")
            self.assertEqual(good["method"], "classifier")
            self.assertTrue(good["passed"])
            self.assertFalse(corpus.corpus_fit(AI_DRAFT, "cal")["passed"])
            self.assertFalse(corpus.corpus_fit(_other_author_posts(99, 1)[0], "cal")["passed"])
            self.assertEqual(corpus.corpus_fit(IN_STYLE_DRAFT, "mau")["method"], "distance")
            card = self._assert_card_has_no_raw_text("cal")
            self.assertTrue(card["calibrated"])
            self.assertTrue(0 < len(card["distinctive"]) <= corpus.CARD_TOP_FEATURES)
            for d in card["distinctive"]:
                self.assertEqual(d["direction"] == "nhiều hơn", d["label_mean"] > d["negative_mean"], msg=d["feature"])
            clf = corpus.load_profile("cal")["classifier"]
            effect = {
                n: abs(own - neg) / std
                for n, own, neg, std in zip(clf["feature_names"], clf["label_mean"], clf["negative_mean"], clf["std"])
            }
            shown = [d["feature"] for d in card["distinctive"]]
            self.assertTrue(all(effect[n] >= corpus.CARD_MIN_EFFECT for n in shown))
            self.assertEqual(shown, sorted(shown, key=lambda n: -effect[n]))
            near_equal = [n for n, e in effect.items() if e < corpus.CARD_MIN_EFFECT]
            self.assertTrue(near_equal)
            self.assertFalse(set(near_equal) & set(shown))
            self.assertFalse(self._assert_card_has_no_raw_text("mau")["calibrated"])
            with self.assertRaises(ValueError):
                corpus.calibrate("cal", [], [])
            with self.assertRaises(ValueError):
                corpus.calibrate("cal", [], ["cal"])
        finally:
            corpus.remove("khac")
            corpus.remove("cal")

    def _assert_card_has_no_raw_text(self, label: str) -> dict:
        card = corpus.style_card(label)
        self.assertLessEqual(len(card["lines"]), 25)
        docs_path = pathlib.Path(self.ingest_res["path"]).parent / label / "docs.jsonl"
        doc_grams = set()
        for line in docs_path.read_text(encoding="utf-8").splitlines():
            toks = corpus._tokens(json.loads(line)["text"])
            doc_grams.update(tuple(toks[i:i + 8]) for i in range(len(toks) - 7))
        card_toks = corpus._tokens("\n".join(card["lines"]))
        self.assertTrue(doc_grams)
        self.assertFalse({tuple(card_toks[i:i + 8]) for i in range(len(card_toks) - 7)} & doc_grams)
        return card

    def test_gate_without_corpus_is_unchanged(self) -> None:
        text = "Tuần trước mình giảm thời gian nhập liệu từ 3 tiếng xuống 20 phút nhờ bỏ 2 bước thừa."
        default = core.run_publish_gate(text, genre="social")
        explicit = core.run_publish_gate(text, genre="social", corpus_label=None, humanness_model=None)
        self.assertEqual(default, explicit)
        self.assertEqual(
            set(default),
            {"label", "genre", "dialect", "persona_slug", "passed", "verdict", "slop_score",
             "humanity_score", "estimated_spoken_seconds", "gates", "report", "needs_human_read", "advisories", "char_count"},
        )
        self.assertEqual([g["gate"] for g in default["gates"]], [1, 2, 3, 4, 5])
        self.assertEqual(default["verdict"], "XUẤT BẢN (PASS 5/5)")

    def test_gate2_warning_count_only_fails_outside_corpus_mode(self) -> None:
        # Bài mẫu này do AI viết nên HV21 cũng bắt. Ca này chỉ thử nhánh đếm cảnh báo của Cổng 2, nên tắt HV21 ra.
        only_warnings = {"disable_rules": ["HV21"]}
        plain = core.run_publish_gate(WARN_HEAVY_HUMAN, genre="social", user_config=only_warnings)
        warns = sum(f["severity"] == "warn" for f in plain["report"]["findings"])
        self.assertGreaterEqual(warns, 5)
        self.assertLessEqual(plain["slop_score"], 25)
        self.assertFalse(plain["gates"][1]["passed"])
        self.assertIn("cảnh báo cần gọt", plain["gates"][1]["detail"])

        in_corpus = core.run_publish_gate(WARN_HEAVY_HUMAN, genre="social", corpus_label="mau", user_config=only_warnings)
        self.assertTrue(in_corpus["gates"][1]["passed"])
        self.assertIn(f"Chế độ corpus: {warns} cảnh báo", in_corpus["gates"][1]["detail"])
        self.assertEqual(plain["report"]["findings"], in_corpus["report"]["findings"])

        hard = core.run_publish_gate(IN_STYLE_DRAFT + "\n\nGửi [Tên của bạn] nha", genre="social", corpus_label="mau")
        self.assertFalse(hard["gates"][1]["passed"])

    def test_gate_with_corpus_adds_gate_6(self) -> None:
        res = core.run_publish_gate(IN_STYLE_DRAFT, genre="social", corpus_label="mau", humanness_model=str(self.model_path))
        self.assertEqual([g["gate"] for g in res["gates"]], [1, 2, 3, 4, 5, 6])
        g6 = res["gates"][5]
        self.assertEqual(g6["name"], "Văn phong người thật")
        self.assertTrue(g6["passed"], msg=g6["detail"])
        self.assertEqual(set(res["corpus_style"]), {"corpus_label", "fit", "copy_risk", "humanness"})
        self.assertEqual(res["gates"][4]["detail"], "ĐẠT 5 CỔNG NỀN — phán quyết cuối theo Cổng 6")

        slot = core.run_publish_gate(IN_STYLE_DRAFT + "\n\n[cần bổ sung: số đơn tháng này]", genre="social", corpus_label="mau")
        self.assertFalse(slot["gates"][5]["passed"])
        self.assertEqual(slot["corpus_style"]["placeholders"], ["[cần bổ sung: số đơn tháng này]"])
        self.assertFalse(slot["passed"])

        copied = core.run_publish_gate(self.posts[0], genre="social", corpus_label="mau")
        self.assertFalse(copied["gates"][5]["passed"])
        self.assertTrue(copied["corpus_style"]["copy_risk"]["flagged"])
        self.assertFalse(copied["passed"])

    def _call(self, name: str, args: dict, public_safe: bool) -> dict:
        return mcp.handle_request(
            {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": args}},
            public_safe=public_safe,
        )["result"]

    def test_mcp_public_safe_allowlists(self) -> None:
        corpus.ingest("pub", [self.corpus_file])
        try:
            listed = mcp.handle_request({"jsonrpc": "2.0", "id": 1, "method": "tools/list"}, public_safe=True)
            names = {t["name"] for t in listed["result"]["tools"]}
            self.assertTrue({"unslop_corpus_list", "unslop_corpus_fit", "unslop_corpus_exemplars", "unslop_humanness_score"} <= names)
            fit_args = {"text": IN_STYLE_DRAFT, "label": "mau"}
            ex_args = {"query": "cà phê", "label": "pub"}
            with mock.patch.dict(os.environ, {"UNSLOP_PUBLIC_CORPORA": "pub"}):
                self.assertTrue(self._call("unslop_corpus_fit", fit_args, True)["isError"])
                self.assertTrue(self._call("unslop_corpus_exemplars", {"query": "cà phê", "label": "mau"}, True)["isError"])
                locked = self._call("unslop_corpus_exemplars", ex_args, True)
                self.assertTrue(locked["isError"])
                self.assertIn("UNSLOP_PUBLIC_EXEMPLARS", locked["content"][0]["text"])
                ok = self._call("unslop_corpus_fit", {**fit_args, "label": "pub"}, True)
                self.assertFalse(ok["isError"])
                self.assertNotIn("copy_risk", json.loads(ok["content"][0]["text"]))
                pub_list = json.loads(self._call("unslop_corpus_list", {}, True)["content"][0]["text"])
                self.assertEqual([c["label"] for c in pub_list["corpora"]], ["pub"])
                self.assertEqual(pub_list["corpora"][0]["style_card"], corpus.style_card("pub"))
            with mock.patch.dict(os.environ, {"UNSLOP_PUBLIC_CORPORA": "pub", "UNSLOP_PUBLIC_EXEMPLARS": "pub"}):
                opened = self._call("unslop_corpus_exemplars", ex_args, True)
                self.assertFalse(opened["isError"])
                self.assertTrue(json.loads(opened["content"][0]["text"])["exemplars"])
                fit_open = json.loads(self._call("unslop_corpus_fit", {**fit_args, "label": "pub"}, True)["content"][0]["text"])
                self.assertIn("copy_risk", fit_open)
            with mock.patch.dict(os.environ, {"UNSLOP_PUBLIC_CORPORA": "", "UNSLOP_PUBLIC_EXEMPLARS": "pub"}):
                self.assertTrue(self._call("unslop_corpus_exemplars", ex_args, True)["isError"])
            with mock.patch.dict(os.environ, {"UNSLOP_PUBLIC_CORPORA": "pub"}):
                self.assertTrue(self._call("unslop_humanness_score", {"text": "abc", "model_path": str(self.model_path)}, True)["isError"])
                missing = self._call("unslop_humanness_score", {"text": "abc"}, True)
                self.assertTrue(missing["isError"])
                self.assertNotIn(str(self.tmp), missing["content"][0]["text"])
                default_model = pathlib.Path(os.environ["UNSLOP_HOME"]) / "models" / "humanness.json"
                default_model.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(self.model_path, default_model)
                scored = self._call("unslop_humanness_score", {"text": AI_DRAFT}, True)
                self.assertFalse(scored["isError"])
                self.assertNotIn("model_path", json.loads(scored["content"][0]["text"]))
                default_model.unlink()
            with mock.patch.dict(os.environ, {"UNSLOP_PUBLIC_CORPORA": ""}):
                self.assertTrue(self._call("unslop_corpus_fit", {**fit_args, "label": "pub"}, True)["isError"])
            self.assertIn("copy_risk", json.loads(self._call("unslop_corpus_fit", fit_args, False)["content"][0]["text"]))
            self.assertFalse(self._call("unslop_corpus_exemplars", ex_args, False)["isError"])
            self.assertFalse(self._call("unslop_humanness_score", {"text": AI_DRAFT, "model_path": str(self.model_path)}, False)["isError"])

            persona_mod.save_persona({"slug": "giong-mau", "display_name": "Giọng mẫu"})
            check_args = {"text": IN_STYLE_DRAFT, "persona_slug": "giong-mau"}
            with mock.patch.dict(os.environ, {"UNSLOP_PUBLIC_PERSONAS": "khac"}):
                self.assertTrue(self._call("unslop_persona_check", check_args, True)["isError"])
            with mock.patch.dict(os.environ, {"UNSLOP_PUBLIC_PERSONAS": "khac,giong-mau"}):
                self.assertFalse(self._call("unslop_persona_check", check_args, True)["isError"])
        finally:
            corpus.remove("pub")

    def test_cli_ingest_fit_roundtrip(self) -> None:
        env = dict(os.environ, UNSLOP_HOME=str(self.tmp / "cli-home"))
        draft = self.tmp / "draft.txt"
        draft.write_text(IN_STYLE_DRAFT, encoding="utf-8")

        def run(*args: str) -> subprocess.CompletedProcess:
            return subprocess.run([sys.executable, CLI, *args, "--no-star-prompt"], capture_output=True, text=True, env=env, timeout=60)

        r_ing = run("corpus", "ingest", "cli-mau", str(self.corpus_file), "--json")
        self.assertEqual(r_ing.returncode, 0, msg=r_ing.stderr)
        self.assertEqual(json.loads(r_ing.stdout)["doc_count"], 40)
        r_list = run("corpus", "list", "--json")
        self.assertEqual([c["label"] for c in json.loads(r_list.stdout)["corpora"]], ["cli-mau"])
        r_card = run("corpus", "card", "cli-mau")
        self.assertEqual(r_card.returncode, 0, msg=r_card.stderr)
        self.assertTrue(r_card.stdout.startswith("Thẻ giọng 'cli-mau'"))
        r_fit = run("corpus", "fit", "cli-mau", str(draft), "--json")
        self.assertEqual(r_fit.returncode, 0, msg=r_fit.stderr)
        self.assertGreaterEqual(json.loads(r_fit.stdout)["fit_score"], 60)
        r_gate = run("gate", str(draft), "--corpus", "cli-mau", "--format", "json")
        self.assertEqual(len(json.loads(r_gate.stdout)["gates"]), 6)
        (self.tmp / "cli-home" / "models").mkdir(exist_ok=True)
        shutil.copy(self.model_path, self.tmp / "cli-home" / "models" / "humanness.json")
        r_hm = run("gate", "--humanness", str(draft), "--format", "json")
        hm = json.loads(r_hm.stdout)
        self.assertEqual(hm["label"], str(draft))
        self.assertIn("humanness", hm["corpus_style"])
        r_bad = run("corpus", "fit", "../x", str(draft))
        self.assertEqual(r_bad.returncode, 2)


    def test_v64_style_blueprint_and_exemplar_g3_penalty(self) -> None:
        card = corpus.style_card("mau")
        bp = card.get("writing_blueprint")
        self.assertIsInstance(bp, dict)
        self.assertTrue({"format_archetype", "hook_rule", "layout_rule", "rhythm_rule", "voice_rule", "closing_rule", "avoid_list"} <= set(bp))
        self.assertIsInstance(card.get("structure_dna"), dict)

        rows = [
            {"text": "Có những ly cà phê muối làm buổi sáng trôi qua chậm rãi nhẹ nhàng", "likes": 2000},
            {"text": "Pha cà phê muối chuẩn 3 bước: đánh kem 40 giây, thêm 2g muối", "likes": 120},
        ]
        corpus.ingest("g3filter", [_write_jsonl(self.tmp / "g3filter.jsonl", rows)])
        try:
            ex = corpus.retrieve_exemplars("cà phê muối", "g3filter", k=2)
            self.assertEqual(ex["exemplars"][0]["text"], rows[1]["text"])
            # MCP unslop_corpus_list summary_only & label filter
            with mock.patch.dict(os.environ, {"UNSLOP_PUBLIC_CORPORA": "g3filter"}):
                sum_res = json.loads(self._call("unslop_corpus_list", {"summary_only": True}, True)["content"][0]["text"])
                self.assertEqual(sum_res["count"], 1)
                self.assertIsNone(sum_res["corpora"][0]["style_card"])
                self.assertTrue(sum_res["corpora"][0]["format_archetype"])
                one_res = json.loads(self._call("unslop_corpus_list", {"label": "g3filter"}, True)["content"][0]["text"])
                self.assertIsInstance(one_res["corpora"][0]["style_card"]["writing_blueprint"], dict)
        finally:
            corpus.remove("g3filter")

    def test_v64_mcp_gate_with_corpus_and_humanness_public_safe(self) -> None:
        corpus.ingest("pub", [self.corpus_file])
        default_model = pathlib.Path(os.environ["UNSLOP_HOME"]) / "models" / "humanness.json"
        default_model.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(self.model_path, default_model)
        try:
            diary_slop = (
                "Chiều nay mình mở lại cuốn sổ khách hàng cũ.\n\n"
                "Có người từng hỏi rất kỹ rồi im lặng. Có người mua xong rồi quên.\n\n"
                "Một cuốn sổ gọn gàng giúp mình làm việc hiệu quả hơn mỗi ngày."
            )
            with mock.patch.dict(os.environ, {"UNSLOP_PUBLIC_CORPORA": "pub"}):
                # Public-safe without exemplars must strip copy_risk & model_path, and block forbidden corpus
                self.assertTrue(self._call("unslop_gate", {"text": IN_STYLE_DRAFT, "corpus_label": "mau", "check_humanness": True}, True)["isError"])
                res_ok = self._call("unslop_gate", {"text": IN_STYLE_DRAFT, "genre": "social", "corpus_label": "pub", "check_humanness": True}, True)
                self.assertFalse(res_ok["isError"])
                p_ok = json.loads(res_ok["content"][0]["text"])
                self.assertEqual(len(p_ok["gates"]), 6)
                self.assertIn("corpus_style", p_ok)
                self.assertNotIn("copy_risk", p_ok["corpus_style"])
                self.assertNotIn("model_path", p_ok["corpus_style"]["humanness"])
                self.assertNotIn("trùng nguyên văn", p_ok["gates"][5]["detail"])

                res_bad = self._call("unslop_gate", {"text": diary_slop, "genre": "social", "corpus_label": "pub", "check_humanness": True}, True)
                p_bad = json.loads(res_bad["content"][0]["text"])
                self.assertFalse(p_bad["passed"])
                self.assertFalse(p_bad["gates"][5]["passed"])
                self.assertTrue(p_bad["corpus_style"]["fit"]["structure_alerts"])
        finally:
            default_model.unlink(missing_ok=True)
            corpus.remove("pub")


    def test_graft_persona_blueprint_loads_real_brand_persona(self):
        from pathlib import Path
        import unslop_corpus
        with tempfile.TemporaryDirectory() as tmp:
            old_home = os.environ.get("UNSLOP_HOME")
            os.environ["UNSLOP_HOME"] = tmp
            try:
                cfile = Path(tmp) / "sample.jsonl"
                docs = [
                    "Bữa nay đi cà phê với mấy anh em làm shop.\n\nHỏi ra ai cũng cài 5 con AI nhưng chẳng ai nhắn hỏi thăm khách cũ.\n\nNgồi cười trừ mà thấy nhột ghê kkk",
                    "Tui có thói quen rà lại tin nhắn cũ cuối tuần.\n\nLần nào mở ra cũng thấy vài khách hỏi mua từ tháng trước mà mình quên trả lời luôn.\n\nLàm ăn kiểu này mất đơn oan chứ đâu xa.",
                    "Mấy bạn hay hỏi dùng tool gì viết bài cho nhanh.\n\nThật ra tool nào cũng vậy thôi, không có chuyện thật thì viết sao cũng rỗng.\n\nCứ kể đúng việc mình làm là đủ rồi.",
                    "Hôm qua ngồi sửa lại bảng báo giá cho gọn.\n\nBỏ hết mấy câu màu mè đi, chừa lại đúng 3 dòng giá và bảo hành.\n\nKhách đọc 30 giây chốt luôn khỏi hỏi vòng vo.",
                    "Đừng chạy theo mấy khóa học hứa làm giàu sau 7 ngày.\n\nRa ngoài bán thử 10 đơn lẻ đi rồi tự hiểu khách cần gì.\n\nKinh nghiệm thật nằm ở chỗ va chạm chứ không nằm trong slide.",
                ]
                cfile.write_text("\n".join(json.dumps({"text": d}, ensure_ascii=False) for d in docs), encoding="utf-8")
                unslop_corpus.ingest("graftdemo", [cfile])
                pdir = Path(tmp) / "personas"
                pdir.mkdir(parents=True, exist_ok=True)
                (pdir / "demo-brand.json").write_text(json.dumps({
                    "slug": "demo-brand",
                    "display_name": "Demo Brand Voice",
                    "dialect": "south",
                    "pronouns": {"self": "tui", "audience": "bạn"},
                    "never_say": ["trong kỷ nguyên số"],
                    "protect_list": ["tui", "nha"],
                    "contrarian_beliefs": ["Làm thật ăn thật"],
                    "personal_red_lines": ["0% hashtag"],
                }, ensure_ascii=False), encoding="utf-8")
                g = unslop_corpus.graft_persona_blueprint("graftdemo", "demo-brand")
                self.assertEqual(g["corpus_label"], "graftdemo")
                self.assertIn("layout_rule", g["format_blueprint"])
                self.assertIn("rhythm_rule", g["format_blueprint"])
                self.assertIsNotNone(g["brand_persona"])
                self.assertEqual(g["brand_persona"]["slug"], "demo-brand")
                self.assertEqual(g["brand_persona"]["pronouns"]["self"], "tui")
                self.assertIn("trong kỷ nguyên số", g["brand_persona"]["never_say"])
            finally:
                if old_home is None:
                    os.environ.pop("UNSLOP_HOME", None)
                else:
                    os.environ["UNSLOP_HOME"] = old_home

class TestCorpusHardening(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = pathlib.Path(self._tmp.name)
        self.home = self.tmp / "home"
        self._old_home = os.environ.get("UNSLOP_HOME")
        os.environ["UNSLOP_HOME"] = str(self.home)
        self.sample_file = _write_jsonl(
            self.tmp / "small.jsonl",
            [
                {"text": "sáng nay tui mở quán lúc 6h, pha cà phê cho 5 khách quen nha"},
                {"text": "trưa trời mưa lớn quá, ngồi đóng 12 đơn hàng gửi đi Cần Thơ"},
                {"text": "chiều dọn kho thấy còn 3 thùng áo len, chụp hình đăng bán thử"},
            ],
        )

    def tearDown(self) -> None:
        if self._old_home is None:
            os.environ.pop("UNSLOP_HOME", None)
        else:
            os.environ["UNSLOP_HOME"] = self._old_home
        self._tmp.cleanup()

    def test_graft_rejects_traversal_symlink_and_corrupt_persona_and_corpus_symlink(self) -> None:
        corpus.ingest("demo", [self.sample_file])
        outside = self.tmp / "outside_secret.json"
        outside.write_text(json.dumps({"slug": "leak", "display_name": "Bi Mat", "role": "CEO"}), encoding="utf-8")

        for bad_slug in ("../outside_secret", "../../outside_secret", str(self.tmp / "outside_secret"), "a/b", "   "):
            with self.assertRaises(ValueError, msg=bad_slug):
                corpus.graft_persona_blueprint("demo", bad_slug)

        pdir = self.home / "personas"
        pdir.mkdir(parents=True, exist_ok=True)
        (pdir / "real.json").write_text(json.dumps({"slug": "real", "display_name": "Real"}), encoding="utf-8")
        (pdir / "link-out.json").symlink_to(outside)
        (pdir / "link-in.json").symlink_to(pdir / "real.json")
        with self.assertRaises(ValueError):
            corpus.graft_persona_blueprint("demo", "link-out")
        with self.assertRaises(ValueError):
            corpus.graft_persona_blueprint("demo", "link-in")

        (pdir / "bad-json.json").write_text("{broken", encoding="utf-8")
        with self.assertRaises(ValueError) as ctx:
            corpus.graft_persona_blueprint("demo", "bad-json")
        self.assertNotIn(str(self.tmp), str(ctx.exception))

        (pdir / "bad-type.json").write_text('["not-a-dict"]', encoding="utf-8")
        with self.assertRaises(ValueError):
            corpus.graft_persona_blueprint("demo", "bad-type")

        (pdir / "bad-utf8.json").write_bytes(b"\xff\xfe")
        with self.assertRaises(ValueError):
            corpus.graft_persona_blueprint("demo", "bad-utf8")

        (pdir / "weird-fields.json").write_text(
            json.dumps({"slug": 123, "name": "Legacy", "contrarian_beliefs": 99, "anchors": ["nha"], "never_use": "bad"}),
            encoding="utf-8",
        )
        g = corpus.graft_persona_blueprint("demo", "weird-fields")
        self.assertEqual(g["brand_persona"]["slug"], "weird-fields")
        self.assertEqual(g["brand_persona"]["name"], "Legacy")
        self.assertEqual(g["brand_persona"]["contrarian_beliefs"], [])
        self.assertEqual(g["brand_persona"]["signature_phrases"], ["nha"])
        self.assertEqual(g["brand_persona"]["never_say"], [])

        # Valid missing slug still returns None
        self.assertIsNone(corpus.graft_persona_blueprint("demo", "chua-ton-tai")["brand_persona"])

        # Symlinked corpus directory is rejected (including remove)
        outside_dir = self.tmp / "outside_corpus"
        outside_dir.mkdir()
        (outside_dir / "keep.txt").write_text("keep", encoding="utf-8")
        (self.home / "corpora" / "sym").symlink_to(outside_dir)
        with self.assertRaises(ValueError):
            corpus.remove("sym")
        self.assertTrue((outside_dir / "keep.txt").exists())
        self.assertNotIn("sym", [c["label"] for c in corpus.list_corpora()])

    def test_atomic_write_ignores_tmp_symlink_cleans_up_and_ingest_is_rollback_safe(self) -> None:
        victim = self.tmp / "victim.txt"
        victim.write_text("do-not-touch", encoding="utf-8")
        out = self.tmp / "out.json"
        out.with_name("out.json.tmp").symlink_to(victim)
        corpus._atomic_write(out, b'{"ok": true}\n')
        self.assertEqual(victim.read_text(encoding="utf-8"), "do-not-touch")
        self.assertEqual(stat.S_IMODE(out.stat().st_mode), 0o600)
        self.assertEqual(out.read_bytes(), b'{"ok": true}\n')

        # Failure during os.replace leaves no leftover temp file and preserves existing target
        with mock.patch("os.replace", side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                corpus._atomic_write(out, b'{"new": true}\n')
        self.assertEqual(out.read_bytes(), b'{"ok": true}\n')
        leftovers = [p for p in self.tmp.iterdir() if p.name.startswith(".out.json.")]
        self.assertEqual(leftovers, [])

        # Partial failure while re-ingesting an existing corpus keeps old corpus intact
        corpus.ingest("safe", [self.sample_file])
        old_docs = (self.home / "corpora" / "safe" / "docs.jsonl").read_bytes()
        old_prof = (self.home / "corpora" / "safe" / "profile.json").read_bytes()
        old_shingles = (self.home / "corpora" / "safe" / "shingles.bin").read_bytes()

        new_file = _write_jsonl(self.tmp / "new.jsonl", [{"text": "bài hoàn toàn mới thay thế kho cũ nha"}])
        real_write = corpus._atomic_write
        calls = 0

        def fail_on_third(p: pathlib.Path, data: bytes) -> None:
            nonlocal calls
            calls += 1
            if calls == 3:
                raise OSError("boom")
            real_write(p, data)

        with mock.patch.object(corpus, "_atomic_write", side_effect=fail_on_third):
            with self.assertRaises(OSError):
                corpus.ingest("safe", [new_file])
        self.assertEqual((self.home / "corpora" / "safe" / "docs.jsonl").read_bytes(), old_docs)
        self.assertEqual((self.home / "corpora" / "safe" / "profile.json").read_bytes(), old_prof)
        self.assertEqual((self.home / "corpora" / "safe" / "shingles.bin").read_bytes(), old_shingles)
        self.assertEqual([p.name for p in (self.home / "corpora").iterdir()], ["safe"])

    def test_corrupt_corpus_and_model_files_fail_cleanly_without_breaking_list(self) -> None:
        corpus.ingest("good", [self.sample_file])
        bad_dir = self.home / "corpora" / "badjson"
        bad_dir.mkdir(parents=True)
        (bad_dir / "profile.json").write_text("{corrupt", encoding="utf-8")

        partial_dir = self.home / "corpora" / "partial"
        partial_dir.mkdir(parents=True)
        (partial_dir / "profile.json").write_text(json.dumps({"feature_names": list(corpus.FEATURE_NAMES)}), encoding="utf-8")

        listed = {c["label"]: c for c in corpus.list_corpora()}
        self.assertIn("good", listed)
        self.assertEqual(listed["good"]["doc_count"], 3)
        self.assertTrue(listed["badjson"].get("corrupt"))

        # MCP list keeps healthy corpus and marks corrupt/partial ones stale instead of crashing
        with mock.patch.dict(os.environ, {"UNSLOP_PUBLIC_CORPORA": "good"}):
            pub = mcp.handle_request(
                {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "unslop_corpus_list", "arguments": {}}},
                public_safe=True,
            )["result"]
            self.assertFalse(pub["isError"])
            self.assertEqual([c["label"] for c in json.loads(pub["content"][0]["text"])["corpora"]], ["good"])
        priv = mcp.handle_request(
            {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "unslop_corpus_list", "arguments": {}}},
            public_safe=False,
        )["result"]
        self.assertFalse(priv["isError"])
        by_lbl = {c["label"]: c for c in json.loads(priv["content"][0]["text"])["corpora"]}
        self.assertTrue(by_lbl["badjson"]["stale"])
        self.assertTrue(by_lbl["partial"]["stale"])

        with self.assertRaises(ValueError) as ctx_p:
            corpus.corpus_fit("sáng nay tui đi pha cà phê", "partial")
        self.assertNotIn(str(self.tmp), str(ctx_p.exception))

        # Corrupt docs.jsonl (bad JSON, non-dict, bad engagement)
        docs_path = self.home / "corpora" / "good" / "docs.jsonl"
        orig_docs = docs_path.read_text(encoding="utf-8")
        docs_path.write_text('{"id": 0, "text": "sáng nay tui mở quán cà phê ngon", "engagement": "oops"}\n', encoding="utf-8")
        ex = corpus.retrieve_exemplars("cà phê", "good", k=1)
        self.assertEqual(ex["exemplars"][0]["engagement"], 0.0)
        docs_path.write_text('["not-a-dict"]\n', encoding="utf-8")
        with self.assertRaises(ValueError) as ctx_d:
            corpus.retrieve_exemplars("cà phê", "good", k=1)
        self.assertNotIn(str(self.tmp), str(ctx_d.exception))
        docs_path.write_bytes(b"\xff\xfe\n")
        with self.assertRaises(ValueError):
            corpus.retrieve_exemplars("cà phê", "good", k=1)
        docs_path.write_text(orig_docs, encoding="utf-8")

        # Corrupt shingles.bin (truncated & unsorted)
        sh_path = self.home / "corpora" / "good" / "shingles.bin"
        sh_path.write_bytes(b"\x01\x02\x03")
        with self.assertRaises(ValueError) as ctx_s:
            corpus.copy_risk("a b c d e f g h", "good")
        self.assertNotIn(str(self.tmp), str(ctx_s.exception))
        sh_path.write_bytes((20).to_bytes(8, "little") + (10).to_bytes(8, "little"))
        with self.assertRaises(ValueError):
            corpus.copy_risk("a b c d e f g h", "good")

        # Missing default humanness model does not leak UNSLOP_HOME path
        with self.assertRaises(FileNotFoundError) as ctx_m:
            corpus.score_humanness("xin chào")
        self.assertNotIn(str(self.tmp), str(ctx_m.exception))

        # Unhashable / duplicate feature_names, negative std, bad UTF-8 humanness model -> ValueError
        mpath = self.tmp / "bad_model.json"
        for payload in (
            {"schema": corpus.HUMANNESS_SCHEMA, "feature_names": [["x"]], "mean": [0], "std": [1], "weights": [0], "bias": 0, "threshold": 0.5},
            {"schema": corpus.HUMANNESS_SCHEMA, "feature_names": ["words_log", "words_log"], "mean": [0, 0], "std": [1, 1], "weights": [0, 0], "bias": 0, "threshold": 0.5},
            {"schema": corpus.HUMANNESS_SCHEMA, "feature_names": ["words_log"], "mean": [0], "std": [-1], "weights": [0], "bias": 0, "threshold": 0.5},
        ):
            mpath.write_text(json.dumps(payload), encoding="utf-8")
            with self.assertRaises(ValueError):
                corpus.score_humanness("xin chào", model_path=mpath)
        mpath.write_bytes(b"\xff\xfe")
        with self.assertRaises(ValueError) as ctx_u:
            corpus.score_humanness("xin chào", model_path=mpath)
        self.assertNotIn(str(self.tmp), str(ctx_u.exception))

        # build_profile skips non-dict and non-string text entries
        prof = corpus.build_profile(["bad", {"text": 123}, {"text": ["a"]}, {"text": "tui đi pha cà phê sáng nay"}])  # type: ignore[list-item]
        self.assertEqual(prof["doc_count"], 1)

    def test_calibrate_and_train_humanness_bounds_and_dedup_others(self) -> None:
        h_file = _write_jsonl(self.tmp / "h.jsonl", [{"text": t} for t in _human_posts(41, 12)])
        o_file = _write_jsonl(self.tmp / "o.jsonl", [{"text": t} for t in _other_author_posts(42, 12)])
        a_file = _write_jsonl(self.tmp / "a.jsonl", [{"text": t} for t in _ai_posts(43, 12)])
        corpus.ingest("h1", [h_file])
        corpus.ingest("o1", [o_file])

        for bad_folds in (0, 1, -2, 20):
            with self.assertRaises(ValueError, msg=bad_folds):
                corpus.calibrate("h1", [a_file], [], folds=bad_folds)

        # Duplicate other_labels must not double-load or inflate dropped_duplicates
        r1 = corpus.calibrate("h1", [], ["o1"], iterations=10)
        r2 = corpus.calibrate("h1", [], ["o1", "o1", "o1"], iterations=10)
        self.assertEqual(r1["metrics"]["dropped_duplicates"], r2["metrics"]["dropped_duplicates"])

        # p_ref clamped strictly inside (0, 1) even if OOF quantile underflows to 0.0
        with mock.patch.object(corpus, "_quantile", return_value=0.0):
            corpus.calibrate("h1", [a_file], [], iterations=5)
        loaded = corpus.load_profile("h1")
        self.assertGreater(loaded["classifier"]["p_ref"], 0.0)
        self.assertLess(loaded["classifier"]["p_ref"], 1.0)

        for kwargs in (
            {"val_ratio": 0.0},
            {"test_ratio": 0.0},
            {"val_ratio": 0.5, "test_ratio": 0.5},
            {"val_ratio": 0.48, "test_ratio": 0.48},
            {"max_fpr": 1.0},
            {"max_fpr": -0.1},
        ):
            with self.assertRaises(ValueError, msg=kwargs):
                corpus.train_humanness([h_file], [a_file], out=self.tmp / "m.json", iterations=5, **kwargs)


if __name__ == "__main__":
    unittest.main()
