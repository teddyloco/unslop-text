# Quyết định: Chuyển kiến trúc `unslop-text` v7 sang vòng lặp học → viết → chấm (2026-12-17)

- **Trạng thái:** đã hoàn tất đủ **4/4 lát cắt v7.0.0** (`2026-12-20`) trên nhánh `feat/v7-viral-engine`.
- **Phạm vi:** toàn bộ quy trình sinh và kiểm định bài viết dài/ngắn trong `unslop-text` (ưu tiên `social`, `micro_social`, `sales`, `script`, `visual_text`, `english`).

## Bối cảnh

Mô hình cũ là "bộ linter regex + bộ quy tắc rất dài". Cách này bắt tốt từ sáo cũ nhưng vẫn chấm `SlopScore 0/100` và `Humanity 100/100` cho những câu mở bài cấu trúc kiểu tư vấn mà người đọc nhận ra ngay là văn AI (ví dụ: mở bài úp mở trước dấu `:`, mở bài khuôn ngành hàng `Với tiệm X, cảnh Y rất dễ Z lẫn W`, bài dài không có mốc cụ thể).

Ngoài ra, chỉ nhét thêm quy tắc và vài con số thống kê (độ dài câu, CV, số emoji) không đủ để mô hình viết ra đúng nhịp và giọng thật của một tác giả.

## Quyết định

`unslop-text` v7 chuyển từ "linter + rulebook rất dài" sang **vòng lặp `learn → write → judge`**:

1. **Học Gói Giọng (Voice Pack) từ bài mẫu thật:** gồm các bài mẫu tuyển chọn (curated exemplars) kèm danh sách mẫu tương phản cần tránh học trực tiếp từ dữ liệu đối chứng, không chỉ lưu các chỉ số định lượng.
2. **Viết kèm ví dụ gần nhất (generator):** mỗi lượt sinh bài lấy 3 bài mẫu gần chủ đề nhất đưa thẳng vào prompt để neo giọng, nhịp và cách vào đề.
3. **Chấm và viết lại (judge):** kết hợp `lint` (bao gồm họ luật `G4` và `anchor_density`), `corpus fit`, `humanness`, và chấm so sánh cặp mù (blind pairwise judge) bằng một mô hình khác; nếu chưa đạt thì viết lại tối đa 3 vòng.
4. **Bộ đánh giá sinh bài cố định:** giữ một tập đề/bài đánh giá cố định để đo rõ trước/sau mỗi khi thay đổi prompt, luật hoặc Voice Pack.

## Lộ trình lát cắt (đã hoàn tất 4/4 ở `v7.0.0`)

- **Lát cắt 1 (Hoàn tất):** bổ sung họ luật soft-slop `G4-*` (`G4-REVEAL`, `G4-SECTOR-OPENER`, `G4-NOT-X-BUT-Y`, `G4-TRIAD`, `G4-ABSTRACT-OPENER`, `G4-SCENE-CLICHE`), `anchor_density` + `G4-NO-ANCHOR`, 4 luật No AI Slop Manifesto 2026, và 4 luật micro-craft (`A7_CLICKBAIT_EMPTY_HOOK`, `A8_COMMENT_KEYWORD_BAIT_VN`, `G4_SOFT_TRANSITION_FILLER_VN`, `G4_LINKEDIN_BROETRY_VN`).
- **Lát cắt 2 (Hoàn tất):** định dạng Voice Pack (`scripts/unslop_voice.py` — `unslop voice-pack build|show`), truy xuất `k=3` exemplar theo BM25 (`unslop write-prompt`, MCP `voice_pack_build` & `write_prompt`).
- **Lát cắt 3 (Hoàn tất):** bộ chấm 6 trục Craft + Gen-5 + Corpus/Humanness (`scripts/unslop_judge.py` — `unslop judge`), so sánh cặp mù 2 chiều A↔B chống Position Bias (`unslop pairwise`, kèm 2 gói prompt mù cho model khác họ) và bộ điều khiển vòng lặp viết lại tối đa 3 vòng (`evaluate_rewrite_loop` / MCP `unslop_rewrite_loop`).
- **Lát cắt 4 (Hoàn tất):** bộ đánh giá 3 tầng cố định tái lập (`unslop benchmark --suite all` — 101 ca eval, 120 ca Micro-Content Craft Benchmark trong `benchmarks/content_craft_corpus.json`, và 18 cặp Trước/Sau cố định trong `benchmarks/gen_eval_prompts.json` + `scripts/unslop_gen_eval.py`).
