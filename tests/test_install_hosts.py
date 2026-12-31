"""Kiểm thử hành vi công khai của scripts/install_hosts.py trong thư mục tạm."""
from __future__ import annotations

import contextlib
import io
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "install_hosts.py"
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))
import install_hosts  # noqa: E402


class _IsolatedCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        base = pathlib.Path(self._tmp.name)
        self.home, self.work = base / "home", base / "work"
        self.home.mkdir()
        self.work.mkdir()

        orig_cwd = os.getcwd()
        os.chdir(self.work)
        self.addCleanup(os.chdir, orig_cwd)

        for patcher in (
            mock.patch.dict(os.environ, {"HOME": str(self.home)}),
            mock.patch.object(install_hosts, "HOME", self.home),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)

    def run_cli(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(SCRIPT), *args],
            capture_output=True,
            text=True,
            cwd=str(self.work),
            env={**os.environ, "HOME": str(self.home)},
            timeout=10,
        )

    def read_json(self, path: pathlib.Path) -> dict:
        return json.loads(path.read_text(encoding="utf-8"))

    def assert_symlink(self, link: pathlib.Path, target: pathlib.Path) -> None:
        self.assertTrue(link.is_symlink(), msg=f"không phải symlink: {link}")
        self.assertEqual(link.resolve(), target.resolve())


class TestMergeJsonKey(_IsolatedCase):
    def test_create_merge_preserve_keys_unicode_and_null_section(self) -> None:
        cfg = self.home / "nested" / "mcp.json"
        self.assertIn("[OK]", install_hosts.merge_json_key(cfg, "mcpServers", "unslop-text", {"cmd": "py"}, dry_run=False))
        raw = cfg.read_text(encoding="utf-8")
        self.assertTrue(raw.endswith("\n"))
        self.assertEqual(json.loads(raw), {"mcpServers": {"unslop-text": {"cmd": "py"}}})

        existing = {"note": "giữ tiếng Việt", "mcpServers": {"other": {"command": "node"}}}
        cfg.write_text(json.dumps(existing, ensure_ascii=False), encoding="utf-8")
        install_hosts.merge_json_key(cfg, "mcpServers", "unslop-text", {"command": "python3"}, dry_run=False)
        updated = cfg.read_text(encoding="utf-8")
        self.assertIn("giữ tiếng Việt", updated)
        self.assertEqual(
            json.loads(updated),
            {"note": "giữ tiếng Việt", "mcpServers": {"other": {"command": "node"}, "unslop-text": {"command": "python3"}}},
        )

        null_cfg = self.home / "null_section.json"
        null_cfg.write_text('{"keep": 1, "mcpServers": null}\n', encoding="utf-8")
        install_hosts.merge_json_key(null_cfg, "mcpServers", "unslop-text", {"k": "v"}, dry_run=False)
        self.assertEqual(self.read_json(null_cfg), {"keep": 1, "mcpServers": {"unslop-text": {"k": "v"}}})

    def test_dry_run_does_not_create_or_modify_files(self) -> None:
        missing = self.home / "missing_dir" / "mcp.json"
        self.assertIn("[DRY-RUN]", install_hosts.merge_json_key(missing, "mcpServers", "unslop-text", {"k": 1}, dry_run=True))
        self.assertFalse(missing.parent.exists())

        existing = self.home / "existing.json"
        original = '{"keep": true}\n'
        existing.write_text(original, encoding="utf-8")
        self.assertIn("[DRY-RUN]", install_hosts.merge_json_key(existing, "mcpServers", "unslop-text", {"k": 1}, dry_run=True))
        self.assertEqual(existing.read_text(encoding="utf-8"), original)

    def test_rejects_jsonc_invalid_json_and_empty_without_overwriting(self) -> None:
        for idx, payload in enumerate(('// comment JSONC\n{"mcpServers": {}}\n', '{"mcpServers": [bad', "")):
            cfg = self.home / f"bad_{idx}.json"
            cfg.write_text(payload, encoding="utf-8")
            for dry_run in (False, True):
                with self.assertRaises(ValueError, msg=f"idx={idx} dry_run={dry_run}"):
                    install_hosts.merge_json_key(cfg, "mcpServers", "unslop-text", {"k": 1}, dry_run=dry_run)
                self.assertEqual(cfg.read_text(encoding="utf-8"), payload)

    def test_rejects_non_object_root_and_non_object_section(self) -> None:
        for name, payload in (
            ("list_root.json", '["not", "object"]\n'),
            ("scalar_root.json", '"just-a-string"\n'),
            ("bad_section.json", '{"mcpServers": ["wrong"], "keep": 1}\n'),
        ):
            cfg = self.home / name
            cfg.write_text(payload, encoding="utf-8")
            with self.assertRaises(ValueError, msg=name):
                install_hosts.merge_json_key(cfg, "mcpServers", "unslop-text", {"k": 1}, dry_run=False)
            self.assertEqual(cfg.read_text(encoding="utf-8"), payload)


