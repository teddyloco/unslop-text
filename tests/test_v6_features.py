import io
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import unslop_core as core  # noqa: E402
import unslop_mcp as mcp  # noqa: E402
import unslop_persona as persona_mod  # noqa: E402
import unslop_research as research_mod  # noqa: E402


class TestV6Features(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self._old_home = os.environ.get("UNSLOP_HOME")
        os.environ["UNSLOP_HOME"] = self._tmpdir.name

    def tearDown(self) -> None:
        if self._old_home is None:
            os.environ.pop("UNSLOP_HOME", None)
        else:
            os.environ["UNSLOP_HOME"] = self._old_home
        self._tmpdir.cleanup()

    def test_persona_slug_security_and_interview_modes(self) -> None:
        with self.assertRaises(ValueError):
            persona_mod.sanitize_slug("../etc/passwd")
        with self.assertRaises(ValueError):
            persona_mod.sanitize_slug("Ten Co Dau")

        q_step1 = persona_mod.get_interview_step(mode="quick", step=1)
        self.assertEqual(len(q_step1["questions"]), 3)
        self.assertEqual(q_step1["total_questions"], 6)

        d_all_count = persona_mod.get_interview_step(mode="deep", step=1)["total_questions"]
        self.assertEqual(d_all_count, 15)

        existing = {"role": "Founder", "dialect": "south", "audience_icp": "SME", "common_enemy": "Lùa gà"}
        q_skip = persona_mod.get_interview_step(mode="quick", existing_persona=existing)
        self.assertIn("q1_role_dialect", q_skip["skipped_already_known"])
        self.assertIn("q2_audience_enemy", q_skip["skipped_already_known"])
        self.assertEqual(len(q_skip["questions"]), 1)

    def test_persona_protect_list_never_say_and_redzone_immutability(self) -> None:
        p, path = persona_mod.save_persona({
            "slug": "founder-south",
            "display_name": "Founder Nam",
            "role": "Founder",
            "dialect": "south",
            "pronouns": {"self": "mình", "audience": "anh em"},
            "emoji_budget": 1,
            "protect_list": ["nói một cách đơn giản", "gọn ơ"],
            "never_say": ["bứt phá ngoạn mục", "chìa khóa vàng"],
            "story_proof_bank": [{"id": "SP-01", "topic": "vận hành", "fact": "cắt thời gian đối soát từ 3 giờ xuống 15 phút"}],
        })
        self.assertTrue(path.exists())
        loaded = persona_mod.load_persona("founder-south")
        self.assertEqual(loaded["dialect"], "south")

        # Cụm trong protect_list được miễn luật mềm SYN_MORE_THAN_EVER
        txt_protected = "Nói một cách đơn giản, mình vừa cắt thời gian đối soát từ 3 giờ xuống 15 phút cho anh em gọn ơ luôn nha."
        rep_p = core.analyze_text(txt_protected, genre="social", persona_profile=loaded)
        rids_p = {f["rule_id"] for f in rep_p["findings"]}
        self.assertNotIn("SYN_MORE_THAN_EVER", rids_p)

        # Nhưng Protect-List TUYỆT ĐỐI không được miễn lỗi cứng RED3_SECRET_LEAK
        p_evil = dict(loaded)
        p_evil["protect_list"] = ["sk-1234567890abcdefghijklmnop"]
        rep_red = core.analyze_text("Khóa bị lọt sk-1234567890abcdefghijklmnop ở đây.", genre="social", persona_profile=p_evil)
        self.assertIn("RED3_SECRET_LEAK", {f["rule_id"] for f in rep_red["findings"]})

        # Vi phạm never_say bị bắt ngay + Blind Voice Check báo trượt
        txt_bad = "Anh em hãy bứt phá ngoạn mục đấy nhé, đừng bỏ lỡ."
        align_bad = core.check_persona_alignment(txt_bad, loaded, genre="social")
        self.assertFalse(align_bad["passed"])
        self.assertTrue(align_bad["checks"]["never_say_violations"])
        self.assertTrue(align_bad["checks"]["dialect_issues"])

        align_ok = core.check_persona_alignment(txt_protected, loaded, genre="social")
        self.assertTrue(align_ok["passed"])
        self.assertIn("SP-01", align_ok["checks"]["story_proof_ids_matched"])

    def test_edit_diff_calibration_learns_never_say_and_protect_phrases(self) -> None:
        p, _ = persona_mod.save_persona({"slug": "cal-user", "dialect": "south", "emoji_budget": 2})
        ai_draft = "🔥 Hãy tối ưu hóa quy trình ngay hôm nay để vươn tầm cao mới nhé bạn."
        user_edited = "Nói thiệt, cứ gọt quy trình cho gọn ơ trước đã nha anh em."
        cal = persona_mod.calibrate_persona_from_edit(ai_draft, user_edited, p, save=True)
        self.assertTrue(cal["saved"])
        self.assertTrue(cal["learned"]["added_never_say"])
        self.assertTrue(cal["learned"]["added_protect_phrases"])
        reloaded = persona_mod.load_persona("cal-user")
        self.assertEqual(len(reloaded["calibration_history"]), 1)
        self.assertEqual(reloaded["emoji_budget"], 0)

    def test_vn_three_region_dialects_clash_quote_exempt_and_caricature(self) -> None:
        # Miền Nam dính tiểu từ Bắc
        rep_clash = core.analyze_text("Mình thấy cách này ổn đấy nhé, anh em thử xem nhỉ.", genre="social", dialect="south")
        self.assertIn("DIALECT_MIX_CLASH", {f["rule_id"] for f in rep_clash["findings"]})

        # Nhưng nếu nằm trong trích dẫn trực tiếp thì được miễn
        rep_quote = core.analyze_text('Khách ngoài Hà Nội nhắn: "Ổn đấy nhé em", mình nghe xong thấy ấm lòng quá nha.', genre="social", dialect="south")
        self.assertNotIn("DIALECT_MIX_CLASH", {f["rule_id"] for f in rep_quote["findings"]})

        # Miền Bắc dính tiểu từ Nam
        rep_north_clash = core.analyze_text("Thiệt ra cách này hông có hiệu quả đâu nha nghen.", genre="social", dialect="north")
        self.assertIn("DIALECT_MIX_CLASH", {f["rule_id"] for f in rep_north_clash["findings"]})

        # Miền Trung giữ 90% phổ thông + 1 điểm nhấn nhẹ -> sạch 0 lỗi phương ngữ
        rep_central_ok = core.analyze_text("Làm xong đơn sáng nay lúc 8h, thiệt tình thấy nhẹ đầu hẳn nghe.", genre="social", dialect="central")
        self.assertEqual(rep_central_ok["metrics"]["clash_count"], 0)
        self.assertEqual(rep_central_ok["metrics"]["caricature_flags"], 0)

        # Miền Trung nhồi giả giọng lố -> bắt DIALECT_CARICATURE_OVERLOAD
        rep_cari = core.analyze_text("Trời ơi mô tê răng rứa chi mô eng ơi mi tau khổ quá.", genre="social", dialect="central")
        self.assertIn("DIALECT_CARICATURE_OVERLOAD", {f["rule_id"] for f in rep_cari["findings"]})

    def test_micro_social_fb_background_gate_and_viral_depth_rules(self) -> None:
        # Status nền màu Facebook 15 từ siêu sắc -> PASS 5/5 trên micro_social!
        bg_status = "Người bận nhất phòng thường không phải người làm nhiều nhất, mà là người sửa lỗi nhiều nhất."
        gate_ok = core.run_publish_gate(bg_status, genre="micro_social", target_archetype="AR-12")
        self.assertTrue(gate_ok["passed"], msg=json.dumps(gate_ok["gates"], ensure_ascii=False))
        self.assertLessEqual(gate_ok["slop_score"], 15)

        # Rỗng trên micro_social vẫn bị chặn EMPTY_CONTENT
        gate_empty = core.run_publish_gate("   ", genre="micro_social")
        self.assertFalse(gate_empty["passed"])
        self.assertIn("EMPTY_CONTENT", gate_empty["verdict"])

        # Bắt câu chuyển đoạn rỗng (Low Information Gain) mà GPT 6.3 Astra chỉ ra
        generic_bridge = "Hai thông tin đặt cạnh nhau mang đến một góc nhìn thực tế: cơ hội rõ hơn và rủi ro cũng rõ theo."
        rep_bridge = core.analyze_text(generic_bridge, genre="social")
        self.assertIn("LEX_GENERIC_TRANSITION_BRIDGE", {f["rule_id"] for f in rep_bridge["findings"]})

    def test_living_slop_tell_ingestion_and_redos_guard(self) -> None:
        with self.assertRaises(ValueError):
            persona_mod.add_custom_tell(pattern="(a+)+$", label="ReDoS xấu")

        added = persona_mod.add_custom_tell(
            pattern=r"một bước chuyển dịch thầm lặng",
            label="Dấu AI mới ghi nhận tháng 12",
            weight=8,
        )
        tid = added["added"]["id"]
        rep = core.analyze_text("Đây là một bước chuyển dịch thầm lặng của toàn ngành.", genre="social")
        self.assertIn(tid, {f["rule_id"] for f in rep["findings"]})

        rm = persona_mod.remove_custom_tell(tid)
        self.assertTrue(rm["removed"])
        rep2 = core.analyze_text("Đây là một bước chuyển dịch thầm lặng của toàn ngành.", genre="social")
        self.assertNotIn(tid, {f["rule_id"] for f in rep2["findings"]})

    def test_market_research_brief_and_content_bundle_v1(self) -> None:
        brief = research_mod.build_viral_research_brief(
            "Chi phí sàn TMĐT tăng 2026",
            market_signals=["Phí sàn tăng 3% từ tháng 11", "Nhiều shop doanh thu 1 tỷ vẫn lỗ ròng"],
            goal="viral_reach",
            dialect="south",
        )
        self.assertTrue(brief["market_research_gate"]["has_live_signals"])
        concept_ids = [c["id"] for c in brief["recommended_concepts"]]
        self.assertIn("fb_bg_oneliner", concept_ids)
        self.assertIn("visualize_image_caption", concept_ids)
        self.assertEqual(len(brief["hook_variants"]), 4)

        sample_post = (
            "Đội mình làm báo cáo mỗi ngày còn 15 phút, trước đây mất 4 tiếng.\n\n"
            "Có mua thêm phần mềm gì đâu, chỉ là bỏ hẳn 3 bước chép tay, mà 3 bước đó chép đi chép lại cùng một con số từ sổ kho qua sổ đơn rồi qua file gửi sếp.\n\n"
            "8h30 là chốt xong số, còn nguyên buổi sáng để xử lý đơn"
        )
        bundle = core.export_content_bundle(sample_post, genre="social", dialect="south", topic="Cắt 4 tiếng làm báo cáo")
        self.assertEqual(bundle["schema"], "unslop.content_bundle.v1")
        self.assertTrue(bundle["gate_verdict"]["passed"])
        self.assertTrue(bundle["visualize_image_brief"]["visual_gate_check"]["passed"])
        self.assertGreaterEqual(len(bundle["visual_slides"]), 2)
        self.assertGreaterEqual(len(bundle["video_beats"]), 2)
        self.assertEqual(bundle["video_beats"][0]["dialect"], "south")

    def test_mcp_v6_public_safe_isolation(self) -> None:
        resp_full = mcp.handle_request({"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}, public_safe=False)
        resp_pub = mcp.handle_request({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}}, public_safe=True)
        full_names = {t["name"] for t in resp_full["result"]["tools"]}
        pub_names = {t["name"] for t in resp_pub["result"]["tools"]}
        self.assertEqual(len(full_names), 38)
        self.assertEqual(len(pub_names), 33)
        self.assertIn("unslop_persona_clone", pub_names)
        self.assertIn("unslop_spy_analyze", pub_names)
        self.assertIn("unslop_voice_fidelity", pub_names)
        for blocked in ("unslop_star_repo", "unslop_persona_save", "unslop_tell_manage", "voice_pack_build", "voice_pack_learn_edit"):
            self.assertNotIn(blocked, pub_names)
            r_blk = mcp.handle_request(
                {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": blocked, "arguments": {}}},
                public_safe=True,
            )
            self.assertTrue(r_blk["result"]["isError"])

        # unslop_persona_calibrate trong --public-safe ép save=False không ghi ra đĩa
        r_cal = mcp.handle_request(
            {
                "jsonrpc": "2.0",
                "id": 4,
                "method": "tools/call",
                "params": {
                    "name": "unslop_persona_calibrate",
                    "arguments": {
                        "ai_draft": "Hãy tối ưu hóa quy trình ngay hôm nay nhé.",
                        "user_edited": "Làm cho gọn trước đã nha.",
                        "save": True,
                    },
                },
            },
            public_safe=True,
        )
        self.assertFalse(r_cal["result"]["isError"])
        payload = json.loads(r_cal["result"]["content"][0]["text"])
        self.assertFalse(payload["saved"])

    def test_cli_v6_commands_smoke(self) -> None:
        env = dict(os.environ, UNSLOP_HOME=self._tmpdir.name)
        r_dia = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "unslop_cli.py"), "dialect", "list", "--json"],
            capture_output=True, text=True, check=False, env=env,
        )
        self.assertEqual(r_dia.returncode, 0, msg=r_dia.stderr)
        self.assertEqual(json.loads(r_dia.stdout)["count"], 4)

        r_res = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "unslop_cli.py"), "research", "Thuế TMĐT 2026", "--dialect", "south", "--json"],
            capture_output=True, text=True, check=False, env=env,
        )
        self.assertEqual(r_res.returncode, 0, msg=r_res.stderr)
        self.assertIn("recommended_concepts", json.loads(r_res.stdout))

    def test_persona_clone_from_any_corpus_and_public_safe(self) -> None:
        samples = [
            {"text": "Bữa vô tình ngồi quán cà phê, tui thấy nhiều bạn cứ vội chạy theo trào lưu...\nNhưng nếu làm chắc từng bước thì đỡ mệt hơn nhiều nha.", "reactions": 500, "shares": 40},
            {"text": "Mấy chuyện nhỏ ngoài đời (tưởng vô hại) nhưng lặp lại 3 tháng thì thành thói quen lớn luôn nha.\nCứ từ từ mà sửa thôi.", "reactions": 800, "shares": 90},
            {"text": "Chạy nhanh mà sai hướng thì càng chạy càng xa đích.\nNhiều khi dừng lại 15 phút nhìn bản đồ lại về sớm hơn cả tuần.", "reactions": 1200, "shares": 150},
        ]
        cloned = persona_mod.clone_persona_from_records(
            samples,
            slug="cloned-creator",
            display_name="Cloned Creator",
            formal_spelling=True,
            sanitize_fn=core.sanitize_for_learning,
            save=True,
        )
        self.assertTrue(cloned["saved"])
        self.assertTrue(cloned["privacy"]["anonymized"])
        self.assertEqual(cloned["persona"]["dialect"], "south")
        self.assertEqual(cloned["persona"]["pronouns"]["self"], "mình")  # formal_spelling đổi tui -> mình
        self.assertEqual(cloned["stylometry_blueprint"]["casing_profile"]["allcaps_full_lines"], 0)
        self.assertIn("stylometry_blueprint", persona_mod.load_persona("cloned-creator"))

        # Kiểm trong --public-safe ép save=False
        r_pub = mcp.handle_request(
            {
                "jsonrpc": "2.0",
                "id": 9,
                "method": "tools/call",
                "params": {"name": "unslop_persona_clone", "arguments": {"records": samples, "slug": "ephemeral-clone", "save": True}},
            },
            public_safe=True,
        )
        self.assertFalse(r_pub["result"]["isError"])
        p_pub = json.loads(r_pub["result"]["content"][0]["text"])
        self.assertFalse(p_pub["saved"])

    def test_spy_competitor_cli_and_mcp(self) -> None:
        env = dict(os.environ, UNSLOP_HOME=self._tmpdir.name)
        corpus_file = pathlib.Path(self._tmpdir.name) / "rival.jsonl"
        rows = [
            {"text": f"Bữa nay ngồi coi lại số đơn tháng {i+1}, thấy nhiều bạn cứ vội chạy quảng cáo...\nNhưng nếu làm chắc sản phẩm trước thì đỡ tốn nhiều nha.", "reactions": 1200 if i < 2 else 180, "comments": 90 if i < 2 else 12, "shares": 140 if i < 2 else 8, "has_image": i >= 3}
            for i in range(8)
        ]
        corpus_file.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")
        out_md = pathlib.Path(self._tmpdir.name) / "spy_report.md"
        proc = subprocess.run(
            [
                sys.executable, str(ROOT / "scripts" / "unslop_cli.py"),
                "spy", str(corpus_file), "--slug", "rival-style",
                "--formal-spelling", "--save-persona", "--out-report", str(out_md), "--json",
            ],
            capture_output=True, text=True, check=False, env=env,
        )
        self.assertEqual(proc.returncode, 0, msg=proc.stdout + proc.stderr)
        data = json.loads(proc.stdout)
        self.assertEqual(data["schema"], "unslop.spy_report.v1")
        self.assertTrue(data["persona_saved"])
        self.assertGreater(data["viral_stratification"]["engagement_multiplier"], 2.0)
        self.assertTrue(out_md.exists())
        self.assertIn("TOP 20% Viral", out_md.read_text(encoding="utf-8"))

        # MCP unslop_spy_analyze ở --public-safe ép persona_saved=False
        r_spy = mcp.handle_request(
            {
                "jsonrpc": "2.0",
                "id": 11,
                "method": "tools/call",
                "params": {"name": "unslop_spy_analyze", "arguments": {"records": rows, "slug": "pub-rival", "save_persona": True}},
            },
            public_safe=True,
        )
        self.assertFalse(r_spy["result"]["isError"])
        self.assertFalse(json.loads(r_spy["result"]["content"][0]["text"])["persona_saved"])

    def test_12_hybrid_deep_editorial_ar14_tpl25_and_watercolor_bundle(self) -> None:
        arch = json.loads((ROOT / "rules" / "archetypes.json").read_text(encoding="utf-8"))
        ar_ids = {a["id"] for a in arch["archetypes"]}
        self.assertIn("AR-14", ar_ids)

        tpls = json.loads((ROOT / "rules" / "templates.json").read_text(encoding="utf-8"))
        t25 = [t for t in tpls["templates"] if t["id"] == "TPL-25"]
        self.assertEqual(len(t25), 1)
        sample = t25[0].get("agentsea_sample", "")
        self.assertGreater(len(sample), 400)

        gate = core.run_publish_gate(sample, genre="social", target_archetype="AR-14")
        self.assertTrue(gate["passed"], msg=f"TPL-25 sample không qua cổng: {gate}")
        self.assertLessEqual(gate["slop_score"], 10)
        # Kiểm chứng trần đoạn AR-14 = 62 từ: đoạn 54 từ không bị phạt CAD_MOBILE_LONG_PARA ở AR-14, nhưng bị phạt ở social mặc định (45 từ)
        para_54w = "Tháng rồi ngồi cà phê với một anh bạn mở xưởng được 4 năm, anh khoe doanh thu quý này tăng 45% nhưng tới ngày trả lương vẫn phải xoay thêm ngoài vì mấy khoản rò rỉ nhỏ như hàng làm lại và 3 tiếng chờ duyệt mẫu không nằm chung một dòng báo động."
        rep_ar14 = core.analyze_text(para_54w, genre="social", target_archetype="AR-14")
        rep_default = core.analyze_text(para_54w, genre="social")
        self.assertNotIn("CAD_MOBILE_LONG_PARA", [f["rule_id"] for f in rep_ar14["findings"]])
        self.assertIn("CAD_MOBILE_LONG_PARA", [f["rule_id"] for f in rep_default["findings"]])

        brief = research_mod.build_viral_research_brief("tự động hóa vận hành doanh nghiệp nhỏ", goal="authority")
        concept_ids = [c["id"] for c in brief["recommended_concepts"]]
        self.assertIn("deep_editorial_essay", concept_ids)

        bundle = research_mod.build_content_bundle(
            sample,
            gate_result=gate,
            visual_gate_fn=lambda tx: core.run_publish_gate(tx, genre="visual_text"),
            topic="cái bẫy nồi tự động",
            dialect="south",
            visual_style="editorial_watercolor",
        )
        self.assertEqual(bundle["visualize_image_brief"]["concept_type"], "editorial_watercolor")
        self.assertEqual(bundle["visualize_image_brief"]["aspect_ratio"], "4:5")
        self.assertEqual(bundle["bundle_minor"], "1.1")
        self.assertIn("render_tokens", bundle["visualize_image_brief"])
        self.assertEqual(bundle["tts_profile"]["engine"], "vieneu-tts")
        self.assertGreater(bundle["video_beats"][0]["duration_ms"], 0)
        self.assertIn("tts_text", bundle["video_beats"][0])

    def test_13_gen3_soft_ai_shield_and_vi_word_number_gate1(self) -> None:
        # 1. Phải bắt chết mở đầu 'Có những ngày...' & ẩn dụ gượng 'căn bếp bật lửa'
        bad_open = core.run_publish_gate(
            "Có những ngày mở 20 tab từ sáng tới tối mà chẳng chốt được việc gì.",
            genre="micro_social",
            dialect="south",
        )
        self.assertFalse(bad_open["passed"])
        self.assertIn("G3_FAKE_NOSTALGIA_OPENER", [f["rule_id"] for f in bad_open["report"]["findings"]])

        bad_meta = core.run_publish_gate(
            "Bạn cứ hình dung một căn bếp bật gas lửa lớn. Bếp ngon chưa bao giờ nằm ở cái lò lửa to nhất, mà nằm ở cách chọn từng bó rau.",
            genre="social",
            dialect="south",
        )
        self.assertFalse(bad_meta["passed"])
        fids = [f["rule_id"] for f in bad_meta["report"]["findings"]]
        self.assertIn("G3_FORCED_METAPHOR_CUE", fids)
        self.assertIn("G3_FRAMED_CLOSING_CLICHE", fids)

        # 2. Gate 1 KHÔNG được phạt oan bài viết thật dùng số từ tiếng Việt ('bốn năm', 'ba phần mềm', 'tối qua')
        good_vi_words = core.run_publish_gate(
            "Tối qua tui ngồi tắt bớt ba phần mềm quản lý mới mua hồi đầu tháng. Bốn năm làm nghề rồi mới thấy cài càng nhiều bảng thì đội càng mất giờ điền báo cáo thay vì lo cho khách.",
            genre="social",
            dialect="south",
        )
        self.assertTrue(good_vi_words["gates"][0]["passed"], msg=good_vi_words["gates"][0])
        self.assertEqual(good_vi_words["slop_score"], 0)

    def test_14_carbon_audit_security_public_safe_allowlist_and_bundle_redact(self) -> None:
        # 1. allowlist word-boundary: 'nha' trong protect_list KHÔNG được miễn phạt 'nhanh tay' hay substring khác
        rep_allow = core.analyze_text(
            "Trong kỷ nguyên số này, bạn hãy nhanh tay mở khóa tiềm năng nha.",
            genre="social",
            user_config={"allowlist": ["nha"]},
        )
        self.assertGreater(rep_allow["slop_score"], 0)

        # 2. TITLE_CASE_HEADING_RE không được phạt nhầm tiêu đề chữ thường có dấu tiếng Việt
        rep_heading = core.analyze_text("## cách quản lý dòng tiền của xưởng nhỏ", genre="general")
        self.assertNotIn("FMT_TITLE_CASE_HEADING", [f["rule_id"] for f in rep_heading["findings"]])

        # 3. --public-safe KHÔNG đọc custom_tells.json ở unslop_platform_hint / unslop_rewrite_plan / unslop_persona_check / unslop_export_bundle
        persona_mod.add_custom_tell(
            pattern="mật khẩu riêng nội bộ xyz",
            label="INTERNAL_ONLY_TELL",
            dimension="lexical",
            weight=25,
        )
        r_pub = mcp.handle_request(
            {
                "jsonrpc": "2.0",
                "id": 21,
                "method": "tools/call",
                "params": {"name": "unslop_rewrite_plan", "arguments": {"text": "Bài viết có mật khẩu riêng nội bộ xyz này.", "genre": "social"}},
            },
            public_safe=True,
        )
        self.assertFalse(r_pub["result"]["isError"])
        r_priv = mcp.handle_request(
            {
                "jsonrpc": "2.0",
                "id": 22,
                "method": "tools/call",
                "params": {"name": "unslop_rewrite_plan", "arguments": {"text": "Bài viết có mật khẩu riêng nội bộ xyz này.", "genre": "social"}},
            },
            public_safe=False,
        )
        self.assertFalse(r_priv["result"]["isError"])
        # Chế độ riêng tư thấy tell tùy biến (id TELL_*), chế độ public-safe thì không
        self.assertIn("TELL_", r_priv["result"]["content"][0]["text"])
        self.assertNotIn("TELL_", r_pub["result"]["content"][0]["text"])

        # compare / learn_corpus ở public-safe cũng không được nạp tell riêng
        probe = "Bài viết có mật khẩu riêng nội bộ xyz này."
        cmp_priv = core.compare_before_after(probe, "Bài viết ngắn.", genre="social", include_custom_tells=True)
        cmp_pub = core.compare_before_after(probe, "Bài viết ngắn.", genre="social", include_custom_tells=False)
        self.assertGreater(cmp_priv["slop_before"], cmp_pub["slop_before"])

        # 4. ContentBundle v1.1 phải che RED3 secret khỏi image_prompt_en & source_text và đặt export_ready=False
        b_sec = core.export_content_bundle(
            "Đây là khóa thử nghiệm sk-1234567890abcdefghijklmnop cần che tuyệt đối.",
            genre="social",
            topic="khóa sk-1234567890abcdefghijklmnop",
            include_custom_tells=False,
        )
        self.assertFalse(b_sec["export_ready"])
        self.assertNotIn("sk-1234567890", b_sec["source_text"])
        self.assertNotIn("sk-1234567890", b_sec["visualize_image_brief"]["image_prompt_en"])

    def test_16_pr1_review_g3_false_positives_and_robustness(self) -> None:
        human_sentences = [
            "Có những ngày tui chạy 3 đơn giao tận Thủ Đức, về tới nhà là 11 giờ đêm…",
            "Mấy tuần nay bạn hỏi về thuế khoán 2026, nên tui ghi lại 3 mốc: 1 tỷ, 500 triệu và 100 triệu.",
            "Lỗi không nằm ở phần mềm mà nằm ở chỗ nhân viên nhập sai mã kho",
            "Tôi nghỉ việc không hẳn vì lương thấp mà vì sếp hay chửi…",
            "Làm bánh mì không cần lò xịn, chỉ cần bột ngon…",
            "Mẹ tôi ngồi nhâm nhi ly cà phê sữa ở hiên nhà",
            "Thử so cái hóa đơn tháng 3 với tháng 4…",
            "Nói một cách đơn giản thì hóa đơn này sai mã số thuế",
            "giảm 80% thời gian kiểm hàng, từ 5 tiếng còn 1 tiếng",
        ]
        for s in human_sentences:
            for genre in ("social", "micro_social"):
                res = core.run_publish_gate(s, genre=genre)
                g3 = [f["rule_id"] for f in res["report"]["findings"] if f["rule_id"].startswith("G3_")]
                self.assertEqual(g3, [], msg=f"{genre}: {s!r}")
                self.assertTrue(res["gates"][2]["passed"], msg=f"{genre}: {s!r} -> {res['gates'][2]}")

        # Vẫn bắt đúng bản máy: không mốc cụ thể trong 2 câu đầu
        for s in ("Có những ngày mình chỉ muốn dừng lại và lắng nghe bản thân.", "Mấy tuần nay bạn hỏi mình mãi về chuyện này."):
            res = core.run_publish_gate(s, genre="social")
            self.assertFalse(res["gates"][2]["passed"], msg=s)

        # Khuôn đóng khung chỉ bắt khi chốt đoạn bằng vế trừu tượng
        clichee = core.analyze_text("Bí quyết chưa bao giờ nằm ở công cụ, mà nằm ở tư duy.", genre="social")
        self.assertIn("G3_FRAMED_CLOSING_CLICHE", [f["rule_id"] for f in clichee["findings"]])

    def test_17_nested_quantifier_guard_corpus_long_samples_and_mcp_drain(self) -> None:
        self.assertTrue(persona_mod.has_unbounded_nested_quant(r"(a+)+$"))
        self.assertTrue(persona_mod.has_unbounded_nested_quant(r"((?:\w+ )+x)*"))
        self.assertTrue(persona_mod.has_unbounded_nested_quant(r"(\w{2,})*"))
        self.assertFalse(persona_mod.has_unbounded_nested_quant(r"(?:\w+ ){2,3}ngủ"))
        self.assertFalse(persona_mod.has_unbounded_nested_quant(r"[+*]+(?:abc|def)"))
        self.assertFalse(persona_mod.has_unbounded_nested_quant(r"\(\w+\)+"))

        # add_custom_tell dùng chung guard: nhận lượng từ có cận trên, vẫn chặn lồng không cận trên
        ok_tell = persona_mod.add_custom_tell(pattern=r"(?:\w+ ){2,3}ngủ khò", label="Tell có cận trên")
        self.assertTrue(persona_mod.remove_custom_tell(ok_tell["added"]["id"])["removed"])
        with self.assertRaises(ValueError):
            persona_mod.add_custom_tell(pattern=r"(\w+ )+ngủ khò", label="Tell lồng không cận")

        bounded = {"id": "CUSTOM_BOUNDED", "dimension": "lexical", "severity": "warn", "weight": 6, "label": "bounded", "pattern": r"(?:\w+ ){2,3}ngủ"}
        nested = {"id": "CUSTOM_NESTED", "dimension": "lexical", "severity": "warn", "weight": 6, "label": "nested", "pattern": r"(\w+ )+ngủ"}
        rep = core.analyze_text(
            "Hôm qua tui đi ngủ rất sớm vì mệt quá.",
            genre="social",
            user_config={"custom_rules": [bounded, nested]},
        )
        self.assertIn("CUSTOM_BOUNDED", [f["rule_id"] for f in rep["findings"]])
        self.assertEqual(rep["skipped_rules"], [{"rule_id": "CUSTOM_NESTED", "reason": "nested_unbounded_quantifier"}])

        # learn_from_corpus bỏ qua bài quá dài thay vì làm hỏng cả lượt
        good = "Sáng nay tui mở quán lúc 5h30, đếm 14 khay sườn rồi xếp lên kệ cho khách ghé mua."
        too_long = "tui " * (core.MAX_TEXT_CHARS // 4 + 10)
        res = core.learn_from_corpus([good, too_long, good + " Chiều xuống thì hết sạch."], name="long-skip")
        self.assertEqual(res["corpus_summary"]["skipped_long"], 1)
        self.assertEqual(res["corpus_summary"]["kept_clean"], 2)

        # Dòng MCP quá dài: bỏ nốt phần còn lại của dòng rồi mới báo lỗi, tin nhắn kế tiếp đọc sạch
        old_max = mcp.MAX_CONTENT_LENGTH_BYTES
        mcp.MAX_CONTENT_LENGTH_BYTES = 100
        try:
            payload = b'{"jsonrpc":"2.0","id":1,"method":"ping","pad":"' + b"x" * 20000 + b'"}\n'
            stream = io.BytesIO(payload + b'{"jsonrpc":"2.0","id":2,"method":"ping"}\n')
            with self.assertRaises(ValueError):
                mcp._read_message(stream)
            msg, _ = mcp._read_message(stream)
            self.assertEqual(msg["id"], 2)
        finally:
            mcp.MAX_CONTENT_LENGTH_BYTES = old_max

    def test_18_opener_exemption_needs_anchor_without_generic_second_person(self) -> None:
        # Mốc cụ thể nhưng vẫn thuyết giáo/vỗ về xưng "bạn" chung chung -> vẫn bị bắt, Cổng 3 trượt
        preachy = "Có những ngày bạn làm việc 12 tiếng mà vẫn chẳng thấy kết quả. Đừng lo, bạn không cô đơn."
        res = core.run_publish_gate(preachy, genre="social")
        self.assertIn("G3_FAKE_NOSTALGIA_OPENER", [f["rule_id"] for f in res["report"]["findings"]])
        self.assertFalse(res["gates"][2]["passed"])

        # Địa điểm thật (chợ + tên riêng, sạp số) là mốc cụ thể
        real = "Mấy tháng nay anh em hay hỏi tui chỗ mua giấy in nhiệt, đây nè: chợ Kim Biên, sạp số 12."
        res2 = core.run_publish_gate(real, genre="social")
        self.assertNotIn("G3_PHANTOM_CROWD_OPENER", [f["rule_id"] for f in res2["report"]["findings"]])
        self.assertTrue(res2["gates"][2]["passed"], msg=res2["gates"][2])
        # "chợ" + chữ thường không phải địa danh
        self.assertFalse(core._has_concrete_anchor("ra chợ nào cũng thấy đông"))
        self.assertTrue(core._has_concrete_anchor("quầy ở đường Nguyễn Huệ, tầng 2"))
        # Địa danh cần ≥2 âm tiết viết hoa liền nhau; "chợ Tết" và tiêu đề Title Case không phải mốc
        self.assertTrue(core._has_concrete_anchor("ngồi ở chợ Bến Thành"))
        self.assertTrue(core._has_concrete_anchor("quầy ở chợ Kim Biên"))
        self.assertFalse(core._has_concrete_anchor("sắp tới chợ Tết rồi"))
        self.assertTrue(core._has_concrete_anchor("quán cà phê ở quận 7"))
        self.assertTrue(core._has_concrete_anchor("nhà ở phường 12"))
        self.assertFalse(core._has_concrete_anchor("Ra Đường Thấy Đông"))
        # Ngày tháng dạng "tháng 3/2026" là mốc thời gian
        self.assertTrue(core._has_concrete_anchor("bảng sang nhượng dán từ tháng 3/2026"))

        # "bạn" danh từ (thằng bạn, bạn hàng) không phải ngôi 2 chung chung; "bạn" ngôi 2 thì vẫn bị bắt
        for s in (
            "Có những ngày tui chạy 3 đơn với thằng bạn, về tới nhà là 11 giờ đêm.",
            "Có những ngày tui ngồi với bạn hàng ở chợ Bến Thành tới 9 giờ tối.",
            "Có những ngày tui ngồi quán cà phê ở quận 7 tới khuya với bạn tui.",
            "Không biết từ bao giờ quán phở đầu hẻm đóng cửa, chỉ còn tấm bảng sang nhượng dán từ tháng 3/2026.",
        ):
            r = core.run_publish_gate(s, genre="social")
            self.assertEqual([f["rule_id"] for f in r["report"]["findings"] if f["rule_id"].startswith("G3_")], [], msg=s)
            self.assertTrue(r["gates"][2]["passed"], msg=s)
        self.assertIsNotNone(core.GENERIC_SECOND_PERSON_RE.search("hôm nay bạn mệt chưa"))
        self.assertIsNone(core.GENERIC_SECOND_PERSON_RE.search("đi với thằng bạn và bạn bè"))

    def test_19_soft_ai_story_post_fails_gate(self) -> None:
        # Viết lại cùng khung với bài AI "kể chuyện mềm" đã lọt cổng (v6.3.0): mở phiếm chỉ, dựng cảnh giả định,
        # tự sửa giả kịch tính, so sánh giải thích + "Có thứ…, có thứ…", kết răn dạy đối xứng, dòng "Gợi ý ảnh:"
        body = (
            "Có những người nằm im trong danh bạ nhà cung cấp lâu tới mức mình quên mất họ từng giúp mình nhiều lần.\n\n"
            "Hình dung một buổi sáng, mình mở lại danh bạ cũ. Có người từng báo giá rồi hẹn dịp khác. "
            "Có người đã giao hàng một lần. Cũng có cuộc trao đổi dừng giữa chừng.\n\n"
            "Lúc đầu, mình định xóa hết rồi tìm mối mới cho nhanh. Nhưng đọc lại vài tin nhắn, "
            "mình thấy mỗi mối có một lý do riêng để dừng.\n\n"
            "Vậy là mình dọn chậm lại.\n\n"
            "Dọn danh bạ cũ giống như sắp lại một kệ hàng. Có thứ cần bỏ đi, có thứ cần đặt đúng chỗ. "
            "Khi cần, mình biết tìm ở đâu.\n\n"
            "Một danh bạ gọn giúp mình làm việc nhẹ hơn. Còn mối nào quay lại hay không, hãy để họ tự quyết."
        )
        post = body + "\n\nGợi ý ảnh: Một cuốn danh bạ mở trên bàn, cạnh tách trà; ánh sáng tự nhiên."
        res = core.run_publish_gate(post, genre="social")
        ids = {f["rule_id"] for f in res["report"]["findings"]}
        self.assertTrue({
            "G3_VAGUE_PLURAL_OPENER", "G3_IMAGINE_SCENE_CUE", "G3_FAKE_SELF_CORRECTION",
            "G3_EXPLAINER_SIMILE_PAIR", "G3_SYMMETRIC_MORAL_CLOSE", "G3_IMAGE_NOTE_LEAK",
        } <= ids, msg=ids)
        self.assertFalse(res["passed"])
        self.assertFalse(res["gates"][1]["passed"], msg=res["gates"][1])
        self.assertFalse(res["gates"][2]["passed"], msg=res["gates"][2])
        self.assertFalse(res["gates"][3]["passed"], msg=res["gates"][3])
        by_id = {f["rule_id"]: f for f in res["report"]["findings"]}
        self.assertEqual(by_id["G3_IMAGINE_SCENE_CUE"]["line"], 3)
        self.assertTrue(by_id["G3_SYMMETRIC_MORAL_CLOSE"]["snippet"].startswith("Còn"))

        # Bỏ dòng "Gợi ý ảnh" thì vẫn trượt Cổng 2 bằng SlopScore (không chỉ nhờ lỗi cứng) và Cổng 3
        clean = core.run_publish_gate(body, genre="social")
        self.assertEqual(clean["report"]["hard_errors"], 0)
        self.assertGreater(clean["slop_score"], 25)
        self.assertFalse(clean["gates"][1]["passed"])
        self.assertFalse(clean["gates"][2]["passed"])

    def test_20_soft_ai_story_rules_spare_real_writing(self) -> None:
        for s in (
            # Mở "Có những khách" nhưng có số liệu/mốc thật
            "Có những khách 3 năm chưa quay lại tiệm, tối qua tui gọi lại 12 người thì 4 người hẹn ghé.",
            # So sánh một vế, không có cặp "Có thứ…, có thứ…"
            "Chạy quảng cáo khi chưa có tệp khách cũ giống như đổ nước vào thùng thủng. Tui đốt 6 triệu mới hiểu.",
            # "hình dung một" không đứng đầu câu
            "Mình không hình dung một ngày shop đóng cửa lại nhanh vậy. Tháng 9 còn 40 đơn, tháng 10 còn 3.",
            # "như là" mang nghĩa "coi như", không phải so sánh giải thích AI mềm
            "Mình coi anh như là bạn. Có người khen, có người chê.",
            # "Còn …, cứ để … tự …" giữa đoạn, chưa chốt đoạn
            "Còn chuyện giá, cứ để khách tự hỏi rồi báo sau. Tui ghi giá vào file riêng, 3 mức.",
        ):
            ids = [f["rule_id"] for f in core.analyze_text(s, genre="social")["findings"] if f["rule_id"].startswith("G3_")]
            self.assertEqual(ids, [], msg=s)
        # Kịch bản video được phép ghi chú hình ảnh cho người dựng
        script = "Cảnh 1: chủ quán mở két lúc 6h sáng.\nGợi ý hình ảnh: cận tay đếm tiền lẻ."
        self.assertNotIn(
            "G3_IMAGE_NOTE_LEAK", [f["rule_id"] for f in core.analyze_text(script, genre="script")["findings"]]
        )

    def test_15_global_vn_psychology_guide_and_tpl26_tpl27(self) -> None:
        guide = ROOT / "references" / "tam-ly-va-ban-dia-hoa-quoc-te.md"
        self.assertTrue(guide.exists())
        guide_txt = guide.read_text(encoding="utf-8")
        self.assertIn("TPL-26", guide_txt)
        self.assertIn("TPL-27", guide_txt)
        self.assertIn("Bảng 12 Điều Cấm Tuyệt Đối", guide_txt)

        tpls = json.loads((ROOT / "rules" / "templates.json").read_text(encoding="utf-8"))
        by_id = {t["id"]: t for t in tpls["templates"]}
        self.assertEqual(len(by_id), 27)
        self.assertIn("TPL-26", by_id)
        self.assertIn("TPL-27", by_id)
        self.assertEqual(by_id["TPL-26"]["domain"], "sales-offer-conversion")
        self.assertEqual(by_id["TPL-27"]["domain"], "sales-offer-conversion")


    def test_21_v64_diary_opener_vague_people_and_tidy_wrapup_rules(self) -> None:
        bad = (
            "Chiều nay mình mở lại cuốn sổ khách hàng cũ.\n\n"
            "Có người từng hỏi rất kỹ rồi im lặng. Có người mua xong rồi quên luôn.\n\n"
            "Một cuốn sổ gọn gàng giúp công việc trôi chảy hơn mỗi ngày."
        )
        ids = {f["rule_id"] for f in core.analyze_text(bad, genre="social")["findings"]}
        self.assertTrue({"G3_SAFE_DIARY_OPENER", "G3_VAGUE_PEOPLE_ANAPHORA", "G3_SAFE_TIDY_WRAPUP"} <= ids, msg=ids)

        good = (
            "Lọc 48 số khách cũ từ tháng 5, 19 người nhắn lại đúng 1 câu: tưởng nghỉ bán rồi.\n\n"
            "Anh Hùng ở Bình Chánh chụp cái bill cũ 1tr450 hỏi mẫu mới."
        )
        gids = {f["rule_id"] for f in core.analyze_text(good, genre="social")["findings"] if f["rule_id"].startswith("G3_")}
        self.assertEqual(gids, set())


    def test_gen5_depolish_detectors_and_raw_note_grounding(self):
        ai_3act_fake = (
            "Cả tháng nay tui bận lắm.\n\n"
            "Ngày nào cũng test hết con AI này tới tool viết bài kia.\n\n"
            "Tối nay rảnh tay, lội lại đống tin nhắn Zalo cũ mới tá hỏa.\n\n"
            "Mấy chục người hỏi mua từ tháng 8 nằm im re đó. Cả team quên bẵng, ko ai nhắn lại đc một câu.\n\n"
            "Chưa hết, có ông khách hỏi hẳn số tài khoản rồi mà kẹt họp trôi tin luôn.\n\n"
            "Thiệt tình tới giờ tui cũng ko nhớ bữa đó họp cái gì mà quan trọng dữ vậy nữa."
        )
        res_ai = core.gen5_depolish_scan(ai_3act_fake)
        codes = {h["code"] for h in res_ai["gen5_flags"]}
        self.assertIn("G5C_FORMULAIC_THREE_ACT_ARC", codes)
        self.assertIn("G5D_FAKE_COLLOQUIAL_GRAFTING", codes)

        raw_human = (
            "Thú tội chút bà con.\n\n"
            "Nay dọn Zalo công ty mới thấy 37 tin hỏi gói chăm page từ tháng 8, chưa ai rep. 37 nha, hông phải 3.\n\n"
            'Có chị bên Thủ Đức xin luôn stk, ghi "em gửi đi chị ck liền". Tin ngày 12/9. Tui seen xong đi họp, rồi thôi luôn.\n\n'
            "Giờ đang nhắn lại từng người, ai còn cần tui bớt 20% coi như xin lỗi."
        )
        res_hum = core.gen5_depolish_scan(raw_human, raw_notes="dọn Zalo công ty thấy 37 tin hỏi gói chăm page từ tháng 8 chưa rep, chị Thủ Đức xin stk ngày 12/9 tui seen xong quên, giờ nhắn lại bớt 20%")
        self.assertEqual(res_hum["gen5_count"], 0)
        self.assertTrue(res_hum["raw_note_grounding"]["grounded"])

    def test_gen4_and_humanize_line_audit(self):
        import unslop_core as core
        fictional = "Chị chủ shop lật từng trang sổ, mép giấy đã cong lên.\n\nChị nhìn màn hình một lúc rồi đặt điện thoại xuống cạnh cuốn sổ."
        aud = core.humanize_line_audit(fictional, genre="social", corpus_label="editorial_demo")
        self.assertFalse(aud["passed"])
        self.assertGreaterEqual(aud["flagged_lines"], 1)
        self.assertTrue(any("ngôi 3" in g for g in aud["global_flags"]))

        cosplay = "Tui thấy bạn nên bắt đầu bằng việc xem lại đơn hàng.\n\nAds cứ chạy đều, còn sổ khách cũ thì lấy ra chăm đi."
        aud2 = core.humanize_line_audit(cosplay, genre="social", corpus_label="casual_demo")
        self.assertFalse(aud2["passed"])
        self.assertTrue(any("Fake colloquial" in g for g in aud2["global_flags"]))

    def test_22_persona_and_tells_atomic_private_writes_and_no_corrupt_wipe(self) -> None:
        import stat
        from unittest import mock

        _, fpath = persona_mod.save_persona({"slug": "priv-user", "display_name": "Riêng tư"})
        self.assertEqual(stat.S_IMODE(fpath.parent.stat().st_mode), 0o700)
        self.assertEqual(stat.S_IMODE(fpath.stat().st_mode), 0o600)
        before = fpath.read_text(encoding="utf-8")
        with mock.patch("os.replace", side_effect=OSError("fail-replace")):
            with self.assertRaises(OSError):
                persona_mod.save_persona({"slug": "priv-user", "display_name": "Bị lỗi"})
        self.assertEqual(fpath.read_text(encoding="utf-8"), before)
        self.assertEqual([p.name for p in fpath.parent.iterdir()], ["priv-user.json"])

        # Symlink inside personas/ is rejected on save & load
        sym = fpath.parent / "alias.json"
        sym.symlink_to(fpath)
        with self.assertRaises(ValueError):
            persona_mod.load_persona("alias")
        with self.assertRaises(ValueError):
            persona_mod.save_persona({"slug": "alias"})

        # custom_tells.json created with 0o600 and atomic write
        persona_mod.add_custom_tell(pattern="mẫu thử an toàn", label="Safe")
        tpath = persona_mod.get_custom_tells_path()
        self.assertEqual(stat.S_IMODE(tpath.stat().st_mode), 0o600)

        # Corrupted custom_tells.json must NOT be silently wiped by add/remove
        corrupt_payload = "{truncated json"
        tpath.write_text(corrupt_payload, encoding="utf-8")
        self.assertEqual(persona_mod.load_custom_tells(), [])
        with self.assertRaises(ValueError) as ctx:
            persona_mod.add_custom_tell(pattern="mẫu mới", label="New")
        self.assertNotIn(self._tmpdir.name, str(ctx.exception))
        self.assertEqual(tpath.read_text(encoding="utf-8"), corrupt_payload)
        with self.assertRaises(ValueError):
            persona_mod.remove_custom_tell("TELL_001")

    def test_23_apify_fetch_hides_token_and_handles_errors_safely(self) -> None:
        import urllib.error
        from unittest import mock

        secret_tok = "apify_tok_" + "s" * 20
        captured: dict[str, object] = {}

        class _FakeResp(io.BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, *args):
                self.close()
                return False

        def fake_urlopen(req, timeout=0):
            captured["url"] = req.full_url
            captured["auth"] = req.get_header("Authorization")
            return _FakeResp(
                json.dumps([
                    {"text": "bài mẫu hợp lệ nha", "likes": "1.2K", "comments": {"total": 3}, "shares": -5, "media": [1]},
                    {"text": ["not-a-str"], "likes": 10},
                    {"text": "bài hai ổn định", "reactions": 12.9, "comments": True, "shares": "4"},
                    "skip-me",
                ]).encode("utf-8")
            )

        with mock.patch("urllib.request.urlopen", side_effect=fake_urlopen):
            items = persona_mod.fetch_public_apify_facebook("https://example.com/sample-page", apify_token=secret_tok)
        self.assertNotIn(secret_tok, str(captured["url"]))
        self.assertNotIn("token=", str(captured["url"]))
        self.assertEqual(captured["auth"], f"Bearer {secret_tok}")
        self.assertEqual(len(items), 2)
        self.assertEqual((items[0]["reactions"], items[0]["comments"], items[0]["shares"]), (0, 0, 0))
        self.assertEqual((items[1]["reactions"], items[1]["comments"], items[1]["shares"]), (12, 0, 4))

        # HTTPError echoing token must scrub token and NOT chain original exception
        http_err = urllib.error.HTTPError(
            f"https://api.apify.com/v2?token={secret_tok}",
            401,
            "Unauthorized",
            {},  # type: ignore[arg-type]
            io.BytesIO(f"bad token {secret_tok}".encode("utf-8")),
        )
        with mock.patch("urllib.request.urlopen", side_effect=http_err):
            with self.assertRaises(RuntimeError) as ctx_h:
                persona_mod.fetch_public_apify_facebook("https://example.com/sample-page", apify_token=secret_tok)
        self.assertNotIn(secret_tok, str(ctx_h.exception))
        self.assertIsNone(ctx_h.exception.__cause__)

        # URLError and invalid JSON raise RuntimeError without leaking token
        with mock.patch("urllib.request.urlopen", side_effect=urllib.error.URLError(f"boom {secret_tok}")):
            with self.assertRaises(RuntimeError) as ctx_u:
                persona_mod.fetch_public_apify_facebook("https://example.com/sample-page", apify_token=secret_tok)
        self.assertNotIn(secret_tok, str(ctx_u.exception))
        self.assertIsNone(ctx_u.exception.__cause__)

        with mock.patch("urllib.request.urlopen", return_value=_FakeResp(b"<html>not json</html>")):
            with self.assertRaises(RuntimeError):
                persona_mod.fetch_public_apify_facebook("https://example.com/sample-page", apify_token=secret_tok)

        # Reject header injection in token and invalid URL schemes
        with self.assertRaises(ValueError):
            persona_mod.fetch_public_apify_facebook("https://example.com/p", apify_token="abc\r\nX-Evil: 1")
        for bad_url in ("", "file:///etc/passwd", "javascript:alert(1)", "not-a-url"):
            with self.assertRaises(ValueError, msg=bad_url):
                persona_mod.fetch_public_apify_facebook(bad_url, apify_token=secret_tok)

    def test_24_persona_load_normalize_clone_and_spy_hardening(self) -> None:
        # load_persona missing slug must not leak UNSLOP_HOME path
        with self.assertRaises(FileNotFoundError) as ctx_miss:
            persona_mod.load_persona("khong-ton-tai")
        self.assertNotIn(self._tmpdir.name, str(ctx_miss.exception))

        # load_persona rejects corrupt JSON, bad UTF-8, and non-dict JSON cleanly with ValueError
        pdir = persona_mod.get_personas_dir()
        pdir.mkdir(parents=True, exist_ok=True)
        (pdir / "broken.json").write_text("{oops", encoding="utf-8")
        (pdir / "badutf8.json").write_bytes(b"\xff\xfe")
        (pdir / "arr.json").write_text('["not-a-dict"]', encoding="utf-8")
        for slug in ("broken", "badutf8", "arr"):
            with self.assertRaises(ValueError, msg=slug) as ctx_b:
                persona_mod.load_persona(slug)
            self.assertNotIn(self._tmpdir.name, str(ctx_b.exception))

        # Directory ending in .json is not opened as a file
        dir_json = pathlib.Path(self._tmpdir.name) / "folder.json"
        dir_json.mkdir()
        with self.assertRaises(ValueError):
            persona_mod.load_persona(str(dir_json))

        # normalize_persona tolerates corrupted field types and clamps NaN/Inf to finite JSON
        with self.assertRaises(ValueError):
            persona_mod.normalize_persona(["not-a-dict"])  # type: ignore[arg-type]
        norm = persona_mod.normalize_persona({
            "slug": "clean-me",
            "story_proof_bank": 123,
            "voice_metrics": {"avg_sentence_words": float("nan"), "max_para_words": "bad", "min_cv_cadence": float("inf")},
            "emoji_budget": None,
            "stylometry_blueprint": "not-a-dict",
            "calibration_history": 999,
        })
        json.dumps(norm, allow_nan=False)
        self.assertEqual(norm["emoji_budget"], 1)
        self.assertEqual(norm["voice_metrics"]["avg_sentence_words"], 15.0)
        self.assertEqual(norm["voice_metrics"]["max_para_words"], 45)
        self.assertEqual(norm["story_proof_bank"], [])
        self.assertEqual(norm["stylometry_blueprint"], {})
        self.assertEqual(norm["calibration_history"], [])

        # clone_persona_from_records: anonymized=False when sanitize_fn is None, deduplicates,
        # ignores non-string text / bad engagement, and filters secret-like ALL-CAPS tokens
        fake_aws = "AKIA" + "IOSFODNN7EXAMPLE"
        dup_text = f"Sáng nay tui kiểm tra KPI và {fake_aws} cho 10 đơn hàng nha."
        recs = [
            {"text": dup_text, "reactions": "bad", "comments": {"x": 1}, "shares": float("nan")},
            {"text": dup_text, "reactions": 500},  # duplicate
            {"text": ["not", "a", "string", "here"], "reactions": 999},
            {"text": "Chiều nay tui đóng 12 đơn hàng gửi khách Cần Thơ gọn ơ nha.", "engagement": float("inf")},
        ]
        cloned_raw = persona_mod.clone_persona_from_records(recs, slug="no-san")
        self.assertFalse(cloned_raw["privacy"]["anonymized"])
        self.assertEqual(cloned_raw["stylometry_blueprint"]["sample_count"], 2)
        self.assertEqual(cloned_raw["stylometry_blueprint"]["duplicates_skipped"], 1)
        caps = cloned_raw["stylometry_blueprint"]["casing_profile"]["top_emphasis_words"]
        self.assertIn("KPI", caps)
        self.assertNotIn(fake_aws, caps)
        json.dumps(cloned_raw, allow_nan=False)

        # spy_analyze_records deduplicates & produces finite JSON with corrupted engagement
        spy_rows = [
            {"text": f"Bài phân tích thực tế số {i} giúp đội giảm 30 phút mỗi ngày.", "reactions": 100 * (i + 1)}
            for i in range(6)
        ] + [
            {"text": "Bài phân tích thực tế số 0 giúp đội giảm 30 phút mỗi ngày.", "reactions": 99999},
            {"text": "Bài có tương tác vô cực để thử lỗi JSON.", "engagement": "Infinity", "likes": "abc"},
        ]
        spy_res = persona_mod.spy_analyze_records(spy_rows, slug="spy-clean", sanitize_fn=core.sanitize_for_learning)
        self.assertTrue(spy_res["privacy"]["anonymized"])
        self.assertEqual(spy_res["stylometry_blueprint"]["sample_count"], 7)
        self.assertEqual(spy_res["viral_stratification"]["sample_with_engagement"], 6)
        json.dumps(spy_res, allow_nan=False)

    def test_25_research_bundle_redacts_topic_think_and_avoids_dup_slide(self) -> None:
        tok_proj = "sk-proj-" + "a" * 24
        tok_gh = "github_pat_" + "b" * 24
        tok_apify = "apify_api_" + "c" * 24
        tok_aws = "AKIA" + "IOSFODNN7EXAMPLE"
        ok_gate = {
            "passed": True,
            "verdict": "PASS",
            "slop_score": 0,
            "humanity_score": 100,
            "genre": "english",
            "report": {"findings": []},
        }

        # 1. Secret only in topic (or on genre like 'english' where RED3_SECRET_LEAK is skipped) must be redacted and block export_ready
        b_topic = research_mod.build_content_bundle(
            "Clean three-paragraph post.\n\nSecond point with 15 minutes saved.\n\nFinal takeaway line.",
            gate_result=ok_gate,
            visual_gate_fn=lambda _: {"passed": True, "slop_score": 0, "verdict": "PASS"},
            topic=f"Release note {tok_proj} <think>secret thought",
            dialect="SOUTH ",
        )
        self.assertFalse(b_topic["export_ready"])
        self.assertNotIn(tok_proj, b_topic["topic"])
        self.assertNotIn("secret thought", b_topic["topic"])
        self.assertNotIn(tok_proj, b_topic["visualize_image_brief"]["image_prompt_en"])
        self.assertEqual(b_topic["dialect"], "south")

        # 2. Unclosed <think> and extended secret formats inside text are stripped and block export_ready
        b_text = research_mod.build_content_bundle(
            f"Summary uses {tok_gh}, {tok_apify}, {tok_aws}.\n<think>unclosed internal chain of thought",
            gate_result=ok_gate,
            visual_gate_fn=lambda _: {"passed": True, "slop_score": 0, "verdict": "PASS"},
        )
        self.assertFalse(b_text["export_ready"])
        for leak in (tok_gh, tok_apify, tok_aws, "unclosed internal"):
            self.assertNotIn(leak, b_text["source_text"])
            self.assertNotIn(leak, json.dumps(b_text, ensure_ascii=False))

        # 3. 3-paragraph post must NOT duplicate the final paragraph as both 'point' and 'closing' slide
        roles = [s["role"] for s in b_topic["visual_slides"]]
        self.assertEqual(roles, ["cover", "point", "closing"])
        headlines = [s["headline"] for s in b_topic["visual_slides"]]
        self.assertEqual(len(headlines), len(set(headlines)))

        # 4. generate_hook_angles & build_viral_research_brief accept bare string (not split into chars),
        # normalize dialect, tolerate non-dict persona, and redact secrets from queries/signals
        hooks = research_mod.generate_hook_angles(f"Chủ đề {tok_proj}", facts="12 đơn mỗi ngày", dialect="North ")
        self.assertEqual(hooks["dialect"], "north")
        self.assertIn("12 đơn mỗi ngày", hooks["angles"][1]["skeleton"])
        self.assertNotIn(tok_proj, json.dumps(hooks, ensure_ascii=False))

        brief = research_mod.build_viral_research_brief(
            f"Tối ưu {tok_gh}",
            market_signals=f"Phí tăng 3% kèm {tok_apify}",  # type: ignore[arg-type]
            dialect="unknown-dialect",
            persona="not-a-dict",  # type: ignore[arg-type]
        )
        self.assertEqual(brief["dialect"], "neutral")
        self.assertEqual(len(brief["market_research_gate"]["captured_signals"]), 1)
        self.assertNotIn(tok_gh, json.dumps(brief, ensure_ascii=False))
        self.assertNotIn(tok_apify, json.dumps(brief, ensure_ascii=False))


if __name__ == "__main__":
    unittest.main()
