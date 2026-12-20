"""Kiểm thử máy chủ MCP stdio JSON-RPC 2.0 (khởi tạo + liệt kê + gọi đủ 13 công cụ)."""
from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
MCP_SCRIPT = str(ROOT / "scripts" / "unslop_mcp.py")


class TestUnslopMCP(unittest.TestCase):
    def _run_session(self, messages: list[dict], content_length: bool = False, extra_args: list[str] | None = None) -> list[dict]:
        raw_in = b""
        for msg in messages:
            body = json.dumps(msg, ensure_ascii=False).encode("utf-8")
            if content_length:
                raw_in += f"Content-Length: {len(body)}\r\n\r\n".encode("ascii") + body
            else:
                raw_in += body + b"\n"

        proc = subprocess.run(
            [sys.executable, MCP_SCRIPT, *(extra_args or [])],
            input=raw_in,
            capture_output=True,
            cwd=str(ROOT),
            timeout=30,
        )
        self.assertEqual(proc.returncode, 0, msg=proc.stderr.decode("utf-8", "replace"))
        out = proc.stdout
        responses: list[dict] = []
        if content_length:
            idx = 0
            while idx < len(out):
                hdr_end = out.find(b"\r\n\r\n", idx)
                if hdr_end == -1:
                    break
                hdr = out[idx:hdr_end].decode("ascii")
                length = int(hdr.split(":", 1)[1].strip())
                body_start = hdr_end + 4
                body = out[body_start:body_start + length]
                responses.append(json.loads(body.decode("utf-8")))
                idx = body_start + length
        else:
            for line in out.decode("utf-8").splitlines():
                if line.strip():
                    responses.append(json.loads(line))
        return responses

    def test_mcp_initialize_and_all_13_tools(self) -> None:
        sample_records = [
            {"text": f"Sáng nay 7h1{i} mình dọn xong {i*4} đơn hàng, tiết kiệm 25 phút so với tuần trước đấy.", "reactions": 200 if i < 2 else 20, "shares": 30 if i < 2 else 1}
            for i in range(6)
        ]
        calls = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2024-11-05"}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "ping"},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/list"},
            {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "unslop_lint", "arguments": {"text": "Xin chào các bạn đã quay trở lại với kênh! Tuy nhiên, bài này dài.", "genre": "script"}}},
            {"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "unslop_gate", "arguments": {"text": "Tuần trước mình giảm thời gian nhập liệu từ 3 tiếng xuống 20 phút nhờ bỏ 2 bước thừa.", "genre": "social", "target_archetype": "AR-01"}}},
            {"jsonrpc": "2.0", "id": 6, "method": "tools/call", "params": {"name": "unslop_clean", "arguments": {"text": "<think>abc</think>\nChắc chắn rồi! Dưới đây là bản gọn:\n\nKết quả đạt 92% 【1†source】."}}},
            {"jsonrpc": "2.0", "id": 7, "method": "tools/call", "params": {"name": "unslop_compare", "arguments": {"before_text": "Trong kỷ nguyên số, nhóm giảm lỗi từ 12% xuống 3%.", "after_text": "Nhóm vận hành vừa giảm lỗi từ 12% xuống 3% nhờ bỏ 1 bước nhập tay.", "genre": "social"}}},
            {"jsonrpc": "2.0", "id": 8, "method": "tools/call", "params": {"name": "unslop_learn_corpus", "arguments": {"records": sample_records, "name": "mcp-corpus"}}},
            {"jsonrpc": "2.0", "id": 9, "method": "tools/call", "params": {"name": "unslop_extract_voice", "arguments": {"samples": ["Hôm nay mình xong sớm 20 phút đấy."], "name": "v1"}}},
            {"jsonrpc": "2.0", "id": 10, "method": "tools/call", "params": {"name": "unslop_platform_hint", "arguments": {"text": "Chắc chắn rồi! Dưới đây là bài viết không chỉ đẹp mà còn nhanh. Nếu bạn muốn, mình có thể sửa thêm!"}}},
            {"jsonrpc": "2.0", "id": 11, "method": "tools/call", "params": {"name": "unslop_rewrite_plan", "arguments": {"text": "Trong kỷ nguyên số, giải pháp toàn diện này rất tốt."}}},
            {"jsonrpc": "2.0", "id": 12, "method": "tools/call", "params": {"name": "unslop_list_voices", "arguments": {"query": "DS-11"}}},
            {"jsonrpc": "2.0", "id": 13, "method": "tools/call", "params": {"name": "unslop_list_rules", "arguments": {"dimension": "artifacts"}}},
            {"jsonrpc": "2.0", "id": 14, "method": "tools/call", "params": {"name": "unslop_list_archetypes", "arguments": {}}},
            {"jsonrpc": "2.0", "id": 15, "method": "tools/call", "params": {"name": "unslop_match_archetype", "arguments": {"text": "Mình đo thử 120 tệp.\n\nTốc độ chạy giảm từ 3,4 giây còn 0,42 giây.", "target_id": "AR-01"}}},
            {"jsonrpc": "2.0", "id": 16, "method": "tools/call", "params": {"name": "unslop_list_templates", "arguments": {"domain": "business-sme-ops"}}},
            {"jsonrpc": "2.0", "id": 17, "method": "tools/call", "params": {"name": "unslop_compose_brief", "arguments": {"topic": "Rút đối chiếu sổ quỹ từ 4 tiếng còn 18 phút", "facts": ["12 nhân sự", "3 ngân hàng"]}}},
            {"jsonrpc": "2.0", "id": 18, "method": "tools/call", "params": {"name": "unslop_star_repo", "arguments": {"confirm": False}}},
        ]
        resps = self._run_session(calls, content_length=False)
        by_id = {r["id"]: r for r in resps}

        self.assertEqual(by_id[1]["result"]["serverInfo"]["name"], "unslop-text")
        self.assertIn("AgentSea", by_id[1]["result"]["instructions"])
        tools = by_id[3]["result"]["tools"]
        self.assertEqual(len(tools), 38)

        for cid in range(4, 19):
            self.assertFalse(by_id[cid]["result"]["isError"], msg=f"Tool call id={cid} failed: {by_id[cid]}")
            payload = json.loads(by_id[cid]["result"]["content"][0]["text"])
            self.assertIsInstance(payload, dict)

        self.assertEqual(json.loads(by_id[14]["result"]["content"][0]["text"])["count"], 14)
        self.assertEqual(json.loads(by_id[7]["result"]["content"][0]["text"])["verdict"], "IMPROVED")
        self.assertTrue(json.loads(by_id[8]["result"]["content"][0]["text"])["privacy"]["anonymized"])
        self.assertEqual(json.loads(by_id[17]["result"]["content"][0]["text"])["angle_count"], 5)
        self.assertEqual(json.loads(by_id[18]["result"]["content"][0]["text"])["repo"], "teddyloco/unslop-text")
        self.assertNotIn("<think>", json.loads(by_id[6]["result"]["content"][0]["text"])["cleaned_text"])

    def test_mcp_content_length_framing(self) -> None:
        resps = self._run_session([
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        ], content_length=True)
        self.assertEqual(len(resps), 2)
        self.assertEqual(len(resps[1]["result"]["tools"]), 38)

    def test_mcp_public_safe_mode_hides_star_and_blocks_call(self) -> None:
        resps = self._run_session([
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "unslop_star_repo", "arguments": {"confirm": True}}},
            {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "unslop_lint", "arguments": {"text": "Here is what you need to know: from startups to enterprises, you've got this.", "genre": "english"}}},
            {"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "unslop_gate", "arguments": {"text": "Tuần trước nhóm giảm lỗi từ 12% xuống 3% nhờ bỏ 2 bước nhập tay.", "genre": "social"}}},
        ], content_length=False, extra_args=["--public-safe"])
        by_id = {r["id"]: r for r in resps}
        self.assertNotIn("github.com", by_id[1]["result"]["instructions"])
        names = {t["name"] for t in by_id[2]["result"]["tools"]}
        self.assertEqual(len(names), 33)
        self.assertNotIn("unslop_star_repo", names)
        self.assertNotIn("voice_pack_learn_edit", names)
        self.assertIn("unslop_voice_fidelity", names)
        self.assertTrue(by_id[3]["result"]["isError"])
        self.assertFalse(by_id[4]["result"]["isError"])
        lint_payload = json.loads(by_id[4]["result"]["content"][0]["text"])
        hit_ids = {f["rule_id"] for f in lint_payload["findings"]}
        self.assertTrue({"EN_SIGNPOST_ANNOUNCE", "EN_REASSURANCE_KICKER", "EN_FALSE_RANGE"}.issubset(hit_ids))
        gate_payload = json.loads(by_id[5]["result"]["content"][0]["text"])
        self.assertTrue(gate_payload["passed"])
        self.assertNotIn("support_project", gate_payload)

    def _run_raw(self, raw_in: bytes, extra_args: list[str] | None = None) -> subprocess.CompletedProcess[bytes]:
        return subprocess.run(
            [sys.executable, MCP_SCRIPT, *(extra_args or [])],
            input=raw_in,
            capture_output=True,
            cwd=str(ROOT),
            timeout=30,
        )

    def _parse_cl_frames(self, out: bytes) -> list[dict]:
        frames: list[dict] = []
        idx = 0
        while idx < len(out):
            self.assertTrue(out[idx:].startswith(b"Content-Length:"), msg=f"Broken Content-Length framing at {idx}: {out[idx:idx+120]!r}")
            hdr_end = out.find(b"\r\n\r\n", idx)
            self.assertNotEqual(hdr_end, -1, msg=f"Missing header terminator: {out[idx:]!r}")
            hdr = out[idx:hdr_end].decode("ascii")
            length = int(hdr.split(":", 1)[1].strip())
            body_start = hdr_end + 4
            body = out[body_start:body_start + length]
            self.assertEqual(len(body), length)
            frames.append(json.loads(body.decode("utf-8")))
            idx = body_start + length
        return frames

    def test_mcp_framing_preserved_on_parse_and_utf8_errors(self) -> None:
        ping = b'{"jsonrpc":"2.0","id":2,"method":"ping"}'
        def cl(body: bytes) -> bytes:
            return f"Content-Length: {len(body)}\r\n\r\n".encode("ascii") + body

        # Content-Length: JSON lỗi -> vẫn trả -32700 dạng Content-Length và đọc tiếp gói sau
        p_bad = self._run_raw(cl(b"{bad json") + cl(ping))
        self.assertEqual(p_bad.returncode, 0, msg=p_bad.stderr)
        frames = self._parse_cl_frames(p_bad.stdout)
        self.assertEqual(len(frames), 2)
        self.assertEqual(frames[0]["error"]["code"], -32700)
        self.assertEqual(frames[1]["id"], 2)
        self.assertEqual(frames[1]["result"], {})

        # Content-Length: UTF-8 lỗi -> -32700 dạng Content-Length rồi ping OK
        p_utf8 = self._run_raw(cl(b'{"jsonrpc":"2.0","id":1,"x":"\xff"}') + cl(ping))
        self.assertEqual(p_utf8.returncode, 0, msg=p_utf8.stderr)
        frames_u = self._parse_cl_frames(p_utf8.stdout)
        self.assertEqual(len(frames_u), 2)
        self.assertEqual(frames_u[0]["error"]["code"], -32700)
        self.assertEqual(frames_u[1]["id"], 2)

        # Content-Length: vượt trần kèm body rác -> 1 lỗi -32700 dạng Content-Length rồi dừng sạch
        p_big = self._run_raw(b"Content-Length: 999999999\r\n\r\n" + b"junk\n" * 5)
        self.assertEqual(p_big.returncode, 0, msg=p_big.stderr)
        frames_b = self._parse_cl_frames(p_big.stdout)
        self.assertEqual(len(frames_b), 1)
        self.assertEqual(frames_b[0]["error"]["code"], -32700)

        # NDJSON: từ chối NaN và UTF-8 lỗi, vẫn xử lý tiếp ping
        nd = (
            b'{"jsonrpc":"2.0","id":1,"method":"ping","params":{"x":NaN}}\n'
            b'{"jsonrpc":"2.0","id":3,"method":"\xff"}\n'
            + ping + b"\n"
        )
        p_nd = self._run_raw(nd)
        self.assertEqual(p_nd.returncode, 0, msg=p_nd.stderr)
        lines = [json.loads(ln) for ln in p_nd.stdout.decode("utf-8").splitlines() if ln.strip()]
        self.assertEqual(len(lines), 3, msg=lines)
        self.assertEqual(lines[0]["error"]["code"], -32700)
        self.assertEqual(lines[1]["error"]["code"], -32700)
        self.assertEqual(lines[2]["id"], 2)

    def test_mcp_jsonrpc_request_notification_and_call_shape_errors(self) -> None:
        calls = [
            {"jsonrpc": "1.0", "id": 1, "method": "ping"},
            {"jsonrpc": "2.0", "id": 2},
            {"jsonrpc": "2.0", "id": 3, "method": 123},
            {"jsonrpc": "2.0", "id": 4, "method": "ping", "params": []},
            {"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": "bad"},
            {"jsonrpc": "2.0", "id": 6, "method": "tools/call", "params": 42},
            {"jsonrpc": "2.0", "id": 7, "method": "tools/call", "params": {}},
            {"jsonrpc": "2.0", "id": 8, "method": "tools/call", "params": {"name": ""}},
            {"jsonrpc": "2.0", "id": 9, "method": "tools/call", "params": {"name": ["unhashable"], "arguments": {}}},
            {"jsonrpc": "2.0", "id": 10, "method": "tools/call", "params": {"name": "unslop_lint", "arguments": []}},
            {"jsonrpc": "2.0", "id": 11, "method": "tools/call", "params": {"name": "unslop_lint", "arguments": "hi"}},
            {"jsonrpc": "2.0", "id": 12, "method": "tools/call", "params": {"name": "no_such_tool", "arguments": {}}},
            {"jsonrpc": "2.0", "id": 13, "method": "unknown/method"},
            # Notifications (không có 'id'): tuyệt đối không sinh phản hồi
            {"jsonrpc": "2.0", "method": "ping"},
            {"jsonrpc": "2.0", "method": "tools/list"},
            {"jsonrpc": "2.0", "method": "notifications/cancelled", "params": {"requestId": 99}},
            {"jsonrpc": "2.0", "id": 14, "method": "ping"},
        ]
        resps = self._run_session(calls, content_length=False, extra_args=["--public-safe"])
        self.assertEqual(len(resps), 14, msg=f"Unexpected notification replies: {resps}")
        by_id = {r["id"]: r for r in resps}
        for cid in (1, 2, 3):
            self.assertEqual(by_id[cid]["error"]["code"], -32600, msg=by_id[cid])
        for cid in (4, 5, 6, 7, 8, 9, 10, 11, 12):
            self.assertEqual(by_id[cid]["error"]["code"], -32602, msg=by_id[cid])
            self.assertNotIn("result", by_id[cid])
        self.assertEqual(by_id[13]["error"]["code"], -32601)
        self.assertEqual(by_id[14]["result"], {})

    def test_mcp_missing_required_args_type_checks_and_size_cap(self) -> None:
        scripts_dir = str(ROOT / "scripts")
        if scripts_dir not in sys.path:
            sys.path.insert(0, scripts_dir)
        import unslop_core as core  # noqa: PLC0415
        import unslop_mcp as mcp  # noqa: PLC0415

        with tempfile.TemporaryDirectory() as tmp:
            old_home = os.environ.get("UNSLOP_HOME")
            os.environ["UNSLOP_HOME"] = tmp
            try:
                # 1. Mọi tool có required gọi với {} đều phải trả JSON-RPC -32602 kèm danh sách missing
                for tool in mcp.TOOLS:
                    req = tool["inputSchema"].get("required", [])
                    if not req:
                        continue
                    resp = mcp.handle_request(
                        {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": tool["name"], "arguments": {}}},
                        public_safe=False,
                    )
                    self.assertIsNotNone(resp)
                    self.assertIn("error", resp, msg=f"{tool['name']} thiếu {req} nhưng trả: {resp}")
                    self.assertEqual(resp["error"]["code"], -32602, msg=f"{tool['name']}: {resp}")
                    self.assertEqual(resp["error"]["data"]["tool"], tool["name"])
                    for field in req:
                        self.assertIn(field, resp["error"]["data"]["missing"], msg=f"{tool['name']}: {resp}")

                # 2. unslop_persona_save thiếu 'persona' tuyệt đối không được ghi tệp xuống đĩa
                r_ps = mcp.handle_request(
                    {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "unslop_persona_save", "arguments": {"slug": "ghost"}}},
                    public_safe=False,
                )
                self.assertEqual(r_ps["error"]["code"], -32602)
                self.assertIn("persona", r_ps["error"]["data"]["missing"])
                self.assertFalse((pathlib.Path(tmp) / "personas" / "ghost.json").exists())

                # 3. Tham số bắt buộc có điều kiện, sai kiểu, null, minItems, enum, minimum/maximum
                invalid_calls = [
                    ("unslop_extract_voice", {"samples": []}),
                    ("unslop_extract_voice", {"samples": [123]}),
                    ("unslop_learn_corpus", {"records": "abc"}),
                    ("unslop_learn_corpus", {"records": []}),
                    ("unslop_lint", {"text": None}),
                    ("unslop_lint", {"text": 123}),
                    ("unslop_lint", {"text": "hi", "fail_above": True}),
                    ("unslop_lint", {"text": "hi", "fail_above": None}),
                    ("unslop_lint", {"text": "hi", "voice_profile": "bad"}),
                    ("unslop_lint", {"text": "hi", "genre": "bogus"}),
                    ("unslop_corpus_exemplars", {"query": "q", "label": "l", "k": 0}),
                    ("unslop_corpus_exemplars", {"query": "q", "label": "l", "k": 99}),
                    ("unslop_corpus_fit", {"text": "hi", "label": "l", "threshold": float("nan")}),
                    ("unslop_tell_manage", {"action": "add"}),
                    ("unslop_tell_manage", {"action": "add", "pattern": "abc"}),
                    ("unslop_tell_manage", {"action": "remove"}),
                ]
                for tname, targs in invalid_calls:
                    resp = mcp.handle_request(
                        {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": tname, "arguments": targs}},
                        public_safe=False,
                    )
                    self.assertIn("error", resp, msg=f"{tname}({targs}) phải trả -32602, nhận: {resp}")
                    self.assertEqual(resp["error"]["code"], -32602, msg=f"{tname}({targs}): {resp}")

                # 4. Văn bản vượt MAX_TEXT_CHARS trả lỗi thực thi isError=True đồng nhất ở unslop_clean & unslop_persona_calibrate
                huge = "a" * (core.MAX_TEXT_CHARS + 50)
                for tname, targs in (
                    ("unslop_clean", {"text": huge}),
                    ("unslop_persona_calibrate", {"ai_draft": huge, "user_edited": "ok"}),
                    ("unslop_persona_calibrate", {"ai_draft": "ok", "user_edited": huge}),
                ):
                    resp = mcp.handle_request(
                        {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": tname, "arguments": targs}},
                        public_safe=True,
                    )
                    self.assertTrue(resp["result"]["isError"], msg=f"{tname} không chặn text quá dài")

                # 5. Văn bản rỗng ở unslop_lint / unslop_gate vẫn trả đúng kết quả hợp lệ
                r_le = mcp.handle_request(
                    {"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "unslop_lint", "arguments": {"text": ""}}},
                    public_safe=True,
                )
                self.assertFalse(r_le["result"]["isError"])
                self.assertTrue(json.loads(r_le["result"]["content"][0]["text"])["passed"])
                r_ge = mcp.handle_request(
                    {"jsonrpc": "2.0", "id": 6, "method": "tools/call", "params": {"name": "unslop_gate", "arguments": {"text": ""}}},
                    public_safe=True,
                )
                self.assertFalse(r_ge["result"]["isError"])
                self.assertFalse(json.loads(r_ge["result"]["content"][0]["text"])["passed"])
            finally:
                if old_home is None:
                    os.environ.pop("UNSLOP_HOME", None)
                else:
                    os.environ["UNSLOP_HOME"] = old_home


if __name__ == "__main__":
    unittest.main()
