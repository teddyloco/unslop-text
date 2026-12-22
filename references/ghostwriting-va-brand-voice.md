# Ghostwriting & Xây Dựng Hồ Sơ Giọng Thương Hiệu (Voice Bible)

Áp dụng khi viết thay cho lãnh đạo, chuyên gia, chủ doanh nghiệp hoặc dựng bộ nhận diện câu chữ cho một thương hiệu cá nhân / đội ngũ — bảo đảm **giữ đúng chất người thật, khóa cứng dữ kiện thật, không trộn giọng AI chung chung**.

---

## 1. Hai đường dựng Hồ Sơ Giọng (Voice Bible)

### Đường 1 — Trích xuất định lượng từ bài mẫu sẵn (Ưu tiên khi có ≥ 3 bài cũ)
1. Gom 3–100 bài viết, email, tin nhắn hoặc bản ghi giọng nói do chính tác giả tạo ra.
2. Chạy trích xuất định lượng ẩn danh:
   ```bash
   # 1-lệnh học trọn gói Voice Pack v2 (User-DNA: text, spacing, dấu câu, chữ ký từ vựng) từ thư mục/tệp bất kỳ
   unslop voice-pack learn brand-voice ./bai-viet-that/ --ai-samples ./ai.jsonl
   unslop write-prompt --brief ./brief.json --voice brand-voice --format short --k 3

   # Tập nhỏ (1–15 mẫu) xuất nhanh Voice Profile
   unslop voice extract ./mau-bai-cu/s1.md --name brand-voice --out ./voice-profile.json

   # Tập lớn (20–100+ bài kèm tương tác) hoặc Clone thành Living Persona
   unslop learn ./corpus.jsonl --name brand-style --out-voice ./voice-profile.json --out-archetype ./brand-archetype.json
   unslop persona clone ./corpus.jsonl --slug brand-voice --save
   ```
3. Kiểm tra 5 chỉ số xương sống trong `voice-profile.json`: độ dài câu trung bình, độ lệch nhịp câu (`CV`), tiểu từ quen dùng, mật độ emoji/dấu gạch dài, và mẫu mở/kết bài.

### Đường 2 — Phỏng vấn 13 chiều phong cách (Khi tác giả chưa có bài cũ)
Hỏi gọn tối đa 3–5 câu mỗi lượt (không dội 13 câu cùng lúc) để khóa 13 trục của Voice Bible:
1. **Vai & Quan hệ với người đọc:** anh/chị đi trước, đồng nghiệp ngang hàng, thợ làm nghề, hay cố vấn?
2. **Xưng hô cố định:** tôi/bạn, mình/anh em, em/anh chị, hay xưng tên?
3. **Độ dài câu & nhịp thở:** thích câu ngắn dứt khoát hay văn kể giàu chi tiết xen câu chốt ngắn?
4. **Mức độ thân mật / trang trọng:** thang 1 (trò chuyện quán cà phê) → 5 (công văn/báo cáo hội đồng).
5. **Thái độ lập trường:** điềm đạm lắng sâu, phản biện sắc trực diện, hay thực dụng hướng dẫn từng bước?
6. **Bằng chứng ưa dùng:** số liệu đo thật, câu chuyện hậu trường vấp ngã, hay ảnh chụp màn hình quy trình?
7. **Khẩu khí & tiểu từ đặc trưng:** từ hay dùng ngoài đời (ví dụ: *thật ra, nói thẳng, chốt lại, khổ nỗi*).
8. **Danh sách từ CẤM tuyệt đối:** những từ tác giả ghét cay ghét đắng hoặc không bao giờ nói ngoài đời.
9. **Khuôn mở bài ưa thích:** vào thẳng sự kiện, đặt nghịch lý, hay 1 câu quan sát vi mô?
10. **Cách kết bài:** bỏ lửng gợi nghĩ, 1 bước hành động gọn, hay câu nhắn ấm áp?
11. **Thói quen dấu câu & trình bày:** có dùng em-dash không, có dùng emoji không (0 hay tối đa 1–2), thích đoạn 1–2 câu hay văn xuôi liền?
12. **Ranh giới chủ đề & nhạy cảm:** những điều tuyệt đối không đụng, không hứa hẹn, không bêu tên.
13. **Mục tiêu dài hạn của kênh:** kéo uy tín chuyên môn, nuôi cộng đồng, hay chuyển đổi đơn trực tiếp?

