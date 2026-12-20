# Cổng kiểm trước khi xuất bản, 3 Vùng Đỏ và bốn module sản xuất nội dung

Dùng khi nội dung không dừng ở văn bản mà đi ra ngoài thành bài đăng, ảnh, slide, trang bán hàng, email hoặc kịch bản video. Cổng kiểm áp cho mọi thứ rời tay, kể cả khi chỉ sửa một đoạn văn.

Chạy kiểm định tự động bằng lệnh:

```bash
python3 scripts/unslop_cli.py gate <file> --genre social --archetype AR-06
python3 scripts/unslop_cli.py gate <file> --genre sales --corpus my-voice --humanness
python3 scripts/unslop_cli.py judge <file> --genre social --voice my-voice
```

## 1. Bốn module sản xuất tài sản nội dung

### Module 1 — Card ảnh cho bài đăng

Biến bài viết thành bộ card ảnh tỉ lệ 4:5 hoặc 1:1.

- Khung viền và tiêu đề nhận diện nhất quán giữa các card trong cùng bộ.
- Mỗi card mang một thông điệp trọn vẹn (một ý nguyên tử); không cắt câu giữa hai card.
- Chữ to, tương phản cao, đọc lướt trên điện thoại được; tỉ lệ chữ gọn (ưu tiên tối đa 8–12 từ cho câu chốt trên ảnh).
- Không dùng khung gạch chéo lặp khuôn `/ ... /`, không dùng khẩu hiệu đạo lý hai vế "Đừng X mà Y", không dùng dấu gạch ngang dài `—` trên ảnh.

### Module 2 — Infographic và carousel

Cấu trúc 3–8 slide:

1. Slide 1: Hook thị giác + đặt vấn đề nhức nhối hoặc phá định kiến.
2. Slide giữa: khung giải pháp, bảng so sánh trước/sau, hoặc quy trình từng bước có ví dụ thật.
3. Slide cuối: một lời kêu gọi hành động duy nhất, rõ và cụ thể đúng một việc.

### Module 3 — Trang bán hàng và trang đích ba bước

1. **Khung kiến trúc và lời hứa cốt lõi** — chốt ICP, nỗi đau, đề xuất giá trị và lời hứa trước khi vẽ giao diện (xem `references/chuyen-doi-va-ke-chuyen.md`).
2. **Giao diện thật** — HTML/CSS/Tailwind, font đủ dấu tiếng Việt, tương phản cao, đọc mượt trên màn hình điện thoại.
3. **Kiểm toán chất lượng** — chạy `python3 scripts/unslop_cli.py gate <file.html> --genre sales` trên toàn bộ trang HTML để trích chữ thật, chấm SlopScore 7 chiều và kiểm tra thị giác/Vùng Đỏ.

### Module 4 — Kịch bản video ngắn và thuyết minh

Một ý một cảnh. 3 giây đầu (≤ 8 chữ) là câu giữ người xem bằng nghịch lý, con số hoặc tình huống cụ thể — không chào hỏi rườm rà. Lời thoại viết theo nhịp nói tự nhiên, không theo nhịp văn hành chính; đọc thành tiếng thấy vấp chỗ nào sửa ngay chỗ đó.

## 2. Năm / Sáu cổng kiểm trước khi xuất bản

Thứ tự bắt buộc, trượt cổng nào sửa cổng đó rồi mới đi tiếp:

```
CỔNG 1: NGUYÊN LIỆU THẬT  →  CỔNG 2: BỘ LỌC SLOP (115 LUẬT)  →  CỔNG 3: MỞ BÀI 3 GIÂY
                          →  CỔNG 4: KỸ THUẬT & 3 VÙNG ĐỎ    →  CỔNG 5: PHÁN QUYẾT (5/5)
                          →  [TÙY CHỌN] CỔNG 6: VĂN PHONG NGƯỜI THẬT (--corpus / --humanness · 6/6)
```

**Cổng 1 — Nguyên liệu thật.** Bài có trải nghiệm sống thật, con số kèm đơn vị, mốc thời gian, trích dẫn hoặc ca cụ thể không? Không còn chỗ trống `[Tên...]` (H1). Viết từ lý thuyết suông là trượt; thiếu dữ kiện thật thì đánh dấu `[cần bổ sung: …]` và đi lấy, tuyệt đối không bịa.

