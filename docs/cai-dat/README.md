# Hướng dẫn cài đặt `unslop-text` cho mọi Agent Coding & CI (v7.1.0)

`unslop-text` (Apache-2.0 · **AgentSea**) chạy **100% offline bằng thư viện chuẩn Python 3.10+** — không cần API key, không cần cài thư viện ngoài.

## 1. Cài tự động 1 lệnh cho 7 AI Coding Agent + lệnh CLI toàn cục

```bash
# Xem trước kế hoạch cài (không ghi đĩa)
python3 scripts/install_hosts.py --host all --install-bin --dry-run

# Cài từng nền tảng (Skill + MCP + ~/.local/bin/unslop)
python3 scripts/install_hosts.py --host antigravity --install-bin
python3 scripts/install_hosts.py --host claude --install-bin
python3 scripts/install_hosts.py --host codex --install-bin
python3 scripts/install_hosts.py --host cursor
python3 scripts/install_hosts.py --host opencode
python3 scripts/install_hosts.py --host vscode
python3 scripts/install_hosts.py --host windsurf

# Hoặc cài editable qua pip để có sẵn lệnh `unslop` và `unslop-mcp`
pip install -e .
```

## 2. Manifest đóng gói sẵn theo từng nền tảng

| Nền tảng | Tệp cấu hình sẵn trong repo | Cách kích hoạt |
|---|---|---|
| **Claude Code** | `.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json`, `.mcp.json` | Cài plugin từ gốc repo hoặc chạy `install_hosts.py --host claude` |
| **Google Antigravity (`agy`)** | `gemini-extension.json`, `SKILL.md` | Chạy `install_hosts.py --host antigravity` (tự link skill + cấu hình MCP cho cả `antigravity` và `antigravity-cli`) |
| **OpenAI Codex** | `.codex-plugin/plugin.json`, `SKILL.md` | Chạy `install_hosts.py --host codex` |
| **Cursor** | `.cursor/mcp.json`, `.cursor/rules/unslop-text.mdc` | Chạy `install_hosts.py --host cursor` |
| **OpenCode** | `opencode.json` | Chạy `install_hosts.py --host opencode` |
| **VS Code / GitHub Copilot** | `.vscode/mcp.json` | Chạy `install_hosts.py --host vscode` |
| **Windsurf** | `scripts/install_hosts.py --host windsurf` | Gắn MCP vào `~/.codeium/windsurf/mcp_config.json` |
| **Chatbot một tệp (ChatGPT, Claude web, Gemini web)** | `dist/unslop-text-skill.zip`, `UNSLOP-TEXT-full.md`, `dist/unslop-text-compact.md` | Tải ZIP hoặc dán bản gọn vào Project Knowledge |
| **GitHub Actions / Pre-commit CI** | `.github/workflows/ci.yml` | Chạy `unslop lint ./docs --fail-above 30 --format sarif` |

## 3. Tự kiểm tra cổng chất lượng sau khi cài

```bash
unslop doctor
unslop eval
unslop benchmark
unslop lint --demo
```

> ⭐ Thấy hữu ích? Ủng hộ repo nguồn mở tại `https://github.com/teddyloco/unslop-text` hoặc chạy `unslop star`.