---

## 2. Sổ Dữ Kiện Khóa Cứng (Fact Ledger) — Chống Bịa Trải Nghiệm

Trước khi viết bất kỳ bài ghostwrite nào, tách dữ liệu đầu vào thành 3 ngăn rõ ràng:
- **Ngăn 1 — Sự kiện đã xác minh (`VERIFIED`):** con số, mốc thời gian, sai lầm thật, trích dẫn nguyên văn từ cuộc phỏng vấn/ghi âm của tác giả → **được dùng thẳng**.
- **Ngăn 2 — Góc nhìn & Nhận định của tác giả (`OPINION`):** lập trường tác giả đã duyệt → **giữ đúng sắc thái, không làm nhạt thành trung tính**.
- **Ngăn 3 — Phần còn thiếu (`MISSING`):** tuyệt đối **không tự bịa trải nghiệm, không tự chế khách hàng mẫu, không tự ghép con số** → đặt nhãn `[cần tác giả bổ sung: ...]` rồi chốt sau.

---

## 3. Sáu chế độ tác chiến Ghostwriting 1-Cửa

1. **`interview` (Đào nguyên liệu):** dùng `unslop persona interview --mode quick|deep` hỏi từng bước lấy 1 câu chuyện thật, 1 con số thật, 1 chỗ làm hớ (nếu có) và góc nhìn riêng từ 5–10 phút trao đổi/ghi âm, rồi điền đủ 6 ô của phiếu trước khi viết (`references/nguoi-that-va-ai.md`, mục 5). Ô nào tác giả chưa trả lời thì hỏi lại, không tự điền.
2. **`outline` (Khóa dàn ý & góc viết):** dùng `unslop research "<chủ đề>"` và `unslop template compose --topic "..." --facts "..."` tách 1 chất liệu thô thành 3–5 góc triển khai khác nhau.
3. **`ghostwrite` (Chấp bút 2 lượt bám bài mẫu thật):** chạy `unslop write-prompt --brief brief.json --voice brand-voice --format short` → Lượt 1 viết bám Fact Ledger + Voice Pack v2; Lượt 2 soi từng dòng qua `unslop judge --voice brand-voice` (MCP `unslop_humanize_audit` + `unslop_judge`).
4. **`review` (Soát bài trước xuất bản):** chạy `unslop voice-pack fidelity draft.md --voice brand-voice` + `unslop gate --corpus brand-voice --humanness` (PASS 5/5 hoặc 6/6) + `unslop pairwise before.md after.md --before-after --voice brand-voice` (`FACT_DRIFT = 0`).
5. **`repurpose` (Nhân bản đa kênh từ 1 text gốc sạch):** từ 1 bài gốc đã PASS → chạy `unslop bundle post.md --dialect south --out bundle.json` (`ContentBundle v1.1`) để chuyển thể sang `micro_social`, kịch bản video (`--genre script`), thẻ chữ trên ảnh (`--genre visual_text`) và email (`--genre sales`).
6. **`voice-calibration` (Hiệu chỉnh định kỳ từ bản sửa tay):** mỗi khi tác giả tự sửa bản nháp, chạy `unslop voice-pack learn-edit brand-voice --before ai.md --after author.md` (và `unslop persona calibrate ai.md author.md --persona <slug> --save`) để học thẳng cụm xóa, cụm thay thế, spacing/dấu câu và cặp đối chiếu vào Voice Pack v2.
