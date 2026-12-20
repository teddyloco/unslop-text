# Voice Pack & Write Prompt (`unslop_voice.py`)

Thay vì chỉ đưa số trung bình (độ dài câu, MATTR) vào prompt, **Voice Pack** gom trực tiếp bài thật đã khử PII, thói quen viết đo được và danh sách cụm cấm để LLM bám đúng giọng khi viết mới hoặc biên tập lại.

## 1. Nơi lưu & quyền riêng tư

- Lưu cục bộ tại `$UNSLOP_HOME/voices/<label>/pack.json` (mặc định `~/.unslop`), thư mục quyền `700`, tệp `pack.json` ghi nguyên tử với quyền `600`.
- Không đưa bài thật của người dùng hay đối thủ vào kho công khai; mọi URL, email, số điện thoại, `@handle` và đường dẫn cục bộ đều được lọc qua `core.sanitize_for_learning` trước khi lưu.
- Phải chạy `unslop corpus ingest <label> <tệp.jsonl>` trước khi dựng Voice Pack.

## 2. Cấu trúc `pack.json`

| Trường | Nội dung |
|---|---|
| `exemplars` | Chia 4 nhóm: `micro` (<40 từ), `short` (40–150 từ), `long` (>150 từ), `sales` (có giá VND/`k`/`đ` hoặc CTA như `inbox`, `đăng ký`, `mua`). Trong mỗi nhóm xếp theo tương tác (`_engagement`) rồi lọc đa dạng bằng MMR trên 3-gram Jaccard (`lambda = 0.7`). Mỗi mẫu giữ nguyên văn đã khử PII, `word_count`, `engagement`. |
| `moves` | Phân bố kiểu mở bài (câu hỏi / mở bằng số / kể chuyện ngôi thứ nhất / trích thoại / nhận định thẳng), tỷ trọng đại từ (`mình`, `tôi`, `em`, `anh`, `chị`, `tui`, `bạn`, `các bạn`, `anh chị`), trợ từ cuối câu (`nha`, `nhé`, `á`, `nè`, `đó`, `thôi`, `luôn`, `ha`, `hen`) trên 100 câu, tỷ lệ code-mix Anh-Việt, emoji/100 từ, trung vị từ/câu và câu/đoạn, tỷ lệ đoạn 1 câu, mẫu câu kết/CTA — kèm `bullets` (6–10 gạch đầu dòng tiếng Việt để đưa thẳng vào prompt). |
| `learned_bans` | Nếu truyền `--ai-samples <file.jsonl>`, tính weighted log-odds với informative Dirichlet prior (Monroe et al. 2008) cho 1–3 gram (AI vs người), giữ tối đa 40 cụm `z > 2.5`, xuất hiện `>= 3`, bỏ cụm toàn stopword, lưu kèm `z`. Nếu không truyền, lấy fallback từ luật `lexical` tiếng Việt trong `rules/rules.json` (`z: null`). |

## 3. Lệnh CLI & công cụ MCP

```bash
# 1. Nạp corpus (nếu chưa có)
unslop corpus ingest my-voice posts.jsonl

# 2. Dựng & xem Voice Pack (tùy chọn --ai-samples để học cụm cấm)
unslop voice-pack build my-voice --ai-samples ai.jsonl --json
unslop voice-pack show my-voice

# 3. Sinh prompt viết bài bám bài mẫu thật (BM25 trong phạm vi pack)
unslop write-prompt --brief brief.json --voice my-voice --format short --k 3
```

Ví dụ `brief.json`:

```json
{
  "topic": "Kiểm kho sáng thứ hai tránh sót đơn",
  "facts": ["18 thùng hàng nhập lúc 8h", "giảm thời gian đếm từ 35 phút xuống 12 phút"],
  "audience": "chủ tiệm nhỏ tự quản lý kho",
  "goal": "chia sẻ mẹo gọn dễ làm ngay",
  "cta": "hỏi người đọc hay kiểm kho vào khung giờ nào",
  "length_words": 110
}
```

- **MCP (`scripts/unslop_mcp.py`):** thêm `voice_pack_build` (bị ẩn trong `--public-safe` vì ghi đĩa cục bộ) và `write_prompt` (trong `--public-safe` yêu cầu nhãn nằm trong cả `UNSLOP_PUBLIC_CORPORA` lẫn `UNSLOP_PUBLIC_EXEMPLARS`).
- **Biên tập lại:** `core.build_rewrite_prompt(..., voice_pack=pack)` nhận thêm tham số tùy chọn `voice_pack` để nối tối đa 2 bài mẫu và danh sách `moves.bullets` (mặc định `None` giữ nguyên hành vi cũ).
