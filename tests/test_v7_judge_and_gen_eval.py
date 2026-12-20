from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPTS_DIR = ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import unslop_content_bench as content_bench  # noqa: E402
import unslop_core as core  # noqa: E402
import unslop_gen_eval as gen_eval  # noqa: E402
import unslop_judge as judge  # noqa: E402
import unslop_mcp as mcp  # noqa: E402


class TestV7JudgeAndGenEval(unittest.TestCase):
    def test_four_new_micro_craft_rules_and_anti_fp(self) -> None:
        # 1. Clickbait empty hook vs real 99% metric
        r_click = core.analyze_text(
            "99% chủ shop mới mở đều không biết cách tính lãi ròng sau phí sàn.",
            genre="social",
            include_custom_tells=False,
        )
        self.assertIn("A7_CLICKBAIT_EMPTY_HOOK", {f["rule_id"] for f in r_click["findings"]})

        r_real_99 = core.analyze_text(
            "Tháng 11 vừa rồi 99% đơn đặt trước 15h tại kho Bình Thạnh giao kịp trong ngày, chỉ sót 4 kiện.",
            genre="social",
            include_custom_tells=False,
        )
        self.assertNotIn("A7_CLICKBAIT_EMPTY_HOOK", {f["rule_id"] for f in r_real_99["findings"]})

        # 2. Comment keyword bait vs natural question containing 'bình luận'
        r_bait = core.analyze_text(
            "Mình gom xong 12 công thức kiểm kho. Comment \"QUAN TÂM\" bên dưới để mình gửi file miễn phí nhé!",
            genre="social",
            include_custom_tells=False,
        )
        self.assertIn("A8_COMMENT_KEYWORD_BAIT_VN", {f["rule_id"] for f in r_bait["findings"]})

        r_clean_cta = core.analyze_text(
            "Tiệm mình đổi giờ chốt đơn sang 15h30. Anh chị bình luận khung giờ chốt đơn thực tế để mọi người tham khảo nha.",
            genre="social",
            include_custom_tells=False,
        )
        self.assertNotIn("A8_COMMENT_KEYWORD_BAIT_VN", {f["rule_id"] for f in r_clean_cta["findings"]})

        # 3. Soft transition filler
        r_trans = core.analyze_text(
            "Tháng 11 quán tăng 18 đơn sáng. Không dừng lại ở đó, nhưng điều quan trọng hơn cả là giữ nhịp đều.",
            genre="social",
            include_custom_tells=False,
        )
        self.assertIn("G4_SOFT_TRANSITION_FILLER_VN", {f["rule_id"] for f in r_trans["findings"]})

        # 4. LinkedIn Broetry VN vs numbered list
        broetry = "\n\n".join([
            "Sáng thứ hai mình ngồi kiểm lại bảng thu chi của cửa hàng.",
            "Tháng rồi tổng đơn hàng vẫn tăng hơn 22 phần trăm so với quý trước.",
            "Nhưng tiền mặt còn trong két lại mỏng hơn hẳn hồi đầu năm.",
            "Mình mở từng tờ phiếu nhập hàng tháng 10 ra ngồi cộng lại bằng tay.",
            "Hóa ra gần 18 triệu đang nằm chết trong 4 mã hàng bán chậm.",
        ])
        r_bro = core.analyze_text(broetry, genre="social", include_custom_tells=False)
        self.assertIn("G4_LINKEDIN_BROETRY_VN", {f["rule_id"] for f in r_bro["findings"]})

        numbered = "\n\n".join([
            "Quy trình khóa ca tối 21h30 gồm 5 bước:",
            "1. In tổng kết ca trên máy POS lúc 21h25.",
            "2. Đếm tiền mặt theo từng mệnh giá từ 500k xuống 10k.",
            "3. Chụp màn hình sao kê QR cùng ngày gửi nhóm quản lý.",
            "4. Ghi rõ 2 khoản chi vặt đá viên và ống hút vào sổ.",
            "5. Khóa két rồi mới tắt đèn quầy.",
        ])
        r_num = core.analyze_text(numbered, genre="social", include_custom_tells=False)
        self.assertNotIn("G4_LINKEDIN_BROETRY_VN", {f["rule_id"] for f in r_num["findings"]})

    def test_humanize_line_audit_uses_suggestion_and_valid_genres(self) -> None:
        text = (
            "Chị chủ shop thời trang ở quận 10 kể với tôi rằng tháng nào cũng bán 300 đơn.\n"
            "Không dừng lại ở đó, việc bắt đầu bằng việc rà soát quy trình sẽ tạo thêm cơ hội bán hàng."
        )
        audit = core.humanize_line_audit(text, genre="general")
        self.assertFalse(audit["passed"])
        self.assertTrue(
            any("ngôi 3" in gf for gf in audit["global_flags"]),
            msg=f"Expected fictional 3rd-person global flag on genre=general, got {audit['global_flags']}",
        )
        all_cuts = [cut for li in audit["line_audit"] for cut in li.get("surgical_cuts", [])]
        self.assertTrue(
            any("Cắt bỏ cụm đệm" in c or "Xóa nhân vật" in c or "động từ" in c for c in all_cuts),
            msg=f"Expected suggestion-derived surgical_cuts, got {all_cuts}",
        )

    def test_judge_six_axes_and_surgical_plan(self) -> None:
        clean = (
            "Tháng 10 cửa hàng mình mất 14,6 triệu tiền hoàn đơn chỉ vì 1 bước ghi sai mã huyện.\n\n"
            "Hôm kiểm lại 420 vận đơn cũ mới thấy ca tối hay gõ tắt tên xã nên đơn đi lòng vòng 5 ngày rồi quay đầu.\n\n"
            "Bật khóa danh mục phường xã xong, tuần này tỷ lệ hoàn tụt từ 9,2% xuống còn 2,4%."
        )
        slop = (
            "99% chủ shop mới mở đều không biết điều này! Trong kỷ nguyên số ngày nay, "
            "câu chuyện quản lý đơn hàng đóng vai trò then chốt.\n\n"
            "Không dừng lại ở đó, giải pháp toàn diện này cam kết ra đơn 100% trong 7 ngày. "
            "Comment \"QUAN TÂM\" bên dưới để mình gửi bí kíp nhé!"
        )
        jc = judge.judge_text(clean, genre="social", include_rewrite_prompt=True)
        js = judge.judge_text(slop, genre="social", include_rewrite_prompt=True)

        self.assertTrue(jc["passed"])
        self.assertIn(jc["grade"], {"S", "A"})
        self.assertGreaterEqual(jc["judge_score"], 90.0)
        self.assertEqual(set(jc["craft_axes"].keys()), set(judge.CRAFT_AXIS_ORDER))

        self.assertFalse(js["passed"])
        self.assertEqual(js["verdict"], "REJECT")
        self.assertLess(js["judge_score"], 55.0)
        self.assertLess(js["craft_axes"]["hook"]["score"], 75.0)
        self.assertLess(js["craft_axes"]["bait_cta"]["score"], 75.0)
        self.assertTrue(len(js["surgical_rewrite_plan"]) >= 2)
        self.assertEqual(js["surgical_rewrite_plan"][0]["priority"], "P0")
        self.assertIn("rewrite_prompt", js)

    def test_blind_pairwise_position_invariance_and_fact_guard(self) -> None:
        ai_text = (
            "Trong kỷ nguyên số, việc kiểm kho đóng vai trò then chốt. "
            "Tuần trước tụi mình đếm 180 mã hàng mất 14 phút nhờ giải pháp toàn diện. "
            "Comment \"QUAN TÂM\" bên dưới để nhận tài liệu!"
        )
        human_same_facts = (
            "Sáng thứ hai tụi mình bỏ các cột ghi tay thừa trong bảng kiểm kho, "
            "đếm xong 180 mã hàng chỉ mất đúng 14 phút thay vì dò tới trưa."
        )
        human_dropped_facts = (
            "Sáng thứ hai tụi mình bỏ vài cột ghi tay thừa trong bảng kiểm kho, "
            "đếm hàng xong rất nhanh và gọn gàng hơn hẳn trước kia."
        )

        pw_ab = judge.blind_pairwise_judge(
            ai_text,
            human_same_facts,
            genre="social",
            is_before_after=True,
            include_blind_prompt=True,
        )
        pw_ba = judge.blind_pairwise_judge(
            human_same_facts,
            ai_text,
            genre="social",
            is_before_after=False,
        )
        self.assertEqual(pw_ab["winner"], "B")
        self.assertEqual(pw_ba["winner"], "A")
        self.assertTrue(pw_ab["position_consistent"])
        self.assertTrue(pw_ba["position_consistent"])
        self.assertTrue(pw_ab["fact_preservation"]["passed"])
        self.assertIn("blind_llm_prompts", pw_ab)
        self.assertEqual(pw_ab["blind_llm_prompts"]["order_ab"]["mapping"], {"1": "A", "2": "B"})
        self.assertEqual(pw_ab["blind_llm_prompts"]["order_ba"]["mapping"], {"1": "B", "2": "A"})

        # Fact regression must block B from winning in before-after mode
        pw_reg = judge.blind_pairwise_judge(
            ai_text,
            human_dropped_facts,
            genre="social",
            is_before_after=True,
        )
        self.assertTrue(pw_reg["fact_regression"])
        self.assertFalse(pw_reg["fact_preservation"]["passed"])
        self.assertEqual(pw_reg["winner"], "A")
        self.assertEqual(pw_reg["decision_reason"], "fact_regression_blocked_b")

    def test_rewrite_loop_three_rounds_and_fact_halt(self) -> None:
        r1 = (
            "99% chủ tiệm không biết điều này! Hôm qua mình mất 4 tiếng dò 38 giao dịch. "
            "Giải pháp toàn diện giúp rút còn 18 phút. Chấm nhẹ 1 cái nhé!"
        )
        r2 = (
            "Trước đây mình mất 4 tiếng dò 38 giao dịch. "
            "Không dừng lại ở đó, tách cột sao kê giúp rút xuống còn 18 phút."
        )
        r3 = (
            "Trước đây cuối ngày mình mất 4 tiếng dò tay 38 giao dịch chuyển khoản.\n\n"
            "Tuần rồi mình tách riêng cột mã đơn theo từng ca, hôm nay chốt xong trong đúng 18 phút."
        )
        loop_res = judge.evaluate_rewrite_loop([r1, r2, r3], genre="social", max_rounds=3)
        self.assertTrue(loop_res["best_passed"])
        self.assertEqual(loop_res["best_round"], 3)
        self.assertEqual(loop_res["stop_reason"], "passed_early")
        self.assertGreater(loop_res["total_judge_gain"], 20.0)
        self.assertGreater(loop_res["total_slop_drop"], 15)

        # Fact drift halts loop safely
        r2_bad = "Trước đây mình dò giao dịch rất lâu, nay đã nhanh hơn nhiều."
        loop_halt = judge.evaluate_rewrite_loop([r1, r2_bad, r3], genre="social", max_rounds=3)
        self.assertEqual(loop_halt["stop_reason"], "fact_regression_halt")
        self.assertEqual(loop_halt["rounds_evaluated"], 2)

    def test_expanded_120_craft_corpus_and_18_gen_eval_pass(self) -> None:
        bm = content_bench.run_content_benchmark(latency_rounds=1)
        self.assertGreaterEqual(bm["overall"]["total"], 120)
        self.assertEqual(bm["overall"]["f1"], 1.0)
        self.assertEqual(bm["overall"]["fpr"], 0.0)
        self.assertEqual(bm["misses"], [])
        self.assertGreater(bm["overall"]["craft_separation_margin"], 20.0)

        ge = gen_eval.run_gen_eval()
        self.assertGreaterEqual(ge["overall"]["total_pairs"], 18)
        self.assertTrue(ge["overall"]["passed"], msg=f"Gen-eval misses: {ge['misses']}")
        self.assertEqual(ge["overall"]["win_rate"], 1.0)
        self.assertEqual(ge["overall"]["position_consistency_rate"], 1.0)
        self.assertEqual(ge["overall"]["fact_preservation_rate"], 1.0)

    def test_cli_judge_pairwise_eval_gen_and_benchmark_suites(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            td_p = pathlib.Path(td)
            fa = td_p / "a.txt"
            fb = td_p / "b.txt"
            fa.write_text(
                "99% chủ tiệm không biết: bỏ 2 bước nhập tay giúp giảm lỗi từ 12% xuống 3%. Chấm nhẹ 1 cái nhé!",
                encoding="utf-8",
            )
            fb.write_text(
                "Bỏ đúng 2 bước nhập tay ở quầy kho, tuần rồi tỷ lệ sai mã tụt thẳng từ 12% xuống 3%.",
                encoding="utf-8",
            )

            p_jdg = subprocess.run(
                [sys.executable, str(SCRIPTS_DIR / "unslop_cli.py"), "judge", str(fb), "--genre", "micro_social", "--format", "json", "--no-star-prompt"],
                capture_output=True, text=True, cwd=str(ROOT), timeout=20,
            )
            self.assertEqual(p_jdg.returncode, 0, msg=p_jdg.stderr)
            jdata = json.loads(p_jdg.stdout)
            self.assertTrue(jdata["passed"])
            self.assertEqual(jdata["verdict"], "PASS")

            p_pw = subprocess.run(
                [sys.executable, str(SCRIPTS_DIR / "unslop_cli.py"), "pairwise", str(fa), str(fb), "--genre", "micro_social", "--before-after", "--blind-prompt", "--format", "json", "--no-star-prompt"],
                capture_output=True, text=True, cwd=str(ROOT), timeout=20,
            )
            self.assertEqual(p_pw.returncode, 0, msg=p_pw.stderr)
            pwdata = json.loads(p_pw.stdout)
            self.assertEqual(pwdata["winner"], "B")
            self.assertTrue(pwdata["position_consistent"])
            self.assertIn("blind_llm_prompts", pwdata)

            p_eg = subprocess.run(
                [sys.executable, str(SCRIPTS_DIR / "unslop_cli.py"), "eval-gen", "--json", "--no-star-prompt"],
                capture_output=True, text=True, cwd=str(ROOT), timeout=30,
            )
            self.assertEqual(p_eg.returncode, 0, msg=p_eg.stderr)
            egdata = json.loads(p_eg.stdout)
            self.assertTrue(egdata["overall"]["passed"])

            p_all = subprocess.run(
                [sys.executable, str(SCRIPTS_DIR / "unslop_cli.py"), "benchmark", "--suite", "all", "--rounds", "1", "--json", "--no-star-prompt"],
                capture_output=True, text=True, cwd=str(ROOT), timeout=30,
            )
            self.assertEqual(p_all.returncode, 0, msg=p_all.stderr)
            alldata = json.loads(p_all.stdout)
            self.assertTrue(alldata["passed"])
            self.assertEqual(alldata["craft"]["overall"]["total"], 120)
            self.assertEqual(alldata["gen_eval"]["overall"]["total_pairs"], 18)

    def test_mcp_v7_tools_and_public_safe_guards(self) -> None:
        r_j = mcp.call_tool("unslop_judge", {"text": "Tuần trước mình chốt 38 đơn trong 18 phút.", "genre": "social"}, public_safe=True)
        self.assertTrue(r_j["passed"])

        r_pw = mcp.call_tool(
            "unslop_pairwise_judge",
            {
                "text_a": "99% chủ shop không biết: chốt 38 đơn trong 18 phút. Chấm nhẹ 1 cái!",
                "text_b": "Tuần trước mình chốt 38 đơn chuyển khoản trong đúng 18 phút.",
                "genre": "social",
                "is_before_after": True,
                "include_blind_prompt": True,
            },
            public_safe=True,
        )
        self.assertEqual(r_pw["winner"], "B")
        self.assertIn("blind_llm_prompts", r_pw)

        r_lp = mcp.call_tool(
            "unslop_rewrite_loop",
            {
                "drafts": [
                    "99% chủ shop không biết chuyện 38 đơn mất 18 phút. Chấm nhẹ 1 cái!",
                    "Tối nay mình chốt xong 38 đơn chuyển khoản trong đúng 18 phút.",
                ],
                "genre": "social",
            },
            public_safe=True,
        )
        self.assertTrue(r_lp["best_passed"])
        self.assertEqual(r_lp["best_round"], 2)

        # Reject > 5 drafts
        with self.assertRaises(ValueError):
            mcp.call_tool("unslop_rewrite_loop", {"drafts": ["a"] * 6}, public_safe=True)

        # Reject oversized text
        with self.assertRaises(ValueError):
            mcp.call_tool("unslop_judge", {"text": "a" * (core.MAX_TEXT_CHARS + 10)}, public_safe=True)

    def test_review_p1_01_corpus_fail_closed_and_real_api(self) -> None:
        # P1-01: Missing corpus or humanness model must fail closed, never PASS
        clean = "Tuần trước tụi mình chốt 38 đơn trong đúng 18 phút tại kho Bình Thạnh."
        res_bad = judge.judge_text(clean, genre="social", corpus_label="nonexistent-corpus-xyz")
        self.assertFalse(res_bad["passed"])
        self.assertIn("error", res_bad["corpus_style"]["fit"])

        res_bad_hum = judge.judge_text(clean, genre="social", humanness_model="/nonexistent/humanness.json")
        self.assertFalse(res_bad_hum["passed"])
        self.assertIn("error", res_bad_hum["corpus_style"]["humanness"])

        audit_bad = core.humanize_line_audit(clean, genre="social", corpus_label="nonexistent-corpus-xyz")
        self.assertFalse(audit_bad["passed"])
        self.assertIn("error", audit_bad["corpus_fit"])

    def test_review_p1_02_public_safe_hides_private_custom_tells(self) -> None:
        # P1-02: Private custom tells must NOT fire or leak in public_safe=True
        fake_tell = [{
            "id": "CUSTOM_SECRET_TELL",
            "code": "CT1",
            "dimension": "lexical",
            "severity": "error",
            "weight": 20,
            "label": "SECRET_PRIVATE_LABEL_XYZ",
            "pattern": "chốt 38 đơn",
            "suggestion": "private secret suggestion",
        }]
        text = "Tuần trước tụi mình chốt 38 đơn trong đúng 18 phút."
        with mock.patch.object(core.persona_mod, "load_custom_tells", return_value=fake_tell):
            res_priv = mcp.call_tool("unslop_judge", {"text": text, "genre": "social"}, public_safe=False)
            self.assertIn("CUSTOM_SECRET_TELL", {v["rule_id"] for v in res_priv["violations"]})

            res_pub = mcp.call_tool("unslop_judge", {"text": text, "genre": "social"}, public_safe=True)
            self.assertNotIn("CUSTOM_SECRET_TELL", {v["rule_id"] for v in res_pub["violations"]})
            self.assertNotIn("SECRET_PRIVATE_LABEL_XYZ", json.dumps(res_pub, ensure_ascii=False))

            pw_pub = mcp.call_tool(
                "unslop_pairwise_judge",
                {"text_a": text, "text_b": text, "genre": "social"},
                public_safe=True,
            )
            self.assertNotIn("SECRET_PRIVATE_LABEL_XYZ", json.dumps(pw_pub, ensure_ascii=False))

            audit_pub = mcp.call_tool("unslop_humanize_audit", {"text": text, "genre": "social"}, public_safe=True)
            self.assertNotIn("SECRET_PRIVATE_LABEL_XYZ", json.dumps(audit_pub, ensure_ascii=False))

    def test_review_p1_03_04_05_fact_counts_business_units_and_scoped_exemption(self) -> None:
        # P1-03: Occurrence count drop must trigger fact regression
        a_cnt = "Kho Bắc mất 14 phút, kho Nam mất 14 phút. 99% chủ shop không biết điều này!"
        b_cnt = "Kho Bắc mất 14 phút, kho Nam cũng xử lý xong nhanh."
        pw_cnt = judge.blind_pairwise_judge(a_cnt, b_cnt, genre="social", is_before_after=True)
        self.assertTrue(pw_cnt["fact_regression"])
        self.assertFalse(pw_cnt["fact_preservation"]["passed"])
        self.assertTrue(len(pw_cnt["fact_preservation"]["count_mismatches"]) >= 1)

        # P1-04: Changed business count noun ('38 đơn' -> '83 đơn') must trigger fact regression
        a_ord = "99% chủ shop không biết: mình xử lý 38 đơn trong 18 phút."
        b_ord = "Mình xử lý 83 đơn trong 18 phút."
        pw_ord = judge.blind_pairwise_judge(a_ord, b_ord, genre="social", is_before_after=True)
        self.assertTrue(pw_ord["fact_regression"])
        self.assertIn("38 đơn", pw_ord["fact_preservation"]["dropped_facts"])
        self.assertIn("83 đơn", pw_ord["fact_preservation"]["added_facts"])

        # P1-05: Clickbait exemption must NOT erase genuine duration '18 phút' inside same sentence
        a_cb = "99% chủ shop mất 18 phút mà không biết lý do."
        b_cb = "Chủ shop chưa tìm ra lý do."
        pw_cb = judge.blind_pairwise_judge(a_cb, b_cb, genre="social", is_before_after=True)
        self.assertTrue(pw_cb["fact_regression"])
        self.assertIn("18 phút", pw_cb["fact_preservation"]["dropped_facts"])
        self.assertIn("99%", pw_cb["fact_preservation"]["stripped_slop_tokens"])

    def test_review_p1_06_and_p2_07_linear_performance_no_redos(self) -> None:
        # P1-06: Near-match transition whitespace run must stay fast (no quadratic backtracking)
        evil_trans = "Nghe có vẻ đơn giản" + (" " * 4000) + "mà lại sai."
        t0 = time.perf_counter()
        core.analyze_text(evil_trans, genre="social", include_custom_tells=False)
        self.assertLess(time.perf_counter() - t0, 0.5)

        # P2-07: Long broetry document (800 short single-line paragraphs) must run fast in O(n)
        many_paras = "\n\n".join(f"Hôm nay đội kho chốt xong {i} kiện hàng sớm." for i in range(1, 801))
        t1 = time.perf_counter()
        rep = core.analyze_text(many_paras, genre="social", include_custom_tells=False)
        self.assertLess(time.perf_counter() - t1, 1.5)
        self.assertIn("G4_LINKEDIN_BROETRY_VN", {f["rule_id"] for f in rep["findings"]})

    def test_review_p2_01_02_03_empty_candidate_passing_rank_and_zero_tie_margin(self) -> None:
        # P2-01: Empty draft must NEVER beat a nonempty draft even if nonempty has hard errors
        bad_nonempty = "Gói học cam kết ra đơn 100% trong 7 ngày."
        pw_empty = judge.blind_pairwise_judge(bad_nonempty, "   ", genre="sales")
        self.assertEqual(pw_empty["winner"], "A")
        self.assertTrue(pw_empty["position_consistent"])

        pw_both_empty = judge.blind_pairwise_judge("", "   ", genre="social")
        self.assertEqual(pw_both_empty["winner"], "tie")
        self.assertEqual(pw_both_empty["decision_reason"], "both_empty")

        # P2-03: tie_margin=0 on identical drafts must be symmetric tie, not position inconsistency
        pw_zero = judge.blind_pairwise_judge("Cùng một bài 18 phút.", "Cùng một bài 18 phút.", tie_margin=0)
        self.assertEqual(pw_zero["winner"], "tie")
        self.assertTrue(pw_zero["position_consistent"])
        with self.assertRaises(ValueError):
            judge.blind_pairwise_judge("A", "B", tie_margin=-1.0)

        # P2-02: Passing round with slightly lower score must beat non-passing round with higher score
        fake_r1 = {"passed": False, "verdict": "REWRITE", "grade": "B", "judge_score": 95.0, "craft_score": 95.0, "slop_score": 6, "hard_errors": 0, "weakest_axis": "hook", "violations": [], "surgical_rewrite_plan": []}
        fake_r2 = {"passed": True, "verdict": "PASS", "grade": "A", "judge_score": 93.0, "craft_score": 93.0, "slop_score": 0, "hard_errors": 0, "weakest_axis": "hook", "violations": [], "surgical_rewrite_plan": []}
        with mock.patch.object(judge, "judge_text", side_effect=[fake_r1, fake_r2]):
            lp = judge.evaluate_rewrite_loop(["draft 1", "draft 2"], enforce_fact_preservation=False)
        self.assertEqual(lp["stop_reason"], "passed_early")
        self.assertTrue(lp["best_passed"])
        self.assertEqual(lp["best_round"], 2)

    def test_review_p2_04_05_06_08_09_10_validation_boundaries_cli_and_symlinks(self) -> None:
        # P2-05: Required fact boundary ('38 đơn' must NOT match '138 đơn')
        self.assertEqual(gen_eval._check_required_facts("Đã xử lý 138 đơn.", ["38 đơn"]), ["38 đơn"])
        self.assertEqual(gen_eval._check_required_facts("Đã xử lý 38 đơn.", ["38 đơn"]), [])

        # P2-06: Ordinary factual interaction with shop owner must NOT trigger fictional error
        factual = "Chị chủ shop thời trang đã nhắn tôi lúc 8h sáng nay để xác nhận 20 kiện hàng."
        rep_fac = core.analyze_text(factual, genre="social", include_custom_tells=False)
        self.assertNotIn("G4_FICTIONAL_THIRD_PERSON_SHOP", {f["rule_id"] for f in rep_fac["findings"]})

        with tempfile.TemporaryDirectory() as td:
            td_p = pathlib.Path(td)
            # P2-04: Empty / malformed gen-eval suites must raise ValueError
            empty_suite = td_p / "empty.json"
            empty_suite.write_text('{"cases": []}', encoding="utf-8")
            with self.assertRaises(ValueError):
                gen_eval.load_gen_eval_suite(empty_suite)

            bad_rf = td_p / "bad_rf.json"
            bad_rf.write_text(json.dumps({
                "cases": [{
                    "id": "c1", "genre": "social", "topic": "t",
                    "baseline_ai": "a", "refined_human": "b", "required_facts": "18 phút",
                }]
            }), encoding="utf-8")
            with self.assertRaises(ValueError):
                gen_eval.load_gen_eval_suite(bad_rf)

            # P2-10: Symlink target must be rejected atomically without touching sentinel
            sentinel = td_p / "sentinel.txt"
            sentinel.write_text("KEEP_ME", encoding="utf-8")
            link_md = td_p / "report.md"
            os.symlink(sentinel, link_md)
            with self.assertRaises(ValueError):
                judge.write_text_atomic_no_symlink(link_md, "OVERWRITE")
            self.assertEqual(sentinel.read_text(encoding="utf-8"), "KEEP_ME")

            # P2-08: pairwise --blind-prompt text output must include both prompt orders
            fa = td_p / "a.txt"
            fb = td_p / "b.txt"
            fa.write_text("99% chủ tiệm không biết chuyện 18 phút.", encoding="utf-8")
            fb.write_text("Sáng nay mình chốt sổ trong đúng 18 phút.", encoding="utf-8")
            p_pw = subprocess.run(
                [sys.executable, str(SCRIPTS_DIR / "unslop_cli.py"), "pairwise", str(fa), str(fb), "--blind-prompt", "--no-star-prompt"],
                capture_output=True, text=True, cwd=str(ROOT), timeout=20,
            )
            self.assertEqual(p_pw.returncode, 0, msg=p_pw.stderr)
            self.assertIn("ORDER A→B", p_pw.stdout)
            self.assertIn("ORDER B→A", p_pw.stdout)

            # P2-09: Long inline --raw-notes (> 260 chars single line) must not fail with ENAMETOOLONG
            long_notes = "ghi chú thô thực tế về 18 phút kiểm kho " * 10
            p_rn = subprocess.run(
                [sys.executable, str(SCRIPTS_DIR / "unslop_cli.py"), "judge", str(fb), "--raw-notes", long_notes, "--format", "json", "--no-star-prompt"],
                capture_output=True, text=True, cwd=str(ROOT), timeout=20,
            )
            self.assertIn(p_rn.returncode, (0, 1), msg=p_rn.stderr)
            self.assertTrue(json.loads(p_rn.stdout)["schema_version"])


if __name__ == "__main__":
    unittest.main()
