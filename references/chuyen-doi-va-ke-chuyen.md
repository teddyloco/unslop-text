# Chuyển đổi, bán hàng trực tiếp và kể chuyện không mùi AI

Áp dụng cho: trang bán hàng (sales page), trang đích (landing page), thư chào hàng, bài viết xây dựng niềm tin, chuỗi email/tin nhắn nuôi dưỡng, kịch bản video bán hàng hoặc kể chuyện thương hiệu.

Mục tiêu: **bán hàng sắc bén bằng cấu trúc tâm lý thật và bằng chứng thật, tuyệt đối không trượt sang sáo ngữ quảng cáo hay giọng AI phóng đại.** Mọi thành phẩm đều phải qua `python3 scripts/unslop_cli.py gate <file> --genre sales`.

---

## 1. Bước 0 trước khi viết một chữ nào: ICP Insight & 5 Mức Nhận Biết

Không bao giờ viết cho "mọi người". Áp dụng **Luật 1 bài = 1 chân dung khách hàng (1 ICP)**.

### 1.1. Chẩn đoán Chân dung Khách hàng (ICP) & Ngôn ngữ thật (VoC)
Trước khi đặt bút, điền đủ 5 mảnh bằng lời khách hàng thật (từ bình luận, tin nhắn, cuộc gọi hỗ trợ — không đoán suông):
1. **Việc họ đang cố hoàn thành (Job-to-be-done):** công việc chức năng, cảm xúc và xã hội họ muốn xong trong quý này.
2. **Nỗi đau thật lúc 2 giờ sáng (Bleeding Neck):** chi phí ẩn, lỗi lặp lại, cảm giác bế tắc họ ngại nói ra.
3. **Cách cũ đã thử nhưng hỏng:** họ đã mua/làm gì trước đây và tại sao nó gãy?
4. **3 câu nghi ngờ lớn nhất:** rào cản khiến họ chưa trả tiền (giá, thời gian, sợ không làm được, sợ bị lừa).
5. **Từ ngữ nguyên văn của khách (Voice of Customer):** giữ nguyên cách họ gọi tên vấn đề; không dịch lại thành tiếng "quản trị học" khô cứng.

### 1.2. 5 Mức Nhận Biết Khách Hàng (Awareness Levels)
Viết sai tầng nhận biết là lỗi đốt ngân sách tốn kém nhất:

| Tầng | Trạng thái người đọc | Điểm mở đầu bắt buộc |
|---|---|---|
| 1. Chưa biết vấn đề | Chưa nhận ra mình đang mất tiền/thời gian | Mở bằng một sự thật bất ngờ, câu chuyện đời thật hoặc số liệu giật mình |
| 2. Biết nỗi đau | Đang mệt vì vấn đề nhưng chưa rõ lối ra | Tả chính xác triệu chứng để họ thấy mình trong đó (hiệu ứng soi gương) |
| 3. Biết nhóm giải pháp | Đang so sánh các phương án khác nhau | Trình bày cơ chế khác biệt và lý do cách cũ thất bại |
| 4. Biết sản phẩm của bạn | Đã theo dõi, còn lưỡng lự niềm tin/giá | Đưa ca thực tế, xử lý 3 câu phản đối, đảo ngược rủi ro |
| 5. Sẵn sàng mua | Chỉ chờ lý do hành động ngay | Nói thẳng gói ưu đãi, cách nhận và thời hạn thật |

---

## 2. Đề xuất giá trị (Value Proposition) & Phương trình Offer không thể từ chối

### 2.1. Khung Value Proposition (Khớp 1–1)
Mỗi tính năng nêu ra phải nối thẳng với một nỗi đau hoặc kết quả cụ thể của khách, gói gọn trong một câu rõ ràng:

> *Dành cho [nhóm ICP cụ thể] đang gặp [nỗi đau đo được], giải pháp giúp [kết quả cụ thể] trong [mốc thời gian thật] mà không phải [rào cản/hy sinh họ ghét nhất], nhờ [cơ chế khác biệt].*

Nếu câu này chứa chữ như "toàn diện", "tối ưu hóa", "đẳng cấp", "nâng tầm" → **viết lại ngay**.

