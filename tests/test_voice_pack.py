"""Kiểm thử Voice Pack learner & exemplar-grounded write prompt (dữ liệu tổng hợp tự viết)."""
from __future__ import annotations

import json
import os
import pathlib
import random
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
import unslop_voice as voice  # noqa: E402

CLI = str(ROOT / "scripts" / "unslop_cli.py")


def _write_jsonl(path: pathlib.Path, rows: list[dict]) -> pathlib.Path:
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    return path


def _make_short_post(seed_word: str) -> str:
    return (
        f"Sáng nay tui kiểm lại lô {seed_word} vừa nhập về kho từ hôm qua. "
        "Mỗi thùng đều có phiếu dán rõ ngày đóng gói và số lượng từng mẫu. "
        "Lần trước ghi tay vội nên sót hai thùng nhỏ ở góc kệ, tới chiều phải lôi hết ra đếm lại mất hơn nửa tiếng.\n\n"
        "Từ tuần này tui chụp thêm một tấm hình kệ hàng trước khi khóa cửa. "
        "Làm vậy tốn chưa tới hai phút mà hôm sau mở sổ ra đối chiếu rất gọn, khỏi phải đoán mò gì nữa nha."
    )


def _make_long_post() -> str:
    para1 = (
        "Thứ hai tuần rồi tui thử ghi lại toàn bộ thời gian xử lý một buổi đóng gói từ lúc in phiếu đến khi bàn giao cho xe nhận hàng. "
        "Trước giờ cứ tưởng khâu chậm nhất là lúc quấn băng keo, nhưng bấm giờ xong mới thấy gần một nửa thời gian trôi qua ở việc đi tìm lại đúng hộp bìa và kiểm xem đơn nào có ghi chú đổi màu. "
        "Kệ hộp để sát cửa sau, còn bàn cân lại kê gần cửa trước nên mỗi đơn phải đi qua đi lại hai vòng."
    )
    para2 = (
        "Tới thứ ba tui kéo kệ hộp sang ngay cạnh bàn cân, chia ba ngăn theo cỡ nhỏ, vừa và lớn, rồi dán giấy ghi chú màu vàng cho những đơn có yêu cầu riêng. "
        "Khâu in phiếu cũng gộp thành hai đợt cố định lúc chín giờ sáng và hai giờ chiều thay vì có đơn nào in lẻ đơn đó. "
        "Nhờ không bị cắt ngang liên tục, cả buổi sáng đóng xong nhanh hơn hẳn mà bàn làm việc cũng đỡ bày bừa."
    )
    para3 = (
        "Hết năm ngày đo lại, thời gian trung bình cho một đợt hai mươi gói giảm từ bảy mươi phút xuống còn bốn mươi hai phút. "
        "Chẳng cần đổi phần mềm hay sắm thêm máy móc gì phức tạp, chỉ dọn lại vị trí đồ đạc cho thuận tay là khác liền. "
        "Ai đang tự đóng hàng ở nhà thử bấm giờ một buổi coi sao nha."
    )
    return "\n\n".join([para1, para2, para3])


# Ba ô bắt buộc của phiếu trước khi viết (ngoài chủ đề, chi tiết thật, người đọc)
THOUGHT = {
    "reader_mind": "đếm hàng cuối ngày là ngán, chỉ muốn về cho lẹ",
    "own_view": "đếm mỗi ngày một ít thì khỏe hơn dồn cuối tuần",
    "insight": "chỗ lệch hay nằm ở món bán chạy nhất",
}


