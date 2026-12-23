"""Cổng kiểm định toàn vẹn gói, Plugin Manifests & Zero-Leak (cấm tên bên thứ ba, dự án nội bộ, đường dẫn máy và chữ CJK/Cyrillic)."""
from __future__ import annotations

import hashlib
import json
import pathlib
import re
import subprocess
import sys
import unittest
import zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent

# Hash SHA-256 rút gọn (16 hex) của các tên cá nhân bên thứ ba / tài khoản ngoài / dự án khách hàng nội bộ cấm lọt vào bản public
BLOCKED_TOKEN_HASHES = [
    "027c35cfa06ba149",
    "0bbeaa5b170b8714",
    "0cc066a3176bf376",
    "0d2385eaa8a86391",
    "0db3470c1110cc1d",
    "0e07001f65a3dd4e",
    "0fd11dd0676ceece",
    "0fda47fcdab40049",
    "17a817d1305cb7d3",
    "17b5716e58012954",
    "18f747e944ebc87a",
    "1cb0c1dcdac28856",
    "1d6287715ae32c24",
    "22332ea609476e33",
    "29cf64f73a654bec",
    "2e40f2565216e9c9",
    "30cb3e64e6a63e12",
    "316bbe05af9c5d21",
    "3293dfd1a99a5771",
    "33b17add02d08347",
    "3a1899a97bc0060c",
    "3b1ba1177af9d10f",
    "3c3fbf5ff04129d3",
    "3d34b90b898105df",
    "3f951f9d9bf61a01",
    "405037bd72dd0595",
    "40c6871f6077d4a9",
    "454f705cfc6fbfca",
    "5383fd3a3ead4b97",
    "54df7973a7e2e21d",
    "58247d034c68bf54",
    "58f2210d018bae46",
    "5adb2758e382675e",
    "5bd882f7aaf2a26c",
    "5c28bac030379e01",
    "5e67fe7782b9a5c7",
    "5ec216c3f7f63b79",
    "600bd53e2568f884",
    "6d8b40250260c9d5",
    "6dcbac4eaa4198c5",
    "6fa6dc31125745e1",
    "71902557e0938be6",
    "725b82fca0a54791",
    "739e0b0586573ce7",
    "7435bc7d809952fd",
    "744b94052fea3223",
    "770dbb6709fad0a9",
    "7b2c02c6ee8285b4",
    "7cd69f659e251e05",
    "7d3c7baf1b119562",
    "7f42235799a815f5",
    "813985c0fd6d12d2",
    "81b55ad0847e72cb",
    "8bd20d56d7153238",
    "8cfde6efdfc4ed5a",
    "8d67a48e78605cd3",
    "8de85d6d6394dce9",
    "925c5c3a2909151d",
    "93df9a3498f52fc7",
    "96f554421c5ede59",
    "9877edde14fa2bac",
    "9915c735b1ddf04b",
    "999635345e735221",
    "a01f43917c547d3c",
    "a1eeb680aaac94dc",
    "a320a59e4317161e",
    "a3b8e80cf2e70bf1",
    "a4174086c3b0aa30",
    "a48103f85c238635",
    "a607df8cdb2f2b57",
    "a94028a15df0d9c9",
    "a9ddb5f301ec485f",
    "ad41b8735a56a80f",
    "af02b97dc90c1ddc",
    "b0bf45233aaead1e",
    "b10fcc4c629671b7",
    "b1a588432fdee898",
    "b1e7c3e3753570a8",
    "b206aa00968fab60",
    "b4fb1728207e6b49",
    "b85b13e0938c7bc4",
    "b91bc5b9daf126ba",
    "bec85a9ae24aa157",
    "c4b692affa00f5a4",
    "c8276138cc446bf4",
    "ca4eac44756fdb25",
    "cc05db780805f23b",
    "d02626962f3b7812",
    "d20a448d275b2d0a",
    "d291e9e4808f208d",
    "d4466f1b62fc3606",
    "d458eb0530617f73",
    "d5da674069f59968",
    "d6350ffed137cf2e",
    "d87590699c4f6188",
    "d88dfeaa20749976",
    "ddce7c182b9b7413",
    "e5d0f1794153fbe5",
    "e8a5557cd21e3beb",
    "f2daf52a85711c11",
    "f5b6a90da2eca38b",
    "f6c356b395ad098c",
    "f7e0469a5883bb23",
    "f81fbc4412163641",
    "fe9f1d7e06b090ae",
    "ff38aec09f7be307",
]

LEAK_PATH_RE = re.compile(
    r"(?:/Users/[A-Za-z0-9._-]+|/root/[A-Za-z0-9._-]+|/srv/[a-z0-9_-]+|facebook\.com/[A-Za-z0-9_.?=-]+)",
    re.IGNORECASE,
)
CJK_CYRILLIC_RE = re.compile(r"[\u4e00-\u9fff\u3400-\u4dbf\u0400-\u04ff]")
WORD_TOKEN_RE = re.compile(r"[\wÀ-ỹ-]+", re.UNICODE)


def _h(s: str) -> str:
    return hashlib.sha256(s.lower().encode("utf-8")).hexdigest()[:16]