### 2.2. Phương trình Giá trị & Cấu trúc Offer Giá Trị Cao
Giá trị cảm nhận của một lời chào hàng tăng khi tăng tử số và ép mẫu số về sát 0:

```
Giá trị = (Kết quả mơ ước × Độ tin chắc sẽ đạt được) ÷ (Thời gian chờ × Công sức & Hy sinh)
```

Cấu trúc trình bày Offer rõ ràng, minh bạch (tuân thủ Vùng Đỏ 1 — không bịa số liệu hay FOMO giả):
1. **Sản phẩm lõi:** giải quyết trực diện vấn đề chính.
2. **Xếp tầng giá trị (Value Stack):** tách từng phần hỗ trợ/tài liệu/mẫu sẵn giải quyết đúng từng rào cản phụ; ghi giá trị quy đổi hợp lý nếu có căn cứ, không kê khống.
3. **Bằng chứng cụ thể:** ca thực tế, ảnh chụp quy trình thật, thông số trước/sau. Thiếu bằng chứng thật thì đánh dấu `[cần bổ sung: bằng chứng thật]`.
4. **Đảo ngược rủi ro (Risk Reversal):** cam kết hoàn tiền, dùng thử, bảo hành hoặc điều kiện đồng hành thật sự thực hiện được.
5. **Một lời kêu gọi hành động duy nhất (1 CTA):** nói rõ bấm vào đâu, mất bao lâu, bước tiếp theo xảy ra điều gì.

---

## 3. Khung Copywriting Phản Hồi Trực Tiếp 5 Bước (Bẻ gãy phòng thủ)

Dùng cho thư bán hàng dài, bài quảng cáo chuyển đổi cao, hoặc phần dẫn của trang bán hàng:

1. **Móc nghịch lý (Counter-Intuitive Hook):** đi ngược niềm tin đám đông đang làm theo nhưng không ra kết quả. Ví dụ: *"Đừng cố đăng bài mỗi ngày nếu 2 dòng đầu chưa trả lời vì sao người lạ phải dừng tay."*
2. **Chọc đúng nỗi đau thầm kín (Hidden Bleeding Neck):** tả bằng chi tiết đời thực (giờ giấc, bảng tính, tin nhắn bỏ sót, cảm giác làm mãi không gọn), không nói nỗi đau trừu tượng.
3. **Chỉ kẻ thù chung & giải tội (Common Enemy & Absolution):** nói rõ vấn đề không nằm ở việc họ kém, mà do công cụ/quy trình cũ hoặc cách làm sai cấu trúc.
4. **Cơ chế mới độc bản (New Mechanism):** đặt tên rõ ràng cho cách vận hành mới và giải thích ngắn gọn vì sao nó giải quyết được điểm nghẽn mà cách cũ bó tay.
5. **Lời đề nghị không rủi ro & CTA gọn (No-Brainer Offer):** chốt gói, điều kiện bảo vệ người mua, và đúng 1 bước hành động tiếp theo.

---

## 4. Khung Kể Chuyện Chuyển Đổi (Storytelling Thực Chiến)

### 4.1. Nguyên lý cốt lõi: Kể chuyện ≠ Kể lể
Tránh hai bẫy phá hỏng bài kể chuyện:
- **Tâm lý nạn nhân:** than vãn, đổ lỗi cho hoàn cảnh mà không có quyết định thay đổi.
- **Tâm lý khoe khoang:** kể thành tích nhưng không cho thấy vấp ngã và bài học người đọc dùng được.

