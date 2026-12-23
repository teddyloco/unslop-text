"""Bộ kiểm thử E2E không mock cho unslop-text v7.2.1:
Voice Pack v2 User-DNA, Học đa nguồn 1 lệnh, Học từ sửa tay (Edit-Diff),
Voice Fidelity trong Judge/Pairwise/Rewrite Loop, Unicode NFC/NFD, bảo mật MCP --public-safe,
luật 2026 chống FP và kiểm chứng 12/12 bài mẫu chuẩn xịn.
"""
from __future__ import annotations

import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import unicodedata
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPTS_DIR = ROOT / "scripts"
CLI_SCRIPT = str(SCRIPTS_DIR / "unslop_cli.py")
MCP_SCRIPT = str(SCRIPTS_DIR / "unslop_mcp.py")

if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import unslop_core as core  # noqa: E402
import unslop_corpus as corpus_mod  # noqa: E402
import unslop_gen_eval as gen_eval_mod  # noqa: E402
import unslop_judge as judge_mod  # noqa: E402
import unslop_persona as persona_mod  # noqa: E402
import unslop_voice as voice_mod  # noqa: E402


AUTHOR_A_POSTS = [
    (
        "sáng nay 7h15 tui ngồi rà 14 đơn hàng cũ...\n\n"
        "anh em tin không, 3 đơn ghi trùng mã kho mà cả tuần không ai để ý (đúng kiểu mắt nhắm mắt mở luôn).\n\n"
        "nhớ hồi tháng 9 tui cũng bị y chang :)) bỏ 15 phút dọn sạch là trưa giao gọn hơ hà."
    ),
    (
        "hôm qua 21h30 tui kiểm lại bảng công ở xưởng Tân Bình...\n\n"
        "một cột nhập tay sai có 2 dòng mà lệch 480k tiền ca (cũng may soi kịp trước khi chuyển khoản).\n\n"
        "anh em làm kho nhỏ cứ chốt sổ lúc 17h30 cho nhẹ đầu :)) đỡ mất ngủ tối chủ nhật nha."
    ),
    (
        "trưa nay 12h20 tui ghé quán cơm tấm đầu hẻm...\n\n"
        "cô chủ bán 65 hộp chỉ trong 1 tiếng, bí quyết là gói sẵn nước mắm từ 10h sáng (khách ghé lấy 10 giây xong).\n\n"
        "nhìn quán nhỏ mà chạy còn mượt hơn mấy kho lớn nữa anh em à :)) làm gọn là thắng."
    ),
    (
        "chiều thứ sáu tui cắt 2 bước duyệt thừa ở kho...\n\n"
        "từ 45 phút xuống còn 11 phút cho 30 kiện hàng (mấy bạn đóng gói mừng ra mặt luôn).\n\n"
        "cứ tưởng phải mua máy quét mới, ai dè dọn bảng Excel là đủ rồi anh em :)) thử đi nha."
    ),
    (
        "tối qua tui lục sổ tồn kho quý 3...\n\n"
        "phát hiện 18 thùng giấy nằm góc ẩm suốt 9 ngày (lỗ nhẹ 1,4 triệu tiền đổi vỏ mới).\n\n"
        "anh em nhớ dán tem ngày nhập ngay lúc xe xuống hàng :)) chậm 1 phút đỡ đền tiền triệu."
    ),
    (
        "sáng thứ hai tui mở sổ quỹ lúc 8h05...\n\n"
        "tuần rồi thu đủ 42 đơn, chỉ rớt đúng 1 đơn khách hẹn dời sang thứ tư (báo trước nên shipper không chạy uổng).\n\n"
        "chốt giờ giao rõ ngay từ tin đầu là khỏe re anh em :)) đỡ cãi nhau cuối tuần nha."
    ),
]

AUTHOR_B_POSTS = [
    (
        "Tuần trước mình tổng kết 48 đơn hàng tồn ở kho quận 3 trong tháng 10.\n"
        "Ba nguyên nhân lặp lại nhiều nhất gồm:\n"
        "- Nhập sai mã sản phẩm ở khâu nhận đơn: chiếm 19 trường hợp.\n"
        "- Chưa tách cột đơn hoàn tiền khỏi doanh thu: lệch 2,6 triệu.\n"
        "- Giao trễ khung giờ khách hẹn: phát sinh 9 đơn hoàn.\n"
        "Các bạn áp dụng quy trình kiểm chéo lúc 17h00 sẽ giảm rõ tỷ lệ lệch sổ."
    ),
    (
        "Báo cáo kiểm kho quý 3 tại xưởng 15 nhân sự cho thấy thời gian đóng gói trung bình là 14 phút mỗi kiện.\n"
        "Sau khi bố trí lại kệ hàng theo 3 nhóm chính:\n"
        "- Nhóm bán chạy đặt sát bàn đóng hàng: rút ngắn 4 phút mỗi đơn.\n"
        "- Nhóm hàng dễ vỡ dùng sẵn hộp 20x15cm: giảm hư hỏng từ 6% xuống 1,2%.\n"
        "- Nhóm hoàn kho để riêng giá màu vàng: kiểm soát ngay trong ngày.\n"
        "Mình gửi bảng mẫu chi tiết để các bạn đối chiếu với kho hiện tại."
    ),
    (
        "Tháng 11 mình thử nghiệm đổi khung giờ gọi xác nhận đơn cho 120 khách tỉnh.\n"
        "Kết quả đo được trên 3 ca làm việc:\n"
        "- Ca sáng 8h30–10h00: tỷ lệ nghe máy đạt 74%.\n"
        "- Ca trưa 12h00–13h30: chỉ đạt 31% do khách nghỉ trưa.\n"
        "- Ca chiều 16h30–18h00: đạt 82% và xác nhận nhanh nhất.\n"
        "Các bạn nên chuyển toàn bộ lịch gọi xác nhận sang sáng và cuối chiều."
    ),
    (
        "Khi mở rộng từ 60 lên 150 đơn mỗi ngày, bảng tính cũ bắt đầu phát sinh lỗi nhập liệu.\n"
        "Mình chuẩn hóa lại 3 điểm cố định:\n"
        "- Khóa định dạng ngày tháng và mã vận đơn trên toàn bộ cột.\n"
        "- Phân quyền 2 người nhập và 1 người đối soát cuối ngày.\n"
        "- Lưu bản sao lưu tự động lúc 18h00 mỗi ngày làm việc.\n"
        "Nhờ đó cả tháng 12 chưa phát sinh thêm ca lệch công nợ nào."
    ),
    (
        "Hôm qua mình rà lại chi phí đóng gói của 90 đơn gửi đi miền Trung.\n"
        "Ba khoản cắt giảm được ngay mà vẫn giữ nguyên độ an toàn:\n"
        "- Đổi sang thùng đúng kích thước sản phẩm: tiết kiệm 2.100 đồng mỗi hộp.\n"
        "- Gom băng keo in sẵn theo lô 50 cuộn: giảm 14% đơn giá vật tư.\n"
        "- Bỏ phiếu in màu dư thừa bên trong kiện: giảm 18 giây thao tác.\n"
        "Các bạn rà lại định mức vật tư mỗi quý sẽ thấy khoản tiết kiệm rất rõ."
    ),
    (
        "Sáng thứ Tư mình họp với tổ vận hành về tốc độ xử lý đơn hỏa tốc nội thành.\n"
        "Ba quy tắc bắt buộc được chốt ngay trong buổi sáng:\n"
        "- Đơn vào trước 10h00 phải xuất kho chậm nhất 10h45.\n"
        "- Mọi thay đổi địa chỉ phải xác nhận lại bằng tin nhắn có giờ rõ ràng.\n"
        "- Cuối ca 17h30 kiểm đủ biên bản giao nhận của từng tài xế.\n"
        "Tỷ lệ giao đúng hẹn tuần này đạt 96% trên tổng 85 đơn."
    ),
]


