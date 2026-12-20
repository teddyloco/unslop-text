#!/usr/bin/env python3
"""Regression tests cho toàn bộ 12 findings (3 P1 + 9 P2) từ review chéo ags-advisor trên feat/v7-viral-engine."""
from __future__ import annotations

import json
import os
import pathlib
import stat
import sys
import tempfile
import time
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import unslop_cli as cli  # noqa: E402
import unslop_core as core  # noqa: E402
import unslop_corpus as corpus  # noqa: E402
import unslop_mcp as mcp  # noqa: E402
import unslop_persona as persona  # noqa: E402
import unslop_research as research  # noqa: E402
import unslop_voice as voice  # noqa: E402


class TestUnslopReviewP1P2Fixes(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.home = pathlib.Path(self.tmp.name) / "unslop_home"
        self.home.mkdir(parents=True, exist_ok=True)
        self._old_home = os.environ.get("UNSLOP_HOME")
        os.environ["UNSLOP_HOME"] = str(self.home)

    def tearDown(self) -> None:
        if self._old_home is None:
            os.environ.pop("UNSLOP_HOME", None)
        else:
            os.environ["UNSLOP_HOME"] = self._old_home
        self.tmp.cleanup()

    # P1 #1: Re-ingestion preserves unrelated user files in corpus dir
    def test_p1_1_corpus_reingest_preserves_unrelated_files(self) -> None:
        cdir = self.home / "corpora" / "demo"
        cdir.mkdir(parents=True, exist_ok=True)
        src = cdir / "source.jsonl"
        sentinel = cdir / "notes.txt"
        sentinel.write_text("giữ nguyên tệp người dùng", encoding="utf-8")
        rows = [
            {"text": f"Bài viết mẫu số {i} kể chuyện sáng thứ hai mở tiệm lúc 6h30 ở quận 3, bán 42 ly cà phê.", "likes": 10 + i}
            for i in range(1, 7)
        ]
        src.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")

        res1 = corpus.ingest("demo", [str(src)])
        self.assertEqual(res1["doc_count"], 6)
        self.assertTrue(src.is_file(), "source.jsonl bên trong thư mục corpus phải được giữ lại")
        self.assertTrue(sentinel.is_file(), "tệp lạ của người dùng phải được giữ lại")
        self.assertEqual(sentinel.read_text(encoding="utf-8"), "giữ nguyên tệp người dùng")

        # Re-ingest một lần nữa từ chính file đó
        res2 = corpus.ingest("demo", [str(src)])
        self.assertEqual(res2["doc_count"], 6)
        self.assertTrue(src.is_file())
        self.assertTrue(sentinel.is_file())

    # P1 #2: Voice-pack storage rejects symlinks at voices root, label dir, and pack.json
    def test_p1_2_voice_pack_rejects_symlinks_and_preserves_external_perms(self) -> None:
        src = pathlib.Path(self.tmp.name) / "posts.jsonl"
        rows = [
            {"text": f"Sáng thứ hai lúc 7h mình mở quán bán {30 + i} đơn, lời 450k ở quận 1.", "likes": 20 + i}
            for i in range(1, 10)
        ]
        src.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")
        corpus.ingest("demo", [str(src)])

        ext_dir = pathlib.Path(self.tmp.name) / "external_dir"
        ext_dir.mkdir(mode=0o755)
        os.chmod(ext_dir, 0o755)
        ext_pack = ext_dir / "pack.json"
        ext_pack.write_text('{"sentinel": true}', encoding="utf-8")

        voices_root = self.home / "voices"
        voices_root.mkdir(parents=True, exist_ok=True)
        link_dir = voices_root / "demo"
        link_dir.symlink_to(ext_dir)

        with self.assertRaises(ValueError):
            voice.build_voice_pack("demo")
        with self.assertRaises(ValueError):
            voice.load_voice_pack("demo")

        self.assertEqual(stat.S_IMODE(ext_dir.stat().st_mode), 0o755)
        self.assertEqual(ext_pack.read_text(encoding="utf-8"), '{"sentinel": true}')

        # Also test symlinked pack.json inside real dir
        link_dir.unlink()
        real_vdir = voices_root / "demo"
        real_vdir.mkdir(parents=True, exist_ok=True)
        (real_vdir / "pack.json").symlink_to(ext_pack)
        with self.assertRaises(ValueError):
            voice.load_voice_pack("demo")
        with self.assertRaises(ValueError):
            voice.build_voice_pack("demo")
        self.assertEqual(ext_pack.read_text(encoding="utf-8"), '{"sentinel": true}')

    # P1 #3: Secret redaction handles tokens followed by hyphens and punctuation
    def test_p1_3_secret_redaction_with_hyphen_suffix(self) -> None:
        ghp_tok = "ghp_" + "A" * 36
        topic_with_secret = f"Kinh nghiệm cấu hình {ghp_tok}-backup và {ghp_tok}."
        clean_article = (
            "Sáng thứ hai lúc 7h15 ở quận 3, anh Hùng kiểm lại 12 đơn hàng còn tồn từ tối qua.\n\n"
            "Mỗi đơn lệch tầm 35.000đ tiền ship nên cuối tháng hụt hơn 2,4 triệu.\n\n"
            "Anh đổi lại mẫu ghi đơn trong 20 phút, tới thứ sáu không còn sót đơn nào."
        )
        gate_res = core.run_publish_gate(clean_article, genre="social")
        bundle = research.build_content_bundle(
            clean_article,
            topic=topic_with_secret,
            gate_result=gate_res,
            visual_gate_fn=lambda t: core.run_publish_gate(t, genre="visual_text"),
        )
        serialized = json.dumps(bundle, ensure_ascii=False)
        self.assertNotIn(ghp_tok, serialized)
        self.assertFalse(bundle["export_ready"])
        self.assertIn("[REDACTED_SECRET]-backup", bundle["topic"])

    # P2 #4: Gate JSON violations array matches normalized report.findings order
    def test_p2_4_gate_json_violations_equals_report_findings(self) -> None:
        text = " ".join(["— Một hai ba bốn năm —."] * 30)
        res = core.run_publish_gate(text, genre="social")
        payload = cli._gate_contract_payload(res)
        self.assertEqual(payload["violations"], payload["report"]["findings"])
        self.assertGreater(len(payload["violations"]), 0)

    # P2 #5: MCP recursively validates nested write_prompt.brief properties & required fields
    def test_p2_5_mcp_validates_nested_write_prompt_brief(self) -> None:
        bad_cases = [
            {"label": "demo", "format": "short", "brief": {"topic": 42}},
            {"label": "demo", "format": "short", "brief": {"topic": "OK", "facts": [True]}},
            {"label": "demo", "format": "short", "brief": {"topic": "OK", "length_words": 1.9}},
            {"label": "demo", "format": "short", "brief": {"facts": ["a"]}},  # missing topic
        ]
        for args in bad_cases:
            req = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "write_prompt", "arguments": args}}
            resp = mcp.handle_request(req)
            self.assertIn("error", resp, f"Expected -32602 for {args}")
            self.assertEqual(resp["error"]["code"], -32602)

    # P2 #6: G4 triad parsing runs in linear time on long whitespace runs
    def test_p2_6_g4_triad_linear_on_long_whitespace(self) -> None:
        sent = "Họ cần tối ưu quy trình," + (" " * 40000) + "giảm chi phí," + (" " * 40000) + "tăng doanh thu."
        t0 = time.monotonic()
        tri = core._extract_sentence_triad(sent)
        elapsed = time.monotonic() - t0
        self.assertIsNotNone(tri)
        self.assertLess(elapsed, 0.5)

    # P2 #7: Anchor density counts grouped monetary amounts as a single anchor
    def test_p2_7_anchor_density_grouped_money_single_count(self) -> None:
        ad1 = core.compute_anchor_density("Giá 1.250.000đ")
        self.assertEqual(ad1["anchor_count"], 1, f"Expected 1 anchor, got {ad1}")
        ad2 = core.compute_anchor_density("Chi phí 1,250,000 VND")
        self.assertEqual(ad2["anchor_count"], 1, f"Expected 1 anchor, got {ad2}")

        # 80-word article with only one grouped price should stay below 1.5/100 and trigger G4-NO-ANCHOR
        filler = " ".join(["việc quản lý cửa hàng cần nhìn kỹ quy trình vận hành mỗi ngày"] * 6)
        article = f"Giá gói bảo trì là 1.250.000đ cho toàn bộ phần mềm bán hàng. {filler}."
        rep = core.analyze_text(article, genre="social")
        self.assertEqual(rep["metrics"]["anchor_count"], 1)
        g4_ids = {f["rule_id"] for f in rep["findings"]}
        self.assertIn("G4_NO_ANCHOR", g4_ids)

    # P2 #8: G4 findings report accurate absolute line and column coordinates
    def test_p2_8_g4_finding_coordinates_accurate(self) -> None:
        text = "Hôm nay trời mưa. Vấn đề không phải thiếu vốn mà là thiếu người phụ."
        rep = core.analyze_text(text, genre="social")
        hits = [f for f in rep["findings"] if f["rule_id"] == "G4_NOT_X_BUT_Y"]
        self.assertEqual(len(hits), 1)
        expected_col = text.index("không phải") + 1
        self.assertEqual(hits[0]["line"], 1)
        self.assertEqual(hits[0]["col"], expected_col)

        # Multiline paragraph check
        ml_text = "Dòng đầu trời mưa nhẹ.\nSang dòng hai không phải thiếu vốn mà là thiếu người phụ."
        rep_ml = core.analyze_text(ml_text, genre="social")
        hits_ml = [f for f in rep_ml["findings"] if f["rule_id"] == "G4_NOT_X_BUT_Y"]
        self.assertEqual(len(hits_ml), 1)
        self.assertEqual(hits_ml[0]["line"], 2)
        self.assertEqual(hits_ml[0]["col"], ml_text.splitlines()[1].index("không phải") + 1)

    # P2 #9: Standalone verb 'mua' in personal story does not classify as sales
    def test_p2_9_voice_sales_classification_personal_story_vs_cta(self) -> None:
        self.assertEqual(voice.classify_format("Hôm qua mình mua ổ bánh mì rồi chạy về nhà."), "micro")
        self.assertEqual(voice.classify_format("Đặt mua ngay hôm nay để nhận ưu đãi freeship toàn quốc."), "sales")
        self.assertEqual(voice.classify_format("Bộ mẫu vận hành giá chỉ 199k cho chủ quán."), "sales")

    # P2 #10: RED1 skips negated disclaimers while catching affirmative claims
    def test_p2_10_red1_skips_negated_disclaimers_and_catches_claims(self) -> None:
        disclaimer = "Chúng tôi không cam kết hoàn vốn trong 7 ngày và không đảm bảo ra đơn ngay ngày đầu."
        rep_ok = core.analyze_text(disclaimer, genre="sales")
        red1_ok = [f for f in rep_ok["findings"] if f["rule_id"] == "RED1_UNVERIFIED_MONEY_CLAIM"]
        self.assertEqual(red1_ok, [], f"Disclaimer bị bắt oan RED1: {red1_ok}")

        claim1 = "Chúng tôi cam kết hoàn vốn trong 7 ngày cho mọi khách hàng."
        rep_bad1 = core.analyze_text(claim1, genre="sales")
        self.assertTrue(any(f["rule_id"] == "RED1_UNVERIFIED_MONEY_CLAIM" for f in rep_bad1["findings"]))

        claim2 = "Gói nhập hàng đảm bảo không lỗ dù bạn mới làm lần đầu."
        rep_bad2 = core.analyze_text(claim2, genre="sales")
        self.assertTrue(any(f["rule_id"] == "RED1_UNVERIFIED_MONEY_CLAIM" for f in rep_bad2["findings"]))

    # P2 #11: save_persona rejects symlinked personas dir without altering external permissions
    def test_p2_11_save_persona_rejects_symlinked_personas_dir(self) -> None:
        ext_dir = pathlib.Path(self.tmp.name) / "shared_personas"
        ext_dir.mkdir(mode=0o755)
        os.chmod(ext_dir, 0o755)
        (self.home / "personas").symlink_to(ext_dir)

        with self.assertRaises(ValueError):
            persona.save_persona({"slug": "demo", "display_name": "Demo"})
        self.assertEqual(stat.S_IMODE(ext_dir.stat().st_mode), 0o755)

    # P2 #12: Apify resultsLimit clamps 0 and -1 to 5 instead of jumping to 60
    def test_p2_12_apify_max_posts_clamping(self) -> None:
        seen_limits: list[int] = []

        class _FakeResp:
            def __enter__(self) -> "_FakeResp":
                return self

            def __exit__(self, *args: object) -> None:
                return None

            def read(self, _n: int = -1) -> bytes:
                return b"[]"

        def _fake_urlopen(req: object, timeout: int = 120) -> _FakeResp:
            body = json.loads(req.data.decode("utf-8"))  # type: ignore[attr-defined]
            seen_limits.append(body["resultsLimit"])
            return _FakeResp()

        with mock.patch("urllib.request.urlopen", side_effect=_fake_urlopen):
            for val, expected in [(-1, 5), (0, 5), (5, 5), (60, 60), (501, 500)]:
                seen_limits.clear()
                persona.fetch_public_apify_facebook("https://example.com/demo-page", apify_token="apify_tok_test_1234567890", max_posts=val)
                self.assertEqual(seen_limits, [expected], f"max_posts={val} expected {expected}, got {seen_limits}")


if __name__ == "__main__":
    unittest.main()
