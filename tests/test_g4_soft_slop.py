"""Kiểm thử họ luật Soft-AI Gen-4 (G4-*), chỉ số anchor_density và chống phạt nhầm (v7 slice 1)."""
from __future__ import annotations

import pathlib
import re
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import unslop_core as core  # noqa: E402

OWNER_OPENER_A = (
    "Chuyển đổi doanh nghiệp sang AI Native, có một chuyện khó hơn chuyện chọn công nghệ: "
    "Làm sao để mọi người thay đổi cách làm việc mỗi ngày."
)
OWNER_OPENER_B = (
    "Với tiệm spa và dịch vụ làm đẹp, cảnh khách hẹn cuối tuần rồi sát giờ không ghé "
    "rất dễ làm trống ca thợ lẫn lỡ doanh thu."
)
NEW_G4_CODES = {
    "G4-REVEAL",
    "G4-SECTOR-OPENER",
    "G4-NOT-X-BUT-Y",
    "G4-TRIAD",
    "G4-ABSTRACT-OPENER",
    "G4-SCENE-CLICHE",
    "G4-NO-ANCHOR",
}
EXEMPT_GENRES = ("academic", "administrative", "technical")
ANCHOR_GENRES = ("social", "micro_social", "sales", "script")


def _codes(text: str, genre: str = "social", **kwargs: object) -> set[str]:
    rep = core.analyze_text(text, genre=genre, include_custom_tells=False, **kwargs)  # type: ignore[arg-type]
    return {f["code"] for f in rep["findings"]}