class TestLinkPath(_IsolatedCase):
    def test_creates_and_replaces_existing_and_broken_symlinks(self) -> None:
        src, old_target = self.work / "target_dir", self.work / "old_dir"
        src.mkdir()
        old_target.mkdir()
        dest = self.home / "links" / "skill"

        self.assertIn("[OK]", install_hosts.link_path(src, dest, dry_run=False))
        self.assert_symlink(dest, src)

        for stale in (old_target, self.work / "does_not_exist"):
            dest.unlink()
            os.symlink(stale, dest)
            install_hosts.link_path(src, dest, dry_run=False)
            self.assert_symlink(dest, src)
            self.assertEqual(list(dest.parent.glob("skill.bak-*")), [])

    def test_backs_up_real_dir_and_file_and_respects_dry_run(self) -> None:
        src_dir, dest_dir = self.work / "src_dir", self.home / "real_dir"
        src_dir.mkdir()
        dest_dir.mkdir()
        (dest_dir / "keep.txt").write_text("du lieu cu", encoding="utf-8")

        dry_msg = install_hosts.link_path(src_dir, dest_dir, dry_run=True)
        self.assertIn("[DRY-RUN]", dry_msg)
        self.assertIn("sẽ sao lưu", dry_msg)
        self.assertFalse(dest_dir.is_symlink())
        self.assertEqual(list(self.home.glob("real_dir.bak-*")), [])

        self.assertIn("đã sao lưu", install_hosts.link_path(src_dir, dest_dir, dry_run=False))
        self.assert_symlink(dest_dir, src_dir)
        backups = list(self.home.glob("real_dir.bak-*"))
        self.assertEqual(len(backups), 1)
        self.assertEqual((backups[0] / "keep.txt").read_text(encoding="utf-8"), "du lieu cu")

        src_file, dest_file = self.work / "src_bin", self.home / "unslop"
        src_file.write_text("#!/bin/sh\n", encoding="utf-8")
        dest_file.write_text("old-bin", encoding="utf-8")
        install_hosts.link_path(src_file, dest_file, dry_run=False)
        self.assert_symlink(dest_file, src_file)
        file_baks = list(self.home.glob("unslop.bak-*"))
        self.assertEqual(len(file_baks), 1)
        self.assertEqual(file_baks[0].read_text(encoding="utf-8"), "old-bin")