class TestVoicePack(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = pathlib.Path(self._tmp.name)
        self._old_home = os.environ.get("UNSLOP_HOME")
        self.home = self.tmp / "unslop-home"
        os.environ["UNSLOP_HOME"] = str(self.home)

    def tearDown(self) -> None:
        if self._old_home is None:
            os.environ.pop("UNSLOP_HOME", None)
        else:
            os.environ["UNSLOP_HOME"] = self._old_home
        self._tmp.cleanup()

    def test_missing_corpus_and_pack_errors(self) -> None:
        with self.assertRaises(FileNotFoundError) as ctx_build:
            voice.build_voice_pack("chua-nap")
        self.assertIn("ingest", str(ctx_build.exception))

        with self.assertRaises(FileNotFoundError) as ctx_prompt:
            voice.build_write_prompt(
                {"topic": "Gọn kho cuối tuần", "facts": ["kho còn 14 thùng chưa dán mã", "cuộn tem hết từ thứ năm"], "audience": "chủ shop nhỏ", **THOUGHT},
                "chua-nap", "short",
            )
        self.assertIn("voice-pack build", str(ctx_prompt.exception))

        with self.assertRaises(ValueError):
            voice.build_voice_pack("../bad")

    def test_bucket_assignment_pii_scrubbing_and_permissions(self) -> None:
        rows = [
            {
                "text": "Chiều nay trời mát, tui pha ấm trà ngồi ghi sổ nha. Xem thêm https://example.org/demo",
                "likes": 12,
            },
            {
                "text": "Liên hệ demo@example.org hoặc 0901234567 gặp @demo_acc, sổ tay 199k inbox đặt hàng nha.",
                "likes": 45,
                "shares": 3,
            },
            {
                "text": "Khóa ghi chép tối thứ năm, học phí 450.000đ, đăng ký sớm giúp mình nhé.",
                "likes": 20,
            },
            {
                "text": "Áo khoác vải thô mới về giá 320.000 VND, ai cần mua thì nhắn sớm.",
                "likes": 15,
            },
            {
                "text": _make_short_post("sổ tay"),
                "likes": 80,
            },
            {
                "text": _make_long_post(),
                "likes": 120,
            },
        ]
        src = _write_jsonl(self.tmp / "buckets.jsonl", rows)
        corpus.ingest("demo-b", [src])

        pack = voice.build_voice_pack("demo-b", per_format=4)
        self.assertEqual(pack["schema"], voice.VOICE_PACK_SCHEMA)
        self.assertEqual(pack["format_counts"], {"micro": 1, "short": 1, "long": 1, "sales": 3})
        self.assertEqual({k: len(v) for k, v in pack["exemplars"].items()}, {"micro": 1, "short": 1, "long": 1, "sales": 3})

        # Short post with 199k/inbox went into sales, not micro
        self.assertTrue(all("199k" not in ex["text"] for ex in pack["exemplars"]["micro"]))
        self.assertTrue(any("199k" in ex["text"] for ex in pack["exemplars"]["sales"]))

        # Stored fields and engagement calculation (45 + 4*3 = 57)
        sales_top = pack["exemplars"]["sales"][0]
        self.assertEqual(set(sales_top.keys()), {"text", "word_count", "engagement"})
        self.assertEqual(sales_top["engagement"], 57.0)
        self.assertGreater(sales_top["word_count"], 0)

        # PII scrubbed everywhere in saved pack.json
        pack_path = self.home / "voices" / "demo-b" / "pack.json"
        self.assertTrue(pack_path.is_file())
        self.assertFalse(pack_path.with_name("pack.json.tmp").exists())
        self.assertEqual(stat.S_IMODE(pack_path.parent.stat().st_mode), 0o700)
        self.assertEqual(stat.S_IMODE(pack_path.stat().st_mode), 0o600)
        raw_pack = pack_path.read_text(encoding="utf-8")
        for leaked in ("example.org", "0901234567", "@demo_acc"):
            self.assertNotIn(leaked, raw_pack)
        self.assertGreaterEqual(pack["pii_redacted"], 4)

    def test_mmr_diversity_prefers_distinct_over_near_duplicate(self) -> None:
        doc_a = "Sáng nay tui ra quán cà phê đầu hẻm ngồi gõ báo cáo tuần rất gọn."
        doc_a_near = "Sáng nay tui ra quán cà phê đầu hẻm ngồi gõ báo cáo tuần rất nhanh."
        doc_b = "Tối qua mưa lớn nên kệ sách ngoài hiên bị tạt ướt mất ba cuốn bìa cứng."
        rows = [
            {"text": doc_a, "likes": 100},
            {"text": doc_a_near, "likes": 95},
            {"text": doc_b, "likes": 60},
        ]
        corpus.ingest("mmr", [_write_jsonl(self.tmp / "mmr.jsonl", rows)])
        pack = voice.build_voice_pack("mmr", per_format=2)
        picked = [ex["text"] for ex in pack["exemplars"]["micro"]]
        self.assertEqual(picked, [doc_a, doc_b])

        # Without engagement, MMR also selects diverse items
        rows_zero = [{"text": doc_a}, {"text": doc_a_near}, {"text": doc_b}]
        corpus.ingest("mmr0", [_write_jsonl(self.tmp / "mmr0.jsonl", rows_zero)])
        pack0 = voice.build_voice_pack("mmr0", per_format=2)
        picked0 = set(ex["text"] for ex in pack0["exemplars"]["micro"])
        self.assertIn(doc_b, picked0)
        self.assertEqual(len(picked0 & {doc_a, doc_a_near}), 1)

    def test_moves_measurements_and_bullets(self) -> None:
        rows = [
            # question opener; 1 para of 1 sentence; pronouns: bạn; particle: nha; 1 emoji
            {"text": "Chiều nay bạn có ghé quán đọc sách với tụi nhỏ không nha? 🔥"},
            # number_first opener; 1 para of 2 sentences; pronouns: các bạn; english: workflow, feedback
            {"text": "3 bước làm workflow gọn hơn. Các bạn cứ gửi feedback thẳng nha."},
            # first_person_story opener; 2 paras of 1 sentence each; pronouns: mình; particle: nhé
            {"text": "Sáng nay mình đi chợ sớm chọn cam tươi.\n\nVề tới nhà vắt hai ly mát rượi nhé."},
            # quote opener; 1 para of 1 sentence; pronouns: anh chị; particle: á
            {"text": '"Ghi rõ ngày giao giúp bếp" là câu anh chị hay nhắc á.'},
            # bold_claim opener; 1 para of 1 sentence; pronouns: tui; english: dashboard; 1 emoji
            {"text": "Bảng dashboard gọn giúp tui đỡ rối đầu hẳn. ✅"},
        ]
        corpus.ingest("mv", [_write_jsonl(self.tmp / "mv.jsonl", rows)])
        pack = voice.build_voice_pack("mv")
        mv = pack["moves"]

        # Exact 1/5 for each of the 5 opener types
        self.assertEqual(
            mv["opener_types"],
            {"question": 0.2, "number_first": 0.2, "first_person_story": 0.2, "quote": 0.2, "bold_claim": 0.2},
        )
        # 5 pronoun matches total: bạn, các bạn, mình, anh chị, tui (no double counting "bạn"/"anh"/"chị")
        self.assertEqual(mv["pronoun_shares"]["bạn"], 0.2)
        self.assertEqual(mv["pronoun_shares"]["các bạn"], 0.2)
        self.assertEqual(mv["pronoun_shares"]["mình"], 0.2)
        self.assertEqual(mv["pronoun_shares"]["anh chị"], 0.2)
        self.assertEqual(mv["pronoun_shares"]["tui"], 0.2)
        self.assertEqual(mv["pronoun_shares"]["anh"], 0.0)
        self.assertEqual(mv["pronoun_shares"]["chị"], 0.0)

        # 7 sentences total: 2 end with 'nha', 1 'nhé', 1 'á'
        self.assertAlmostEqual(mv["particles_per_100_sentences"]["nha"], round(200.0 / 7.0, 2))
        self.assertAlmostEqual(mv["particles_per_100_sentences"]["nhé"], round(100.0 / 7.0, 2))
        self.assertAlmostEqual(mv["particles_per_100_sentences"]["á"], round(100.0 / 7.0, 2))
        self.assertEqual(list(mv["particles_per_100_sentences"].keys())[0], "nha")

        # 6 paragraphs total: [1, 2, 1, 1, 1, 1] -> median 1.0, 1-sent share 5/6
        self.assertEqual(mv["median_paragraph_sentences"], 1.0)
        self.assertAlmostEqual(mv["one_sentence_paragraph_share"], round(5.0 / 6.0, 4))
        self.assertGreater(mv["median_sentence_words"], 0.0)
        self.assertGreater(mv["english_code_mix_rate"], 0.0)
        self.assertGreater(mv["emoji_per_100_words"], 0.0)
        self.assertTrue(mv["cta_style_examples"])
        self.assertTrue(mv["cta_style_examples"][0].endswith("?"))
        self.assertTrue(6 <= len(mv["bullets"]) <= 10)

        # Pure Vietnamese text has 0.0 English code-mix rate
        corpus.ingest("vn", [_write_jsonl(self.tmp / "vn.jsonl", [{"text": "Anh em trong nhà ăn cơm tối rồi đi ngủ sớm nha."}])])
        self.assertEqual(voice.build_voice_pack("vn")["moves"]["english_code_mix_rate"], 0.0)

    def test_log_odds_picks_ai_only_phrase_and_fallback_rules(self) -> None:
        human_rows = [
            {"text": f"Ngày {i} tui dọn kệ gỗ, phơi áo ngoài sân, pha trà nóng và ghi sổ chi tiêu gọn gàng."}
            for i in range(1, 31)
        ]
        ai_rows = [
            {"text": f"Mẫu {i} nhấn mạnh chìa khóa vàng và bước nhảy vọt trong quy trình vận hành."}
            for i in range(1, 31)
        ]
        corpus.ingest("lo", [_write_jsonl(self.tmp / "hu.jsonl", human_rows)])
        ai_file = _write_jsonl(self.tmp / "ai.jsonl", ai_rows)

        # With AI samples: Monroe log-odds
        pack_ai = voice.build_voice_pack("lo", ai_samples_path=ai_file)
        self.assertEqual(pack_ai["learned_bans_source"], "log_odds")
        bans = pack_ai["learned_bans"]
        self.assertTrue(0 < len(bans) <= voice.MAX_LEARNED_BANS)
        self.assertTrue(all(b["z"] > voice.LOG_ODDS_MIN_Z for b in bans))
        self.assertTrue(all(b["ai_count"] >= voice.LOG_ODDS_MIN_COUNT for b in bans))
        self.assertEqual([b["z"] for b in bans], sorted((b["z"] for b in bans), reverse=True))
        phrases = {b["phrase"] for b in bans}
        self.assertIn("chìa khóa vàng", phrases)
        self.assertIn("bước nhảy vọt", phrases)
        # Never picks stopword-only n-grams or human-only words
        for ph in phrases:
            self.assertFalse(all(tok in voice.STOPWORDS for tok in ph.split()), msg=f"stopword-only: {ph}")
        self.assertNotIn("kệ gỗ", phrases)

        # Without AI samples: fallback to rules.json lexical bans
        pack_fb = voice.build_voice_pack("lo")
        self.assertEqual(pack_fb["learned_bans_source"], "rules_fallback")
        fb_bans = pack_fb["learned_bans"]
        self.assertTrue(0 < len(fb_bans) <= voice.MAX_LEARNED_BANS)
        self.assertTrue(all(b["source"] == "rules_fallback" and b["z"] is None for b in fb_bans))
        self.assertIn("trong kỷ nguyên số", {b["phrase"] for b in fb_bans})

    def test_write_prompt_contents_bm25_fallback_and_determinism(self) -> None:
        rows = [
            {"text": _make_short_post("sổ tay"), "likes": 30},
            {"text": _make_short_post("cà phê rang"), "likes": 10},
            {"text": "Hôm nay trời mát nên tui mở cửa sổ làm việc sớm nha.", "likes": 50},
            {"text": "Túi vải nhỏ 150k, inbox tui giữ màu nha.", "likes": 40},
            *[
                {"text": f"Buổi sáng ngày {i} tui quét sân, tưới chậu cây và ghi chú lịch giao hàng."}
                for i in range(1, 21)
            ],
        ]
        corpus.ingest("wp", [_write_jsonl(self.tmp / "wp.jsonl", rows)])
        ai_rows = [
            {"text": f"Đoạn {i} luôn nhắc cụm tối ưu hóa và chìa khóa vàng."}
            for i in range(30)
        ]
        ai_file = _write_jsonl(self.tmp / "wp_ai.jsonl", ai_rows)

        p1 = voice.build_voice_pack("wp", ai_samples_path=ai_file, per_format=4)
        bytes1 = (self.home / "voices" / "wp" / "pack.json").read_bytes()
        p2 = voice.build_voice_pack("wp", ai_samples_path=ai_file, per_format=4)
        bytes2 = (self.home / "voices" / "wp" / "pack.json").read_bytes()
        self.assertEqual(p1, p2)
        self.assertEqual(bytes1, bytes2)

        # Shuffled input produces identical content
        rng = random.Random(42)
        shuffled = list(rows)
        rng.shuffle(shuffled)
        corpus.ingest("wp-shuf", [_write_jsonl(self.tmp / "wp_shuf.jsonl", shuffled)])
        p_shuf = voice.build_voice_pack("wp-shuf", ai_samples_path=ai_file, per_format=4)
        self.assertEqual(p1["exemplars"], p_shuf["exemplars"])
        self.assertEqual(p1["moves"], p_shuf["moves"])
        self.assertEqual(p1["learned_bans"], p_shuf["learned_bans"])

        brief = {
            "topic": "Kiểm kho cà phê rang đầu tuần",
            "facts": ["18 túi cà phê rang mới về sáng thứ hai", "thiếu 2 nhãn dán ngày rang"],
            "audience": "chủ quán nhỏ tự quản kho",
            "goal": "chia sẻ mẹo đếm nhanh tránh sót hàng",
            "cta": "hỏi xem mọi người hay kiểm kho vào thứ mấy",
            "length_words": 100,
            **THOUGHT,
        }
        prompt = voice.build_write_prompt(brief, "wp", "short", k=1)
        self.assertEqual(prompt, voice.build_write_prompt(brief, "wp", "short", k=1))
        self.assertIn("không bịa thêm số liệu/tên/giá", prompt)
        for fact in brief["facts"]:
            self.assertIn(fact, prompt)
        self.assertIn("BÀI THẬT MẪU — học giọng, nhịp, cách mở, KHÔNG chép câu", prompt)
        # BM25 picks cà phê rang exemplar over sổ tay for k=1
        self.assertIn("lô cà phê rang", prompt)
        self.assertNotIn("lô sổ tay", prompt)
        self.assertIn("không dùng", prompt)
        self.assertIn("tối ưu hóa", prompt)
        for bullet in p1["moves"]["bullets"]:
            self.assertIn(bullet, prompt)
        for rule_frag in (
            "có một điều/chuyện ... hơn ...:",
            "không phải X mà là Y",
            "Với [ngành]...",
            "Chỉ trả về bài viết hoàn chỉnh cuối cùng",
        ):
            self.assertIn(rule_frag, prompt)

        # Empty 'long' bucket falls back to available buckets in the pack
        prompt_long = voice.build_write_prompt(brief, "wp", "long", k=2)
        self.assertIn("mượn từ nhóm khác", prompt_long)
        self.assertIn("lô cà phê rang", prompt_long)

    def test_build_rewrite_prompt_optional_voice_pack(self) -> None:
        rows = [
            {"text": _make_short_post("bút bi"), "likes": 90},
            {"text": _make_short_post("giấy in"), "likes": 40},
            {"text": "Sáng nay mở quán sớm hai mươi phút, pha ly trà nóng nha.", "likes": 10},
        ]
        corpus.ingest("rw", [_write_jsonl(self.tmp / "rw.jsonl", rows)])
        pack = voice.build_voice_pack("rw")
        draft = "Trong kỷ nguyên số, giải pháp toàn diện này rất tốt."
        rep = core.analyze_text(draft, genre="social")

        base = core.build_rewrite_prompt(draft, rep)
        self.assertEqual(base, core.build_rewrite_prompt(draft, rep, voice_pack=None))

        with_pack = core.build_rewrite_prompt(draft, rep, voice_pack=pack)
        self.assertTrue(with_pack.startswith(base))
        self.assertIn("BÀI THẬT MẪU", with_pack)
        self.assertIn("lô bút bi", with_pack)
        self.assertIn("lô giấy in", with_pack)
        # At most 2 exemplars appended
        self.assertNotIn("### Mẫu 3", with_pack)
        for bullet in pack["moves"]["bullets"]:
            self.assertIn(bullet, with_pack)

    def test_cli_and_mcp_roundtrip(self) -> None:
        rows = [
            {"text": "Sáng nay tui dọn bàn làm việc hết mười phút, nhìn thoáng hẳn nha.", "likes": 25},
            {"text": _make_short_post("trà hoa"), "likes": 60},
            {"text": "Hộp trà hoa 180k, inbox tui gửi bảng mùi nha.", "likes": 35},
        ]
        src = _write_jsonl(self.tmp / "cli.jsonl", rows)
        brief_file = self.tmp / "brief.json"
        brief_file.write_text(
            json.dumps({
                "topic": "Đóng gói trà hoa cuối tuần",
                "facts": ["12 hộp trà hoa đóng xong lúc 16h", "cuộn băng keo hết giữa chừng"],
                "audience": "khách mua lẻ",
                "goal": "kể chuyện giao hàng gọn",
                **THOUGHT,
            }, ensure_ascii=False),
            encoding="utf-8",
        )
        env = dict(os.environ, UNSLOP_HOME=str(self.home))

        def run(*args: str) -> subprocess.CompletedProcess[str]:
            return subprocess.run([sys.executable, CLI, *args, "--no-star-prompt"], capture_output=True, text=True, env=env, timeout=30)

        self.assertEqual(run("corpus", "ingest", "cli-vp", str(src), "--json").returncode, 0)
        r_build = run("voice-pack", "build", "cli-vp", "--json")
        self.assertEqual(r_build.returncode, 0, msg=r_build.stderr)
        built = json.loads(r_build.stdout)
        self.assertEqual(built["label"], "cli-vp")
        self.assertEqual(r_build.stderr.strip(), "")

        r_show = run("voice-pack", "show", "cli-vp")
        self.assertEqual(r_show.returncode, 0, msg=r_show.stderr)
        self.assertIn("Voice pack 'cli-vp'", r_show.stdout)

        r_wp = run("write-prompt", "--brief", str(brief_file), "--voice", "cli-vp", "--format", "short", "--k", "2")
        self.assertEqual(r_wp.returncode, 0, msg=r_wp.stderr)
        self.assertIn("12 hộp trà hoa đóng xong lúc 16h", r_wp.stdout)
        self.assertIn("BÀI THẬT MẪU", r_wp.stdout)

        r_err = run("voice-pack", "build", "khong-ton-tai")
        self.assertEqual(r_err.returncode, 2)
        self.assertNotIn("Traceback", r_err.stderr)

        # MCP normal + --public-safe gating
        def call_mcp(name: str, args: dict, public_safe: bool) -> dict:
            return mcp.handle_request(
                {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": args}},
                public_safe=public_safe,
            )["result"]

        r_mbuild = call_mcp("voice_pack_build", {"label": "cli-vp"}, False)
        self.assertFalse(r_mbuild["isError"], msg=r_mbuild)
        self.assertEqual(json.loads(r_mbuild["content"][0]["text"])["label"], "cli-vp")

        wp_args = {"brief": {"topic": "Trà hoa", "facts": ["5 hộp trà hoa bị móp góc", "khách chê hộp cũ khó mở nắp"], "audience": "khách mua lẻ", **THOUGHT}, "label": "cli-vp", "format": "short", "k": 1}
        r_mwp = call_mcp("write_prompt", wp_args, False)
        self.assertFalse(r_mwp["isError"], msg=r_mwp)
        self.assertIn("5 hộp", json.loads(r_mwp["content"][0]["text"])["prompt"])

        # public-safe blocks voice_pack_build and gates write_prompt behind both allowlists
        self.assertTrue(call_mcp("voice_pack_build", {"label": "cli-vp"}, True)["isError"])
        with mock.patch.dict(os.environ, {"UNSLOP_PUBLIC_CORPORA": "cli-vp", "UNSLOP_PUBLIC_EXEMPLARS": ""}):
            self.assertTrue(call_mcp("write_prompt", wp_args, True)["isError"])
        with mock.patch.dict(os.environ, {"UNSLOP_PUBLIC_CORPORA": "cli-vp", "UNSLOP_PUBLIC_EXEMPLARS": "cli-vp"}):
            self.assertFalse(call_mcp("write_prompt", wp_args, True)["isError"])


if __name__ == "__main__":
    unittest.main()