class TestG4SoftSlop(unittest.TestCase):
    def test_rules_json_schema_for_g4_family(self) -> None:
        rules = core.load_rules()["rules"]
        by_code = {r["code"]: r for r in rules if r.get("code") in NEW_G4_CODES}
        self.assertEqual(set(by_code), NEW_G4_CODES)
        valid_dims = {"artifacts", "lexical", "syntax", "cadence", "redundancy", "formatting"}
        for code, rule in by_code.items():
            self.assertTrue(rule.get("id", "").startswith("G4_"), msg=code)
            self.assertIn(rule["dimension"], valid_dims, msg=code)
            self.assertTrue(str(rule.get("label", "")).strip(), msg=code)
            self.assertTrue(str(rule.get("suggestion", "")).strip(), msg=code)
            self.assertGreater(int(rule["weight"]), 0, msg=code)
            re.compile(rule["pattern"])
            overrides = rule.get("genre_overrides", {})
            for g in EXEMPT_GENRES:
                self.assertEqual(overrides.get(g), 0, msg=f"{code} phải miễn phạt genre={g}")

    def test_owner_openers_a_and_b_caught_and_exempt_in_formal_genres(self) -> None:
        rep_a = core.analyze_text(OWNER_OPENER_A, genre="social", include_custom_tells=False)
        self.assertGreater(rep_a["slop_score"], 0)
        self.assertLess(rep_a["humanity_score"], 100)
        self.assertIn("G4-REVEAL", {f["code"] for f in rep_a["findings"]})
        self.assertIn("G4-ABSTRACT-OPENER", {f["code"] for f in rep_a["findings"]})
        self.assertEqual(rep_a["metrics"]["anchor_density"], 0.0)

        rep_b = core.analyze_text(OWNER_OPENER_B, genre="social", include_custom_tells=False)
        self.assertGreater(rep_b["slop_score"], 0)
        self.assertLess(rep_b["humanity_score"], 100)
        self.assertIn("G4-SECTOR-OPENER", {f["code"] for f in rep_b["findings"]})
        self.assertIn("G4-SCENE-CLICHE", {f["code"] for f in rep_b["findings"]})
        self.assertEqual(rep_b["metrics"]["anchor_density"], 0.0)

        for g in EXEMPT_GENRES:
            self.assertEqual(_codes(OWNER_OPENER_A, genre=g) & NEW_G4_CODES, set(), msg=f"a/{g}")
            self.assertEqual(_codes(OWNER_OPENER_B, genre=g) & NEW_G4_CODES, set(), msg=f"b/{g}")

    def test_g4_reveal_variants_and_guards(self) -> None:
        positives = [
            "Làm xưởng lâu, có một chuyện khó hơn chuyện kiếm khách: giữ thợ giỏi ở lại.",
            "Có một vấn đề quan trọng hơn nhiều so với giá nhập: tốc độ xoay vòng vốn.",
            "Có một điều lớn hơn cả doanh thu:",
            "Có một thứ đắt hơn tiền bạc: uy tín với bạn hàng.",
            "Điều đáng sợ nhất là: không ai dám báo lỗi sớm.",
            "Điều quan trọng nhất ở đây: ghi rõ lịch hẹn.",
            "Điều thú vị là: khách cũ quay lại nhờ một tin nhắn ngắn.",
            "Sự thật là nhiều đội bận cả ngày vì thiếu đầu mối chốt việc.",
            "Bí mật nằm ở cách chia ca buổi sáng.",
        ]
        for s in positives:
            self.assertIn("G4-REVEAL", _codes(s), msg=s)

        negatives = [
            "Điều quan trọng là nhớ tắt bếp trước khi ra khỏi nhà.",
            "Đây là tài liệu bí mật của phòng kỹ thuật.",
            "Mình kể lại sự thật với anh Nam lúc 9h sáng.",
            "Có một chuyện nhỏ xảy ra ở kho chiều qua.",
        ]
        for s in negatives:
            self.assertNotIn("G4-REVEAL", _codes(s), msg=s)

        for g in EXEMPT_GENRES:
            self.assertNotIn("G4-REVEAL", _codes("Sự thật là quy trình cần rà lại.", genre=g))

    def test_g4_sector_opener_variants_and_guards(self) -> None:
        positives = [
            "Với tiệm tóc nhỏ, lịch trống buổi chiều rất dễ gây lãng phí thợ lẫn hụt thu.",
            "Với các chủ quán ăn, nguyên liệu thừa thường làm đội chi phí và khó kiểm sổ.",
            "Với những doanh nghiệp dịch vụ, quy trình rối hay khiến trễ hẹn cũng như mất khách.",
            "Với shop quần áo, tồn mẫu cũ rất dễ đọng vốn lẫn chật kho.",
            "Với người mới mở lớp, lịch dày thường gây mệt mỏi và giảm sức bền.",
            "Với anh chị làm nhân sự, tin tuyển gấp hay làm sót hồ sơ cũng như chậm phản hồi.",
        ]
        for s in positives:
            self.assertIn("G4-SECTOR-OPENER", _codes(s), msg=s)

        negatives = [
            # Không có 'rất dễ|thường|hay'
            "Với tiệm bánh mình ở Tân Bình, sáng nay bán hết 40 ổ trước 8h.",
            # 'và' đứng TRƯỚC 'rất dễ', không có 'lẫn|và|cũng như' sau 'rất dễ'
            "Với tiệm spa và làm đẹp, mưa lớn rất dễ vắng khách.",
            # Nằm ở câu thứ 2, không phải câu đầu
            "Sáng nay 8h mình ghé tiệm Lan. Với tiệm spa nhỏ, hủy lịch sát giờ rất dễ trống ca lẫn hụt thu.",
        ]
        for s in negatives:
            self.assertNotIn("G4-SECTOR-OPENER", _codes(s), msg=s)

    def test_g4_not_x_but_y_position_and_count(self) -> None:
        # 1 lần ở câu 1 -> bắt
        s1 = "Vấn đề không phải thiếu vốn mà là thiếu người phụ."
        self.assertIn("G4-NOT-X-BUT-Y", _codes(s1))

        # 1 lần ở câu 2 -> bắt
        s2 = "Sáng nay 8h mình mở cửa kho. Cách sắp mới không chỉ gọn chỗ mà còn dễ đếm hàng."
        self.assertIn("G4-NOT-X-BUT-Y", _codes(s2))

        # 2 lần ở câu 3 và câu 4 -> bắt
        s34 = (
            "Sáng nay 8h mình giao 12 đơn ở quận 5. "
            "Chiều 15h trời đổ mưa to. "
            "Bán bền không phải là chạy thật nhiều tin mà là giữ hẹn giao. "
            "Cách đó không chỉ giảm đơn hoàn mà còn giữ khách quay lại."
        )
        self.assertIn("G4-NOT-X-BUT-Y", _codes(s34))

        # 1 lần duy nhất ở câu 3 -> không bắt
        s3_once = (
            "Sáng nay 8h mình giao 12 đơn ở quận 5. "
            "Chiều 15h trời đổ mưa to. "
            "Trễ chuyến không phải lỗi của tài xế mà do đường ngập."
        )
        self.assertNotIn("G4-NOT-X-BUT-Y", _codes(s3_once))

        # Tiểu từ 'mà' cuối câu -> không bắt
        self.assertNotIn("G4-NOT-X-BUT-Y", _codes("Tôi không phải quản lý đâu mà."))

    def test_g4_triad_count_and_guards(self) -> None:
        two_triads = (
            "Sổ gọn giúp đội nắm rõ đầu việc, giảm bớt sai sót, rút ngắn chờ đợi. "
            "Cuối tuần cả nhóm dễ theo dõi tiến độ, đối chiếu chi phí, chốt lại lịch mới."
        )
        self.assertIn("G4-TRIAD", _codes(two_triads))

        # Dạng A, B và C lặp 2 câu
        two_triads_va = (
            "Cách ghi mới giúp giảm giờ chờ, cắt bước thừa và tránh nhập nhầm. "
            "Mỗi sáng nhóm chỉ cần xem đơn mới, chia tuyến giao và chốt giờ chạy."
        )
        self.assertIn("G4-TRIAD", _codes(two_triads_va))

        # Chỉ 1 câu -> không bắt
        one_triad = "Sổ gọn giúp đội nắm rõ đầu việc, giảm bớt sai sót, rút ngắn chờ đợi."
        self.assertNotIn("G4-TRIAD", _codes(one_triad))

        # Có số liệu cụ thể hoặc liên từ nối câu -> không bắt
        not_triad = (
            "Sáng nay mình đi kho, kiểm 12 thùng, rồi ghé chợ. "
            "Chiều nay mình lấy 3 hộp, trả 200 nghìn, xong về nhà."
        )
        self.assertNotIn("G4-TRIAD", _codes(not_triad))

        # Danh từ mở đầu 'Hôm qua,' / 'Thứ nhất,' không phải 3 cụm song song
        lead_comma = (
            "Hôm qua, tôi xem sổ, ghi lại giá. "
            "Hôm nay, tôi đóng hàng, gửi ra bến."
        )
        self.assertNotIn("G4-TRIAD", _codes(lead_comma))

        # 1 âm tiết liệt kê đơn giản -> không bắt
        single_words = "Mình mua táo, lê, cam. Chị Lan mua gạo, muối, đường."
        self.assertNotIn("G4-TRIAD", _codes(single_words))

    def test_g4_abstract_opener_requires_zero_anchors(self) -> None:
        self.assertIn(
            "G4-ABSTRACT-OPENER",
            _codes("Giải pháp tốt luôn cần sự kiên nhẫn của cả tập thể."),
        )
        self.assertIn(
            "G4-ABSTRACT-OPENER",
            _codes("Tư duy làm việc gọn nhẹ giúp mọi người đỡ căng thẳng hơn."),
        )
        # Có mốc cụ thể ở câu đầu -> không bắt
        for anchored in (
            "Giải pháp này giúp xưởng 12 người rút kiểm sổ còn 18 phút.",
            "Câu chuyện của anh Minh ở Đà Nẵng khiến mình nghĩ lại.",
            'Bài học bắt đầu từ câu nói "hàng giao trễ rồi em ơi".',
            "Tôi đã sửa lại quy trình để tăng hiệu quả giao hàng.",
        ):
            self.assertNotIn("G4-ABSTRACT-OPENER", _codes(anchored), msg=anchored)

        # Từ trừu tượng chỉ xuất hiện ở câu 2 -> không bắt
        self.assertNotIn(
            "G4-ABSTRACT-OPENER",
            _codes("Mưa rơi từ sáng sớm. Hành trình mới bắt đầu từ đây."),
        )

    def test_g4_scene_cliche_opener_only(self) -> None:
        for s in (
            "Cảnh khách đứng chờ dài trước quầy khiến ai cũng sốt ruột.",
            "Hình ảnh quen thuộc mỗi sáng là bàn giấy chất đầy hồ sơ.",
            "Chắc hẳn ai cũng từng quên trả lời một tin nhắn quan trọng.",
            "Bạn có bao giờ tự hỏi vì sao lịch làm lúc nào cũng kín?",
        ):
            self.assertIn("G4-SCENE-CLICHE", _codes(s), msg=s)

        # Ở câu 2 trở đi -> không bắt
        later = "Sáng nay 7h quán mở cửa ở quận 1. Hình ảnh quen thuộc là hai bàn đầu đã kín chỗ."
        self.assertNotIn("G4-SCENE-CLICHE", _codes(later))

    def test_anchor_density_types_and_no_double_counting(self) -> None:
        empty_rep = core.analyze_text("   ", genre="social")
        self.assertEqual(empty_rep["metrics"]["anchor_density"], 0.0)
        self.assertEqual(empty_rep["metrics"]["anchor_count"], 0)

        # Số/giá/giờ/ngày
        self.assertEqual(core.compute_anchor_density("Giá 150 nghìn lúc 8h30 ngày 12/12")["anchor_count"], 3)
        self.assertEqual(core.compute_anchor_density("Mình trả $5 cho gói 1tr450")["anchor_count"], 2)

        # Tên riêng giữa câu, không tính đầu câu / sau dấu hai chấm / AI Native / ALL CAPS / Title Case
        self.assertEqual(core.compute_anchor_density("Hôm nay mình gọi Minh và Lan")["anchor_count"], 2)
        self.assertEqual(core.compute_anchor_density("Lý do: Làm sao để gọn hơn")["anchor_count"], 0)
        self.assertEqual(core.compute_anchor_density("Hướng đi AI Native đang rất phổ biến")["anchor_count"], 0)
        self.assertEqual(core.compute_anchor_density("Ra Đường Thấy Đông Quá Trời")["anchor_count"], 0)
        self.assertEqual(core.compute_anchor_density("BẢY CÁCH LÀM VIỆC NHANH HƠN")["anchor_count"], 0)
        self.assertEqual(core.compute_anchor_density("Hôm nay mọi người học tiếng Việt")["anchor_count"], 0)

        # Lời thoại trích dẫn
        self.assertEqual(core.compute_anchor_density('Họ nói "để em kiểm lại ngay"')["anchor_count"], 1)

        # Hành động ngôi 1 quá khứ; không bắt 'anh chị đã'
        self.assertGreaterEqual(core.compute_anchor_density("Tôi đã gửi thư lúc nãy")["anchor_count"], 1)
        self.assertEqual(core.compute_anchor_density("Tui vừa ghé tiệm")["anchor_count"], 1)
        self.assertEqual(core.compute_anchor_density("Anh chị đã từng thấy chưa?")["anchor_count"], 0)

        # Địa điểm cụ thể không bị đếm đúp
        self.assertEqual(core.compute_anchor_density("mình đi chợ Bến Thành")["anchor_count"], 1)
        self.assertEqual(core.compute_anchor_density("TP.HCM mưa rất to")["anchor_count"], 1)

        # 'cuối tuần rồi' / 'hết tháng rồi' không phải 'tuần rồi' / 'tháng rồi'
        self.assertEqual(core.compute_anchor_density("hẹn cuối tuần rồi không ghé")["anchor_count"], 0)
        self.assertEqual(core.compute_anchor_density("hết tháng rồi mà chưa xong")["anchor_count"], 0)
        self.assertEqual(core.compute_anchor_density("tuần rồi trời mưa to")["anchor_count"], 1)

    def test_g4_no_anchor_threshold_and_genres(self) -> None:
        # Đúng 60 từ, 0 mốc -> KHÔNG cảnh báo (chỉ phạt khi > 60 từ)
        base_sentence = "Mỗi người trong nhóm đều muốn công việc trôi chảy hơn khi chia rõ từng phần nhỏ để dễ nhìn."
        words_20 = core.WORD_RE.findall(base_sentence)
        self.assertEqual(len(words_20), 20)
        text_60 = "\n\n".join([base_sentence] * 3)
        rep_60 = core.analyze_text(text_60, genre="social", include_custom_tells=False)
        self.assertEqual(rep_60["metrics"]["total_words"], 60)
        self.assertEqual(rep_60["metrics"]["anchor_density"], 0.0)
        self.assertNotIn("G4-NO-ANCHOR", {f["code"] for f in rep_60["findings"]})

        # 61 từ, 0 mốc -> cảnh báo ở 4 thể loại social/micro_social/sales/script
        text_61 = text_60 + " Đúng."
        for g in ANCHOR_GENRES:
            rep = core.analyze_text(text_61, genre=g, include_custom_tells=False)
            self.assertEqual(rep["metrics"]["total_words"], 61)
            hits = [f for f in rep["findings"] if f["code"] == "G4-NO-ANCHOR"]
            self.assertEqual(len(hits), 1, msg=f"thiếu G4-NO-ANCHOR ở {g}")
            self.assertEqual(hits[0]["severity"], "warn")

        # 61 từ, 0 mốc -> KHÔNG cảnh báo ở các thể loại còn lại
        for g in ("general", "academic", "administrative", "technical", "visual_text"):
            self.assertNotIn("G4-NO-ANCHOR", _codes(text_61, genre=g), msg=g)

        # 61 từ, 1 mốc -> 1/61*100 = 1.64 >= 1.5 -> KHÔNG cảnh báo
        text_61_one = " ".join(words_20[:-1]) + " 12.\n\n" + "\n\n".join([base_sentence] * 2) + " Đúng."
        rep_ok = core.analyze_text(text_61_one, genre="social", include_custom_tells=False)
        self.assertEqual(rep_ok["metrics"]["total_words"], 61)
        self.assertEqual(rep_ok["metrics"]["anchor_count"], 1)
        self.assertGreaterEqual(rep_ok["metrics"]["anchor_density"], 1.5)
        self.assertNotIn("G4-NO-ANCHOR", {f["code"] for f in rep_ok["findings"]})

        # 80 từ, 1 mốc -> 1/80*100 = 1.25 < 1.5 -> CÓ cảnh báo
        text_80_one = " ".join(words_20[:-1]) + " 12.\n\n" + "\n\n".join([base_sentence] * 3)
        rep_low = core.analyze_text(text_80_one, genre="social", include_custom_tells=False)
        self.assertEqual(rep_low["metrics"]["total_words"], 80)
        self.assertEqual(rep_low["metrics"]["anchor_density"], 1.25)
        self.assertIn("G4-NO-ANCHOR", {f["code"] for f in rep_low["findings"]})

    def test_disable_rules_and_allowlist_apply_to_g4(self) -> None:
        codes_disabled = _codes(
            OWNER_OPENER_A,
            genre="social",
            user_config={"disable_rules": ["G4-REVEAL", "G4_ABSTRACT_OPENER"]},
        )
        self.assertEqual(codes_disabled & NEW_G4_CODES, set())

        codes_allowed = _codes(
            "Sự thật là việc này cần làm sớm.",
            genre="social",
            user_config={"allowlist": ["sự thật là"]},
        )
        self.assertNotIn("G4-REVEAL", codes_allowed)


if __name__ == "__main__":
    unittest.main()