class TestSanitizeAndIntegrity(unittest.TestCase):
    def test_zero_forbidden_names_paths_and_foreign_scripts(self) -> None:
        violations: list[str] = []
        blocked = set(BLOCKED_TOKEN_HASHES)
        for p in sorted(ROOT.rglob("*")):
            if any(part in {".git", "__pycache__"} for part in p.parts):
                continue
            if not p.is_file() or p.name == pathlib.Path(__file__).name:
                continue
            if p.suffix.lower() not in {".md", ".py", ".json", ".yml", ".yaml", ".txt", ".svg", ".mdc", ".cff", ".toml", ""}:
                continue
            text = p.read_text(encoding="utf-8", errors="ignore")
            rel = p.relative_to(ROOT).as_posix()

            # 1. Đường dẫn cục bộ / URL profile mạng xã hội
            for m in LEAK_PATH_RE.finditer(text):
                ln = text.count("\n", 0, m.start()) + 1
                violations.append(f"{rel}:{ln} leaked path/url {m.group(0)!r}")

            # 2. Ký tự ngoài Latin/Việt (CJK / Cyrillic)
            for m in CJK_CYRILLIC_RE.finditer(text):
                ln = text.count("\n", 0, m.start()) + 1
                violations.append(f"{rel}:{ln} non-Latin char {m.group(0)!r}")

            # 3. Kiểm tra đơn từ, 2-gram, 3-gram và 4-gram theo tập hash cấm
            words = [w.lower() for w in WORD_TOKEN_RE.findall(text)]
            for n in (1, 2, 3, 4):
                for i in range(max(0, len(words) - n + 1)):
                    gram = " ".join(words[i:i + n])
                    if _h(gram) in blocked:
                        violations.append(f"{rel} matched blocked token hash ({n}-gram)")
                        break

        zip_path = ROOT / "dist" / "unslop-text-skill.zip"
        if zip_path.exists():
            with zipfile.ZipFile(zip_path, "r") as zf:
                for member in zf.namelist():
                    if member.endswith("/"):
                        continue
                    ztext = zf.read(member).decode("utf-8", errors="ignore")
                    if LEAK_PATH_RE.search(ztext) or CJK_CYRILLIC_RE.search(ztext):
                        violations.append(f"zip:{member} leaked path/non-Latin")
                    zwords = [w.lower() for w in WORD_TOKEN_RE.findall(ztext)]
                    for n in (1, 2, 3, 4):
                        for i in range(max(0, len(zwords) - n + 1)):
                            if _h(" ".join(zwords[i:i + n])) in blocked:
                                violations.append(f"zip:{member} matched blocked hash ({n}-gram)")
                                break

        self.assertEqual(violations, [], msg="Phát hiện rò rỉ trong repo public:\n" + "\n".join(violations[:20]))

    def test_all_referenced_files_in_skill_exist(self) -> None:
        skill = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        refs = re.findall(r"`((?:references|rules|scripts|evals|bin)/[A-Za-z0-9_./-]+)`", skill)
        missing = [r for r in refs if "*" not in r and not (ROOT / r).exists()]
        self.assertEqual(missing, [], msg=f"SKILL.md trỏ tới tệp không tồn tại: {missing}")

    def test_all_json_files_valid(self) -> None:
        for p in sorted(ROOT.rglob("*.json")):
            if any(part in {".git", "dist"} for part in p.parts):
                continue
            with p.open("r", encoding="utf-8") as fh:
                json.load(fh)

    def test_build_full_check_succeeds(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "build_full.py"), "--check"],
            capture_output=True,
            text=True,
            cwd=str(ROOT),
            timeout=20,
        )
        self.assertEqual(proc.returncode, 0, msg=proc.stderr)
        self.assertIn("full:", proc.stdout)

    def test_branding_license_and_plugin_manifests_consistent(self) -> None:
        expected_version = "7.2.0"
        for req_file in ("LICENSE", "NOTICE", "TRADEMARKS.md", "CITATION.cff", "llms.txt", "pyproject.toml"):
            p = ROOT / req_file
            self.assertTrue(p.exists(), msg=f"Thiếu tệp branding/license: {req_file}")
            txt = p.read_text(encoding="utf-8")
            self.assertIn("AgentSea", txt)
            self.assertTrue(
                ("Apache-2.0" in txt) or ("Apache License" in txt),
                msg=f"{req_file} thiếu tuyên bố Apache-2.0",
            )

        for asset in (
            "assets/hero-dark.svg",
            "assets/hero-light.svg",
            "assets/terminal-demo.svg",
            "assets/benchmark-dark.svg",
            "assets/benchmark-light.svg",
            "assets/social-preview.png",
            "benchmarks/BENCHMARK.md",
        ):
            self.assertTrue((ROOT / asset).exists(), msg=f"Thiếu tài sản flagship: {asset}")

        for manifest in (
            ".claude-plugin/plugin.json",
            ".claude-plugin/marketplace.json",
            ".codex-plugin/plugin.json",
            "gemini-extension.json",
        ):
            data = json.loads((ROOT / manifest).read_text(encoding="utf-8"))
            ver = data.get("version") or data.get("metadata", {}).get("version")
            self.assertEqual(ver, expected_version, msg=f"Lệch phiên bản ở {manifest}")

        init_txt = (ROOT / "unslop_text" / "__init__.py").read_text(encoding="utf-8")
        self.assertIn(f'__version__ = "{expected_version}"', init_txt)


if __name__ == "__main__":
    unittest.main()
