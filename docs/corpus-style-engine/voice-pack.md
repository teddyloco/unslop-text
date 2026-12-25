# Voice Pack v2 (User-DNA Deep Learning) & Write Prompt (`unslop_voice.py`)

Thay vì chỉ đưa vài con số trung bình vào prompt, **Voice Pack v2 (`unslop.voice_pack.v2`, tương thích ngược 100% `v1`)** học trọn vẹn DNA thật của người viết từ chính kho bài viết và lịch sử tự tay sửa bài — bao gồm **văn bản, spacing/bố cục, typography/dấu câu, cụm cửa miệng, động tác viết theo từng định dạng, cụm cấm từ log-odds lẫn sửa tay** — để sinh prompt bám sát giọng gốc và chấm `voice_fidelity` (0–100) trực tiếp trong `unslop judge` và `unslop pairwise`.

## 1. Nơi lưu & quyền riêng tư

- Lưu cục bộ tại `$UNSLOP_HOME/voices/<label>/pack.json` (mặc định `~/.unslop`), thư mục quyền `700`, tệp `pack.json` ghi nguyên tử với quyền `600`, khóa chặn symlink trên cả thư mục lẫn tệp nguồn.
- Không đưa bài thật của người dùng hay đối thủ vào kho công khai; mọi URL, email, số điện thoại (đã bảo vệ an toàn số tiền hàng tỷ kiểu `20.000.000.000` và không nuốt `\n`), `@handle`, đường dẫn cục bộ, thẻ `<think>` và bí mật API đều được lọc qua `core.sanitize_for_learning` trước khi lưu hoặc tính diff.
- Nạp 1 lệnh đa nguồn bằng `unslop voice-pack learn <label> <file|folder>...` (hỗ trợ `.jsonl`, `.json`, `.csv`, `.md`, `.txt`, thư mục hỗn hợp; tự bảo toàn YAML frontmatter, code fence, Setext H2 và bảng Markdown) hoặc nạp trước qua `unslop corpus ingest <label> <tệp.jsonl>`.

## 2. Cấu trúc `pack.json` (`unslop.voice_pack.v2`)

| Trường | Nội dung |
|---|---|
| `exemplars` | Chia 4 nhóm: `micro` (<40 từ), `short` (40–150 từ), `long` (>150 từ), `sales` (có giá VND/`k`/`đ` hoặc CTA như `inbox`, `đăng ký`, `mua`). Mỗi nhóm xếp theo tương tác (`_engagement`), lọc đa dạng MMR trên 3-gram Jaccard (`lambda = 0.7`), giữ đúng khóa `text`, `word_count`, `engagement`. |
| `moves` & `moves_by_format` | Phân bố kiểu mở bài, tỷ trọng đại từ, trợ từ cuối câu/100 câu (NFC-safe), code-mix Anh-Việt, emoji/100 từ, trung vị từ/câu & câu/đoạn, tỷ lệ đoạn 1 câu, câu kết/CTA — tách riêng theo từng nhóm `micro`/`short`/`long`/`sales` trong `moves_by_format`, kèm `bullets` (6–10 gạch đầu dòng). |
| `spacing_dna` | Đo hình học bố cục thật: khoảng cách dòng đơn `\n` vs dòng trống `\n\n`, nhịp câu 1 dòng, số từ/đoạn p10/p50/p90, độ dài hook dòng đầu, kiểu danh sách (`- `, `•`, `1.`, không bullet), ngắt nhịp giữa các khối và nhãn kiểu bố cục (`airy_1line_mobile`, `dense_prose_paragraphs`, `structured_bullet_blocks`, `mixed_cadence`). |
| `typography_dna` | Dấu câu & thói quen gõ theo thứ tự bóc chuẩn (`...`, `—`/`–`, `(...)`, `"..."`, `:`, `!`, `?`), tỷ lệ mở đầu viết thường (`lowercase_start_share`), `ALL CAPS` dòng, emoticon văn bản (`:))`, `:v`, `=))`, `^^`), `k`/`tr` viết tắt giá và mật độ emoji/dòng. |
| `signature_phrases` & `protect_candidates` | Cụm cửa miệng đặc trưng của tác giả phân 4 vai (`opener`, `bridge`, `closer`, `habit`), lọc phân tán nhiều chủ đề + kiểm qua cổng anti-slop để không học nhầm cụm AI; tự đề xuất danh sách `protect_candidates` nạp vào Living Persona. |
| `learned_bans` | Nếu truyền `--ai-samples <file.jsonl>`, tính weighted log-odds với informative Dirichlet prior đầy đủ (Monroe et al. 2008, eq. 21) cho 1–3 gram (AI vs người), giữ tối đa 40 cụm `z > 2.5`, xuất hiện `>= 3`. Không truyền thì dùng fallback từ luật `lexical` tiếng Việt (`z: null`). |
| `edit_memory` | Học từ các lần người dùng tự tay sửa nháp AI (`voice-pack learn-edit`): `edit_bans` (cụm xóa lặp), `edit_replacements` (`before -> after`), `spacing_deltas` (`strip_bullets`, `strip_em_dash`, `shorter_paragraphs`, `more_blank_lines`), `punctuation_deltas`, `pronoun_shifts` và `contrastive_pairs` (khử trùng SHA-256 + đa dạng MMR). Được bảo toàn tự động khi rebuild `voice-pack build` trừ khi bật `--reset-edits`. |

