"""Regression tests for long-form viral essay calibration (G10/MOB1/Red-Zone P0)
and Copywriting/Storytelling AI-slop rules (STO1, STO2, CPY1)."""

from __future__ import annotations

import pathlib
import sys
import unittest

SCRIPTS = pathlib.Path(__file__).resolve().parents[1] / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import unslop_core as core  # noqa: E402
import unslop_judge as judge  # noqa: E402


class TestLongformAndCopyStorySlop(unittest.TestCase):
    def test_red_trigram_repeat_not_misclassified_as_red_zone_p0(self) -> None:
        # Short post (<500w) repeating a 3-word phrase 5 times triggers RED_TRIGRAM_REPEAT (warn),
        # which belongs to redundancy — NOT a Red Zone P0 blocker.
        para = (
            "Người lao động phải tự học công cụ mới mỗi tuần. "
            "Thu nhập của người lao động bị nén lại khi giá dịch vụ giảm. "
            "Nhiều người lao động làm 9 tiếng mỗi ngày mà vẫn thiếu ngủ. "
            "Khi người lao động chuyển sang làm độc lập, họ phải tự tìm khách. "
            "Bởi vậy người lao động cần một quy trình gọn trong 3 tiếng buổi sáng."
        )
        res = judge.judge_text(para, genre="social")
        p0_targets = [p["target"] for p in res.get("surgical_plan", []) if p.get("priority") == "P0"]
        self.assertNotIn("RED_TRIGRAM_REPEAT", p0_targets)

    def test_longform_essay_scales_g10_and_mob1(self) -> None:
        # ~1.650-word analytical essay with diverse ~105-word paragraphs and 6 occurrences
        # of a core topic noun ('người lao động') must not be falsely flagged by G10 or MOB1.
        themes = [
            ("kỹ sư phần mềm", "sửa lỗi đường truyền lúc nửa đêm", "máy chủ phân tán", "bản ghi giao dịch"),
            ("kế toán doanh nghiệp", "đối chiếu hóa đơn đầu vào", "bảng cân đối quý", "chứng từ thuế"),
            ("bác sĩ lâm sàng", "khám bệnh nhân cao tuổi", "hồ sơ bệnh án", "phác đồ điều trị"),
            ("kiến trúc sư", "đo đạc khu đất dốc", "bản vẽ kết cấu", "vật liệu gỗ tự nhiên"),
            ("chủ xưởng may", "kiểm tra từng đường chỉ", "cuộn vải cotton", "lô hàng xuất khẩu"),
            ("giáo viên tiểu học", "chấm vở tập viết", "phòng học buổi chiều", "phụ huynh học sinh"),
            ("thợ sửa điện lạnh", "leo mái tôn kiểm tra ống đồng", "đồng hồ đo áp suất", "máy nén điều hòa"),
            ("nhân viên vận hành kho", "sắp xếp kiện hàng dễ vỡ", "mã vạch kiểm kê", "chuyến xe liên tỉnh"),
            ("đầu bếp quán cơm", "nêm nồi nước dùng từ sáng sớm", "nguyên liệu tươi chợ đầu mối", "thực khách quen"),
            ("nhà nghiên cứu nông nghiệp", "theo dõi độ ẩm đất phù sa", "giống lúa chịu mặn", "mùa vụ đồng bằng"),
            ("kỹ thuật viên âm thanh", "cân chỉnh tiếng vang hội trường", "bàn trộn tín hiệu", "buổi diễn trực tiếp"),
            ("chuyên viên chăm sóc khách", "gọi điện xin lỗi khi đơn trễ", "lịch sử mua hàng", "khách lâu năm"),
            ("biên tập viên xuất bản", "rà từng chú thích lịch sử", "bản thảo in thử", "tư liệu lưu trữ"),
            ("tài xế giao vận", "tránh đoạn đường ngập nước", "lộ trình ngoại thành", "biên nhận ký tay"),
            ("thợ mộc đóng tủ", "bào phẳng mặt ván sồi", "khớp mộng âm dương", "xưởng thủ công"),
            ("quản lý chuỗi quán cà phê", "thử độ rang từng mẻ hạt", "máy pha áp suất", "ca bán buổi sáng"),
        ]
        # ~1.650-word analytical essay with diverse paragraphs (each ~105 words) where a core
        # topic trigram ('người lao động') appears 6 times: must NOT trigger G10 or MOB1.
        extra_sentences = [
            "Nhóm kỹ thuật phải dựng lại kịch bản kiểm thử tải cao sau khi lưu lượng cuối tuần tăng gấp ba.",
            "Sổ sách cuối quý cho thấy biên lợi nhuận ròng co hẹp do chi phí quảng cáo bám đuổi tăng liên tục.",
            "Hồ sơ bệnh nhân tuyến dưới thiếu ảnh chụp đối chiếu khiến bác sĩ trực đêm mất thêm hai tiếng rà soát.",
            "Bản vẽ móng băng trên sườn đồi buộc phải đổi sang cọc khoan nhồi sau đợt mưa kéo dài bốn ngày.",
            "Xưởng may giữ nguyên hai thợ cả kiểm từng lô vải mới thay vì giao khoán toàn bộ cho dây chuyền tự động.",
            "Giáo viên lớp hai dành mười lăm phút đầu giờ nghe từng em đọc to thay vì chỉ chấm bài tập trắc nghiệm.",
            "Đội bảo trì lạnh phải mang đồng hồ cơ dự phòng vì cảm biến điện tử hay báo sai khi độ ẩm vượt chín mươi phần trăm.",
            "Kho trung chuyển phân luồng hàng dễ vỡ riêng một băng chuyền để giảm tỷ lệ bồi hoàn trong mùa cao điểm.",
            "Quán cơm bình dân chốt thực đơn theo nguồn rau củ tươi buổi sáng ở chợ đầu mối thay vì nhập hàng đông lạnh.",
            "Ruộng thử nghiệm đồng bằng ghi nhận giống lúa chịu mặn giữ năng suất ổn định dù nước lợ xâm nhập sớm hai tuần.",
            "Hội trường bảy trăm chỗ cần căn lại độ trễ loa phụ để hàng ghế cuối nghe rõ lời diễn giả mà không bị dội âm.",
            "Tổng đài ưu tiên người trực có kinh nghiệm gọi lại khách gặp lỗi thanh toán thay vì đẩy toàn bộ sang trả lời tự động.",
            "Nhà xuất bản giữ lại hai vòng đọc bông thủ công cho bộ sử địa phương để tránh sai lệch tên địa danh cổ.",
            "Đội giao hàng nội thành chia lại cung giờ tránh bốn tuyến đường thường ngập sau năm giờ chiều mùa mưa.",
            "Thợ mộc chọn gỗ sồi sấy đủ độ ẩm mười hai phần trăm để cánh tủ không cong vênh sau một năm sử dụng.",
            "Chuỗi quán cà phê ghi lại nhiệt độ rang từng mẻ hạt vào sổ riêng để giữ vị ổn định qua các đợt thu hoạch khác nhau.",
        ]
        closings = [
            "Nhờ vậy hệ thống đứng vững trong phiên cao điểm cuối tuần.",
            "Nhờ vậy cửa hàng giữ được biên lãi dương suốt hai quý liền.",
            "Bệnh nhân được xử trí kịp lúc trước khi triệu chứng chuyển nặng.",
            "Công trình không bị lún nứt qua hai mùa mưa bão liên tiếp.",
            "Tỷ lệ hàng lỗi trả về giảm xuống còn chưa tới một phần trăm.",
            "Học sinh tiến bộ rõ rệt sau ba tuần luyện phát âm đều đặn.",
            "Máy lạnh vận hành êm trở lại ngay trong buổi chiều cùng ngày.",
            "Hàng dễ vỡ đến tay khách tỉnh xa nguyên vẹn không sứt mẻ.",
            "Khách quen quay lại ăn trưa đều đặn cả tuần vì đồ luôn tươi.",
            "Năng suất thu hoạch vụ đông xuân đạt cao hơn kỳ vọng ban đầu.",
            "Khán giả ngồi cuối khán phòng vẫn nghe rõ từng đoạn đối thoại.",
            "Khách hàng đánh giá cao thái độ xử lý thẳng thắn của nhân viên.",
            "Ấn phẩm phát hành đúng tiến độ mà không phải đính chính trang nào.",
            "Đơn giao buổi tối kịp giờ ăn cơm của đa số hộ gia đình.",
            "Cánh tủ đóng mở nhẹ tay sau hơn một năm thời tiết nồm ẩm.",
            "Ly cà phê giữ tròn hậu vị ngọt dù đổi nhà cung cấp hạt mới.",
        ]
        blocks = []
        for i, ((role, act, tool, obj), tail, close) in enumerate(zip(themes, extra_sentences, closings)):
            # Repeat 'người lao động' 4 times across ~850 words: old fixed threshold (>=4) would flag G10,
            # while length-scaled threshold (max(4, n//250 + 2) = 5) allows normal topic reuse.
            topic_phrase = "người lao động" if i < 4 else role
            sent = (
                f"Mục {i + 1}: {topic_phrase} {act} "
                f"bằng {tool} cùng {obj}. {tail} {close}"
            )
            blocks.append(sent)
        essay = "\n\n".join(blocks)
        rep = core.analyze_text(essay, genre="social")
        codes = {f["code"] for f in rep["findings"]}
        self.assertGreater(rep["metrics"]["total_words"], 800)
        self.assertNotIn("G10", codes)
        self.assertNotIn("MOB1", codes)

    def test_storytelling_and_copywriting_ai_slop_caught(self) -> None:
        story_slop = (
            "Giữa thế giới đầy ồn ào, tôi từng rất bế tắc. "
            "Nhưng rồi một ngày nọ, tôi chợt nhận ra một chân lý khiến mọi thứ đã thay đổi hoàn toàn kể từ đó. "
            "Và bài học rút ra là hãy sống chậm lại. "
            "Nếu bạn cũng đang chông chênh, tôi để lại bản đồ ở đây."
        )
        rep_s = core.analyze_text(story_slop, genre="social")
        codes_s = {f["code"] for f in rep_s["findings"]}
        self.assertIn("STO1", codes_s)
        self.assertIn("STO2", codes_s)

        copy_slop = (
            "Đừng cố gắng đăng bài mỗi ngày, đó là lý do vì sao bạn mãi không có đơn. "
            "Đó không phải là lỗi của bạn! Đây chính là mảnh ghép còn thiếu và là bí mật mà các chuyên gia không muốn bạn biết. "
            "Hãy hành động ngay hôm nay trước khi quá muộn!"
        )
        rep_c = core.analyze_text(copy_slop, genre="sales")
        codes_c = {f["code"] for f in rep_c["findings"]}
        self.assertIn("CPY1", codes_c)

    def test_authentic_story_and_copy_no_false_positive_on_sto_cpy(self) -> None:
        real_story = (
            "Tối 28 Tết năm đầu mở tiệm, lúc 10 giờ đêm ngồi bệt sau quầy chốt sổ, "
            "chị khách đặt 40 phần quà nhắn đúng một câu: 'Em hỏi từ 8 giờ sáng, giờ 10 giờ tối rồi em ơi.'\n\n"
            "Sáng mùng 4 mình ngồi soạn lại 30 câu trả lời mẫu và đặt lịch trực rõ ràng. "
            "Tháng sau thời gian phản hồi giảm còn 4 phút và không mất thêm đơn nào vì trả lời trễ."
        )
        rep = core.analyze_text(real_story, genre="social")
        codes = {f["code"] for f in rep["findings"]}
        self.assertTrue(codes.isdisjoint({"STO1", "STO2", "CPY1"}))


if __name__ == "__main__":
    unittest.main()
