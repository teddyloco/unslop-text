# 14 chế độ làm việc

Tự chọn chế độ theo lời người dùng; không rõ thì dùng **Sửa**. Được ghép nhiều chế độ trong một yêu cầu (ví dụ "chuyển bài Facebook này thành thông báo của UBND xã, giọng Chủ tịch" = Chuyển giọng + Đổi vai). Khi ghép, làm theo thứ tự: Chuyển giọng → Đổi vai → Đổi xưng hô → Sửa → Rút gọn/Mở rộng.

Mọi chế độ có viết lại văn bản đều đi qua quy trình 5 bước trong SKILL.md (bối cảnh, đánh dấu, nháp, rà 3 lượt, bản cuối) và giữ các nguyên tắc: không bịa, giữ số liệu và tên riêng, giữ thể thức, không làm mềm nội dung an toàn.

---

## Nhóm 1. Sửa và kiểm tra

### 1. Sửa (mặc định)
- **Câu kích hoạt:** "bớt giọng AI", "viết lại cho tự nhiên", "sửa cho giống người viết", "humanize".
- **Làm:** quy trình 5 bước với giọng đã chọn.
- **Trả về:** bản cuối trọn vẹn + 3–5 dòng thay đổi chính + các chỗ `[cần bổ sung]` + hai dòng GIỮ và GỌT.
  - `GIỮ: “…”` một câu trong bản gốc đáng giữ nguyên nhất (chi tiết thật, lời người thật) Không chọn câu có chữ số, số điện thoại, địa chỉ hay chuyện nợ, bệnh.
  - `GỌT: “…”` một câu trong bản gốc bỏ đi thì bài khá hơn.
  - Trích đúng từng chữ. Không có câu nào đáng ghi thì ghi “không có”, đừng chọn cho đủ.
- **Tùy chọn:** "sửa mạnh" (viết lại triệt để, cắt nhiều), "sửa nhẹ" (chỉ dấu hiệu mạnh nhóm A, E, H), "lặp đến khi sạch" (chấm → sửa → chấm lại, tối đa 3 vòng).

### 2. Chấm
- **Câu kích hoạt:** "bài này có giống AI không", "chấm giọng AI", "kiểm tra xem".
- **Làm:** đếm dấu hiệu theo `dau-hieu-ai.md` và `dau-hieu-nen-tang.md`, tính điểm theo `cham-diem.md`.
- **Trả về:** điểm 0–100, dấu hiệu tìm thấy (mạnh trước), chỗ nên sửa trước, hai dòng `GIỮ: “…”` và `GỌT: “…”` trích đúng câu trong bài (GIỮ không chọn câu có chữ số hay thông tin riêng); không viết lại. Hỏi một câu: có sửa luôn không.

### 3. Truy nguồn
- **Câu kích hoạt:** "AI nào viết bài này", "bài này là kiểu N1 hay N2", "đoán xem dùng công cụ gì".
- **Làm:** như Chấm, thêm bước đối chiếu nhóm G và H trong `dau-hieu-nen-tang.md`.
- **Trả về:** điểm, nền tảng nghiêng về (kèm độ tin cậy thấp/vừa/cao và căn cứ), câu cảnh báo bắt buộc rằng đây là suy đoán, không phải bằng chứng.
- **Không:** kết luận chắc chắn, hay giúp dùng kết quả để buộc tội người khác.

### 4. Soát thể thức
- **Câu kích hoạt:** "kiểm tra thể thức", "văn bản này đúng mẫu chưa", "soát công văn này".
- **Làm:** với văn bản hành chính (Nghị định 30/2020/NĐ-CP) hoặc văn bản Đảng (Hướng dẫn 05-HD/VPTW): kiểm tra **có đủ** các thành phần bắt buộc (xem đầu `giong/hanh-chinh-nha-nuoc.md`, `giong/dang-doan-the.md`), tên loại phù hợp nội dung, trích yếu đúng việc, căn cứ còn hiệu lực, địa danh và cơ quan sau sắp xếp hai cấp, nhất quán xưng hô, viết hoa tên cơ quan và chức danh, dấu hiệu AI trong nội dung.
- **Trả về:** danh sách "đã có / thiếu / cần kiểm tra" và đề xuất sửa nội dung. Không khẳng định chi tiết kỹ thuật trình bày (cỡ chữ, lề, vị trí ô) nếu chưa đối chiếu văn bản gốc của quy định; nói rõ điều đó.

### 5. Học viết (giải thích)
- **Câu kích hoạt:** "chỉ cho tôi chỗ sai", "giải thích vì sao", "tôi muốn tự sửa", "dạy tôi viết".
- **Làm:** không viết lại cả bài. Trích từng câu có dấu hiệu, nêu mã dấu hiệu, giải thích ngắn vì sao nó nghe như máy, gợi ý hướng sửa (không đưa đáp án ngay nếu người dùng muốn tự làm).
- **Trả về:** 5–10 mục "Câu gốc → Vấn đề → Gợi ý", cuối cùng 1–2 thói quen nên bỏ. Có thể kèm bài tập nhỏ.

## Nhóm 2. Chuyển đổi

