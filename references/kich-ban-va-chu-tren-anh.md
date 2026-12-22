# Kịch Bản Video, Chữ Trên Ảnh & Quy Trình Học Corpus Mới (`v5.1.0`)

`unslop-text` tập trung giải quyết triệt để **một nỗi đau duy nhất**: loại bỏ tận gốc mùi **AI slop** ở mọi định dạng chữ gốc — bài đăng Facebook/Fanpage, caption, kịch bản video, chữ trên ảnh/carousel, trang bán hàng (salepage), email và tài liệu.

---

## 1. Kịch bản Video / Reels / Shorts / Voiceover (`--genre script` · `AR-09`)

Văn viết và văn nói có hai cấu trúc hoàn toàn khác nhau. Khi AI viết kịch bản nói bằng thói quen văn viết, người xem chỉ cần nghe 2 câu là nhận ra ngay giọng máy:

### 5 lỗi AI nặng nhất trong kịch bản video
1. **Mở đầu dọn họng (`SCR1`):** *"Xin chào các bạn đã quay trở lại..."*, *"Trong video hôm nay mình sẽ chia sẻ..."*, *"Bạn có bao giờ tự hỏi..."* → mất 3 giây đầu là người xem vuốt qua.
   - **Sửa:** Vào thẳng cảnh thật, con số lệch kỳ vọng hoặc câu nói cắt ngang định kiến trong ≤ 10 từ.
2. **Liên từ văn viết lọt vào lời thoại (`SCR2`):** *"Tuy nhiên"*, *"Do đó"*, *"Hơn nữa"*, *"Bên cạnh đó"*, *"Mặt khác"*, *"Ngoài ra"*, *"Tóm lại"*.
   - **Sửa:** Đổi sang nhịp chuyển ý tự nhiên ngoài đời: *"nhưng mà"*, *"chưa hết đâu"*, *"thành ra"*, *"nên là"*, *"à mà"*.
3. **Câu thoại quá dài hụt hơi (`CAD_SPOKEN_UNBREATHABLE`):** Câu > 28 từ không ngắt nghỉ khiến người đọc bị hụt hơi, giọng đều như phát thanh viên đọc báo.
   - **Sửa:** Tách thành từng nhịp nói 8–18 từ; trộn câu kể dài với câu ngắn, đừng câu nào cũng chốt.
4. **Kết bài xin tương tác khuôn (`SCR3`):** *"Đừng quên nhấn like, share và subscribe kênh của mình nhé"*.
   - **Sửa:** Hết chuyện thì dừng, hoặc mời hành động gắn thẳng vào thứ người xem vừa nhận.
5. **Tốc độ & thời lượng mù mờ:** `unslop lint --genre script` tự ước lượng thời lượng đọc theo nhịp nói tự nhiên (~155 từ/phút tiếng Việt, ~145 từ/phút tiếng Anh) để cân chuẩn 30s / 45s / 60s / 90s trước khi bấm máy.

### Ngân hàng 10 công thức Hook 3 giây đầu (≤ 12 từ — chọn 3 biến thể A/B)
1. **Nỗi đau trực diện:** *"Đừng làm [thao tác quen] kiểu này nữa nếu không muốn mất [chi phí thật]."*
2. **Phản trực giác:** *"Ai cũng khuyên [niềm tin phổ biến], nhưng đo thật lại ra ngược lại."*
3. **Số liệu giật mình:** *"[Con số thật] phần trăm lỗi mình gặp đều rơi vào đúng 1 bước này."*
4. **Cảnh thật (POV):** *"Báo cáo này ghép tay từng dòng nè, [số] dòng."* (đưa đồ thật lên hình, khỏi dựng giờ giấc)
5. **Trước / Sau:** *"Từ [trạng thái cũ] xuống [kết quả thật], mình chỉ đổi đúng 1 thứ."*
6. **Cảnh báo gọn:** *"Bước này làm trễ hạn hoài nè."* (không "Khoan.", không "Dừng lại.": `HV4` chặn)
7. **Khoảng trống tò mò:** *"Thứ nhỏ xíu ở dòng thứ ba này mới là chỗ làm tụt nửa lượt xem."*
8. **So sánh nhanh:** *"Cùng 1 giờ làm việc, cách A ra 2 bài còn cách B ra 10 bài sạch."*
9. **Thú nhận thật:** *"Tháng trước mình làm hỏng nguyên một chiến dịch chỉ vì tin một câu mở bài."*
10. **Mệnh lệnh thực hành:** *"Mở ngay bản nháp gần nhất của bạn lên, gạch bỏ dòng đầu tiên xem."*

> Mười khuôn này là điểm xuất phát. Đọc to lên, nghe như đang kể cho người quen thì mới dùng. Kho học chưa có bản ghi lời nói tiếng Việt nên cách viết kịch bản còn là giả thuyết (`references/nguoi-that-va-ai.md`).

### Beat sheet chuẩn từng giây (Short 15–60s & Long 3–8 phút)
- **Video ngắn (TikTok / Reels / Shorts · 30–60 giây):**
  - `0:00–0:03` **Hook:** 1 câu ≤ 12 từ + hình ảnh/text-on-screen chốt chủ đề ngay khung đầu.
  - `0:03–0:15` **Bối cảnh & Nỗi đau:** nêu tình huống cụ thể khán giả gặp hàng ngày (2–3 nhịp nói ngắn).
  - `0:15–0:40` **Cơ chế / 1–3 bước làm thật:** minh họa bằng màn hình thật hoặc ví dụ số thật; đổi khung hình/nhịp mỗi 3–5 giây.
  - `0:40–0:52` **Kết quả đo được / Cú lật:** chỉ rõ điểm khác biệt sau khi áp dụng.
  - `0:52–0:60` **1 CTA gọn:** gắn thẳng vào tài liệu/bước tiếp theo, cấm *"like share subscribe"* sáo rỗng.