**Cổng 2 — Bộ lọc slop 7 chiều.** Kiểm toàn bộ 7 chiều (dấu vết kỹ thuật, từ vựng, cú pháp, nhịp điệu CV/SD/bro-poetry/anaphora/đoạn đều gạch, độ lặp n-gram/zlib, định dạng, tín hiệu giọng người). Cấm từ khóa trong bảng đen; cấm gạch ngang nối chuỗi hành động `A - B - C`; cấm 3+ câu cụt ≤ 8 từ đứng sát nhau; cấm 3+ câu liền nhau mở đầu bằng cùng một từ; cấm bộ ba tính từ cân xứng. Ngưỡng khuyến nghị: SlopScore ≤ 25 với bài MXH/bán hàng và ≤ 35 với tài liệu dài, 0 lỗi cứng.

**Cổng 3 — Mở bài 3 giây.** Hai dòng đầu (hoặc 3 giây đầu video) phải phá định kiến, nêu con số phản trực giác, câu chuyện mở màn hoặc đúng nỗi đau người đọc. Mở bằng "Chào các bạn", "Hôm nay tôi chia sẻ…", "Bài viết này sẽ…", "Trong kỷ nguyên số…" là trượt, cắt ngay.

**Cổng 4 — Kỹ thuật, thị giác & 3 Vùng Đỏ.**
- Sạch rác kỹ thuật H2–H6 (không sót `<think>`, ký hiệu trích nguồn, lời trợ lý, chữ ngoài hệ Latin/Việt).
- Với HTML/thiết kế: font đủ dấu tiếng Việt (Be Vietnam Pro, Lora, Playfair Display…); không gradient tím công nghiệp trên nền trắng; tương phản đủ đọc ngoài trời; không tràn ngang trên màn hình điện thoại; cỡ chữ thân bài ≥ 14px.
- Không vi phạm **3 Vùng Đỏ** bên dưới.

**Cổng 5 — Phán quyết.** Đạt đủ 5/5 cổng (và không vi phạm `never_say` / phương ngữ của `--persona`) mới xuất bản. Còn bất kỳ lỗi cứng hoặc cảnh báo Vùng Đỏ nào phải sửa dứt điểm trước khi giao; không giao kèm câu chữa cháy.

**Cổng 6 — Văn phong người thật (tùy chọn với `--corpus <label>` / `--humanness`).** Chặn sót placeholder `[cần bổ sung: ...]`, kiểm độ khớp corpus `fit_score ≥ 60`, kiểm tỷ lệ chép nguyên văn 8-gram (`copy_risk ≤ 15%`) và xác suất người thật `p_human ≥ ngưỡng` → `XUẤT BẢN (PASS 6/6)`. Khi dùng kèm Voice Pack v2, chạy thêm `unslop judge --voice <label>` hoặc `unslop voice-pack fidelity` để khóa độ khớp spacing, dấu câu và lịch sử sửa tay.

## 3. Khóa 3 Vùng Đỏ an toàn nội dung

Nếu nội dung chạm một trong 3 Vùng Đỏ sau, dừng lại đối chiếu nguồn sự thật trước khi xuất bản:

1. **Đỏ 1 — Tiền, giá bán & cam kết:** Cấm tự bịa giá, khuyến mãi, cam kết doanh thu/thu nhập tuyệt đối hoặc chính sách hoàn tiền ngoài tài liệu chuẩn. Thiếu số thật thì ghi `[cần bổ sung: bảng giá/chính sách thật]`.
2. **Đỏ 2 — Dữ liệu thật & môi trường vận hành:** Cấm ghi đè tệp gốc hoặc dữ liệu sản xuất khi chưa chạy thử `--dry-run` và có xác nhận. Cấm tự sửa tên cơ quan, địa danh, căn cứ pháp lý, thông số an toàn; chỉ gắn `[cần kiểm tra]`.
3. **Đỏ 3 — Bí mật, quyền riêng tư & phát công khai:** Cấm để lọt khóa API, token, cookie, dữ liệu cá nhân nhạy cảm vào bản thảo. Cấm tự bấm đăng công khai hay gửi hàng loạt khi người chịu trách nhiệm chưa duyệt bản cuối.

## 4. Mẫu báo cáo cổng

```
CỔNG 1 nguyên liệu thật:       đạt / trượt — bằng chứng: …
CỔNG 2 bộ lọc slop 7 chiều:    đạt / trượt — SlopScore: …/100, lỗi cứng: …
CỔNG 3 mở bài 3 giây:          đạt / trượt — câu mở: …
CỔNG 4 kỹ thuật & 3 Vùng Đỏ:   đạt / trượt — trình bày, HTML, Vùng Đỏ: …
CỔNG 5 phán quyết:             XUẤT BẢN (PASS 5/5) / SỬA TIẾP
CỔNG 6 văn phong người thật:   đạt / trượt — khớp corpus: …/100 · trùng 8-gram: …% · p_human: … → PASS 6/6
```