def _run_mcp_session(
    messages: list[dict],
    *,
    extra_args: list[str] | None = None,
    env_overrides: dict[str, str] | None = None,
) -> list[dict]:
    raw_in = b"".join(
        json.dumps(m, ensure_ascii=False).encode("utf-8") + b"\n"
        for m in messages
    )
    env = dict(os.environ)
    if env_overrides:
        env.update(env_overrides)
    proc = subprocess.run(
        [sys.executable, MCP_SCRIPT, *(extra_args or [])],
        input=raw_in,
        capture_output=True,
        cwd=str(ROOT),
        env=env,
        timeout=30,
    )
    if proc.returncode != 0:
        raise AssertionError(f"MCP exit={proc.returncode}: {proc.stderr.decode('utf-8', 'replace')}")
    return [json.loads(line) for line in proc.stdout.decode("utf-8").splitlines() if line.strip()]


# Ba ô bắt buộc của phiếu trước khi viết (ngoài chủ đề, chi tiết thật, người đọc)
THOUGHT = {
    "reader_mind": "cuối ngày mệt, thấy bảng kho là muốn để mai",
    "own_view": "đếm mỗi ngày một ít thì khỏe hơn dồn cuối tuần",
    "insight": "chỗ lệch hay nằm ở món bán chạy nhất",
}


