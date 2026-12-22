# Chế độ chấm điểm và truy nguồn xu hướng

Dùng cho chế độ **Chấm** ("bài này có giống AI viết không", "chấm SlopScore", "kiểm tra giọng máy") và **Truy nguồn** ("nghiêng về kiểu nền tảng nào"). Không viết lại bài, trừ khi được yêu cầu.

Chạy đo tự động bằng CLI:

```bash
python3 scripts/unslop_cli.py lint <file> --genre <thể_loại>
python3 scripts/unslop_cli.py judge <file> --genre <thể_loại> [--voice <label>]
python3 scripts/unslop_cli.py pairwise before.md after.md --genre <thể_loại> --before-after [--voice <label>]
python3 scripts/unslop_cli.py platform <file>
```

## 1. Cách tính SlopScore (0–100, càng thấp càng tự nhiên)

1. Quét văn bản bằng **118 luật định lượng** trên **7 chiều gốc + chiều `discourse` (Tropes 2026)** và **10 hồ sơ thể loại** (gồm `micro_social` 5–28 từ) theo `rules/rules.json`, `dau-hieu-ai.md`, `dau-hieu-nen-tang.md`.
2. Miễn phạt tự động theo **Hồ sơ thể loại (`--genre`)**:
   - Bỏ qua trích dẫn, tên riêng, thuật ngữ chuyên ngành và khối code kỹ thuật.
   - Với `administrative`: miễn phạt công thức chuẩn của văn bản hành chính và tổ chức (ví dụ *chủ trì, phối hợp*, *theo dõi, đôn đốc, tổng hợp*, *bảo đảm thiết thực, tiết kiệm, hiệu quả*, `./.`). Văn bản hành chính thật thường đạt dưới 20 điểm.
   - Với `technical`: miễn phạt chuỗi câu mệnh lệnh ngắn trong phiếu thao tác an toàn.
   - Với `micro_social`: chấp nhận bài 1 khối 5–28 từ, không phạt oan thiếu đoạn dài.
3. Trọng số cơ sở theo chiều:
   - `artifacts` (nhóm H & Vùng Đỏ): 8–15 điểm/lần.
   - `lexical` (nhóm A/C/E/EN mạnh): 5–8 điểm/lần; mức nhẹ 3 điểm.
   - `syntax` (phủ định song song, bộ ba, A9, false agency, dash chain): 4–9 điểm/lần.
   - `discourse` (Tropes diễn ngôn 2026: crowning line, stapled afterthought, soft transition filler, self-Q&A pivot, meta-thesis colon): 7 điểm/lần.
   - `cadence` (nhịp đều CV/SD, bro-poetry, LinkedIn Broetry, anaphora, đoạn đều gạch, đoạn mobile > 45 từ): 5–8 điểm/lần.
   - `redundancy` (lặp 3-gram, tỉ lệ nén zlib thấp bất thường): 5 điểm/lần.
   - `formatting` (in đậm giữa câu, bullet nhãn đậm, em-dash lặp, dấu hai chấm dày, emoji công nghiệp): 3–6 điểm/lần.
4. Quy về mật độ chuẩn 300 từ với hệ số khóa biên `scale = max(0.65, min(1.5, 300 / max(100, word_count)))` (giữ sàn `0.65×` để bài dài 800–1.500 từ không pha loãng lỗi slop).
5. Trừ điểm thưởng `human_counterweight` (thô tối đa `-18`, **khóa trần bù thực tế ≤ 35% điểm slop đã quy chuẩn**) khi bài có dữ kiện đo được kèm đơn vị/mốc thời gian, trích dẫn trực tiếp, tiểu từ tình thái tiếng Việt tự nhiên và từ láy tiếng Việt.
6. Giữ kết quả trong `[0, 100]` và tính `HumanityScore = 100 - SlopScore`.

**Tuyên bố giới hạn:** Đây là thước đo mật độ khuôn mẫu công nghiệp để định hướng biên tập, **không phải** máy dò chứng minh tác giả và không dùng để buộc tội bất kỳ ai.

