#!/usr/bin/env python3
"""Bảng kiểu viết địa chỉ nhà và câu dễ báo oan. Mọi địa chỉ trong tệp này là đồ bịa."""

from __future__ import annotations

import pathlib
import sys
import time
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "scripts"))

import unslop_short_form as short  # noqa: E402

# (kiểu viết, câu phải cảnh báo)
ADDRESSES = [
    ("đủ dấu, viết hoa", "Chị ở 45 Lê Lợi, quận 1."),
    ("chữ thường + quận", "Hôm qua chị Lan ở 45 lê lợi, quận 1 mua 3 ổ bánh mì."),
    ("chữ thường + địa chỉ", "Khách quen, địa chỉ: 45 nguyễn trãi, quận 5, mua 3 ổ hôm qua."),
    ("chữ thường + đ/c p4 q5", "Hôm qua mình giao 3 ổ cho chị Lan, đ/c 45/2 lê lợi, p4, q5."),
    ("chữ thường, chỉ chữ dẫn ở", "Chị ấy ở 45 lê lợi."),
    ("chữ thường, nhà số", "Ghé nhà số 45 lê lợi nha."),
    ("chữ thường, giao", "Giao 45 lê lợi p4 q5 giúp em."),
    ("chữ thường, ship", "Ship 45 lê lợi cho chị."),
    ("chữ thường, gửi về", "Gửi về 45 lê lợi giúp mình."),
    ("chữ thường, tên 4 chữ", "Mình ở 45 nguyễn thị minh khai."),
    ("chữ thường, hẻm", "Chị ở hẻm 45 lê lợi."),
    ("chữ thường, đường", "45 đường lê lợi nha shop."),
    ("chữ thường, số + đường", "Khách quen số 12 đường lê lợi."),
    ("không dấu + quận", "chi Lan o 45 le loi, quan 1"),
    ("không dấu + q1", "giao 45 le loi q1 nha"),
    ("không dấu, đường", "nha minh 123 duong le loi phuong 4"),
    ("không dấu, hẻm", "hem 12 nguyen trai, q.5"),
    ("không dấu, đc", "dc: 45/2 le loi, p4, q5"),
    ("p.5 viết hoa", "Chị Lan, 45 Lê Lợi, P.5, mua 3 ổ."),
    ("p.5 viết thường", "45 trần hưng đạo p.5 q.10"),
    ("q1 dính", "45 Lê Lợi Q1"),
    ("số gạch chéo", "Nhà em 45/2/7 Lê Lợi."),
    ("số gạch chéo + đường số", "Ghé 123/4 đường số 7 lúc 3 giờ."),
    ("số gạch nối", "Giao 45-47 Lê Lợi, Q1."),
    ("số + hẻm", "123 hẻm 45 bữa nào ghé."),
    ("ngõ", "Chị ở ngõ 12 Láng Hạ."),
    ("trong ngoặc", "Chị Lan (45 Lê Lợi) mua 3 ổ."),
    ("Đ.", "ở 45 Đ. Lê Lợi"),
    ("số nhà", "Ghi số nhà 12 Nguyễn Trãi."),
    ("số + tên", "Chị Lan số 12 Lê Lợi mua 3 ổ."),
    ("Đc viết hoa", "Đc: 45 Lê Lợi"),
    ("ship đến, có đơn hàng chen giữa", "Mai ship tới 45 Lê Lợi cho chị."),
    ("đường viết hoa không chữ dẫn", "Chị Lan, 5 đường Lê Lợi."),
    ("tiếng Anh", "She lives at 12 Sample Street."),
    ("căn hộ", "Phòng P0903 chung cư Giả."),
]