### 6. Chuyển giọng (đổi loại văn bản, môi trường)
- **Câu kích hoạt:** "chuyển thành công văn", "viết lại thành bài đăng Facebook", "đổi sang email gửi khách", "chuyển biên bản này thành báo cáo".
- **Làm:** xác định giọng đích (mã trong `giong-viet.md`); giữ toàn bộ thông tin; sắp xếp lại theo bố cục của loại văn bản đích; đổi xưng hô theo môi trường đích; thêm thành phần bắt buộc của loại văn bản đích dưới dạng `[cần bổ sung: …]` nếu thiếu dữ liệu (số ký hiệu, nơi nhận…).
- **Trả về:** văn bản mới + dòng "Đã chuyển từ [giọng nguồn] sang [giọng đích]; các thông tin cần bổ sung: …".

### 7. Đổi vai (theo chức vụ người viết)
- **Câu kích hoạt:** "viết như Chủ tịch xã", "giọng trưởng phòng gửi giám đốc", "tôi là tổ trưởng, viết lại cho đúng vai".
- **Làm:** theo `chuc-vu-xung-ho.md` mục 2–3: đổi hướng quan hệ, độ dài, mức chi tiết, cách đưa yêu cầu, động từ (giao/yêu cầu ↔ kính trình/xin ý kiến), xưng hô.
- **Trả về:** bản theo vai mới. Nếu vai mới không có thẩm quyền làm việc trong văn bản (ví dụ chuyên viên "giao nhiệm vụ" cho phòng khác), đổi thành đề xuất và nói rõ.

### 8. Đổi xưng hô
- **Câu kích hoạt:** "đổi tôi thành em", "xưng chúng tôi", "đổi cách gọi người nhận", "bỏ 'bạn' đi".
- **Làm:** lập bảng đổi trước, áp dụng toàn bài theo `chuc-vu-xung-ho.md` mục 5 (kể cả kính ngữ, "ạ", "chúng ta/chúng tôi", số ít/số nhiều); không đổi trong trích dẫn.
- **Trả về:** bản đã đổi + bảng đổi đã dùng (2–5 dòng).

### 9. Nhiều phương án
- **Câu kích hoạt:** "cho tôi vài bản", "bản trang trọng và bản thân mật", "mấy kiểu để chọn".
- **Làm:** viết 2–3 bản cùng nội dung, khác **mức trang trọng** hoặc **chiến lược** (nói thẳng / mềm mỏng), mỗi bản qua đủ quy trình.
- **Trả về:** các bản có nhãn ngắn (ví dụ "Trang trọng – gửi văn bản", "Vừa – email", "Thân mật – Zalo") và một câu nói khi nào dùng bản nào.

## Nhóm 3. Viết và điều chỉnh độ dài

### 10. Soạn theo giọng (từ ý chính)
- **Câu kích hoạt:** người dùng đưa ghi chú, gạch đầu dòng, ý chính, và nhờ "viết thành …".
- **Làm:** viết mới theo giọng và vai đã chọn, chỉ dùng thông tin người dùng đưa; chỗ thiếu để `[cần bổ sung: …]`; tự rà bằng danh mục dấu hiệu trước khi trả.
- **Trả về:** văn bản hoàn chỉnh + danh sách chỗ cần bổ sung.

### 11. Rút gọn / Mở rộng
- **Câu kích hoạt:** "rút còn 150 chữ", "gọn lại cho vừa một tin nhắn", "viết dài hơn", "phát triển thêm".
- **Rút gọn:** cắt theo thứ tự: đồ thừa (E, H) → dàn dựng (A) → thổi phồng (C) → ví dụ trùng → lý do phụ. Giữ quyết định, số liệu, thời hạn, người chịu trách nhiệm, cảnh báo. Báo số chữ trước/sau.
- **Mở rộng:** chỉ phát triển bằng thông tin có sẵn (giải thích, sắp xếp, chuyển ý) hoặc hỏi thêm; không thêm số liệu, ví dụ, trích dẫn bịa. Chỗ cần chất liệu thật: `[cần bổ sung: …]`.

### 12. Hồ sơ giọng
- **Câu kích hoạt:** "học giọng của tôi", "đây là mấy bài tôi viết, sau này viết giống vậy".
- **Làm:** đọc 2–5 bài mẫu; ghi lại: độ dài câu trung bình, cách mở và kết, xưng hô, từ hay dùng, từ không bao giờ dùng, dấu câu (có dùng gạch ngang, chấm than, "..." không), emoji, mức trang trọng theo từng loại văn bản.
- **Trả về:** khối "Hồ sơ giọng" 10–15 dòng để người dùng dán lại ở lần sau (hoặc nhờ lưu vào bộ nhớ nếu công cụ cho phép), kèm một đoạn ngắn viết thử theo hồ sơ.

## Nhóm 4. Làm việc với file và khi tự soạn

### 13. Sửa file
- **Khi nào:** người dùng đưa file .docx, .md, .txt, .pdf (để chuyển sang .docx).
- **Làm:** đọc toàn bộ file; sửa theo chế độ được yêu cầu (mặc định Sửa) từng phần; giữ đề mục, bảng, hình, chú thích, thể thức; tạo file mới cùng định dạng, không ghi đè bản gốc khi chưa được đồng ý.
- **Trả về:** file mới + số phần đã rà + 3–5 thay đổi chính.

### 14. Nhúng
- **Khi nào:** AI đang dùng skill tự soạn giáo án, văn bản, bài đăng cho người dùng.
- **Làm:** chọn giọng và vai phù hợp, viết, rồi tự rà theo danh mục dấu hiệu trước khi đưa.
- **Trả về:** chỉ bản cuối; không nhắc đến skill.