class TestV71UserDNAAndShowcase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp_dir = pathlib.Path(self._tmp.name)
        self._old_home = os.environ.get("UNSLOP_HOME")
        os.environ["UNSLOP_HOME"] = str(self.tmp_dir / "unslop_home")

    def tearDown(self) -> None:
        if self._old_home is None:
            os.environ.pop("UNSLOP_HOME", None)
        else:
            os.environ["UNSLOP_HOME"] = self._old_home
        self._tmp.cleanup()

    def _run_cli(self, args: list[str], *, stdin_text: str | None = None) -> subprocess.CompletedProcess:
        env = dict(os.environ)
        env["UNSLOP_HOME"] = os.environ["UNSLOP_HOME"]
        env["UNSLOP_NO_STAR_PROMPT"] = "1"
        return subprocess.run(
            [sys.executable, CLI_SCRIPT, *args],
            input=stdin_text,
            text=True,
            capture_output=True,
            cwd=str(ROOT),
            env=env,
            timeout=30,
        )

    # ------------------------------------------------------------------
    # 1. Unicode NFC vs NFD parity across core/voice/judge/gen_eval
    # ------------------------------------------------------------------
    def test_01_unicode_nfc_nfd_parity(self) -> None:
        nfc = (
            "Sáng nay 7h15 mình kiểm 18 thùng hàng ở quận 3, "
            "giảm từ 45 phút xuống còn 12 phút nha.\n\n"
            "Tối qua mình chốt đủ 42 đơn, tổng doanh thu 12,5 triệu đồng."
        )
        nfd = unicodedata.normalize("NFD", nfc)
        self.assertNotEqual(nfc, nfd)

        # classify_format
        self.assertEqual(voice_mod.classify_format(nfc), voice_mod.classify_format(nfd))

        # anchor_density
        ad_nfc = core.compute_anchor_density(nfc)
        ad_nfd = core.compute_anchor_density(nfd)
        self.assertEqual(ad_nfc["anchor_count"], ad_nfd["anchor_count"])
        self.assertEqual(ad_nfc["anchor_density"], ad_nfd["anchor_density"])

        # humanize_line_audit
        h_nfc = core.humanize_line_audit(nfc, genre="social")
        h_nfd = core.humanize_line_audit(nfd, genre="social")
        self.assertEqual(len(h_nfc["line_audit"]), len(h_nfd["line_audit"]))

        # judge_text
        j_nfc = judge_mod.judge_text(nfc, genre="social")
        j_nfd = judge_mod.judge_text(nfd, genre="social")
        self.assertEqual(j_nfc["slop_score"], j_nfd["slop_score"])
        self.assertEqual(j_nfc["judge_score"], j_nfd["judge_score"])
        self.assertEqual(j_nfc["grade"], j_nfd["grade"])

        # gen_eval required facts check
        facts = ["18 thùng", "45 phút", "12 phút", "12,5 triệu"]
        miss_nfc = gen_eval_mod._check_required_facts(nfc, facts)
        miss_nfd = gen_eval_mod._check_required_facts(nfd, facts)
        self.assertEqual(miss_nfc, [])
        self.assertEqual(miss_nfd, [])

        # log-odds bans NFC == NFD
        ai_docs = ["Trong kỷ nguyên số giải pháp toàn diện mở khóa tiềm năng."] * 4
        hu_docs = [nfc] * 4
        bans_nfc = voice_mod.compute_log_odds_bans(ai_docs, hu_docs)
        bans_nfd = voice_mod.compute_log_odds_bans(
            [unicodedata.normalize("NFD", s) for s in ai_docs],
            [unicodedata.normalize("NFD", s) for s in hu_docs],
        )
        self.assertEqual(bans_nfc, bans_nfd)

    # ------------------------------------------------------------------
    # 2. 1-command multi-source & folder ingest (voice-pack learn)
    # ------------------------------------------------------------------
    def test_02_multi_source_folder_ingest_and_security_guards(self) -> None:
        src_dir = self.tmp_dir / "mixed_posts"
        src_dir.mkdir()

        # .jsonl
        (src_dir / "a.jsonl").write_text(
            json.dumps({"text": AUTHOR_A_POSTS[0], "likes": 120, "comments": 15, "shares": 9}, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        # .json
        (src_dir / "b.json").write_text(
            json.dumps([{"text": AUTHOR_A_POSTS[1], "likes": 95, "shares": 4}], ensure_ascii=False),
            encoding="utf-8",
        )
        # .csv with UTF-8 BOM + multiline cell
        (src_dir / "c.csv").write_bytes(
            ("\ufefftext,likes,comments,shares\n\"" + AUTHOR_A_POSTS[2].replace("\"", "\"\"") + "\",88,12,7\n").encode("utf-8")
        )
        # .md with YAML frontmatter, code fence containing ---, Setext H2, table, and real --- split
        md_doc = (
            "---\n"
            "title: Nhật ký kho\n"
            "date: 2026-12-10\n"
            "---\n\n"
            "Ghi chú mã kho\n"
            "---\n\n"
            f"{AUTHOR_A_POSTS[3]}\n\n"
            "```yaml\n"
            "---\n"
            "key: 1\n"
            "---\n"
            "```\n\n"
            "| Cột | Giá trị |\n"
            "|---|---|\n"
            "| Đơn | 30 |\n\n"
            "---\n\n"
            f"{AUTHOR_A_POSTS[4]}\n"
        )
        (src_dir / "d.md").write_text(md_doc, encoding="utf-8")
        # .txt
        (src_dir / "e.txt").write_text(AUTHOR_A_POSTS[5], encoding="utf-8")
        # Hidden file must be ignored in folder walk
        (src_dir / ".DS_Store").write_bytes(b"\x00\x01\x02hidden")

        pack = voice_mod.learn_voice_pack_from_sources("mixed-author", [src_dir])
        self.assertEqual(pack["schema"], "unslop.voice_pack.v2")
        self.assertEqual(pack["ingest_summary"]["doc_count"], 6)
        self.assertEqual(pack["ingest_summary"]["files_read"], 5)
        self.assertIn("spacing_dna", pack)
        self.assertIn("typography_dna", pack)
        self.assertIn("signature_phrases", pack)
        self.assertIn("moves_by_format", pack)
        # Verify frontmatter YAML did not leak into any exemplar AND CSV multiline \n\n was preserved
        all_ex = "\n".join(ex["text"] for grp in pack["exemplars"].values() for ex in grp)
        self.assertNotIn("title: Nhật ký kho", all_ex)
        # Verify CSV multiline post retained its paragraph breaks (not collapsed into one line)
        csv_only = self.tmp_dir / "csv_only.csv"
        csv_only.write_bytes(
            ("\ufefftext,likes\n\"Dòng đầu 12 đơn.\n\nDòng sau 8 phút.\",50\n").encode("utf-8")
        )
        csv_pack = voice_mod.learn_voice_pack_from_sources("csv-multiline", [csv_only])
        csv_ex = csv_pack["exemplars"]["micro"][0]["text"]
        self.assertIn("Dòng đầu 12 đơn.\n\nDòng sau 8 phút.", csv_ex)
        self.assertEqual(csv_pack["spacing_dna"]["newline_style"], "double")

        # Binary .txt rejection
        bin_file = self.tmp_dir / "bad.txt"
        bin_file.write_bytes(b"hello\x00\x00binary")
        with self.assertRaises(ValueError):
            voice_mod.learn_voice_pack_from_sources("bin-test", [bin_file])

        # Corrupt JSONL line rejection
        bad_jsonl = self.tmp_dir / "bad.jsonl"
        bad_jsonl.write_text("{not valid json}\n", encoding="utf-8")
        with self.assertRaises(ValueError):
            voice_mod.learn_voice_pack_from_sources("bad-jsonl", [bad_jsonl])

        # Symlink inside folder rejected
        outside = self.tmp_dir / "outside_secret.txt"
        outside.write_text("Mật khẩu nội bộ không được đọc qua symlink.", encoding="utf-8")
        sym_dir = self.tmp_dir / "sym_folder"
        sym_dir.mkdir()
        (sym_dir / "link.txt").symlink_to(outside)
        with self.assertRaises(ValueError):
            voice_mod.learn_voice_pack_from_sources("sym-test", [sym_dir])

    # ------------------------------------------------------------------
    # 3. Spacing & Typography DNA + Multiline & Billion-VND PII Safety
    # ------------------------------------------------------------------
    def test_03_spacing_typography_dna_and_pii_safety(self) -> None:
        # PII safety: preserve billion-VND money & preserve newlines before digits, AND redact phone after comma
        raw_money = "Lỗ 20.000.000.000 VNĐ trong quý 3.\nTồn kho về 0\n12345678 là mã phiếu.\nLiên hệ,0912345678 hoặc mail a@b.co."
        sanitized, count = core.sanitize_for_learning(raw_money)
        self.assertIn("20.000.000.000", sanitized)
        self.assertIn("Tồn kho về 0\n12345678", sanitized)
        self.assertNotIn("0912345678", sanitized)
        self.assertNotIn("a@b.co", sanitized)
        self.assertGreaterEqual(count, 2)

        # Contrast Author A (airy, lowercase, ..., (...), :)), tui/anh em) vs Author B (bullets, :, mình/các bạn)
        dir_a = self.tmp_dir / "a_src"
        dir_b = self.tmp_dir / "b_src"
        dir_a.mkdir()
        dir_b.mkdir()
        for i, txt in enumerate(AUTHOR_A_POSTS):
            (dir_a / f"a{i}.txt").write_text(txt, encoding="utf-8")
        for i, txt in enumerate(AUTHOR_B_POSTS):
            (dir_b / f"b{i}.txt").write_text(txt, encoding="utf-8")

        pack_a = voice_mod.learn_voice_pack_from_sources("author-a", [dir_a])
        pack_b = voice_mod.learn_voice_pack_from_sources("author-b", [dir_b])

        # Author A uses blank lines (\n\n), lowercase starts, ..., (...), :))
        self.assertGreater(pack_a["spacing_dna"]["double_break_share"], pack_b["spacing_dna"]["double_break_share"])
        self.assertGreater(pack_a["typography_dna"]["habits"]["lowercase_line_start_rate"], 0.7)
        self.assertLess(pack_b["typography_dna"]["habits"]["lowercase_line_start_rate"], 0.1)
        self.assertGreater(pack_a["typography_dna"]["punctuation_per_100_words"]["..."], 0.5)
        self.assertEqual(pack_b["typography_dna"]["punctuation_per_100_words"]["..."], 0.0)
        self.assertGreater(pack_a["typography_dna"]["habits"]["laugh_rate"], 0.5)
        self.assertEqual(pack_b["typography_dna"]["habits"]["laugh_rate"], 0.0)
        # Author B uses bullet lists and colons heavily
        self.assertGreater(pack_b["spacing_dna"]["bullet_post_rate"], 0.7)
        self.assertEqual(pack_a["spacing_dna"]["bullet_post_rate"], 0.0)
        self.assertGreater(pack_b["typography_dna"]["punctuation_per_100_words"][":"], pack_a["typography_dna"]["punctuation_per_100_words"][":"])
        # Byte-for-byte determinism check on build_voice_pack
        p_path = voice_mod.voice_pack_path("author-a")
        voice_mod.build_voice_pack("author-a")
        b1 = p_path.read_bytes()
        voice_mod.build_voice_pack("author-a")
        b2 = p_path.read_bytes()
        self.assertEqual(b1, b2)

    # ------------------------------------------------------------------
    # 4. Edit-Diff / Contrastive Learning + Preservation Across Rebuild
    # ------------------------------------------------------------------
    def test_04_edit_diff_learning_and_rebuild_preservation(self) -> None:
        src = self.tmp_dir / "ed_src"
        src.mkdir()
        for i, txt in enumerate(AUTHOR_A_POSTS):
            (src / f"p{i}.txt").write_text(txt, encoding="utf-8")
        voice_mod.learn_voice_pack_from_sources("editor-v", [src])

        ai_draft = (
            "Chào bạn hàng thân mến — dưới đây là giải pháp tối ưu hóa toàn diện cho 20 đơn hôm nay!\n"
            "- Bước 1: rà mã kho tại https://secret.example.com/key?token=sk-proj-1234567890abcdef123456\n"
            "- Bước 2: gọi 0912345678 chốt đơn cùng anh trai.\n"
            "Thực sự mà nói thì bạn nên triển khai ngay để tối ưu hóa toàn diện quy trình."
        )
        user_final = (
            "sáng nay tui rà 35 đơn ở kho quận 3...\n\n"
            "bỏ đúng 2 bước nhập tay thừa là anh em giao gọn trong 15 phút luôn (không phải gọi hỏi từng đơn nữa).\n\n"
            "chốt sổ lúc 17h30 cho nhẹ đầu nha."
        )

        # Learn twice so recurring deletions qualify for edit_bans
        voice_mod.learn_edit_into_voice_pack("editor-v", ai_draft, user_final)
        mem = voice_mod.learn_edit_into_voice_pack(
            "editor-v",
            ai_draft.replace("20 đơn", "24 đơn"),
            user_final.replace("35 đơn", "38 đơn"),
        )
        pack = voice_mod.load_voice_pack("editor-v")
        em = pack["edit_memory"]
        self.assertGreaterEqual(em["edit_count"], 2)
        self.assertGreaterEqual(len(em["contrastive_pairs"]), 1)

        # PII & secrets must NOT appear anywhere in pack
        raw_pack = json.dumps(pack, ensure_ascii=False)
        self.assertNotIn("sk-proj-1234567890abcdef123456", raw_pack)
        self.assertNotIn("0912345678", raw_pack)
        self.assertNotIn("secret.example.com", raw_pack)

        # Numeric facts (20 đơn / 24 đơn) must NOT be learned as edit_bans
        ban_phrases = {b["phrase"] if isinstance(b, dict) else b for b in em["edit_bans"]}
        for bp in ban_phrases:
            self.assertFalse(any(ch.isdigit() for ch in bp), msg=f"Numeric phrase learned as ban: {bp}")

        # Must distinguish bullet removal vs em-dash removal
        sd = em["spacing_deltas"]
        pd = em["punctuation_deltas"]
        self.assertEqual(sd.get("bullet_action"), "strip_bullets")
        self.assertIn("em_dash", pd.get("suppressed", []))

        # Pronoun shifts must NOT falsely match 'bạn hàng' or 'anh trai'
        ps = em.get("pronoun_shifts", [])
        for entry in ps:
            s_entry = json.dumps(entry, ensure_ascii=False)
            self.assertNotIn("bạn hàng", s_entry)
            self.assertNotIn("anh trai", s_entry)

        # Rebuild preserves edit_memory by default
        rebuilt = voice_mod.build_voice_pack("editor-v", preserve_edits=True)
        self.assertEqual(rebuilt["edit_memory"]["edit_count"], em["edit_count"])

        # build_write_prompt injects spacing directives + contrastive pairs
        prompt = voice_mod.build_write_prompt(
            {"topic": "Rà mã kho 30 đơn", "facts": ["30 đơn rà hết 15 phút", "có 2 mã dán nhầm kệ"], "audience": "chủ kho", "goal": "chia sẻ", "length_words": 90, **THOUGHT},
            "editor-v",
            "short",
        )
        self.assertIn("spacing", prompt.lower())
        self.assertTrue("TRƯỚC" in prompt or "NHÁP AI" in prompt or "ĐỐI CHIẾU" in prompt or "SỬA TAY" in prompt)

        # Reset clears edit_memory
        reset_pack = voice_mod.build_voice_pack("editor-v", preserve_edits=False)
        self.assertEqual(reset_pack["edit_memory"]["edit_count"], 0)

    # ------------------------------------------------------------------
    # 5. Frozen Voice Pack v1 backward compatibility
    # ------------------------------------------------------------------
    def test_05_frozen_v1_voice_pack_backward_compatibility(self) -> None:
        v1_pack = {
            "schema": "unslop.voice_pack.v1",
            "label": "legacy-v1",
            "source_docs": 12,
            "exemplars": {
                "micro": [{"text": "Hôm nay kho giao xong 18 đơn trước 16h nha.", "word_count": 10, "engagement": None}],
                "short": [
                    {
                        "text": "Sáng nay 8h10 mình kiểm 22 thùng hàng ở Tân Bình.\n\nCắt 2 cột trùng trên bảng Excel nên rút từ 40 phút xuống còn 14 phút nha.",
                        "word_count": 29,
                        "engagement": 120.5,
                    }
                ],
                "long": [],
                "sales": [],
            },
            "moves": {
                "openers": {"story_1st": 0.6, "number": 0.4},
                "pronouns": {"mình": 0.7, "anh em": 0.3},
                "particles_per_100_sentences": {"nha": 35.0, "đó": 10.0},
                "code_mix_ratio": 0.03,
                "emoji_per_100_words": 0.0,
                "median_words_per_sentence": 15.0,
                "median_sentences_per_paragraph": 2.0,
                "one_sentence_paragraph_share": 0.4,
                "cta_samples": [],
                "bullets": [
                    "Mở bài bằng số liệu hoặc trải nghiệm ngôi thứ nhất.",
                    "Xưng mình và gọi anh em.",
                    "Giữ 0 emoji.",
                    "Câu dài khoảng 15 từ.",
                    "Đoạn ngắn 1–2 câu.",
                    "Kết gọn không hỏi mồi.",
                ],
            },
            "learned_bans": ["trong kỷ nguyên số", {"phrase": "giải pháp toàn diện", "z": 3.2}],
        }
        p = voice_mod.voice_pack_path("legacy-v1")
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(v1_pack, ensure_ascii=False, indent=2), encoding="utf-8")

        loaded = voice_mod.load_voice_pack("legacy-v1")
        self.assertEqual(loaded["schema"], "unslop.voice_pack.v1")
        summary = voice_mod.format_voice_pack_summary(loaded)
        self.assertIn("legacy-v1", summary)

        draft = "Sáng thứ Hai 8h15 mình rà 25 đơn ở kho quận 3.\n\nBỏ 1 bước nhập tay là rút từ 35 phút xuống còn 12 phút nha."
        wp = voice_mod.build_write_prompt({"topic": "Kiểm kho", "facts": ["25 đơn kiểm hết 12 phút", "bỏ 1 bước nhập tay"], "audience": "chủ kho", **THOUGHT}, "legacy-v1", "short")
        self.assertIn("legacy-v1", wp)
        rep_d = core.analyze_text(draft, genre="social")
        rp = core.build_rewrite_prompt(draft, rep_d, voice_pack=loaded)
        self.assertIsInstance(rp, str)
        self.assertTrue(len(rp) > 50)

        vf = voice_mod.score_voice_fidelity(draft, loaded, fmt="short")
        self.assertGreaterEqual(vf["fidelity_score"], 0.0)
        self.assertLessEqual(vf["fidelity_score"], 100.0)

        jr = judge_mod.judge_text(draft, genre="social", voice_pack=loaded)
        self.assertIsNotNone(jr["voice_fidelity"])
        self.assertTrue(jr["passed"])

    # ------------------------------------------------------------------
    # 6. Cross-Author Swap Invariance + Edit-Ban & Copy-Guard Enforcement
    # ------------------------------------------------------------------
    def test_06_cross_author_voice_fidelity_swap_and_guards(self) -> None:
        dir_a = self.tmp_dir / "swap_a"
        dir_b = self.tmp_dir / "swap_b"
        dir_a.mkdir()
        dir_b.mkdir()
        for i, txt in enumerate(AUTHOR_A_POSTS):
            (dir_a / f"a{i}.txt").write_text(txt, encoding="utf-8")
        for i, txt in enumerate(AUTHOR_B_POSTS):
            (dir_b / f"b{i}.txt").write_text(txt, encoding="utf-8")

        pack_a = voice_mod.learn_voice_pack_from_sources("swap-a", [dir_a])
        pack_b = voice_mod.learn_voice_pack_from_sources("swap-b", [dir_b])

        # Same exact facts (16 đơn, 28 phút -> 9 phút, kho quận 7), authored cleanly in Style A vs Style B
        draft_a = (
            "sáng nay 8h10 tui rà 16 đơn giao nội thành ở kho quận 7...\n\n"
            "bỏ đúng 2 bước nhập tay là rút từ 28 phút xuống còn 9 phút (nhẹ hều luôn anh em à).\n\n"
            "chốt sổ sớm lúc 17h30 cho khỏe :)) khỏi ôm máy tới khuya nha."
        )
        draft_b = (
            "Sáng nay 8h10 mình kiểm tra 16 đơn giao nội thành tại kho quận 7.\n"
            "Ba thay đổi cụ thể giúp rút thời gian xử lý từ 28 phút xuống còn 9 phút:\n"
            "- Gộp cột mã vận đơn vào chung một bảng lọc duy nhất.\n"
            "- Tách riêng nhóm đơn hoàn trước giờ chốt sổ 17h30.\n"
            "- Kiểm chéo biên bản giao nhận ngay lúc tài xế rời kho.\n"
            "Các bạn áp dụng đúng 3 bước này sẽ giảm hẳn tình trạng lệch số cuối ngày."
        )

        # Both drafts must be clean Slop=0
        self.assertEqual(core.analyze_text(draft_a, genre="social")["slop_score"], 0)
        self.assertEqual(core.analyze_text(draft_b, genre="social")["slop_score"], 0)

        # Under Pack A: draft_a MUST beat draft_b symmetrically (A vs B and B vs A)
        p_a1 = judge_mod.blind_pairwise_judge(draft_a, draft_b, genre="social", voice_pack=pack_a)
        p_a2 = judge_mod.blind_pairwise_judge(draft_b, draft_a, genre="social", voice_pack=pack_a)
        self.assertEqual(p_a1["winner"], "A", msg=f"Under Pack A expected A>B, got {p_a1['winner']}: {p_a1['decision_reason']}")
        self.assertEqual(p_a2["winner"], "B", msg=f"Under Pack A swapped expected B>A, got {p_a2['winner']}")
        self.assertTrue(p_a1["position_consistent"])

        # Under Pack B: draft_b MUST flip to beat draft_a symmetrically
        p_b1 = judge_mod.blind_pairwise_judge(draft_a, draft_b, genre="social", voice_pack=pack_b)
        p_b2 = judge_mod.blind_pairwise_judge(draft_b, draft_a, genre="social", voice_pack=pack_b)
        self.assertEqual(p_b1["winner"], "B", msg=f"Under Pack B expected B>A, got {p_b1['winner']}: {p_b1['decision_reason']}")
        self.assertEqual(p_b2["winner"], "A", msg=f"Under Pack B swapped expected A>B, got {p_b2['winner']}")
        self.assertTrue(p_b1["position_consistent"])

        # Copy-risk guard: verbatim exemplar copy triggers copy_guard.flagged + fails judge PASS
        copied = AUTHOR_A_POSTS[0]
        jr_copy = judge_mod.judge_text(copied, genre="social", voice_pack=pack_a)
        self.assertTrue(jr_copy["voice_fidelity"]["copy_guard"]["flagged"])
        self.assertFalse(jr_copy["passed"])
        self.assertTrue(any(item["priority"] == "P0" for item in jr_copy["surgical_rewrite_plan"]))

        # Edit-ban violation: inject an explicit edit_ban and verify score drops & judge fails PASS
        pack_ban = json.loads(json.dumps(pack_a))
        pack_ban["edit_memory"]["edit_bans"] = [{"phrase": "về cơ bản", "count": 3}]
        draft_banned = draft_a + "\n\nvề cơ bản là vậy thôi."
        jr_ban = judge_mod.judge_text(draft_banned, genre="social", voice_pack=pack_ban)
        self.assertIn("về cơ bản", jr_ban["voice_fidelity"]["edit_ban_hits"])
        self.assertFalse(jr_ban["passed"])
        self.assertTrue(any(item["priority"] == "P0" for item in jr_ban["surgical_rewrite_plan"]))

    # ------------------------------------------------------------------
    # 7. --public-safe P1 security regressions in MCP
    # ------------------------------------------------------------------
    def test_07_mcp_public_safe_p1_security_regressions(self) -> None:
        # Prepare a real persona + corpus + voice pack + private edit replacement in temp UNSLOP_HOME
        src = self.tmp_dir / "sec_src"
        src.mkdir()
        for i, txt in enumerate(AUTHOR_A_POSTS):
            (src / f"s{i}.txt").write_text(txt, encoding="utf-8")
        voice_mod.learn_voice_pack_from_sources("pub-voice", [src])
        voice_mod.learn_edit_into_voice_pack(
            "pub-voice",
            "Sáng nay mình chốt 12 đơn với cụm bí mật cũ tại kho.",
            "Sáng nay tui chốt 12 đơn với cụm nội bộ mật tại kho.",
        )

        # Create a persona file
        persona_path = self.tmp_dir / "secret_persona.json"
        p_data = persona_mod.normalize_persona({"name": "BiMat", "slug": "secret-p", "protect_list": ["bí mật nội bộ"]})
        persona_path.write_text(json.dumps(p_data, ensure_ascii=False), encoding="utf-8")
        persona_mod.save_persona(p_data)

        env_pub = {
            "UNSLOP_HOME": os.environ["UNSLOP_HOME"],
            "UNSLOP_PUBLIC_CORPORA": "pub-voice",
            "UNSLOP_PUBLIC_EXEMPLARS": "",
            "UNSLOP_PUBLIC_PERSONAS": "",
        }
        calls = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            # P1 #1: unslop_corpus_list with persona_slug blocked when UNSLOP_PUBLIC_PERSONAS is empty
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "unslop_corpus_list", "arguments": {"persona_slug": "secret-p"}}},
            # P1 #2: unslop_lint with raw file path persona_slug rejected
            {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "unslop_lint", "arguments": {"text": "Hôm nay 8h mình giao 12 đơn.", "persona_slug": str(persona_path)}}},
            # P1 #2b: unslop_lint with non-allowlisted persona_slug fails closed
            {"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "unslop_lint", "arguments": {"text": "Hôm nay 8h mình giao 12 đơn.", "persona_slug": "secret-p"}}},
            # voice_pack_learn_edit hidden & blocked in --public-safe (using exact schema params!)
            {"jsonrpc": "2.0", "id": 6, "method": "tools/call", "params": {"name": "voice_pack_learn_edit", "arguments": {"label": "pub-voice", "before_text": "Nháp cũ 12 đơn.", "after_text": "Nháp mới 12 đơn."}}},
            # P0 #1/#2: unslop_voice_fidelity with verbatim exemplar + private replacement MUST NOT leak oracle or private edit phrases
            {"jsonrpc": "2.0", "id": 7, "method": "tools/call", "params": {"name": "unslop_voice_fidelity", "arguments": {"label": "pub-voice", "text": AUTHOR_A_POSTS[0] + " cụm bí mật cũ"}}},
            # P0 #2: unslop_judge with voice_label + include_rewrite_prompt=True must NOT leak exemplars OR edit_replacements
            {"jsonrpc": "2.0", "id": 8, "method": "tools/call", "params": {"name": "unslop_judge", "arguments": {"text": "Trong kỷ nguyên số giải pháp toàn diện này dùng cụm bí mật cũ.", "genre": "social", "voice_label": "pub-voice", "include_rewrite_prompt": True}}},
            # P0 #1: unslop_rewrite_loop in --public-safe must NOT leak voice_copy_flagged
            {"jsonrpc": "2.0", "id": 9, "method": "tools/call", "params": {"name": "unslop_rewrite_loop", "arguments": {"drafts": [AUTHOR_A_POSTS[0]], "genre": "social", "voice_label": "pub-voice"}}},
        ]
        resps = _run_mcp_session(calls, extra_args=["--public-safe"], env_overrides=env_pub)
        by_id = {r["id"]: r for r in resps}

        tool_names = {t["name"] for t in by_id[2]["result"]["tools"]}
        self.assertEqual(len(tool_names), 33)
        self.assertNotIn("voice_pack_learn_edit", tool_names)
        self.assertIn("unslop_voice_fidelity", tool_names)

        self.assertTrue(by_id[3]["result"]["isError"], msg="unslop_corpus_list leaked persona_slug in --public-safe")
        self.assertTrue(by_id[4]["result"]["isError"], msg="Raw .json persona path accepted in --public-safe")
        self.assertTrue(by_id[5]["result"]["isError"], msg="Unlisted persona slug accepted in --public-safe")
        self.assertTrue(by_id[6]["result"]["isError"], msg="voice_pack_learn_edit not blocked in --public-safe")
        self.assertIn("public-safe", by_id[6]["result"]["content"][0]["text"].lower())

        self.assertFalse(by_id[7]["result"]["isError"], msg=str(by_id[7]))
        vf_txt = by_id[7]["result"]["content"][0]["text"]
        vf_payload = json.loads(vf_txt)
        self.assertNotIn("copy_guard", vf_payload)
        self.assertNotIn("copy_flagged", vf_payload)
        self.assertNotIn("trùng cụm từ nguyên văn", vf_txt)
        self.assertNotIn("cụm nội bộ mật", vf_txt)
        self.assertNotIn("quán cơm tấm đầu hẻm", vf_txt)

        self.assertFalse(by_id[8]["result"]["isError"], msg=str(by_id[8]))
        jg_txt = by_id[8]["result"]["content"][0]["text"]
        self.assertNotIn("quán cơm tấm đầu hẻm", jg_txt)
        self.assertNotIn("xưởng Tân Bình", jg_txt)
        self.assertNotIn("cụm nội bộ mật", jg_txt)
        self.assertNotIn("copy_flagged", jg_txt)
        self.assertNotIn(str(self.tmp_dir), jg_txt)

        self.assertFalse(by_id[9]["result"]["isError"], msg=str(by_id[9]))
        rl_txt = by_id[9]["result"]["content"][0]["text"]
        self.assertNotIn("voice_copy_flagged", rl_txt)
        self.assertNotIn("REJECT_COPY_RISK", rl_txt)

    # ------------------------------------------------------------------
    # 8. 12/12 Gold Showcase Articles Verification (references/bai-viet-chuan-xin.md)
    # ------------------------------------------------------------------
    def test_08_gold_showcase_12_articles_all_grade_s_zero_slop(self) -> None:
        doc = (ROOT / "references" / "bai-viet-chuan-xin.md").read_text(encoding="utf-8")
        parts = re.split(r"\n## Mẫu (\d+) — ", doc)
        self.assertEqual((len(parts) - 1) // 2, 12, msg="Phải có đúng 12 mẫu bài chuẩn xịn")

        checked = 0
        for i in range(1, len(parts), 2):
            num = int(parts[i])
            block = parts[i + 1]
            title = block.splitlines()[0]
            code_blocks = re.findall(r"```text\n(.*?)\n```", block, re.DOTALL)
            self.assertGreaterEqual(len(code_blocks), 1, msg=f"Mẫu {num} thiếu khối text")

            if num == 11:
                self.assertEqual(len(code_blocks), 2, msg="Mẫu 11 phải có 2 lớp (Chữ ảnh + Caption)")
                specs = [("visual_text", "AR-10", code_blocks[0]), ("social", "AR-06", code_blocks[1])]
            else:
                m_g = re.search(r"`(micro_social|visual_text|social|sales|script|english|general|technical|academic|gov_formal)`", title)
                self.assertIsNotNone(m_g, msg=f"Mẫu {num} thiếu thẻ genre trong tiêu đề: {title}")
                m_ar = re.search(r"\b(AR-\d+)\b", title)
                specs = [(m_g.group(1), m_ar.group(1) if m_ar else None, code_blocks[0])]

            for genre, arch, body in specs:
                checked += 1
                res = judge_mod.judge_text(body.strip(), genre=genre, target_archetype=arch)
                gate = core.run_publish_gate(body.strip(), genre=genre, target_archetype=arch)
                self.assertEqual(res["slop_score"], 0, msg=f"Mẫu {num} ({genre}/{arch}) SlopScore != 0: {res['violations']}")
                self.assertEqual(res["grade"], "S", msg=f"Mẫu {num} ({genre}/{arch}) không đạt Grade S: {res['judge_score']}")
                self.assertTrue(res["passed"], msg=f"Mẫu {num} trượt judge")
                self.assertTrue(gate["passed"], msg=f"Mẫu {num} trượt Publish Gate: {gate['gates']}")
                self.assertEqual(res["hard_errors"], 0)
                self.assertEqual(len(res["gen5_flags"]), 0, msg=f"Mẫu {num} dính Gen-5: {res['gen5_flags']}")

        self.assertEqual(checked, 13)

    # ------------------------------------------------------------------
    # 9. 2026 rules + curly apostrophe + technical EN_SLOP_WORDS anti-FP
    # ------------------------------------------------------------------
    def test_09_new_2026_rules_curly_apostrophe_and_tech_anti_fp(self) -> None:
        # Curly apostrophe Unicode ’ (\u2019)
        en_curly = "In today\u2019s fast-paced world, let\u2019s dive in. Here\u2019s the kicker: clarity matters. And that\u2019s okay."
        rep_en = core.analyze_text(en_curly, genre="english")
        hit_en = {f["rule_id"] for f in rep_en["findings"]}
        self.assertTrue({"EN_SLOP_PHRASES", "EN_SIGNPOST_ANNOUNCE", "EN_REASSURANCE_KICKER"}.issubset(hit_en), msg=str(hit_en))

        # Technical code / paths must NOT false-positive on EN_SLOP_WORDS or IMG_SLASH_FRAME
        tech_clean = (
            "Sáng nay lúc 9h15 đội backend sửa lỗi treo `mutex.unlock()` trên cụm Keycloak realm prod.\n\n"
            "Mình thêm test cho đường dẫn /healthcheck/ và chạy lại bộ test harness mất 14 giây, 0 lỗi."
        )
        rep_tech = core.analyze_text(tech_clean, genre="technical")
        hit_tech = {f["rule_id"] for f in rep_tech["findings"]}
        self.assertNotIn("EN_SLOP_WORDS", hit_tech)
        self.assertNotIn("IMG_SLASH_FRAME", hit_tech)
        self.assertEqual(rep_tech["slop_score"], 0)

        # 3 new 2026 rules fire accurately
        r1 = core.analyze_text("Sáng nay rà 12 đơn ở kho.\n\nKết quả thì sao?\n\nLệch 350 nghìn.", genre="social")
        self.assertIn("G4_STAGED_SELF_QA_PIVOT_2026", {f["rule_id"] for f in r1["findings"]})

        r2 = core.analyze_text("Sáng nay chốt 18 đơn đúng giờ.\n\nVấn đề cốt lõi ở đây là: làm gọn đỡ mệt.", genre="social")
        self.assertIn("G4_META_THESIS_COLON_2026", {f["rule_id"] for f in r2["findings"]})

        r3 = core.analyze_text("Cắt 3 cột thừa giảm kiểm kho từ 4 tiếng xuống 18 phút.\n\nLưu ngay bài này lại kẻo trôi mất nhé!", genre="social")
        self.assertIn("A8_SAVE_BOOKMARK_BAIT_2026", {f["rule_id"] for f in r3["findings"]})

    # ------------------------------------------------------------------
    # 10. Full CLI Showcase Pipeline E2E
    # ------------------------------------------------------------------
    def test_10_cli_e2e_learn_edit_prompt_fidelity_judge_pairwise(self) -> None:
        src = self.tmp_dir / "cli_src"
        src.mkdir()
        for i, txt in enumerate(AUTHOR_A_POSTS):
            (src / f"p{i}.txt").write_text(txt, encoding="utf-8")

        # 1. voice-pack learn
        r_learn = self._run_cli(["voice-pack", "learn", "cli-author", str(src), "--json"])
        self.assertEqual(r_learn.returncode, 0, msg=r_learn.stderr)
        d_learn = json.loads(r_learn.stdout)
        self.assertEqual(d_learn["schema"], "unslop.voice_pack.v2")

        # 2. voice-pack learn-edit
        f_before = self.tmp_dir / "ai_before.txt"
        f_after = self.tmp_dir / "user_after.txt"
        f_before.write_text("Trong kỷ nguyên số — giải pháp toàn diện này giúp tối ưu 10 đơn hàng!", encoding="utf-8")
        f_after.write_text("sáng nay 8h tui chốt 10 đơn hàng gọn trong 12 phút...\n\nkhỏe re anh em :))", encoding="utf-8")
        r_edit = self._run_cli(["voice-pack", "learn-edit", "cli-author", "--before", str(f_before), "--after", str(f_after), "--json"])
        self.assertEqual(r_edit.returncode, 0, msg=r_edit.stderr)
        self.assertEqual(json.loads(r_edit.stdout)["edit_count"], 1)

        # 3. write-prompt
        brief = self.tmp_dir / "brief.json"
        brief.write_text(json.dumps({"topic": "Chốt sổ kho 17h30", "facts": ["18 đơn chốt sổ hết 12 phút", "ổ khóa kho mới thay"], "audience": "chủ kho", **THOUGHT}, ensure_ascii=False), encoding="utf-8")
        r_wp = self._run_cli(["write-prompt", "--brief", str(brief), "--voice", "cli-author", "--format", "short"])
        self.assertEqual(r_wp.returncode, 0, msg=r_wp.stderr)
        self.assertIn("spacing", r_wp.stdout.lower())

        # 4. voice-pack fidelity
        f_good = self.tmp_dir / "draft_good.txt"
        f_good.write_text(
            "sáng nay 8h10 tui rà 16 đơn ở kho quận 7...\n\n"
            "bỏ 2 bước nhập tay là rút từ 28 phút xuống còn 9 phút (nhẹ hều anh em).\n\n"
            "chốt sổ 17h30 cho khỏe :)) khỏi thức khuya nha.",
            encoding="utf-8",
        )
        r_fid = self._run_cli(["voice-pack", "fidelity", str(f_good), "--voice", "cli-author", "--format", "short", "--json"])
        self.assertEqual(r_fid.returncode, 0, msg=r_fid.stderr)
        d_fid = json.loads(r_fid.stdout)
        self.assertGreaterEqual(d_fid["fidelity_score"], 75.0)
        self.assertTrue(d_fid["passed"])

        # 5. judge --voice
        r_judge = self._run_cli(["judge", str(f_good), "--genre", "social", "--voice", "cli-author", "--json"])
        self.assertEqual(r_judge.returncode, 0, msg=r_judge.stderr)
        d_judge = json.loads(r_judge.stdout)
        self.assertTrue(d_judge["passed"])
        self.assertIsNotNone(d_judge["voice_fidelity"])

        # 6. judge --voice + --voice-pack conflict must fail cleanly with rc=2
        r_conf = self._run_cli(["judge", str(f_good), "--voice", "cli-author", "--voice-pack", str(brief)])
        self.assertEqual(r_conf.returncode, 2)

        # 7. pairwise --voice --before-after
        r_pw = self._run_cli(["pairwise", str(f_before), str(f_good), "--genre", "social", "--voice", "cli-author", "--json"])
        self.assertEqual(r_pw.returncode, 0, msg=r_pw.stderr)
        d_pw = json.loads(r_pw.stdout)
        self.assertEqual(d_pw["winner"], "B")
        self.assertTrue(d_pw["position_consistent"])

        # 8. pairwise - - guard must fail cleanly with rc=2
        r_stdin2 = self._run_cli(["pairwise", "-", "-"], stdin_text="hello")
        self.assertEqual(r_stdin2.returncode, 2)

    # ------------------------------------------------------------------
    # 11. Independent Review P1/P2 Hardening Regressions
    # ------------------------------------------------------------------
    def test_11_review_hardening_regressions(self) -> None:
        src = self.tmp_dir / "h_src"
        src.mkdir()
        for i, txt in enumerate(AUTHOR_A_POSTS):
            (src / f"p{i}.txt").write_text(txt, encoding="utf-8")
        voice_mod.learn_voice_pack_from_sources("hard-v", [src])

        # P2 #2: Duplicate edit submission must be idempotent noop (no edit_count inflation)
        b_txt = "Trong kỷ nguyên số giải pháp toàn diện này xử lý 10 đơn."
        a_txt = "sáng nay tui xử lý 10 đơn gọn hơ :v"
        e1 = voice_mod.learn_edit_into_voice_pack("hard-v", b_txt, a_txt)
        e2 = voice_mod.learn_edit_into_voice_pack("hard-v", b_txt, a_txt)
        self.assertTrue(e1["changed"])
        self.assertFalse(e2["changed"])
        self.assertTrue(e2["noop"])
        self.assertEqual(e2.get("reason"), "duplicate_edit")
        self.assertEqual(e2["edit_count"], e1["edit_count"])

        # P2 #5: :v emoticon counted as laugh, NOT as colon ':'
        v_src = self.tmp_dir / "v_emo.txt"
        v_src.write_text("sáng nay tui chốt 14 đơn gọn hơ :v tối rảnh đi uống trà đá :V", encoding="utf-8")
        v_pack = voice_mod.learn_voice_pack_from_sources("emo-v", [v_src])
        self.assertEqual(v_pack["typography_dna"]["punctuation_per_100_words"][":"], 0.0)
        self.assertEqual(v_pack["typography_dna"]["habits"]["laugh_rate"], 1.0)

        # P1 #3: Corrupt existing pack.json raises ValueError on preserve_edits=True (no silent wipe)
        vp_file = voice_mod.voice_pack_path("hard-v")
        orig_bytes = vp_file.read_bytes()
        vp_file.write_text('{"schema": "unslop.voice_pack.v99"}', encoding="utf-8")
        with self.assertRaises(ValueError):
            voice_mod.build_voice_pack("hard-v", preserve_edits=True)
        vp_file.write_bytes(orig_bytes)

        # P2 #3: --ai-samples symlink rejected
        ai_real = self.tmp_dir / "ai_real.jsonl"
        ai_real.write_text('{"text": "Trong kỷ nguyên số giải pháp toàn diện."}\n', encoding="utf-8")
        ai_sym = self.tmp_dir / "ai_sym.jsonl"
        ai_sym.symlink_to(ai_real)
        with self.assertRaises(ValueError):
            voice_mod.build_voice_pack("hard-v", ai_samples_path=ai_sym)

        # P1 #5: Oversized CSV field (>512KB) fails with exit 2 + JSON error envelope (no traceback)
        big_csv = self.tmp_dir / "big.csv"
        big_csv.write_text('text\n"' + ("a" * 520_000) + '"\n', encoding="utf-8")
        r_big = self._run_cli(["voice-pack", "learn", "big-csv", str(big_csv), "--json"])
        self.assertEqual(r_big.returncode, 2, msg=r_big.stderr)
        err_env = json.loads(r_big.stdout)
        self.assertFalse(err_env["ok"])
        self.assertNotIn("Traceback", r_big.stderr)

        # P1 #6: CLI rejects FIFO cleanly with exit 2 (does NOT hang)
        fifo_path = self.tmp_dir / "pipe.txt"
        os.mkfifo(fifo_path)
        r_fifo = self._run_cli(["voice-pack", "fidelity", str(fifo_path), "--voice", "hard-v", "--json"])
        self.assertEqual(r_fifo.returncode, 2, msg=r_fifo.stderr)
        self.assertEqual(json.loads(r_fifo.stdout)["error"]["code"], "invalid_path")

        # P1 #4: Rollback corpus if writing voice pack fails (e.g. symlink at pack.json)
        old_corpus_profile = (corpus_mod._corpus_dir("hard-v") / "profile.json").read_bytes()
        new_src = self.tmp_dir / "new_only.txt"
        new_src.write_text("Bài mới hoàn toàn 99 đơn giao trong 5 phút ở Đà Nẵng.", encoding="utf-8")
        vp_saved = vp_file.read_bytes()
        vp_file.unlink()
        vp_file.symlink_to(ai_real)
        try:
            with self.assertRaises(ValueError):
                voice_mod.learn_voice_pack_from_sources("hard-v", [new_src], preserve_edits=False)
        finally:
            vp_file.unlink(missing_ok=True)
            vp_file.write_bytes(vp_saved)
        self.assertEqual((corpus_mod._corpus_dir("hard-v") / "profile.json").read_bytes(), old_corpus_profile)

        # P2 #4: Continuity of s_sig across 199 -> 200 words (no 32-point cliff)
        pack_sig = json.loads(json.dumps(voice_mod.load_voice_pack("hard-v")))
        pack_sig["signature_phrases"] = {
            "catchphrases": [{"phrase": "anh em"}, {"phrase": "nhẹ đầu"}, {"phrase": "gọn hơ"}],
            "transitions": [], "closers": [], "openers": [],
        }
        base_tokens = ["kho", "hàng", "chốt", "sổ", "đơn", "giao"]
        t199 = "sáng nay 8h tui báo anh em chốt 12 đơn cho nhẹ đầu và gọn hơ " + " ".join(base_tokens[i % 6] for i in range(183)) + "."
        t200 = t199[:-1] + " thêm."
        s199 = voice_mod.score_voice_fidelity(t199, pack_sig)["axes"]["voice_signature_fit"]["score"]
        s200 = voice_mod.score_voice_fidelity(t200, pack_sig)["axes"]["voice_signature_fit"]["score"]
        self.assertLess(abs(s200 - s199), 2.0, msg=f"Cliff detected across 199->200 words: {s199} vs {s200}")

        # P2 #1: Rewrite loop prefers non-edit-ban round over edit-ban round when both fail passed
        pack_ban = json.loads(json.dumps(voice_mod.load_voice_pack("hard-v")))
        pack_ban["edit_memory"]["edit_bans"] = [{"phrase": "về cơ bản", "count": 3, "confidence": "high"}]
        d1_ban = "Sáng nay 8h mình rà 12 đơn hàng.\n\nVề cơ bản thì làm vậy là ổn."
        d2_clean = "Sáng nay 8h mình rà 12 đơn hàng.\n\nLàm gọn hai bước là xong."
        loop_res = judge_mod.evaluate_rewrite_loop([d1_ban, d2_clean], genre="social", voice_pack=pack_ban)
        self.assertEqual(loop_res["best_round"], 2)

        # Pronoun pair ('tui – bạn', 'thầy – các bạn'), section_divider_rate ('...'), and reaction_count
        vp_pair_src = self.tmp_dir / "pair_div.json"
        vp_pair_src.write_text(json.dumps([
            {
                "text": "Hôm nay thầy chia sẻ với các bạn 3 nguyên tắc kiểm kho 18 thùng.\n\n...\n\nCác bạn nhớ chốt sổ 17h30 cho gọn nhé.",
                "reaction_count": 850,
                "comment_count": 40,
                "share_count": 120,
            },
            {
                "text": "Thầy dặn các bạn kiểm kỹ 12 mã hàng trước khi đóng thùng.\n\n...\n\nLàm gọn vậy các bạn đỡ sai hẳn.",
                "reaction_count": 620,
                "comment_count": 20,
                "share_count": 80,
            },
        ], ensure_ascii=False), encoding="utf-8")
        p_mentor = voice_mod.learn_voice_pack_from_sources("mentor-pair", [vp_pair_src])
        self.assertEqual(p_mentor["moves"]["pronoun_pair"]["pair_label"], "thầy – các bạn")
        self.assertGreater(p_mentor["spacing_dna"]["section_divider_rate"], 0.9)
        self.assertEqual(p_mentor["spacing_dna"]["preferred_section_divider"], "...")
        # Verify reaction_count was parsed as engagement (> 0)
        ex_list = [e for grp in p_mentor["exemplars"].values() for e in grp]
        self.assertGreater(ex_list[0]["engagement"], 500.0)

        # English corpus must NOT trigger VN pronouns ('em', 'ta') or VN particles ('ha', 'hen')
        en_src = self.tmp_dir / "en_creator.jsonl"
        en_posts = [
            {"text": "I built a $120k solo business in 14 months. Tell 'em ta-da at the café, drop the résumé cliché, and move on, because you only need 3 repeatable systems that compound every morning, ha."},
            {"text": "If you want leverage, I suggest writing 500 words before 8am. Give 'em proof instead of noise, and you will never chase cold clients again."},
            {"text": "I stopped booking 18 calls a week. You can ship one sharp essay on Saturday and let 'em read your best thinking while you sleep."},
        ]
        en_src.write_text("\n".join(json.dumps(x) for x in en_posts), encoding="utf-8")
        p_en = voice_mod.learn_voice_pack_from_sources("en-creator", [en_src])
        self.assertEqual(p_en["moves"]["language"], "en")
        self.assertEqual(p_en["moves"]["pronoun_pair"]["pair_label"], "I – you")
        self.assertEqual(sum(p_en["moves"]["pronoun_shares"].values()), 0.0)
        self.assertEqual(sum(p_en["moves"]["particles_per_100_sentences"].values()), 0.0)
        self.assertGreater(p_en["moves"]["en_pronoun_shares"]["I"], 0.2)
        self.assertGreater(p_en["moves"]["en_pronoun_shares"]["you"], 0.2)
        # EN fidelity should work cleanly for both EN drafts and VN localized drafts without false VN pronoun clash
        fid_en = voice_mod.score_voice_fidelity(
            "I cut 9 meetings this week.\n\nYou get 12 focused hours back when you protect your morning block.",
            p_en,
        )
        self.assertGreaterEqual(fid_en["axes"]["voice_signature_fit"]["score"], 80.0)

        # Carbon P1-1: French loanwords (tête-à-tête, café, résumé) in EN must stay 'en'; short VN stays 'vi'
        self.assertFalse(voice_mod._is_vi_text("We had a quick tête-à-tête at the café to rewrite our résumé."))
        self.assertTrue(voice_mod._is_vi_text("Mai anh qua kho xem 12 lô."))
        self.assertTrue(voice_mod._is_vi_text("Em chốt 5 ca sáng nay."))
        self.assertTrue(voice_mod._is_vi_text("Sang nay tui ra 14 don hang o kho quan 3 nha anh em."))
        # EN draft with café/résumé using 'we' on 'I – you' pack must still catch pronoun shift
        fid_en_we = voice_mod.score_voice_fidelity(
            "We sat in a café to rewrite our résumé.\n\nWe cut 9 meetings and we shipped two tools.",
            p_en,
        )
        self.assertLess(fid_en_we["axes"]["voice_signature_fit"]["score"], 80.0)

        # Carbon P1-2: Cross-language EN pack -> VN draft must not penalize VN particles or code-mix;
        # Legacy v1 pack missing new pronoun keys must still catch pronoun clash
        fid_cross = voice_mod.score_voice_fidelity(
            "Mình cắt 9 cuộc họp trong tuần này nha.\n\nBạn lấy lại được 12 tiếng tập trung mỗi sáng luôn.",
            p_en,
        )
        self.assertGreaterEqual(fid_cross["axes"]["voice_signature_fit"]["score"], 85.0)
        legacy_v1_pack = json.loads(json.dumps(voice_mod.load_voice_pack("hard-v")))
        legacy_v1_pack["moves"]["pronoun_shares"] = {"mình": 0.6, "bạn": 0.4, "tôi": 0.0}
        legacy_v1_pack["moves"].pop("language", None)
        fid_legacy = voice_mod.score_voice_fidelity(
            "Tụi tui dặn các bác kiểm kho 14 đơn.\n\nCác bác nhớ chốt sổ sớm giúp tụi tui.",
            legacy_v1_pack,
        )
        self.assertLess(fid_legacy["axes"]["voice_signature_fit"]["score"], 75.0)

        # Carbon P1-3: Roman numeral 'Part I', 'Chapter I', 'I.' must not be counted as pronoun 'I'
        roman_txt = "Part I: Why we quit meetings.\nChapter I covers how we scaled.\nI. First principle: you own your calendar."
        self.assertEqual(voice_mod._count_en_self_i(roman_txt), 0)
        self.assertEqual(voice_mod._count_en_self_i("'I built this' and I\u2019ve shipped it."), 2)

        # Carbon P1-4: match_archetype must ignore '...' section dividers (same as SEP_LINE_RE)
        ar_base = (
            "Sáng thứ Hai mình mở bảng chi phí tháng trước ra soi từng dòng, thấy ba khoản chạy quảng cáo đốt gần hai mươi triệu mà đơn trả về vẫn đếm trên đầu ngón tay.\n\n"
            "Mình không đổ thêm ngân sách nữa mà ngồi đọc lại đúng mười lăm đoạn chat khách rời đi ở bước báo giá để tìm chỗ nghẽn thật sự nằm đâu.\n\n"
            "Chỉ cần viết lại đúng hai câu giải thích phí giao hàng và thời gian bảo hành, tỷ lệ chốt trong tuần này nhích lên hẳn mà không tốn thêm đồng quảng cáo nào."
        )
        ar_div = ar_base.replace("\n\nMình không", "\n\n...\n\nMình không")
        m_base = core.match_archetype(ar_base, target_id="AR-14", include_custom_tells=False)
        m_div = core.match_archetype(ar_div, target_id="AR-14", include_custom_tells=False)
        self.assertEqual(m_base["selected"]["fit_score"], m_div["selected"]["fit_score"])

        # Carbon P1-01: RED3_SECRET_LEAK & PII_SECRET_RE catch sk-proj-, sk-ant-, AKIA, xoxb-, github_pat_
        for tok in (
            "sk-proj-1234567890abcdef1234567890",
            "sk-ant-api03-1234567890abcdef1234567890",
            "AKIAIOSFODNN7EXAMPLE",
            "xoxb-123456789012-123456789012-abcdefgh",
            "github_pat_11ABCDEF0123456789_abcdefghijklmnopqrstuv",
        ):
            rep_sec = core.analyze_text(f"Cấu hình token {tok} ở đây.", genre="technical", include_custom_tells=False)
            self.assertIn("RED3_SECRET_LEAK", [f["rule_id"] for f in rep_sec["findings"]], msg=f"Missed {tok}")
            san, cnt = core.sanitize_for_learning(f"Token {tok} test.")
            self.assertGreaterEqual(cnt, 1, msg=f"Not redacted {tok}")
            self.assertNotIn(tok, san)

        # Carbon P2-2 & P2-3: CSV thousands engagement & occupational noun exclusions
        self.assertEqual(core._extract_engagement({"reaction_count": "1,200", "comments": "10", "shares": "5"}), 1240.0)
        mv_occ = voice_mod._measure_moves([{"text": "Thầy giáo dạy toán, thầy thuốc kê đơn, cô giáo chấm bài, anh shipper giao hàng cho chị khách.", "word_count": 19}])
        self.assertEqual(sum(mv_occ["pronoun_shares"].values()), 0.0)


if __name__ == "__main__":
    unittest.main()