NOT_ADDRESSES = [
    "The album has 36 phone backgrounds inside.",
    "Your first 20 photographs will look bad.",
    "2030 PHONG CÁCH mới đang về.",
    "Bước 2: Xác Định 2 Nhu Cầu Quan Trọng Nhất.",
    "Nhìn tổng quan, bước 2 gửi 11 nhánh song song cho máy chạy.",
    "Cái áo 500k mặc xà xã 2 năm vẫn tốt.",
    "Giao 15 việc quan trọng cho đội.",
    "So 30 pots were sold in one morning.",
    "Ship 30 helped me write every day.",
    "Giá 45 nghìn một phần ở quận 1.", "Mình bán ở 45 nghìn thôi.", "gia 45 nghin o quan 1",
    "Bán 30 ổ bánh ở quận 1.", "Giao 30 đơn quận 7 xong trong sáng.", "Ship 15 phần quận 3 hết 2 tiếng.",
    "Mở 2 chi nhánh ở quận 7.", "Có 12 năm kinh nghiệm ở quận 1.", "Hơn 30 shop tại quận 1 đóng cửa.",
    "Ở 3 ngày là chán.", "Ở 20 năm nay rồi.", "Tại 3 Cửa Hàng bán 2 món.", "Nhà 3 Tầng Mặt Tiền.",
    "Mở cửa từ 8-22 giờ tại quận 1.", "Mở cửa 7 giờ 30 đường Nguyễn Huệ đông nghẹt.",
    "Sáng 12/3 đường Lê Lợi cấm xe.", "Ngày 9/7/2011, Nam Sudan.", "Đầu năm 2011, Đường Sách mở lại.",
    "Tháng 12 đường Lê Lợi ngập.", "Năm 2019 đường Nguyễn Huệ đông nghẹt.", "Mở 24/7 Slack DM.",
    "Luật 80/20 Framework For teams.", "Two books (4 Focus Habits) here.", "Tỷ lệ 1/2 đường, 1/2 sữa.",
    "Pha thêm 2 đường cát trắng.", "cho 2 pho bo tai nha", "Quán phở số 1 Sài Gòn đó.", "Quán số 1 phố này.",
    "Bánh mì số 1 Đà Nẵng đây.", "Tiệm số 1 Việt Nam.", "Áo số 10 Nguyễn Quang Hải ghi 2 bàn.",
    "Metro số 1 Bến Thành chạy rồi.", "Bắt đầu từ Số 0 Đến Triệu đô.", "Đội có số 7 Cristiano Ronaldo.",
    "Đứng ở 100 mét đầu là thấy.", "Ngủ ở 2 Đêm Đà Lạt.", "Đường này ngập 2 hôm.", "Bán 12 phần một ngày.",
    "Giảm 50% ở quận 1.", "Top 10 quán ngon quận 3.", "Trong 5 quán ở quận 5 thì quán này rẻ.",
]


class AddressTableTest(unittest.TestCase):
    def test_addresses_warn(self) -> None:
        missed = [kind for kind, text in ADDRESSES if "PII_ADDRESS" not in {a["rule_id"] for a in short.privacy(text)}]
        self.assertEqual([], missed)

    def test_ordinary_sentences_do_not_warn(self) -> None:
        wrong = [text for text in NOT_ADDRESSES if "PII_ADDRESS" in {a["rule_id"] for a in short.privacy(text)}]
        self.assertEqual([], wrong)

    def test_keep_never_quotes_a_sentence_with_a_number(self) -> None:
        for _, text in ADDRESSES:
            self.assertIsNone(short.keep_cut(text, [])["keep"], text)
        self.assertIsNone(short.keep_cut("Khách nói: “bánh 3 ổ này để mai còn giòn không em?”", [])["keep"])

    def test_many_numbers_stay_fast(self) -> None:
        for text in ("1/" * 30000, "45-" * 20000, "45 lê " * 10000, "số 12 " * 8000):
            start = time.perf_counter()
            short.privacy(text)
            short.keep_cut(text, [])
            self.assertLess(time.perf_counter() - start, 5)


if __name__ == "__main__":
    unittest.main()
