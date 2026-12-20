# Quyết định: Chuyển kiến trúc `unslop-text` v7 sang vòng lặp học → viết → chấm (2026-12-17)

- **Trạng thái:** đã chốt hướng kiến trúc cho v7; PR này triển khai **lát cắt 1 (bộ phát hiện G4 + `anchor_density`)**.
- **Phạm vi:** toàn bộ quy trình sinh và kiểm định bài viết dài/ngắn trong `unslop-text` (ưu tiên `social`, `micro_social`, `sales`, `script`).

## Bối cảnh

Mô hình cũ là "bộ linter regex + bộ quy tắc rất dài". Cách này bắt tốt từ sáo cũ nhưng vẫn chấm `SlopScore 0/100` và `Humanity 100/100` cho những câu mở bài cấu trúc kiểu tư vấn mà người đọc nhận ra ngay là văn AI (ví dụ: mở bài úp mở trước dấu `:`, mở bài khuôn ngành hàng `Với tiệm X, cảnh Y rất dễ Z lẫn W`, bài dài không có mốc cụ thể).

Ngoài ra, chỉ nhét thêm quy tắc và vài con số thống kê (độ dài câu, CV, số emoji) không đủ để mô hình viết ra đúng nhịp và giọng thật của một tác giả.

## Quyết định

`unslop-text` v7 chuyển từ "linter + rulebook rất dài" sang **vòng lặp `learn → write → judge`**:

1. **Học Gói Giọng (Voice Pack) từ bài mẫu thật:** gồm các bài mẫu tuyển chọn (curated exemplars) kèm danh sách mẫu tương phản cần tránh học trực tiếp từ dữ liệu đối chứng, không chỉ lưu các chỉ số định lượng.
2. **Viết kèm ví dụ gần nhất (generator):** mỗi lượt sinh bài lấy 3 bài mẫu gần chủ đề nhất đưa thẳng vào prompt để neo giọng, nhịp và cách vào đề.
3. **Chấm và viết lại (judge):** kết hợp `lint` (bao gồm họ luật `G4` và `anchor_density`), `corpus fit`, `humanness`, và chấm so sánh cặp mù (blind pairwise judge) bằng một mô hình khác; nếu chưa đạt thì viết lại tối đa 3 vòng.
4. **Bộ đánh giá sinh bài cố định:** giữ một tập đề/bài đánh giá cố định để đo rõ trước/sau mỗi khi thay đổi prompt, luật hoặc Voice Pack.

## Lộ trình lát cắt

- **Lát cắt 1 (PR này — bộ phát hiện):** bổ sung họ luật soft-slop `G4-*` (`G4-REVEAL`, `G4-SECTOR-OPENER`, `G4-NOT-X-BUT-Y`, `G4-TRIAD`, `G4-ABSTRACT-OPENER`, `G4-SCENE-CLICHE`), chỉ số `anchor_density` kèm cảnh báo `G4-NO-ANCHOR`, bộ eval và test tương ứng.
- **Các lát cắt tiếp theo:** định dạng Voice Pack, truy xuất 3 exemplar cho bước viết, vòng lặp chấm/viết lại tối đa 3 vòng (gồm blind pairwise judge bằng model khác), và bộ eval sinh bài cố định đo trước/sau.
