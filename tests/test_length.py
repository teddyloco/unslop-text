import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import unslop_human_voice as hv  # noqa: E402
import unslop_length as length  # noqa: E402
import unslop_mcp as mcp  # noqa: E402
import unslop_short_form as short  # noqa: E402

SHORT_POST = "Sáng nay tiệm mở trễ, khách đứng chờ trước cửa."


def words(n: int) -> str:
    return " ".join(["chữ"] * n)


def cli(*args: str, text: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(ROOT / "scripts" / "unslop_cli.py"), *args, "--no-star-prompt"],
                          input=text, capture_output=True, text=True, timeout=60)


class TypeTableTest(unittest.TestCase):
    def test_ranges_touch_and_match_existing_limits(self):
        types = length.load()["types"]
        self.assertEqual(list(types), list(length.IDS))
        for a, b in zip(length.IDS, length.IDS[1:]):
            self.assertEqual(types[a]["max_words"] + 1, types[b]["min_words"])
        self.assertEqual(types["ngan"]["max_words"], short.SHORT_MAX_WORDS)
        import unslop_core as core
        self.assertEqual(types["cuc_ngan"]["max_words"], core.load_rules()["genres"]["micro_social"]["max_words_micro"])

    def test_classify_boundaries(self):
        for n, want in ((1, "cuc_ngan"), (45, "cuc_ngan"), (46, "ngan"), (180, "ngan"),
                        (181, "dai"), (800, "dai"), (801, "cuc_dai")):
            self.assertEqual(length.classify(n), want, n)

    def test_genre_changes_only_from_social(self):
        self.assertEqual(length.resolve(words(10), "auto", "social")[0], "micro_social")
        self.assertEqual(length.resolve(words(10), "auto", "sales")[0], "sales")
        self.assertEqual(length.resolve(words(100), "auto", "social")[0], "social")

    def test_note_when_outside_chosen_type(self):
        self.assertIsNone(length.resolve(words(100), "ngan", "social")[1]["note"])
        self.assertIn("ngoài mốc", length.resolve(words(100), "cuc_ngan", "social")[1]["note"])
        with self.assertRaises(ValueError):
            length.resolve(words(1), "vua", "social")

    def test_templates_come_from_existing_library(self):
        import unslop_core as core
        known = {t["id"] for t in core.list_templates()}
        for type_id in length.IDS:
            self.assertTrue(set(length.templates_for(type_id)) <= known)
        self.assertIn("TPL-23", length.templates_for("cuc_ngan"))


class BriefTest(unittest.TestCase):
    def test_prompt_lines_and_format(self):
        brief = hv.blank_brief("post")
        brief["length"] = "dai"
        self.assertEqual(hv.default_format(brief), "long")
        prompt = "\n".join(hv.prewrite_prompt_lines(brief))
        self.assertIn("LOẠI BÀI: DÀI (181–800 chữ)", prompt)
        self.assertIn("--length dai", prompt)

    def test_no_length_changes_nothing(self):
        prompt = "\n".join(hv.prewrite_prompt_lines(hv.blank_brief("post")))
        self.assertNotIn("LOẠI BÀI", prompt)
        self.assertNotIn("--length", prompt)

    def test_wrong_channel_or_value_is_rejected(self):
        for channel, value in (("threads", "dai"), ("comment", "ngan"), ("post", "vua")):
            brief = hv.blank_brief(channel)
            brief["length"] = value
            with self.assertRaises(ValueError, msg=channel):
                hv.default_format(brief)


class SurfaceTest(unittest.TestCase):
    def test_cli_gate_and_judge(self):
        for command in ("gate", "judge"):
            out = json.loads(cli(command, "-", "--length", "auto", "--format", "json", text=SHORT_POST).stdout)
            self.assertEqual(out["length_type"]["id"], "cuc_ngan", command)
            self.assertEqual(out["length_type"]["genre"], "micro_social" if command == "gate" else "social", command)
            plain = json.loads(cli(command, "-", "--format", "json", text=SHORT_POST).stdout)
            self.assertNotIn("length_type", plain)
            self.assertIn("Loại bài: Cực ngắn", cli(command, "-", "--length", "auto", text=SHORT_POST).stdout)

    def test_mcp_gate_and_judge(self):
        for name in ("unslop_gate", "unslop_judge"):
            res = mcp.call_tool(name, {"text": SHORT_POST, "length": "auto"})
            self.assertEqual(res["length_type"]["genre"], "micro_social" if name == "unslop_gate" else "social", name)
            self.assertNotIn("length_type", mcp.call_tool(name, {"text": SHORT_POST}))

    def test_brief_length_applies_on_gate_and_judge(self):
        brief = {**hv.blank_brief("post"), "length": "cuc_ngan"}
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "brief.json"
            path.write_text(json.dumps(brief), encoding="utf-8")
            for command in ("gate", "judge"):
                out = json.loads(cli(command, "-", "--brief", str(path), "--format", "json", text=SHORT_POST).stdout)
                self.assertEqual(out["length_type"]["id"], "cuc_ngan", command)
        for name in ("unslop_gate", "unslop_judge"):
            res = mcp.call_tool(name, {"text": SHORT_POST, "brief": brief})
            self.assertEqual(res["length_type"]["id"], "cuc_ngan", name)
        self.assertEqual(length.choose("ngan", brief), "ngan")

    def test_bad_brief_length_is_rejected_everywhere(self):
        for brief in ({**hv.blank_brief("post"), "length": "vua"}, {**hv.blank_brief("comment"), "length": "ngan"},
                      {**hv.blank_brief("post"), "length": "cuc_ngan", "length_words": 500}):
            with self.assertRaises(ValueError):
                length.choose(None, brief)
            with self.assertRaises(ValueError):
                length.choose("auto", brief)


if __name__ == "__main__":
    unittest.main()
