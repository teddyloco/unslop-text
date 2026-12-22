"""Kiểm thử lõi phân tích 7 chiều, 7 thể loại, đa định dạng (HTML/DOCX/thư mục), SARIF và Archetype."""
from __future__ import annotations

import json
import pathlib
import sys
import tempfile
import unittest
import zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import unslop_core as core  # noqa: E402
import unslop_lint as compat_lint  # noqa: E402


class TestUnslopCore(unittest.TestCase):
    def test_heavy_slop_scores_high_and_reports_evidence_spans(self) -> None:
        sample = (
            "Chắc chắn rồi! Dưới đây là bài viết dành cho bạn:\n\n"
            "Trong kỷ nguyên số phát triển như vũ bão, giải pháp toàn diện này không chỉ tiết kiệm thời gian "
            "mà còn mở khóa tiềm năng, mang lại trải nghiệm liền mạch và nâng tầm vị thế.\n"
            "Hãy bắt đầu hành trình ngay hôm nay để vươn tới thành công rực rỡ!\n"
            "Nếu bạn muốn, mình có thể viết thêm bản khác."
        )
        rep = core.analyze_text(sample, label="heavy.md", genre="sales")
        self.assertGreaterEqual(rep["slop_score"], 65)
        self.assertFalse(rep["passed"])
        self.assertGreater(rep["hard_errors"], 0)
        self.assertGreater(rep["dimensions"]["artifacts"], 0)
        self.assertGreater(rep["dimensions"]["lexical"], 0)
        self.assertGreater(rep["dimensions"]["syntax"], 0)
        for f in rep["findings"]:
            self.assertGreaterEqual(f["line"], 1)
            self.assertGreaterEqual(f["col"], 1)
            self.assertTrue(f["suggestion"])

    def test_natural_vietnamese_scores_low_with_human_counterweight(self) -> None:
        sample = (
            "Sáng nay lúc 6h45 xe chết máy giữa đường liên xã, mình dắt bộ gần 1 km mới tới tiệm sửa xe chú Bảy.\n\n"
            "Chú tháo bugi ra thấy đen sì, thay cái mới hết 50 nghìn. Tới trường trễ mất 15 phút tiết một, "
            "nhưng được cái về nhà kịp ăn cơm trưa đấy."
        )
        rep = core.analyze_text(sample, label="natural.md", genre="social")
        self.assertLessEqual(rep["slop_score"], 15)
        self.assertTrue(rep["passed"])
        self.assertGreater(rep["score_breakdown"]["human_bonus_raw"], 0)
        self.assertEqual(rep["dimensions"]["human_counterweight"], -rep["score_breakdown"]["human_bonus_applied"])
        self.assertTrue(rep["human_signals"])

    def test_administrative_genre_exempts_standard_formulas_and_catches_h7(self) -> None:
        good_doc = (
            "Giao Sở Nội vụ chủ trì, phối hợp với các sở, ngành và Ủy ban nhân dân các xã, phường tổ chức "
            "kiểm kê tài liệu lưu trữ giấy hoàn thành trong tháng 9/2027; theo dõi, đôn đốc, tổng hợp kết quả "
            "báo cáo Ủy ban nhân dân tỉnh trước ngày 15/12 hằng năm./.\n"
            "Yêu cầu việc triển khai bảo đảm thiết thực, tiết kiệm, hiệu quả."
        )
        rep_good = core.analyze_text(good_doc, genre="administrative")
        self.assertLessEqual(rep_good["slop_score"], 15)
        self.assertTrue(rep_good["passed"])

        outdated_doc = (
            "ỦY BAN NHÂN DÂN HUYỆN AN BÌNH ban hành công văn căn cứ Hướng dẫn số 36-HD/VPTW."
        )
        rep_old = core.analyze_text(outdated_doc, genre="administrative")
        rule_ids = {f["rule_id"] for f in rep_old["findings"]}
        self.assertIn("H7_OUTDATED_DISTRICT", rule_ids)
        self.assertIn("H7_OUTDATED_36HD", rule_ids)

    def test_technical_genre_exempts_switching_steps_and_catches_secret_leak(self) -> None:
        steps = "Cắt máy cắt 471 lúc 08h15. Kiểm tra không còn điện. Đóng tiếp địa 471-76. Treo biển cấm đóng điện."
        rep = core.analyze_text(steps, genre="technical")
        self.assertLessEqual(rep["slop_score"], 10)
        rule_ids = {f["rule_id"] for f in rep["findings"]}
        self.assertNotIn("CAD_BRO_POETRY", rule_ids)

        secret_doc = "Dán khóa sk-EXAMPLE00000000000000000000 vào môi trường chạy."
        rep_sec = core.analyze_text(secret_doc, genre="technical")
        self.assertIn("RED3_SECRET_LEAK", {f["rule_id"] for f in rep_sec["findings"]})
        self.assertFalse(rep_sec["passed"])

    def test_english_genre_and_2026_tells(self) -> None:
        slop_en = (
            "In today's fast-paced world, we must delve into this tapestry of seamless solutions. "
            "It's not just a tool, it's a game-changer — elevating every workflow — let that sink in."
        )
        rep = core.analyze_text(slop_en, genre="english")
        self.assertGreaterEqual(rep["slop_score"], 50)
        codes = {f["code"] for f in rep["findings"]}
        self.assertTrue({"EN1", "EN2", "EN3"}.issubset(codes))

    def test_html_and_docx_readers_and_directory_scan(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tdir = pathlib.Path(tmp)
            html_file = tdir / "page.html"
            html_file.write_text(
                "<!doctype html><html lang='vi'><head><style>.hero{background:linear-gradient(90deg,#6366f1,#8b5cf6);}</style></head>"
                "<body><h1>Trong kỷ nguyên số</h1><p>Giải pháp toàn diện mang lại trải nghiệm liền mạch.</p></body></html>",
                encoding="utf-8",
            )
            plain, raw, is_html = core.read_document(html_file)
            self.assertTrue(is_html)
            self.assertIn("Trong kỷ nguyên số", plain)
            rep_html = core.analyze_text(plain, label=str(html_file), genre="sales", raw_html=raw)
            self.assertIn("HTML_PURPLE_GRADIENT", {f["rule_id"] for f in rep_html["findings"]})

            # Create minimal valid .docx in memory
            docx_file = tdir / "memo.docx"
            doc_xml = (
                '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
                '<w:body><w:p><w:r><w:t>Trong kỷ nguyên số, đây là chìa khóa vàng.</w:t></w:r></w:p></w:body>'
                '</w:document>'
            )
            with zipfile.ZipFile(docx_file, "w") as zf:
                zf.writestr("word/document.xml", doc_xml)
            plain_docx, _, is_html_docx = core.read_document(docx_file)
            self.assertFalse(is_html_docx)
            self.assertIn("chìa khóa vàng", plain_docx)

            found = core.collect_target_files(tdir)
            self.assertEqual(len(found), 2)

    def test_voice_fingerprint_and_allowlist_override(self) -> None:
        samples = [
            "Tối qua mình thử sửa lại báo cáo — mất gần 2 tiếng đồng hồ — nhưng kết quả gọn hơn hẳn đấy!\n\nMình giữ lại 3 con số quan trọng nhất.",
            "Sáng nay anh em họp 20 phút — chốt xong lịch giao hàng thứ Năm — không kéo dài lan man như tuần trước!",
        ]
        fp = core.extract_voice_fingerprint(samples, name="founder-a")
        self.assertTrue(fp["uses_em_dash"])
        self.assertIn("mình", fp["preferred_pronouns"])

        text_with_dashes = "Mình thử hai cách — cách đầu mất 15 phút — cách sau mất 3 phút."
        rep_default = core.analyze_text(text_with_dashes, genre="general")
        rep_voiced = core.analyze_text(text_with_dashes, genre="general", voice_profile=fp)
        self.assertIn("FMT_EM_DASH", {f["rule_id"] for f in rep_default["findings"]})
        self.assertNotIn("FMT_EM_DASH", {f["rule_id"] for f in rep_voiced["findings"]})

    def test_publish_gate_pass_and_fail(self) -> None:
        bad = "Chào các bạn, hôm nay mình muốn chia sẻ giải pháp toàn diện [Tên sản phẩm]."
        g_bad = core.run_publish_gate(bad, genre="sales")
        self.assertFalse(g_bad["passed"])
        self.assertFalse(g_bad["gates"][0]["passed"])
        self.assertFalse(g_bad["gates"][2]["passed"])

        good = (
            "Sổ quỹ của xưởng giờ đối chiếu 18 phút là xong, hồi trước 4 tiếng.\n\n"
            "Bảng Excel cũ có 3 cột trùng nhau, bỏ hết, tiền hoàn thì tách riêng theo mã đơn, chứ trước đó gộp chung một cột nên lệch là khỏi biết lệch từ đâu.\n\n"
            "Xưởng 5 đến 20 người thì cứ thử bỏ 3 cột đó trước, phần mềm mới tính sau"
        )
        g_good = core.run_publish_gate(good, genre="social")
        self.assertTrue(g_good["passed"], msg=json.dumps(g_good["gates"], ensure_ascii=False))

    def test_sarif_and_markdown_formatters_and_compat_check_slop(self) -> None:
        rep = core.analyze_text("Trong kỷ nguyên số, giải pháp toàn diện là chìa khóa vàng.", label="a.md")
        sarif = core.format_reports_sarif([rep])
        self.assertEqual(sarif["version"], "2.1.0")
        self.assertGreater(len(sarif["runs"][0]["results"]), 0)
        md = core.format_report_markdown(rep)
        self.assertIn("SlopScore", md)
        issues = compat_lint.check_slop("Trong kỷ nguyên số, đây là chìa khóa vàng.")
        self.assertGreaterEqual(len(issues), 2)

    def test_archetype_matching(self) -> None:
        ar03_sample = (
            "làm sao biết mình đang vững hơn?\n\n"
            "tối cuối tuần, bạn ngồi một mình ở quán quen gần 2 tiếng mà không thấy sốt ruột hay phải mở điện thoại liên tục để xem có ai nhắn không.\n"
            "bộ phim mình thích, tự mua một vé vào rạp.\n\n"
            "những hiểu lầm vụn vặt ngoài lề, bạn không còn vội nhắn tin thanh minh dài dòng cho những người vốn chẳng muốn nghe lời giải thích.\n"
            "một lời xin lỗi đáng lẽ nên nhận, không có cũng thôi.\n\n"
            "khi xung quanh ai cũng thấp thỏm chạy theo tiếng ồn, bạn chỉ lặng lẽ giữ phần việc của mình gọn gàng hơn mỗi sáng.\n\n"
            "ta nhờ chao đảo mà thêm vững vàng."
        )
        res = core.match_archetype(ar03_sample, target_id="AR-03")
        self.assertEqual(res["selected"]["id"], "AR-03")
        self.assertGreaterEqual(res["selected"]["fit_score"], 75)
        self.assertEqual(len(res["ranking"]), 14)

    def test_script_and_visual_text_genres(self) -> None:
        bad_script = (
            "Xin chào các bạn đã quay trở lại với kênh của mình! Trong video hôm nay mình sẽ chia sẻ mẹo hay. "
            "Tuy nhiên nhiều người hay quên lịch họp buổi sáng vì phải kiểm tra quá nhiều bảng tính chồng chéo nhau mỗi ngày mà không có công cụ nhắc việc tự động trên điện thoại cá nhân. "
            "Đừng quên nhấn like, share và subscribe kênh của mình nhé!"
        )
        rep_bad = core.analyze_text(bad_script, genre="script")
        ids = {f["rule_id"] for f in rep_bad["findings"]}
        self.assertTrue({"SCR_OPEN_CLICHE", "SCR_WRITTEN_CONNECTORS", "SCR_OUTRO_CLICHE", "CAD_SPOKEN_UNBREATHABLE"}.issubset(ids))
        self.assertGreater(rep_bad["metrics"]["estimated_spoken_seconds"], 0)

        good_script = (
            "Mình vừa đốt 18 triệu trong 4 ngày vì sai đúng 1 dòng tiêu đề.\n\n"
            "Lúc đầu mình cứ nghĩ do nhóm khách chưa chuẩn. Đổi 3 tệp mà giá tin vẫn 140 nghìn.\n\n"
            "Tới tối thứ Năm mở ảnh bìa mới thấy chữ nhỏ xíu trên điện thoại. Cắt còn 6 chữ, sáng sau giá tụt xuống 34 nghìn."
        )
        g_script = core.run_publish_gate(good_script, genre="script", target_archetype="AR-09")
        self.assertTrue(g_script["passed"], msg=json.dumps(g_script["gates"], ensure_ascii=False))
        self.assertEqual(g_script["archetype_match"]["selected"]["id"], "AR-09")

        bad_vis = (
            "BẢY BÍ QUYẾT GIÚP BẠN BÁN HÀNG TỐT HƠN MỖI NGÀY KHÔNG BAO GIỜ MẤT KHÁCH\n\n"
            "/ Tư duy đột phá /\n\n"
            "Rất nhiều chủ xưởng nhỏ liên tục gặp cảnh cuối tháng mới cộng dồn doanh thu trên năm cuốn sổ giấy khác nhau nên không biết đơn nào lời đơn nào lỗ khiến tiền mặt lúc nào cũng căng thẳng kéo dài."
        )
        rep_vis = core.analyze_text(bad_vis, genre="visual_text")
        v_ids = {f["rule_id"] for f in rep_vis["findings"]}
        self.assertTrue({"VIS_ALL_CAPS_SCREAM", "VIS_HEADLINE_TOO_LONG", "CAD_VISUAL_BLOCK_OVERFLOW", "IMG_SLASH_FRAME"}.issubset(v_ids))

        good_vis = "4 tiếng đối chiếu sao kê còn 18 phút\n\nThẻ 1: Bỏ 3 cột trùng trong bảng Excel cũ.\n\nThẻ 2: Chốt sổ lúc 17h30 mỗi ngày."
        g_vis = core.run_publish_gate(good_vis, genre="visual_text", target_archetype="AR-10")
        self.assertTrue(g_vis["passed"], msg=json.dumps(g_vis["gates"], ensure_ascii=False))

    def test_compare_before_after_and_fact_preservation(self) -> None:
        before = (
            "Trong kỷ nguyên số, giải pháp toàn diện này là chìa khóa vàng giúp nhóm 12 người "
            "giảm thời gian kiểm kho từ 4 tiếng xuống 25 phút ngày 12/12."
        )
        after_safe = (
            "Nhóm 12 người vừa rút thời gian kiểm kho từ 4 tiếng xuống 25 phút trong đợt rà soát ngày 12/12.\n\n"
            "Họ bỏ 2 bước nhập tay trùng lặp trên bảng tính cũ."
        )
        cmp_ok = core.compare_before_after(before, after_safe, genre="social")
        self.assertEqual(cmp_ok["verdict"], "IMPROVED")
        self.assertTrue(cmp_ok["fact_preservation"]["safe"])
        self.assertLess(cmp_ok["slop_after"], cmp_ok["slop_before"])

        after_drift = (
            "Nhóm 12 người vừa rút thời gian kiểm kho xuống 5 phút và tăng doanh thu 300% ngày 12/12."
        )
        cmp_drift = core.compare_before_after(before, after_drift, genre="social")
        self.assertEqual(cmp_drift["verdict"], "FACT_DRIFT_WARNING")
        self.assertFalse(cmp_drift["fact_preservation"]["safe"])
        self.assertIn("300%", cmp_drift["fact_preservation"]["added_ungrounded_numbers"])
        self.assertIn("4 tiếng", cmp_drift["fact_preservation"]["dropped_facts"])

    def test_learn_from_corpus_anonymizes_and_splits_top_vs_bottom(self) -> None:
        records = []
        for i in range(1, 9):
            is_top = i <= 2
            text = (
                f"\"Đừng vội mua phần mềm đắt tiền.\"\n\n"
                f"Sáng nay lúc 7h{10+i} mình tự đo lại {i*10} đơn hàng, cắt 2 bước thừa nên gọn hơn 30 phút mỗi ngày.\n\n"
                f"Chi tiết xem ở https://example.com/post/{i} hoặc liên hệ @demo_handle test{i}@example.com 0912345678 nhé."
            )
            records.append({
                "text": text,
                "reactions": 1200 if is_top else 40,
                "comments": 180 if is_top else 5,
                "shares": 320 if is_top else 2,
                "has_image": is_top,
                "created_at": f"2026-10-{i:02d}",
            })
        # Thêm 1 mẫu AI slop nặng phải bị lọc bỏ
        records.append({
            "text": "Chắc chắn rồi! Trong kỷ nguyên số phát triển như vũ bão, giải pháp toàn diện không chỉ mở khóa tiềm năng mà còn mang lại trải nghiệm liền mạch và bước nhảy vọt mang tính cách mạng! Hãy bắt đầu hành trình ngay hôm nay để vươn tới thành công rực rỡ!",
            "reactions": 500,
        })
        learned = core.learn_from_corpus(records, name="test-style", archetype_id="AR-99", max_sample_slop=45)
        self.assertEqual(learned["corpus_summary"]["kept_clean"], 8)
        self.assertEqual(learned["corpus_summary"]["skipped_high_slop"], 1)
        self.assertGreaterEqual(learned["privacy"]["pii_tokens_redacted"], 32)
        self.assertEqual(learned["privacy"]["raw_quotes_stored"], 0)
        self.assertIsNotNone(learned["top_vs_bottom"])
        self.assertGreater(learned["top_vs_bottom"]["engagement_multiplier"], 5.0)
        self.assertIsNotNone(learned["longitudinal"])
        self.assertEqual(learned["archetype_candidate"]["id"], "AR-99")
        serialized = json.dumps(learned, ensure_ascii=False)
        self.assertNotIn("example.com", serialized)
        self.assertNotIn("@demo_handle", serialized)
        self.assertNotIn("0912345678", serialized)

    def test_benchmark_metrics_perfect_separation(self) -> None:
        bm = core.run_benchmark()
        self.assertTrue(bm["passed"], msg=json.dumps(bm, ensure_ascii=False))
        self.assertEqual(bm["confusion_matrix"]["fp"], 0)
        self.assertEqual(bm["confusion_matrix"]["fn"], 0)
        self.assertEqual(bm["f1"], 1.0)
        self.assertGreaterEqual(len(bm["by_genre"]), 9)

    def test_one_topic_five_angles_examples_all_pass_publish_gate(self) -> None:
        doc = (ROOT / "references" / "vi-du-1-chu-de-5-goc.md").read_text(encoding="utf-8")
        sections = doc.split("\n## Bản ")
        self.assertEqual(len(sections) - 1, 5)
        specs = [
            ("social", "AR-01"),
            ("social", "AR-03"),
            ("social", "AR-06"),
            ("script", "AR-09"),
            ("visual_text", "AR-10"),
        ]
        for idx, (genre, ar_id) in enumerate(specs, 1):
            body = sections[idx].split("\n\n", 1)[1].split("\n---")[0].strip()
            gate = core.run_publish_gate(body, label=f"ban-{idx}", genre=genre, target_archetype=ar_id)
            self.assertTrue(gate["passed"], msg=f"Bản {idx} ({genre}/{ar_id}) trượt gate: {json.dumps(gate['gates'], ensure_ascii=False)}")
            self.assertLessEqual(gate["slop_score"], 15, msg=f"Bản {idx} có SlopScore cao: {gate['slop_score']}")

        tpls = core.list_templates()
        self.assertEqual(len(tpls), 27)
        ecom_tpls = core.list_templates(domain="ecom-ops-commerce")
        self.assertEqual([t["id"] for t in ecom_tpls], ["TPL-13", "TPL-14"])
        ar11_text = (
            "Bài toán biên lãi sàn quý tới\n"
            "Game khó hơn rồi. Mấy tuần nay nhiều shop nhỏ bắt đầu thấy gọng kìm chi phí khi phí sàn tăng thêm 2,5% còn biên lãi ròng chỉ còn 7%.\n"
            "Ai nhập chính ngạch phải cõng vốn đọng kho 45 ngày, kiểm định, hóa đơn và hoàn đơn 9%. Càng chạy nhiều đơn càng mỏng tiền mặt.\n"
            "Bên mình gom quy trình đóng gói với đối soát tự động cho 4 kho vừa. Cắt gọn 18 triệu tiền nhân sự cố định mỗi tháng mà vẫn giữ giao trong ngày.\n"
            "Quý tới chắc còn gắt hơn nữa. Ai muốn xem bảng P&L mẫu thì nhắn trực tiếp nhé."
        )
        m11 = core.match_archetype(ar11_text, target_id="AR-11")
        self.assertEqual(m11["selected"]["id"], "AR-11")
        self.assertGreaterEqual(m11["selected"]["fit_score"], 85)
        g11 = core.run_publish_gate(ar11_text, genre="social", target_archetype="AR-11")
        self.assertTrue(g11["passed"], msg=str(g11["gates"]))
        brief = core.compose_multi_angle_brief("Kiểm sổ quỹ 18 phút", facts=["12 người", "4 tiếng xuống 18 phút"])
        self.assertEqual(brief["angle_count"], 5)

    def test_astra_p0_empty_content_fails_all_nine_genres(self) -> None:
        all_genres = list(core.load_rules()["genres"].keys())
        self.assertGreaterEqual(len(all_genres), 9)
        for sample in ("", "   \n\t  ", "[cam]   [/cam]"):
            for g in all_genres:
                res = core.run_publish_gate(sample, genre=g)
                self.assertFalse(res["passed"], msg=f"Empty input {sample!r} falsely PASSED genre={g}")
                self.assertIn("EMPTY_CONTENT", res["verdict"])

    def test_astra_p1_prefilter_differential_soundness(self) -> None:
        rules_data = core.load_rules()
        evals = json.loads((core.ROOT / "evals" / "evals.json").read_text(encoding="utf-8"))["cases"]
        samples = [(c["id"], c["input"], c["genre"]) for c in evals] + [
            ("agree-punct-1", "Hoàn toàn đúng. Tôi đã đọc.", "social"),
            ("agree-punct-2", "Bạn nói đúng. Tôi đã xem lại.", "social"),
            ("agree-upper", "HOÀN TOÀN ĐÚNG. Tôi đã đọc.", "social"),
            ("imagine-dblspace", "Hãy thử tưởng  tượng cảnh này.", "social"),
            ("rhetorical-dblspace", "Vậy bạn sẽ  làm gì?", "social"),
            ("contrastive-tab", "Lợi ích không\tnằm\tở số lượng. Nó nằm ở chất lượng.", "social"),
            ("contrastive-question", "Câu hỏi hữu ích lúc này không phải là giao bao nhiêu việc. Câu hỏi là việc nào giao được.", "social"),
            ("dash-tab", "doanh thu\t-\tchi phí\t-\tthuế", "social"),
            ("moral-tab", "Đừng\tchờ đợi mà hãy hành động ngay.", "social"),
            ("script-dblspace", "Trong  video  hôm  nay  em  sẽ chia sẻ 3 mẹo.", "script"),
            ("tricky-unicode-i", "İn this section, let's break it down clearly.", "english"),
        ]
        orig_pref = dict(core.RULE_PREFILTERS)
        try:
            for cid, txt, genre in samples:
                r_fast = core.analyze_text(txt, genre=genre, rules_data=rules_data)
                core.RULE_PREFILTERS.clear()
                core._RULE_PLAN_CACHE.clear()
                r_full = core.analyze_text(txt, genre=genre, rules_data=rules_data)
                core.RULE_PREFILTERS.update(orig_pref)
                core._RULE_PLAN_CACHE.clear()
                self.assertEqual(
                    [f["rule_id"] for f in r_fast["findings"]],
                    [f["rule_id"] for f in r_full["findings"]],
                    msg=f"Prefilter mismatch on {cid}",
                )
        finally:
            core.RULE_PREFILTERS.clear()
            core.RULE_PREFILTERS.update(orig_pref)
            core._RULE_PLAN_CACHE.clear()

        # Verify specific fixed catches explicitly
        self.assertIn("SYN_EMPTY_AGREE_A9", {f["rule_id"] for f in core.analyze_text("Hoàn toàn đúng. Tôi đã đọc.", genre="social")["findings"]})
        self.assertIn("LEX_IMAGINE_OPENER", {f["rule_id"] for f in core.analyze_text("Hãy thử tưởng  tượng cảnh này.", genre="social")["findings"]})
        self.assertIn("A7_RHETORICAL_TITLE_HOOK", {f["rule_id"] for f in core.analyze_text("Vậy bạn sẽ  làm gì?", genre="social")["findings"]})
        self.assertIn("SYN_CONTRASTIVE_REFRAME_2026", {f["rule_id"] for f in core.analyze_text("Câu hỏi hữu ích lúc này không phải là giao bao nhiêu việc. Câu hỏi là việc nào giao được.", genre="social")["findings"]})
        # Concrete everyday phrase must NOT false-positive
        self.assertNotIn("SYN_CONTRASTIVE_REFRAME_2026", {f["rule_id"] for f in core.analyze_text("Thay vì chỉ dùng bút, tôi dùng phấn.", genre="social")["findings"]})

    def test_astra_p1_fact_guard_swapped_subjects_and_score_breakdown(self) -> None:
        cmp_swap = core.compare_before_after("A tăng 27%, B tăng 40%.", "A tăng 40%, B tăng 27%.", genre="social")
        self.assertEqual(cmp_swap["verdict"], "FACT_DRIFT_WARNING")
        self.assertFalse(cmp_swap["fact_preservation"]["safe"])
        self.assertTrue(cmp_swap["fact_preservation"]["swapped_context_facts"])

        # Score breakdown & strict floor <= 35% bonus
        rep = core.analyze_text("Sáng nay lúc 8 giờ, thật ra đây là bức tranh toàn cảnh cho 12 đơn hàng nhé.", genre="social")
        bd = rep["score_breakdown"]
        self.assertLessEqual(bd["human_bonus_applied"], int(bd["scaled_score"] * 0.35))
        self.assertEqual(rep["dimensions"]["human_counterweight"], -bd["human_bonus_applied"])

    def test_astra_p1_gate3_dialogue_zalo_tags_telegram_bento_and_bad_docx(self) -> None:
        # Dialogue in body must NOT fail Gate 3 opening hook
        story = "Sáng nay lúc 8 giờ, tôi giao 12 đơn ở chợ.\n\nMẹ bảo: “Hãy thử tưởng tượng con ở nhà một mình.”"
        g_story = core.run_publish_gate(story, genre="social")
        self.assertTrue(g_story["passed"], msg=str(g_story["gates"]))

        # Zalo color tag wrapping ALL CAPS heading must STILL be caught in social
        z_caps = core.analyze_text("[cam]THÔNG BÁO LỊCH NGHỈ TẾT[/cam]", genre="social")
        self.assertIn("FMT_HEADING_ALLCAPS_SOCIAL", {f["rule_id"] for f in z_caps["findings"]})
        # Normal Zalo color report must remain 0 slop
        z_ok = core.analyze_text("[cam]Giá[/cam] [do]12 đơn[/do] [xanh]đã xong[/xanh]", genre="general")
        self.assertEqual(z_ok["slop_score"], 0)

        # Telegram Bento quote-bullet report in general must NOT false-positive bro-poetry/emoji-bullets
        bento = "> • Sáng nay giao 12 đơn.\n> • Đã thu tiền.\n✅ Xong.\n🟢 Hệ thống chạy ổn."
        b_rep = core.analyze_text(bento, genre="general")
        b_ids = {f["rule_id"] for f in b_rep["findings"]}
        self.assertNotIn("CAD_BRO_POETRY", b_ids)
        self.assertNotIn("FMT_EMOJI_BULLETS", b_ids)

        # Malformed DOCX XML raises clean ValueError
        with tempfile.TemporaryDirectory() as td:
            bad_docx = pathlib.Path(td) / "bad.docx"
            with zipfile.ZipFile(bad_docx, "w") as zf:
                zf.writestr("word/document.xml", "<w:document><w:body><unclosed>")
            with self.assertRaises(ValueError):
                core.extract_plain_text_from_docx(bad_docx)

    def test_rules_schema_and_g4_genre_isolation(self) -> None:
        rules_data = core.load_rules()
        valid_genres = set(rules_data["genres"].keys())
        for rule in rules_data["rules"]:
            rid = rule["id"]
            self.assertNotIn("genres", rule, msg=f"{rid} dùng khóa 'genres' thay vì 'genres_only'")
            self.assertNotIn("fix", rule, msg=f"{rid} dùng khóa 'fix' thay vì 'suggestion'")
            self.assertTrue(str(rule.get("suggestion", "")).strip(), msg=f"{rid} thiếu 'suggestion'")
            for g in rule.get("genres_only", []):
                self.assertIn(g, valid_genres, msg=f"{rid} chứa thể loại không tồn tại: {g!r}")

        # G4_* chỉ áp cho social/micro_social/sales; không phạt nhầm chỉ dẫn cảnh script, technical, administrative
        stage_dir = (
            "Chị chủ quán đặt ly cà phê lên bàn, nhìn màn hình một lúc.\n"
            "Anh nhân viên mở tủ mát bắt đầu bằng việc kiểm tra nhiệt độ. "
            "Có thể bật chế độ tiết kiệm; cũng có thể chỉnh lên 5 độ."
        )
        for genre in ("script", "technical", "administrative", "academic"):
            rep = core.analyze_text(stage_dir, genre=genre)
            g4_ids = [f["rule_id"] for f in rep["findings"] if f["rule_id"].startswith("G4_")]
            self.assertEqual(g4_ids, [], msg=f"{genre} bị dính G4_: {g4_ids}")

        # Trên social và sales, G4_* vẫn bắt và trả về suggestion không rỗng
        for genre in ("social", "sales"):
            rep = core.analyze_text(stage_dir, genre=genre)
            g4_hits = [f for f in rep["findings"] if f["rule_id"].startswith("G4_")]
            self.assertGreaterEqual(len(g4_hits), 3, msg=f"{genre} phải bắt G4_: {g4_hits}")
            for hit in g4_hits:
                self.assertTrue(hit["suggestion"].strip(), msg=f"{hit['rule_id']} thiếu suggestion trong finding")

    def test_h4_assistant_rules_spare_sales_emails_and_catch_wrappers(self) -> None:
        clean_emails = [
            (
                "Chào anh Minh,\n\nEm gửi anh bảng giá in 500 hộp giấy kraft đã trao đổi sáng nay lúc 9h30.\n\n"
                "Dưới đây là bản báo giá chi tiết gồm 2 quy cách:\n"
                "- Hộp 20x15x8cm: 4.800đ/hộp\n"
                "- Hộp 25x20x10cm: 5.900đ/hộp\n\n"
                "Nếu cần thêm mẫu giấy thật hoặc muốn đổi định lượng, anh nhắn lại Zalo 0909123456 giúp em nhé.\n\n"
                "Hy vọng thông tin này hữu ích cho anh trước buổi chốt mẫu thứ Sáu."
            ),
            (
                "Chào chị Lan,\n\nĐơn #DH482 của chị gồm 2 áo khoác size M đã giao lúc 14h15.\n"
                "Nếu bạn cần thêm hóa đơn VAT, vui lòng phản hồi lại email này kèm mã số thuế."
            ),
            (
                "Dưới đây là danh sách 4 bưu cục giao nhanh nhất bên mình vừa test: Cần Thơ, Long Xuyên, Mỹ Tho, Bến Tre.\n"
                "Nếu cần chỉnh sửa kích thước hộp, anh báo em trước 16h."
            ),
            "Dưới đây là bản báo giá chi tiết như sau:\n- Gói 100 hộp: 520.000đ.",
        ]
        for txt in clean_emails:
            for genre in ("sales", "social"):
                rep = core.analyze_text(txt, genre=genre)
                h4 = [f["rule_id"] for f in rep["findings"] if f["code"] == "H4"]
                self.assertEqual(h4, [], msg=f"{genre} phạt nhầm H4: {h4} trên {txt[:60]!r}")

        wrapper_openers = [
            "Chắc chắn rồi! Dưới đây là bài viết dành cho bạn:\nNội dung chính.",
            "Dưới đây là bản viết lại:\nCà phê rang mộc 165k.",
            "Dưới đây là 5 mẫu caption bán hàng bạn có thể tham khảo:\nMẫu 1: 165k.",
            "Tuyệt vời! Mình đã viết lại bài đăng cho bạn như sau:\nBánh mì nóng 20k.",
        ]
        for txt in wrapper_openers:
            rep = core.analyze_text(txt, genre="sales")
            self.assertIn("H4_ASSISTANT_OPENING", {f["rule_id"] for f in rep["findings"]}, msg=txt)

        wrapper_closings = [
            "Nội dung xong.\nNếu bạn muốn, mình có thể viết thêm phiên bản ngắn hơn!",
            "Nội dung xong.\nNếu bạn cần chỉnh sửa thêm, mình sẵn sàng hỗ trợ!",
            "Nội dung xong.\nNếu bạn cần thêm gì, đừng ngần ngại cho tôi biết.",
            "Nội dung xong.\nNếu bạn cần tôi giúp rút gọn thì bảo nhé.",
            "Nội dung xong.\nHy vọng bài viết này sẽ hữu ích cho bạn!",
            "Nội dung xong.\nHy vọng bản viết lại này đúng ý bạn!",
            "Nội dung xong.\nHy vọng thông tin này hữu ích cho bạn!",
        ]
        for txt in wrapper_closings:
            rep = core.analyze_text(txt, genre="sales")
            self.assertIn("H4_ASSISTANT_CLOSING", {f["rule_id"] for f in rep["findings"]}, msg=txt)

    def test_a7_era_boundaries_and_a4_narrative_team_actions(self) -> None:
        # Không phạt nhầm "số" trong "sống", "mới" thiếu ranh giới từ, hoặc đại từ "ai cũng"
        clean_a7 = [
            "Khách chọn đồ gốm vì thích nhịp bình yên trong kỷ nguyên sống xanh.",
            "Cửa hàng trà bán chạy hơn trong thời đại sống chậm hiện tại.",
            "Bán rẻ hơn 5 nghìn trong thời đại ai cũng mở shop online không giữ được khách.",
            "Người mua so giá rất nhanh trong kỷ nguyên ai cũng dùng điện thoại.",
        ]
        for txt in clean_a7:
            ids = {f["rule_id"] for f in core.analyze_text(txt, genre="sales")["findings"]}
            self.assertNotIn("A7_DIGITAL_ERA", ids, msg=txt)
            self.assertNotIn("A7_ERA_40", ids, msg=txt)

        # Vẫn bắt đúng cụm thời đại hóa thật (gồm số, AI hoa, AI thường không phải đại từ)
        for txt, expected in (
            ("Trong kỷ nguyên số, nhiều cửa hàng đổi cách bán.", "A7_DIGITAL_ERA"),
            ("Trong kỷ nguyên AI, đội viết nội dung làm nhanh hơn.", "A7_DIGITAL_ERA"),
            ("Trong kỷ nguyên mới, xưởng mở rộng kho.", "A7_DIGITAL_ERA"),
            ("Trong thời đại 4.0, mọi người đặt hàng qua app.", "A7_ERA_40"),
            ("Trong thời đại AI phát triển, khâu trực tin đổi khác.", "A7_ERA_40"),
            ("Trong thời đại hội nhập, hàng Việt đi xa hơn.", "A7_ERA_40"),
        ):
            ids = {f["rule_id"] for f in core.analyze_text(txt, genre="general")["findings"]}
            self.assertIn(expected, ids, msg=txt)

        # A4_DELVE_INTO không phạt nhầm câu kể việc thật của nhóm/gia đình
        clean_a4 = [
            "Tuần trước nhóm mình cùng tìm hiểu nguyên nhân đơn hoàn ở miền Tây tăng từ 4% lên 11%.",
            "Cuối tuần cả nhà cùng khám phá 2 mẻ hạt mới rang ở Lâm Đồng nha.",
            "Trong 6 buổi tối, hai giảng viên và học viên cùng tìm hiểu cách lọc đơn hoàn.",
        ]
        for txt in clean_a4:
            ids = {f["rule_id"] for f in core.analyze_text(txt, genre="social")["findings"]}
            self.assertNotIn("A4_DELVE_INTO", ids, msg=txt)

        # Vẫn bắt màn dạo đầu mệnh lệnh / mở câu / "không để các bạn chờ lâu"
        bad_a4 = [
            "Hãy cùng nhau tìm hiểu 3 cách tiết kiệm chi phí kho.",
            "Cùng tìm hiểu cách đọc bảng sao kê trong 5 phút:",
            "Cùng mình đi sâu vào bài toán biên lãi sàn.",
            "Hôm nay, cô và các em sẽ cùng nhau bước vào hành trình khám phá tác phẩm.",
            "Không để các bạn chờ lâu nữa, chúng ta bắt đầu ngay thôi.",
        ]
        for txt in bad_a4:
            ids = {f["rule_id"] for f in core.analyze_text(txt, genre="social")["findings"]}
            self.assertIn("A4_DELVE_INTO", ids, msg=txt)

    def test_img_moral_slogan_and_dash_chain_spare_sales_copy(self) -> None:
        clean_warnings = [
            "Đừng vội mua gói năm mà chưa dùng thử 14 ngày miễn phí.",
            "Đừng chuyển khoản mà không kiểm tra đúng số tài khoản công ty.",
            "Khách bảo đừng giao giờ trưa mà giao sau 17h giúp chị.",
            "Khách đừng vội để tủ lạnh mà cứ cất chỗ mát tránh nắng nhé.",
            "Đừng bấm gửi mà quên đính kèm file báo giá.",
        ]
        for txt in clean_warnings:
            ids = {f["rule_id"] for f in core.analyze_text(txt, genre="sales")["findings"]}
            self.assertNotIn("IMG_MORAL_SLOGAN", ids, msg=txt)

        for txt in (
            "Đừng cố chạy nhanh hơn người khác mà hãy chạy đúng hướng của bạn.",
            "Đừng chạy theo số lượng, mà hãy tập trung vào chất lượng đơn hàng.",
            "Đừng\tchờ đợi mà hãy hành động ngay.",
        ):
            ids = {f["rule_id"] for f in core.analyze_text(txt, genre="sales")["findings"]}
            self.assertIn("IMG_MORAL_SLOGAN", ids, msg=txt)

        clean_dashes = [
            "Gói Cơ bản - 299k - 1 tháng\nGói Tiêu chuẩn - 799k - 3 tháng",
            "Hạt điều rang củi - 250g - 120k\nMứt gừng Huế - 200g - 85k",
            "Lịch học: Thứ 2 - Thứ 4 - Thứ 6, từ 20h đến 21h30.",
            "Địa chỉ: 120 Lê Lợi - Phường Bến Thành - Quận 1.",
            "Địa chỉ: 120 Lê Lợi - phường Bến Thành - quận Ba Đình.",
            "Ba chi nhánh: Hà Nội - Đà Nẵng - Cần Thơ.",
            "Áo khoác đủ size S - M - L, giá 349k.",
        ]
        for txt in clean_dashes:
            ids = {f["rule_id"] for f in core.analyze_text(txt, genre="sales")["findings"]}
            self.assertNotIn("SYN_DASH_CHAIN", ids, msg=txt)

        for txt in (
            "Mỗi sáng mình thức dậy - pha cà phê - mở máy kiểm tra đơn.",
            "doanh thu\t-\tchi phí\t-\tthuế",
            "Quy trình mới nhanh gọn - tiết kiệm - an toàn.",
        ):
            rep = core.analyze_text(txt, genre="sales")
            hits = [f for f in rep["findings"] if f["rule_id"] == "SYN_DASH_CHAIN"]
            self.assertTrue(hits, msg=txt)
            self.assertNotIn("\n", hits[0]["snippet"], msg=txt)

    def test_wrapped_image_note_marketing_placeholders_and_red1_variants(self) -> None:
        # 1. G3_IMAGE_NOTE_LEAK bắt cả nhãn đóng markdown/ngoặc trước dấu hai chấm
        for note in (
            "**Gợi ý ảnh**: Chụp cận cảnh thùng hàng xếp gọn.",
            "[Gợi ý hình ảnh]: Học viên đang ngồi trước laptop.",
            "(Prompt ảnh): Flatlay ly cà phê và cuốn sổ.",
            "*Mô tả ảnh*: Hai tờ hóa đơn đặt cạnh nhau.",
        ):
            rep = core.analyze_text(f"Hôm nay giao 30 đơn.\n\n{note}", genre="social")
            self.assertIn("G3_IMAGE_NOTE_LEAK", {f["rule_id"] for f in rep["findings"]}, msg=note)
            self.assertFalse(rep["passed"], msg=note)

        # 2. H1_PLACEHOLDER bắt ô trống marketing/email phổ biến, không bắt link markdown / [Ngày 1] / [cần bổ sung]
        for slot in (
            "[Tên khách hàng]", "[Tên thương hiệu]", "[Tên gói]", "[Link đăng ký]",
            "[Số điện thoại]", "[SĐT]", "[Email]", "[Hotline]", "[Giá bán]", "[Ngày]", "[Mã giảm giá]",
            "[Điền địa chỉ kho]",
        ):
            rep = core.analyze_text(f"Mời xem {slot} hôm nay.", genre="sales")
            self.assertIn("H1_PLACEHOLDER", {f["rule_id"] for f in rep["findings"]}, msg=slot)

        for ok_txt in (
            "Xem chi tiết tại [Link](https://example.com) hoặc [Website](https://example.com).",
            "[Link tham khảo]: https://example.com/bang-gia",
            "[Ngày 1] Khởi hành lúc 6h00. [Ngày 12/12] Giao hàng.",
            "Giá [cần bổ sung: giá bán] và [cần kiểm tra] mã thuế.",
            "[cam]Giá[/cam] [do]199k[/do] [xanh]còn hàng[/xanh]",
        ):
            rep = core.analyze_text(ok_txt, genre="sales")
            self.assertNotIn("H1_PLACEHOLDER", {f["rule_id"] for f in rep["findings"]}, msg=ok_txt)

        # 3. RED1 bắt các biến thể cam kết/đảm bảo tuyệt đối về đơn hàng, lãi, doanh thu, thu nhập
        for claim in (
            "cam kết 100% ra đơn ngay tuần đầu",
            "cam kết x2 doanh thu sau 30 ngày",
            "cam kết tăng doanh thu gấp 3 lần",
            "cam kết hoàn vốn trong 7 ngày",
            "cam kết giúp bạn kiếm 30 triệu/tháng",
            "đảm bảo ra đơn 100%",
            "đảm bảo ra đơn ngay ngày đầu",
            "đảm bảo thu nhập 50 triệu/tháng",
            "đảm bảo không lỗ khi nhập hàng",
        ):
            rep = core.analyze_text(claim, genre="sales")
            self.assertIn("RED1_UNVERIFIED_MONEY_CLAIM", {f["rule_id"] for f in rep["findings"]}, msg=claim)
            gate = core.run_publish_gate(claim, genre="sales")
            self.assertFalse(gate["gates"][3]["passed"], msg=f"Gate 4 phải chặn: {claim}")

        # Không phạt nhầm chính sách hoàn tiền/bảo hành/chính hãng hợp lệ
        for safe_policy in (
            "Cam kết hoàn tiền 100% nếu sản phẩm lỗi trong 14 ngày.",
            "Cam kết 100% chính hãng, bảo hành 12 tháng tại cửa hàng.",
            "Đảm bảo giao đúng hẹn trong 48 giờ và đảm bảo chất lượng từng hộp.",
        ):
            rep = core.analyze_text(safe_policy, genre="sales")
            self.assertNotIn("RED1_UNVERIFIED_MONEY_CLAIM", {f["rule_id"] for f in rep["findings"]}, msg=safe_policy)

    def test_script_cliche_variants_and_marketing_email_ai_slop(self) -> None:
        for opener in (
            "Chào mừng mọi người quay trở lại với kênh!",
            "Xin chào mọi người đã đến với kênh của tụi mình.",
            "Chào mừng cả nhà đã quay trở lại.",
            "Trong video lần này, mình sẽ chỉ cách lọc đơn.",
            "Trong video hôm nay, chúng ta sẽ xem 3 lỗi hay gặp.",
        ):
            ids = {f["rule_id"] for f in core.analyze_text(opener, genre="script")["findings"]}
            self.assertIn("SCR_OPEN_CLICHE", ids, msg=opener)

        # A7_RHETORICAL_TITLE_HOOK áp cho cả script
        ids_rh = {f["rule_id"] for f in core.analyze_text("Bạn đã sẵn sàng chưa?", genre="script")["findings"]}
        self.assertIn("A7_RHETORICAL_TITLE_HOOK", ids_rh)

        for outro in (
            "Đừng quên thả tim và follow kênh nha!",
            "Đừng quên lưu lại video để xem lại sau.",
            "Nhớ bấm chuông để nhận thông báo mới.",
            "Cảm ơn các bạn đã lắng nghe.",
            "Cảm ơn mọi người đã dành thời gian xem video này.",
        ):
            ids = {f["rule_id"] for f in core.analyze_text(outro, genre="script")["findings"]}
            self.assertIn("SCR_OUTRO_CLICHE", ids, msg=outro)

        for mkt_slop in (
            "Còn chần chừ gì nữa, đặt mua hôm nay!",
            "Đây là sự lựa chọn hoàn hảo cho mọi gia đình.",
            "Công cụ giúp tối ưu chi phí, tối đa lợi nhuận và bứt phá mọi giới hạn.",
            "Chúng tôi tự hào là đơn vị hàng đầu trong ngành in ấn.",
            "Chốt đơn ngay kẻo hết hàng đợt này!",
            "Tôi hy vọng email này tìm đến bạn trong tình trạng tốt đẹp.",
            "Chúc bạn một ngày làm việc tràn đầy năng lượng!",
            "Nếu bạn có bất kỳ câu hỏi nào, đừng ngần ngại liên hệ với chúng tôi.",
        ):
            ids = {f["rule_id"] for f in core.analyze_text(mkt_slop, genre="sales")["findings"]}
            self.assertIn("C9_MKT_SALES_EMAIL_CLICHE", ids, msg=mkt_slop)

        # Không phạt nhầm văn bán hàng/email đời thường cụ thể
        clean_mkt = (
            "Đợt này xưởng về thêm 200 áo khoác vải gió, giá 349k/chiếc.\n"
            "Em gửi anh bảng size để chọn; cần đổi size trong 7 ngày anh cứ nhắn em."
        )
        ids_clean = {f["rule_id"] for f in core.analyze_text(clean_mkt, genre="sales")["findings"]}
        self.assertNotIn("C9_MKT_SALES_EMAIL_CLICHE", ids_clean)


if __name__ == "__main__":
    unittest.main()