## 3. Lệnh CLI & công cụ MCP

```bash
# 1. Học 1 lệnh trực tiếp từ thư mục/nhiều tệp bài cũ (.md/.txt/.csv/.json/.jsonl)
unslop voice-pack learn my-voice ./bai-cu/ --ai-samples ai.jsonl --json

# 2. (Tùy chọn) Học thêm từ bản người dùng tự tay sửa nháp AI
unslop voice-pack learn-edit my-voice --before draft_ai.txt --after user_final.txt

# 3. Xem tóm tắt DNA giọng & spacing
unslop voice-pack show my-voice

# 4. Sinh prompt viết bài bám bài mẫu thật + Spacing/Typography DNA + Edit Memory
unslop write-prompt --brief brief.json --voice my-voice --format short --k 3
# Chế độ gọn (lean): bỏ 4 bảng số liệu hình học cơ học, chỉ giữ bài mẫu thật + raw_words + edit_memory + khóa xưng hô + trần tiếng đệm/emoji
unslop write-prompt --brief brief.json --voice my-voice --mode lean --k 3

# 5. Đo độ giống giọng & bố cục (0–100) + chấm hợp nhất Judge / Pairwise
unslop voice-pack fidelity draft.txt --voice my-voice --format short --json
unslop judge draft.txt --genre social --voice my-voice
unslop pairwise draft_a.txt draft_b.txt --genre social --voice my-voice
```

Ví dụ `brief.json`:

```json
{
  "channel": "post",
  "topic": "Kiểm kho để khỏi sót đơn",
  "facts": ["18 thùng hàng nhập một lượt", "giảm thời gian đếm từ 35 phút xuống 12 phút"],
  "audience": "chủ tiệm nhỏ tự quản lý kho",
  "reader_mind": "cuối ngày mệt, thấy bảng kho là muốn để mai",
  "own_view": "đếm mỗi ngày một ít thì khỏe hơn dồn cuối tuần",
  "insight": "chỗ lệch hay nằm ở món bán chạy nhất",
  "length_words": 110
}
```

`topic`, `facts`, `audience`, `reader_mind`, `own_view`, `insight` là bắt buộc: thiếu hoặc trả lời chung chung thì `write-prompt` dừng và in câu cần hỏi lại. `doubt`, `goal`, `cta`, `length_words` tùy chọn. Bỏ `--voice` nếu chưa có kho bài của người đứng tên.

Khi có `--voice`, prompt kèm **mức trần** cho tiếng đệm, emoji, chữ tiếng Anh, tính từ mật độ thật của người đó. So mù cho thấy AI bắt chước mấy thứ này quá tay nên lộ hơn cả khi không học giọng (`references/nguoi-that-va-ai.md`, mục 8).

- **Chấm `voice_fidelity` (5 trục con liên tục, 0 điểm gãy):** `spacing_fit` (0.22), `typography_fit` (0.16), `cadence_fit` (0.20), `voice_signature_fit` (0.20), `ban_and_edit_compliance` (0.22) + bộ gác chép nguyên văn 8-gram (`copy_guard`) ngay trong bộ nhớ. Điểm thấp hoặc dính `edit_ban` / `copy_risk` đẩy thẳng kế hoạch sửa P0/P1 vào `surgical_rewrite_plan` và tạo lợi thế đối xứng trong `blind_pairwise_judge`.
- **MCP (`scripts/unslop_mcp.py`):** 38 công cụ (`33` trong `--public-safe`), bổ sung `voice_pack_learn_edit` (bị ẩn trong `--public-safe`) và `unslop_voice_fidelity` (khóa bởi `UNSLOP_PUBLIC_CORPORA` + tự động `redact_private=True` khi chưa cấp `UNSLOP_PUBLIC_EXEMPLARS`). Các công cụ `unslop_judge`, `unslop_pairwise_judge`, `unslop_rewrite_loop` đều nhận thêm `voice_label` và tự ẩn bài mẫu/CTA khi chạy `--public-safe`.
- **Biên tập lại:** `core.build_rewrite_prompt(..., voice_pack=pack)` nhận thêm `voice_pack` để xếp hạng tối đa 2 bài mẫu trùng chủ đề kèm chỉ dẫn `spacing_dna`, `typography_dna`, `learned_bans` và `edit_memory` (mặc định `None` giữ nguyên hành vi cũ).