- **Video dài (YouTube · 3–8 phút):**
  - `0:00–0:20` Hook + cam kết rõ người xem nhận được gì ở cuối video.
  - `0:20–1:00` Đặt vấn đề thật & vì sao cách làm cũ gãy.
  - `1:00–4:30` Chia 3 chương ngắn (mỗi chương: 1 nguyên lý + 1 ví dụ/demo thật + 1 lỗi hay gặp).
  - `4:30–6:00` Tổng kết checklist làm ngay trong 10 phút + 1 CTA tự nhiên.
- **Bàn giao đủ 1 gói quay & Batch 7–30 ngày:** mỗi kịch bản kèm **3 biến thể A/B Hook**, cột `Thời gian | Hình ảnh/B-roll | Lời thoại | Text-on-screen`, caption sạch slop và lịch quay gom theo lô (tỉ lệ gợi ý: 40% chia sẻ nghề, 30% bắt mạch vấn đề nóng, 20% demo quy trình/sản phẩm, 10% ca thực tế).

### Lệnh kiểm định nhanh
```bash
unslop lint script.md --genre script
unslop gate script.md --genre script --archetype AR-09
```

---

## 2. Chữ Trên Ảnh, Carousel, Static Card & Thumbnail (`--genre visual_text` · `AR-10`)

Chữ đặt lên ảnh là bộ mặt dừng mắt trên newsfeed. Nếu nhồi văn AI dài dòng lên ảnh thì cả ảnh lẫn bài đều gãy:

### 5 nguyên tắc bất biến cho chữ trên ảnh
1. **Ngân sách chữ chặt theo thẻ (`CAD_VISUAL_BLOCK_OVERFLOW`):** Mỗi khối (1 thẻ/slide) giữ ≤ 38 từ (tốt nhất 12–28 từ); tiêu đề thẻ ≤ 14 từ (tốt nhất 4–10 từ).
2. **Không viết hoa hét cả đoạn (`VIS2`):** Không IN HOA liên tục ≥ 7 từ; chỉ nhấn đúng 1–4 từ đắt giá.
3. **Cấm khung template AI (`IMG1` / `IMG2`):** Cấm khung `/ ... /`, cấm khẩu hiệu dạy đời hai vế *"Đừng X mà Y"*, cấm bộ ba tính từ rỗng.
4. **Giữ >65% khoảng trắng thị giác:** Để người đọc lướt 2 giây trên điện thoại đọc trọn ý không cần phóng to.
5. **Mỗi thẻ chỉ làm đúng 1 việc:** Thẻ 1 gây tò mò để kéo sang thẻ 2; thẻ giữa đưa 1 ý + 1 chi tiết cụ thể; thẻ cuối chốt 1 bước hành động.

### Lệnh kiểm định nhanh
```bash
unslop lint carousel.md --genre visual_text
unslop gate carousel.md --genre visual_text --archetype AR-10
```

---

## 3. Quy Trình Học Thêm Bộ Mẫu Mới (50–100 Bài Thực Chiến) — Ẩn Danh 100%

Khi có một bộ 50–100 bài viết thật (từ thư mục `.md`/`.txt` hoặc tệp `.json`/`.jsonl`/`.csv` có cột `text` và tùy chọn cột tương tác `reactions`/`likes`/`comments`/`shares`, `created_at`, `has_image`), dùng trực tiếp `unslop learn` để chưng cất DNA văn phong:

```bash
# 1. Học corpus 50-100 bài (tự ẩn danh URL/handle/email/SĐT, tách TOP 20% vs BOTTOM 50%)
unslop learn ./corpus-posts.jsonl \
  --name ar-custom-01 \
  --max-sample-slop 45 \
  --out-voice ./my-voice.json \
  --out-archetype ./my-archetype.json

# 2. Xem báo cáo định lượng trước khi nạp vào kho Archetype
#    (Kiểm tra: median words, avg_para_words, block_sd, CV, double_newline_ratio,
#     emoji_median, hook_patterns, TOP 20% vs BOTTOM 50%, xu hướng sớm vs gần đây)

# 3. Nếu muốn nạp thẳng vào rules/archetypes.json hoặc kho custom, kiểm tra lại toàn bộ cổng:
unslop doctor
unslop eval
unslop benchmark
```

### Nguyên tắc an toàn dữ liệu khi học corpus
- `unslop learn` **tự động loại bỏ** URL, handle `@...`, email, số điện thoại, đường dẫn cục bộ trước khi phân tích.
- Đầu ra **chỉ lưu thông số thống kê định lượng và mô tả khuôn nhịp trừu tượng** — tuyệt đối không chép câu nguyên văn, không lưu tên tác giả hay tài khoản nguồn vào repo công khai.
- Sau mỗi lần cập nhật `rules/` hoặc `archetypes.json`, bắt buộc chạy `unslop doctor`, `unslop eval`, `unslop benchmark` và `python3 -m unittest discover -s tests -v` (bao gồm cổng SHA-256 Zero-Leak).