### 4.2. Ba dạng câu chuyện kinh doanh cốt lõi
1. **Tìm lý do (Finding Your Why):** từng tin/làm theo cách X → gặp mâu thuẫn thật → quyết định đổi hướng → lý do theo đuổi công việc hiện tại. (Hợp bài nhân hiệu, trang Giới thiệu.)
2. **Hành trình chế tạo giải pháp (Inventor's Journey):** chạm bế tắc X → nghi ngờ "chắc có cách gọn hơn" → thử phương án A/B/C và thất bại thật → tạo ra cơ chế Y → kết quả đo được. (Hợp ra mắt sản phẩm, trang bán hàng, pitch.)
3. **Bài học trả giá (Lesson Learned):** từng đứng đúng chỗ người đọc đang đứng → trả giá cụ thể vì sai lầm → đúc rút 1 nguyên lý ngắn → chia sẻ để người đọc không vấp lại. (Hợp bài MXH, chuỗi email nuôi dưỡng.)

### 4.3. Khung kịch bản 6 nhịp (Áp cho bài viết, email & video 45–90s)
1. **Hook (1,5–3 giây / 1–2 dòng đầu):** nghịch lý, con số phản trực giác, câu hỏi thật hoặc hé lộ kết quả — bắt buộc gieo một vòng lặp tò mò.
2. **Bối cảnh (Premise — 2–4 câu):** đặt mốc thời gian, nơi chốn, nhân vật cụ thể ("quay phim được").
3. **Xung đột leo thang (Conflict):** đẩy tới điểm chạm đáy với chi tiết giác quan thật; không vội giải quyết sớm.
4. **Quyết định & Hành động (Resolution):** bước ngoặt do nhân vật tự nhận trách nhiệm và làm một việc cụ thể.
5. **Phần thưởng / Insight (Reward — 1–2 câu):** một nguyên lý sắc bén, khớp trực tiếp với giá trị cốt lõi sản phẩm.
6. **Kết nối & 1 CTA tự nhiên (Conclusion):** giới thiệu giải pháp như bước hệ thống hóa từ bài học trên; chỉ 1 lời mời gọn, không thúc ép thô.

### 4.4. Trục biên tập 4 cấp độ chất lượng
- **Cấp 1 (Nhạt):** thông tin chung chung, ai viết cũng giống nhau → bỏ.
- **Cấp 2 (Khoe):** liệt kê thành tích nhưng người đọc không mang về được gì → sửa.
- **Cấp 3 (Có quan điểm):** có góc nhìn rõ nhưng thiếu chất liệu đời thật → bổ sung ca cụ thể.
- **Cấp 4 (Đạt chuẩn xuất bản):** chi tiết thật + vấp ngã/ma sát thật + bài học rõ + 1 bước người đọc làm thử được trong ≤ 10 phút.

---

## 5. Kiến trúc Trang Bán Hàng (Sales Page 8 Khối) & Chuỗi Chăm Sóc 70/30

### 5.1. Trang bán hàng 8 khối chuẩn chuyển đổi
1. **Đầu trang (Hero):** 1 câu định vị ICP + kết quả cụ thể + bằng chứng gần nhất + 1 nút hành động chính.
2. **Soi gương nỗi đau:** 3–4 tình huống đời thực khách hàng đang vướng.
3. **Kẻ thù chung & Cơ chế mới:** giải thích vì sao cách cũ kẹt và cơ chế mới xử lý khác ở đâu.
4. **Quy trình / Cấu trúc giải pháp:** cho thấy rõ bên trong gồm những gì, từng bước vận hành ra sao.
5. **Bằng chứng & Ca thực tế:** số liệu thật, ảnh chụp thật, trích lời thật (thiếu → `[cần bổ sung]`).
6. **Xếp tầng Offer & Minh bạch giá:** giá trị từng phần, ai phù hợp và **ai KHÔNG phù hợp**.
7. **Đảo ngược rủi ro & FAQ xử lý 3–5 câu nghi ngờ lớn nhất.**
8. **Chốt cuối trang:** tóm tắt ngắn gọn kết quả + 1 CTA duy nhất.

### 5.2. Chuỗi Email / Tin nhắn nuôi dưỡng 70/30
- Tỉ lệ **70% giá trị thật** (câu chuyện, checklist, mẫu làm thử, phá 1 định kiến) — **30% lời mời rõ ràng**.
- Mỗi email/tin chỉ mang **1 ý chính và 1 CTA**; tự dừng chuỗi chào hàng khi người nhận đã hoàn tất đăng ký.

---

## 6. Bảng Tra 14 Công Thức Copywriting Kinh Điển & 4 Phong Cách Kể Chuyện

### 6.1. Bảng chọn nhanh 14 công thức Copywriting (áp luật 0 AI slop cho mọi ô)

| Công thức | Nhịp triển khai | Phù hợp nhất |
|---|---|---|
| **AIDA** | Attention → Interest → Desire → Action | Bài quảng cáo, landing page tiêu chuẩn |
| **PAS** | Problem → Agitate (bằng chi tiết thật, không hù dọa giả) → Solution | Bài đánh trúng nỗi đau cấp bách, bài ngắn |
| **BAB** | Before (hiện trạng kẹt) → After (kết quả đo được) → Bridge (cơ chế nối) | Case study, bài kể chuyển hóa thực tế |
| **FAB** | Feature → Advantage → Benefit (gắn thẳng công việc khách làm hằng ngày) | Mô tả tính năng sản phẩm, bảng gói dịch vụ |
| **4Cs** | Clear (rõ) → Concise (gọn) → Compelling (thuyết phục) → Credible (có chứng cứ) | Email B2B, tin nhắn chốt đơn, UX copy |
| **SLAP** | Stop (dừng mắt) → Look (giữ đọc) → Act (hành động) → Purchase (mua) | Caption ngắn, quảng cáo chuyển đổi nhanh |
| **ACC** | Awareness → Comprehension → Conviction | Giải thích sản phẩm kỹ thuật / dịch vụ mới |
| **5W1H** | Who · What · Where · When · Why · How | Thông báo ra mắt, sự kiện, quy trình rõ ràng |
| **SSS** | Star (nhân vật thật) → Story (xung đột thật) → Solution (bước giải) | Bài kể chuyện bán hàng tự nhiên |
| **Hook-Value-CTA** | Móc 2 dòng → 1 giá trị làm được ngay → 1 bước tiếp theo | Bài MXH ngắn, video 30–60 giây |
| **PPPP** | Picture (vẽ cảnh) → Promise (hứa đúng năng lực) → Prove (chứng minh) → Push (mời chốt) | Thư chào hàng dài, kịch bản VSL |
| **COC** | Challenge (thách thức) → Outcome (kết quả) → Catalyst (đòn bẩy) | Case study B2B, trang giới thiệu giải pháp |
| **Storytelling 6 nhịp** | Hook → Bối cảnh → Xung đột → Bước ngoặt → Bài học → 1 CTA | Bài nhân hiệu, chuỗi nuôi dưỡng dài hạn |
| **Funnel 3 tầng** | Lạnh (nhận diện nỗi đau) → Ấm (cơ chế & ca thật) → Nóng (Offer + đảo ngược rủi ro) | Toàn bộ chuỗi quảng cáo → trang đích → chăm sóc |

### 6.2. Bốn phong cách viết & tin nhắn chuyển đổi thực chiến
1. **Phản hồi trực tiếp phá rào cản niềm tin (Direct Response Belief-Shifting):** không chê khách sai — chỉ ra lỗi nằm ở công cụ/quy trình cũ; tập trung thẳng vào kết quả đo được và tháo từng rào cản (giá, thời gian, sợ làm không nổi).
2. **Kể chuyện điện ảnh 4 bước (Cinematic Story):** mở bằng 1 việc đang xảy ra, có đồ vật, tiếng nói thật (không dựng "chiều thứ ba, 3 giờ…") → chỗ vướng thật → chuyện sau đó ra sao → hết chuyện là dừng. Khúc "vỡ lẽ ra" chỉ kể khi nó có thật: bài AI dùng khúc này gấp đôi người thật.
3. **Tin nhắn tâm tình tri kỷ (Warm Peer Letter):** hạ cái tôi, không dùng thuật ngữ cao siêu, viết như người làm nghề đi trước ngồi kể lại một chuyện có thật cho người quen nghe; hợp Zalo/Email/DM chăm sóc.
4. **Thẩm quyền tĩnh lặng (Quiet Authority):** quan sát vi mô rất nhỏ → tự soi chiếu không né khuyết điểm → lật góc nhìn → lối mở gọn sâu, không hô hào khẩu hiệu.

### 6.3. Khung Kịch Bản Cuộc Gọi Bán Hàng (Sales Call) & Video Bán Hàng (VSL)
- **Sales Call 5 chặng:** (1) Mở đầu tự nhiên xác nhận mục tiêu buổi nói chuyện → (2) Hỏi sâu hiện trạng, điểm nghẽn và chi phí đang trả nếu giữ nguyên → (3) Vẽ đích đến thực tế trong 30–90 ngày → (4) Trình bày gói khớp đúng 1–1 nhu cầu vừa nghe + nói rõ giá thẳng thắn không vòng vo → (5) Xử lý thắc mắc thật và chốt 1 bước kế tiếp.
- **VSL 5 nhịp không mùi AI:** Hook phản trực giác (≤ 15 giây) → Kể ca thật & lý do cách cũ kẹt → Cơ chế giải quyết cốt lõi → Bằng chứng + xếp tầng Offer minh bạch → Đảo ngược rủi ro + 1 CTA duy nhất.

### 6.4. Bài Bán Hàng Ít Tương Tác Nhưng Chuyển Đổi Cao (Low-Viral High-Conversion)
Nhiều bài bán gói tư vấn, khóa thực hành hoặc dịch vụ giá cao chỉ có rất ít lượt thích/bình luận công khai nhưng vẫn đều đặn tạo tin nhắn 1:1 và đơn hàng — vì người mua chi lớn thường đọc kỹ trong im lặng rồi mới chủ động liên hệ. Năm nguyên tắc chưng cất từ bài bán hàng thực tế:

1. **Đường cong cố vấn 4 nhịp (Chẩn đoán → Giải oan → Khung vật lý → Tự chọn):** mở bằng một cảnh ma sát thật hoặc câu hỏi chỉ thẳng điểm vỡ quy trình (không khoe thành tích trước); tách lỗi khỏi năng lực/đạo đức của người đọc (thiếu khung hoặc sai thứ tự, không phải lười hay kém); quy khái niệm trừu tượng về **một ẩn dụ vật lý tự chứng minh** (xây nền từ móng, bác sĩ khám trước khi kê đơn, dựng đường ống thay vì gánh lẻ); cuối cùng trao quyền tự quyết thay vì thúc ép.
2. **Lộ cách tư duy, không tự dán nhãn chuyên gia:** mổ một quyết định khó, một sai lầm trả giá có số thật hoặc lý do bác bỏ lối làm đại trà. Chọn phe rõ và nêu thẳng **ai chưa phù hợp / chưa nên mua** để tự lọc tệp trước khi nhắn 1:1.
3. **Nhắm đúng 1 người mua âm thầm, ưu tiên chiều sâu hơn độ phủ:** chấp nhận người lướt vui bỏ qua; chọn đúng một bối cảnh cụ thể và gỡ dứt điểm một nút thắt cầm tay (đo bằng số giờ, chi phí rò rỉ, bước làm thử cụ thể).
4. **Hữu hình hóa lời hứa & thắng lợi nhỏ trước gói sâu:** đổi câu hứa trừu tượng thành vật thể, thời lượng, con số trước/sau hoặc ví dụ gần tầm người đọc. Khi kéo về kênh riêng (nhóm cộng đồng, email, tin nhắn), hạ bước đầu xuống thao tác rất nhẹ để trao một mẫu/công cụ dùng ra việc ngay trước khi giới thiệu gói giá cao; luôn nói rõ giới hạn cam kết.
5. **Tách chữ người bán hàng thật khỏi khuôn bán hàng AI:** giữ nhịp câu lệch, tự thoại ngắn trong ngoặc đơn, khẩu ngữ vừa phải và chi tiết chưa hoàn hảo; cắt sạch chuỗi phủ định đối xứng (*"Sai."*, *"Không phải X. Mà là Y."*), triết lý vô nhân xưng đều nhịp, dấu gạch ngang dài lặp đều, emoji phễu dày đặc và bố cục đóng hộp lặp nguyên xi qua nhiều bài liền.

## 7. Kiểm định bắt buộc trước khi xuất

Chạy hai lệnh sau trên bản thảo (Markdown hoặc HTML):

```bash
python3 scripts/unslop_cli.py lint salespage.html --genre sales
python3 scripts/unslop_cli.py gate salespage.html --genre sales
```

Đạt khi: `SlopScore ≤ 25`, `0 lỗi cứng`, vượt `5/5 cổng xuất bản`, không bịa số liệu hay cam kết Vùng Đỏ 1.