class TestInstallHostAndCLI(_IsolatedCase):
    def test_claude_only_merges_claude_json_when_present(self) -> None:
        self.assertEqual(len(install_hosts.install_host("claude", dry_run=False)), 1)
        self.assert_symlink(self.home / ".claude/skills/unslop-text", ROOT)
        claude_cfg = self.home / ".claude.json"
        self.assertFalse(claude_cfg.exists())

        claude_cfg.write_text('{"theme": "dark", "mcpServers": {"keep": {"command": "x"}}}\n', encoding="utf-8")
        self.assertEqual(len(install_hosts.install_host("claude", dry_run=False)), 2)
        parsed = self.read_json(claude_cfg)
        self.assertEqual(parsed["theme"], "dark")
        self.assertEqual(parsed["mcpServers"]["keep"], {"command": "x"})
        self.assertEqual(parsed["mcpServers"]["unslop-text"], install_hosts.MCP_ENTRY)

    def test_each_host_targets_and_unsupported_host_raises(self) -> None:
        expected_mcp = {"command": "python3", "args": [str(ROOT / "scripts" / "unslop_mcp.py")]}
        for host in ("antigravity", "codex", "cursor", "opencode", "vscode", "windsurf"):
            install_hosts.install_host(host, dry_run=False)

        for rel in (".gemini/skills/unslop-text", ".agents/skills/unslop-text", ".codex/skills/unslop-text"):
            self.assert_symlink(self.home / rel, ROOT)

        for rel in (".gemini/antigravity/mcp_config.json", ".gemini/antigravity-cli/mcp_config.json",
                    ".cursor/mcp.json", ".codeium/windsurf/mcp_config.json"):
            self.assertEqual(self.read_json(self.home / rel)["mcpServers"]["unslop-text"], expected_mcp, msg=rel)

        oc = self.read_json(self.home / ".config/opencode/opencode.json")
        self.assertEqual(
            oc["mcp"]["unslop-text"],
            {"type": "local", "command": ["python3", str(ROOT / "scripts" / "unslop_mcp.py")], "enabled": True},
        )
        self.assertEqual(self.read_json(self.work / ".vscode/mcp.json")["servers"]["unslop-text"], {"type": "stdio", **expected_mcp})
        self.assertFalse((self.home / ".vscode").exists())

        with self.assertRaises(ValueError):
            install_hosts.install_host("unknown-agent", dry_run=False)

    def test_cli_dry_run_invalid_host_windsurf_and_install_bin(self) -> None:
        r_dry = self.run_cli("--host", "all", "--install-bin", "--dry-run")
        self.assertEqual(r_dry.returncode, 0, msg=r_dry.stderr)
        self.assertEqual(r_dry.stderr, "")
        self.assertIn("[DRY-RUN]", r_dry.stdout)
        self.assertIn(str(self.home / ".local" / "bin" / "unslop"), r_dry.stdout)
        self.assertIn("Hoàn tất", r_dry.stdout)
        self.assertEqual(list(self.home.iterdir()), [])
        self.assertEqual(list(self.work.iterdir()), [])

        r_bad = self.run_cli("--host", "not-a-host")
        self.assertEqual(r_bad.returncode, 2)
        self.assertIn("--host", r_bad.stderr)
        self.assertEqual(list(self.home.iterdir()), [])
        self.assertEqual(list(self.work.iterdir()), [])

        r_ws = self.run_cli("--host", "windsurf", "--install-bin")
        self.assertEqual(r_ws.returncode, 0, msg=r_ws.stderr)
        self.assertEqual(r_ws.stderr, "")
        self.assertEqual(self.read_json(self.home / ".codeium/windsurf/mcp_config.json")["mcpServers"]["unslop-text"], install_hosts.MCP_ENTRY)
        self.assert_symlink(self.home / ".local/bin/unslop", ROOT / "bin" / "unslop")

    def test_main_partial_failure_returns_one_and_continues_other_hosts(self) -> None:
        cursor_cfg = self.home / ".cursor" / "mcp.json"
        cursor_cfg.parent.mkdir(parents=True)
        bad_raw = '// jsonc comment\n{"mcpServers": {}}\n'
        cursor_cfg.write_text(bad_raw, encoding="utf-8")

        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = install_hosts.main(["--host", "all", "--install-bin"])

        self.assertEqual(rc, 1)
        self.assertIn("[ERROR] cursor:", err.getvalue())
        self.assertNotIn("Hoàn tất", out.getvalue())
        self.assertEqual(cursor_cfg.read_text(encoding="utf-8"), bad_raw)
        self.assert_symlink(self.home / ".claude/skills/unslop-text", ROOT)
        self.assert_symlink(self.home / ".codex/skills/unslop-text", ROOT)
        self.assertIn("unslop-text", self.read_json(self.home / ".config/opencode/opencode.json")["mcp"])
        self.assertIn("unslop-text", self.read_json(self.work / ".vscode/mcp.json")["servers"])
        self.assert_symlink(self.home / ".local/bin/unslop", ROOT / "bin" / "unslop")


if __name__ == "__main__":
    unittest.main()