## 2. Thang đọc kết quả

| SlopScore | HumanityScore | Đọc là | Gợi ý hành động |
|---|---|---|---|
| 0–20 | 80–100 | Tự nhiên | Không cần sửa, hoặc chỉnh nhẹ vài chỗ |
| 21–45 | 55–79 | Có vài dấu vết | Sửa nhẹ theo danh sách bằng chứng |
| 46–70 | 30–54 | Giọng máy rõ | Biên tập 2 lượt (cắt slop + khôi phục nhịp) |
| 71–100 | 0–29 | Nặng mùi máy | Sửa mạnh, giữ ý chính rồi viết lại từ đầu |

## 3. Mẫu báo cáo Chấm

```
SlopScore: 58/100 (Giọng máy rõ) | HumanityScore: 42/100 | Thể loại: general
7 chiều: artifacts=0 · lexical=24 · syntax=12 · cadence=8 · redundancy=0 · formatting=6 · discourse=0 · human_counterweight=-4

Bằng chứng tìm thấy (mạnh trước):
- L1:1 [A7/lexical] mở bài thời đại hóa: "Trong bối cảnh xã hội hiện đại ngày nay"
- L2:10 [A1/syntax] phủ định song song: "không chỉ giúp... mà còn"
- L3:1 [B1/syntax] bộ ba tính từ cân xứng
- L4:1 [A8/lexical] kết bài hô hào

Tín hiệu người thật: có 2 mốc số liệu cụ thể (-4).
Ưu tiên sửa trước: mở bài, kết bài và cấu trúc "không chỉ… mà còn".
```

Sau báo cáo, hỏi ngắn một câu: có muốn sửa luôn không.

## 4. Mẫu báo cáo Truy nguồn xu hướng

```
SlopScore: 74/100 (Nặng mùi máy)

Nghiêng về: Kiểu văn N1 — Hội thoại đa dụng (độ tin cậy: vừa)
Căn cứ:
- H4_ASSISTANT_OPENING: "Chắc chắn rồi! Dưới đây là…"
- FMT_EMOJI_BULLETS: 4 đề mục gắn icon
- SYN_NEG_PARALLEL_VI: 3 lần "không chỉ… mà còn"
- H4_ASSISTANT_CLOSING: "Nếu bạn muốn, mình có thể viết thêm…"

Lưu ý: đây là ước lượng theo thói quen trình bày và cú pháp, không chứng minh
ai đã viết hay dùng công cụ nào; không dùng để buộc tội.
```

## 5. Kiến trúc chấm v7.1 (`Judge 6 Trục + Voice Fidelity + Pairwise + Rewrite Loop 3 vòng`)

1. **Judge 6 trục Craft (`unslop judge` · `JudgeScore 0–100`, hạng `S/A/B/C/D`):** chấm tách bạch `word_sentence` (24%), `hook` (20%), `bait_cta` (14%), `layout_cadence` (16%), `anchor_specificity` (14%), `format_fit` (12%) + Gen-5 De-Polish + kế hoạch phẫu thuật từng dòng (`surgical_rewrite_plan`).
2. **Voice & Spacing Fidelity (`--voice <label>` / `unslop voice-pack fidelity`):** chấm thêm 5 sub-axes (`spacing_fit`, `typography_fit`, `cadence_fit`, `voice_signature_fit`, `ban_and_edit_compliance` + 8-gram copy guard) đối chiếu thẳng với Voice Pack v2 của tác giả.
3. **Blind Pairwise 2 chiều A↔B (`unslop pairwise --before-after`):** so sánh đảo chiều chống Position Bias (0%), khóa bảo toàn 100% số liệu thật và xuất sẵn 2 gói prompt mù cho model khác họ chấm chéo.
4. **Vòng lặp sửa tối đa 3 vòng (`unslop_rewrite_loop`):** chấm → phẫu thuật dòng → chấm lại, tự chọn vòng tốt nhất và dừng sớm ngay khi đạt `PASS` hoặc phát hiện tụt/lệch số liệu hay đạo văn bài mẫu.
