# 14 Khuôn Viết, Nhịp Spacing, Ngôn Ngữ Hình Ảnh & Học Spacing DNA từ Bài User (`AR-01` – `AR-14`)

Chưng cất định lượng từ bộ mẫu dài hạn **657 bài viết thật (gồm 549 bài đa mảng + 108 bài thực chiến TMĐT/P&L)** cùng **42 ảnh thực tế** và đối chiếu hàng nghìn bài viết chuyển đổi chuẩn quốc tế. Mọi thông số đều đo bằng chính engine `unslop-text`, giúp chuẩn hóa **hơi thở, khoảng trắng, độ bất đối xứng đoạn, ảnh đi kèm và lớp tâm lý phía sau câu chữ**.

Tra cứu và đối chiếu tự động bằng CLI:

```bash
python3 scripts/unslop_cli.py archetype list
python3 scripts/unslop_cli.py archetype show AR-14
python3 scripts/unslop_cli.py archetype match draft.md --target-id AR-14
python3 scripts/unslop_cli.py voice-pack learn my-voice ./bai-viet-that/
```

---

## 1. Bảy phát hiện định lượng cốt lõi (TOP 10% Viral vs BOTTOM 50% trên 549 bài)

1. **Kết bài bằng câu hỏi xin bình luận (`?`) = 0% ở 6/7 nhóm TOP 10% viral.** Bài được chia sẻ mạnh nhất (gấp 20–249 lần nhóm dưới) kết bằng câu chốt tĩnh, nhận định dư âm hoặc bước hành động rõ — không kết bằng "Bạn nghĩ sao? Bình luận bên dưới nhé!".
2. **Độ bất đối xứng đoạn (`bSD`) và dao động nhịp câu (`CV`) quyết định chiều sâu giữ chân:**
   - Nhóm bài bình dân/phản biện/kỹ thuật đạt đỉnh viral đều đẩy **`CV` lên `0,46 – 0,60`** và `bSD ≥ 11–14`.
   - Nhóm tự sự sâu đạt đỉnh chia sẻ (gấp >200 lần nhóm dưới) có **`bSD = 44,3`** (xen câu đơn 5 từ với đoạn văn xuôi giàu chi tiết 90–120 từ).
3. **Emoji gần về 0:** 0,0 emoji xuyên suốt 80/80 bài ở nhóm tư duy tối giản; xu hướng dài hạn ở nhóm kỹ thuật hệ thống cắt giảm emoji gần 3 lần (`1,4 → 0,5`).
4. **Hai chiến lược ảnh đối lập rõ ràng theo bản chất bài:**
   - Nhóm kỹ thuật & kiến trúc hệ thống (`AR-01`, `AR-02`): **100% bài TOP 10% viral kèm ảnh chứng cứ thật** (terminal, sơ đồ, benchmark highlight).
   - Nhóm tư duy nhịp đôi, chẩn đoán thời sự & tâm lý đại chúng (`AR-03`, `AR-06`, `AR-07`): **62–86% bài TOP 10% viral chạy thuần chữ không cần ảnh** — câu chữ tự đứng vững nhờ khoảng trắng và độ sắc của ý.
5. **Diễn biến theo thời gian (Longitudinal Shift):** các kênh thực chiến đều dịch chuyển theo hai hướng rõ: (a) bài thuần chữ/phân tích tăng độ sâu từ 60–70 từ lên 130–250 từ; (b) bài kiến trúc kỹ thuật nén chữ ngắn hơn một nửa (`103 → 48 từ`) và dồn thông tin vào sơ đồ/ảnh thật (`78% → 98%`).
6. **SlopScore tự nhiên của 7/7 nhóm viết thật chỉ nằm trong `2,1 – 10,5 / 100`** — xác nhận văn người viết thật gần như không chứa sáo ngữ AI.
7. **Không nhét đường link bán hàng trong thân bài mạng xã hội:** tài nguyên/mã nguồn đặt gọn ở bình luận hoặc dòng tái bút.

---

## 2. Ma trận 14 Khuôn Viết & Thông Số Định Lượng (`AR-01` → `AR-14`)

| Mã | Khuôn viết | Vùng từ TOP 10–20% | Từ/khối | `bSD` mục tiêu | `CV` nhịp | Emoji | Tỷ lệ ảnh TOP & chuẩn ảnh | Cơ chế tâm lý phía sau |
|---|---|---:|---:|---:|---:|---:|---|---|
| `AR-01` | Kỹ sư thực chiến & phản biện kỹ thuật | 150–420 | 16–30 | ≥ 8 (đỉnh 13) | ≥ 0,40 (đỉnh 0,60) | 0–2 | **100%** — Screenshot highlight 1–2 dòng, hóa đơn/benchmark thật | Da thịt thật, dám tự cười lỗi mình |
| `AR-02` | Kiến trúc sư hệ thống & sổ tay thông số | 50–220 *(hoặc sổ tay >1.000)* | 18–32 | ≥ 8 (đỉnh 14) | ≥ 0,28 | 0–1 | **100%** — Terminal/TUI thật, sơ đồ 3 tầng, README mã nguồn | Tiện ích lưu trữ (share-to-save ×24) |
| `AR-03` | Tư duy sâu & Khoảng thở tối giản | 85–180 *(luận 400–550)* | 14–32 | ≥ 7 | ≥ 0,30 | **0** | 38% (nhịp đôi thuần chữ) / 75% (sơ đồ 2 cột >70% khoảng trắng) | Khoảng nghỉ nhận thức, trưởng thành thầm lặng |
| `AR-04` | Thẩm quyền tĩnh lặng & Tự sự sâu | 900–1.800 | 38–62 | **≥ 20 (đỉnh 44)** | ≥ 0,40 | 0–1 | 50–78% — Ảnh đời thường mộc 100% tự chụp, 0 filter, 0 text | Phép thử bản sắc, chi tiết giác quan độc nhất |
| `AR-05` | Hệ thống kỷ luật & Nén ý 1–3–1 | 50–140 *(kể 300–450)* | 12–26 | ≥ 7 | ≥ 0,38 (đỉnh 0,50) | 0–1 | 43–80% — Ảnh xác nhận hành động thật (Proof-of-Work) | Rõ nét trong 5 giây đọc lướt |
| `AR-06` | Chẩn đoán thực chiến & Chủ DN | 120–360 | 24–40 | ≥ 9 | ≥ 0,35 (đỉnh 0,46) | 0–1 | 29–55% — Thuần chữ áp đảo; nếu có ảnh thì ảnh hiện trường thật | Người phát ngôn thay tiếng lòng lúc nóng |
| `AR-07` | Lạ hóa đời thường & Tâm lý đại chúng | 140–380 | 15–26 | ≥ 8 (đỉnh 14) | ≥ 0,38 (đỉnh 0,56) | 0–1 | **14%** — 86% thuần chữ không cần ảnh | Kỹ thuật lạ hóa (defamiliarization), ngang hàng |
| `AR-08` | Bản đồ ý tưởng & Phễu Cộng đồng → SP | 120–300 *(thư >1.000)* | 10–22 | ≥ 6 | ≥ 0,32 | **0** | Sơ đồ 1 trang, ma trận 2×2 đơn sắc | Hào phóng bản đồ tư duy miễn phí (APAG / ACP) |
| `AR-09` | Kịch bản Video nói tự nhiên (30–90s) | 75–210 | 8–22 | ≥ 5 | ≥ 0,30 | **0** | Cảnh mở 3 giây thật + câu thoại ngắn ≤ 28 từ dễ đọc thành tiếng | Nhịp thở khẩu ngữ 100%, cắt sạch văn viết sách |
| `AR-10` | Chữ trên Ảnh, Carousel & Static Card | 30–140 | 6–26 | ≥ 3 | ≥ 0,18 | 0–1 | Nền sạch >65% khoảng trắng, 1 màu nhấn, mỗi thẻ ≤ 35 từ | Dừng mắt lướt feed, lưu bài và gửi đồng nghiệp |
| `AR-11` | Thực chiến TMĐT & P&L / Vận hành Sàn | 160–550 | 19–38 | **≥ 12 (đỉnh 20)** | **≥ 0,43 (đỉnh 0,53)** | **0** | **23%** — 77% bài TOP 20% thuần chữ; tiêu đề ≤ 10 từ + Soft-CTA hài khô | Tiền thật, biên lãi thật, không đạo lý, chia sẻ gấp 6,9× |
| `AR-12` | Status Nền Màu FB & Micro-Punch | 8–22 *(5–28)* | 5–28 | ≥ 0 | ≥ 0,00 | 0–1 | Khung nền màu đơn sắc Facebook (`micro_social` / `TPL-23`) | Ma sát đọc = 0 trong 1,5 giây, đánh 1 cú thẳng nỗi đau |
| `AR-13` | Tâm tình gần gũi & Triết lý đời thường | 95–340 *(40–260)* | 14–24 | ≥ 6 | ≥ 0,41 *(đỉnh 0,55)* | **0** | 80% thuần chữ, 0 bóng nhựa AI (`TPL-24`) | Giải áp đạo lý, 0 hashtag, 0 `!`, 0 hỏi mồi, dùng `...` & `(...)` |
| `AR-14` | Tư duy Chuyên Sâu Gần Gũi (AgentSea Hybrid) | 320–580 *(280–650)* | 32–56 | **≥ 11** | **≥ 0,45** | **0** | Thuần chữ hoặc 1 ảnh màu nước/gouache giấy gân nhám 4:5 (≥65% trắng) | Đoạn đầy đặn + 1 ẩn dụ vật lý + 1 Named Concept + giải áp cuối bài (`TPL-25`) |

---

## 3. Kỹ thuật Spacing & Hơi thở thực hành

### 3.1. Nhịp đôi & Khoảng thở tối giản (`AR-03`)
- Cặp hai dòng song hành kề nhau (xuống dòng đơn), sau đó cách bằng **1 dòng trống** mới sang cặp tiếp theo.
- Có thể dùng toàn bộ chữ thường ở thể tự sự nhẹ để giảm cảm giác "lên lớp"; giữ 0 emoji và kết bằng cặp câu đối xứng âm điệu dịu.

### 3.2. Nhịp nén 1–3–1 & Bậc thang thị giác (`AR-05`, `AR-08`)
- Dòng 1 nén 6–15 từ là một chẩn đoán dứt khoát không hỏi rào.
- Khối giữa gồm 3–4 gạch đầu dòng song hành ngắn gọn (hoặc cặp đối lập *"Đừng gắn bó với… / Hãy gắn bó với…"*).
- Dòng cuối tách riêng 1 câu ngắn chốt hệ quả.

### 3.3. Nhịp văn xuôi bất đối xứng cao (`AR-04`, `AR-06`, `AR-07`)
- Tuyệt đối không chặt vụn từng câu đơn thành bro-poetry; cho phép đoạn kể chi tiết 45–80 từ đứng cạnh đoạn chuyển chỉ 1 câu 10–15 từ (hoặc dấu `...` đứng riêng 1 dòng).
- Mở bài bằng hành động đang diễn ra, con số bất ngờ hoặc mô tả vật lý trần trụi của thói quen quen thuộc (kỹ thuật lạ hóa).

### 3.4. Nhịp kỹ thuật thực chiến (`AR-01`, `AR-02`)
- Hoặc dẫn nguyên câu định kiến phổ biến trong ngoặc kép rồi bẻ ngược ngay dòng 2 bằng con số thiệt hại thật (`AR-01`), hoặc chốt thẳng tên bảng tra cứu kèm thông số chính xác từng đơn vị (`AR-02`).
- Giữ nguyên thuật ngữ kỹ thuật chuẩn, tên lệnh và đơn vị đo (GB, GiB, ms, USD, VND).

### 3.5. Nhịp thực chiến TMĐT & Soft-CTA hài khô (`AR-11`)
- Dòng 1 là tiêu đề nén 2–10 từ chữ thường chuẩn câu (tuyệt đối không ALL CAPS), kéo lượt chia sẻ cao gấp `3,5×` so với mở bài dài lê thê.
- Toàn bài giữ **0 emoji** (100% bài sạch trong nhóm mẫu TMĐT không dùng bất kỳ emoji nào), tập trung vào P&L thật (biên lãi 5–10%, chi phí tuân thủ, vốn đọng, chi phí thuê agency vs tự chạy).
- Khi có đề nghị trao đổi/dịch vụ, lồng đúng 1 dòng **Soft-CTA hài khô** ở cuối sau khi đã trao giá trị thực — tuyệt đối không tạo khan hiếm giả hay dán link trong thân bài.

### 3.6. Nhịp Micro-Punch (`AR-12`), Tâm tình giải áp (`AR-13`) & Đoạn đầy đặn AgentSea Hybrid (`AR-14`)
- **`AR-12` (`micro_social`):** giữ trọn bài trong 1 khối duy nhất 5–28 từ (cảnh báo tràn >45 từ `MIC1`), 1 nhịp đối lập ngắn–dài sắc gọn, không tách đoạn thừa.
- **`AR-13`:** 0 hashtag, 0 `!`, 0 em-dash `—`, dùng liên từ khẩu ngữ (`thì/khi/mà/nhưng/nếu/vì/nên`), chấm lửng `...` và ngoặc đơn `(...)` tự trào để giải áp cuối bài.
- **`AR-14`:** viết đoạn lập luận liền mạch 32–56 từ (chống chặt vụn kiểu `G4_LINKEDIN_BROETRY_VN`), xen 15–20% câu neo chuyển trục 4–10 từ đứng riêng 1 dòng; nối 1 ẩn dụ vật lý với 1 Named Concept gọn.

### 3.7. Học trực tiếp Spacing & Typography DNA từ bài của chính tác giả (`Voice Pack v2`)
- Chạy `unslop voice-pack learn <label> <tệp_hoặc_thư_mục>` để tự trích xuất `spacing_dna` (`newline_style`, `blank_line_ratio`, `block_words p25/p50/p75`, `bSD`, `hook_line_words`, `bullet_style`, `rhythm_archetype_pattern`) và `typography_dna` theo từng định dạng `micro/short/long/sales`.
- Hỗ trợ tách sạch nhận diện ngôn ngữ Việt/Anh (`_is_vi_text` dựa trên ký tự đặc trưng tiếng Việt + ngưỡng mật độ dấu `>= 3%`): khóa cứng 31 đại từ tiếng Việt cho kho mẫu Việt và khóa `I – you` / `we – you` cho kho mẫu tiếng Anh (không nhầm từ vay mượn Latin có dấu hay từ rút gọn tiếng Anh).
- Mỗi lần tác giả tự tay sửa bản nháp AI, chạy `unslop voice-pack learn-edit <label> --before ai.md --after user.md` để cập nhật `spacing_deltas`, `punctuation_deltas`, `pronoun_shifts` và chấm ngược lại bằng `unslop voice-pack fidelity <file> --voice <label>` / `unslop judge <file> --voice <label>`.

### 3.8. Hiệu chuẩn định lượng Mega-Corpus 13.210 bài (8,13 triệu từ · 37 nguồn ẩn danh)
Đo trực tiếp trên tập hợp chuẩn hóa `13.210` bài sạch không trùng lặp (`0` PII) gồm `24` nguồn tiếng Việt (`9.358` bài · `4,68 triệu` từ · `7.467` bài có chỉ số tương tác thật) và `13` nguồn quốc tế (`3.852` bài · `3,46 triệu` từ):

| Chỉ số nhịp & cấu trúc thực đo | Nhóm Việt Nam (`24` nguồn · `9.358` bài) | Nhóm Quốc tế (`13` nguồn · `3.852` bài) | Hàm ý biên tập |
|---|---:|---:|---|
| Trung vị độ dài câu | **`14,5` từ/câu** | **`11,0` từ/câu** | Tiếng Việt kể tự nhiên dài hơn tiếng Anh ~30%; không chặt cụt gượng kiểu dịch máy. |
| Biến thiên độ dài câu (`sentence_cv`) | **`0,524`** | **`0,590`** | Giữ biên độ câu ngắn–dài biến thiên `>= 0,50` để thoát nhịp đều tăm tắp của AI. |
| Độ dài dòng mở bài (`hook`) | **`15` từ** (Top 20%: `15` từ) | **`11` từ** (Top 20%: `11` từ) | Vào thẳng sự việc hoặc nhận định cụ thể ngay dòng 1. |
| Tỷ lệ đoạn 1 câu | **`51,3%`** | **`62,9%`** | Xen kẽ đoạn neo 1 câu với khối lập luận 2–4 câu, không biến toàn bài thành danh sách rời rạc. |
| Tỷ lệ kết bài bằng dấu `?` | **`1,67%`** (Top 20%: **`1,52%`**) | **`1,67%`** (Top 20%: **`0,0%`**) | Tuyệt đại đa số bài hiệu quả chốt bằng câu khẳng định/hệ quả, không kết bằng câu hỏi gợi tương tác sáo rỗng. |
| Độ dài Top 20% tương tác vs Bottom 50% | **`167` vs `139` từ (`+20,1%`)** | **`37` vs `51` từ** (nhóm bài ngắn) | Ở Việt Nam, bài có chi tiết/lập luận sâu hơn thắng về tương tác; với bài siêu ngắn quốc tế, nén gọn hơn thắng. |
| Phân bố cặp xưng hô chủ đạo | `mình – bạn` (`15`), `tôi – bạn` (`4`), `tui – bạn` (`2`), `mình – mọi người` (`1`), `em – bạn` (`1`), `em – anh chị` (`1`) | `I – you` (`13/13` = `100%`) | Khóa cứng đúng 1 cặp xưng hô xuyên suốt từ dòng đầu tới dòng cuối; cấm trượt ngôi giữa bài. |

---

## 4. Bảy chuẩn ảnh chống "Visual Slop" (kèm bài viết)

1. **Annotated Evidence Card (`AR-01`):** chụp đoạn báo cáo/bảng số liệu/code thật, chỉ tô màu nhấn 1–2 dòng quan trọng nhất đặt trên nền sạch.
2. **Raw System / Terminal Shot (`AR-02`):** chụp nguyên bản màn hình terminal, TUI, README mã nguồn hoặc sơ đồ kiến trúc 3 tầng sắc nét.
3. **Minimal Conceptual Diagram (`AR-03`, `AR-08`):** nền xám nhạt (`#f2f2f2` hoặc `#f4f4ef`), chữ đủ dấu tiếng Việt, so sánh 2 cột đường mảnh với **duy nhất 1 màu nhấn** và **≥ 70% khoảng trắng**.
4. **Mood Film Frame — 0 chữ (`AR-03`):** ảnh giàu không khí tĩnh lặng, tuyệt đối không chèn chữ đè lên ảnh.
5. **Unpolished Proof-of-Life (`AR-04`, `AR-05`, `AR-06`):** ảnh chụp thật bằng điện thoại tại hiện trường (kho bãi, bàn làm việc, mảnh vườn, màn hình xác nhận đăng ký thật) — độ mộc là chứng cứ tin cậy cao nhất.
6. **Pure Text — 0 ảnh (`AR-03`, `AR-06`, `AR-07`, `AR-12` nền màu FB):** khi câu chữ đã đủ sắc và spacing thoáng mắt, bỏ ảnh trang trí thừa.
7. **Editorial Watercolor / Gouache Metaphor (`AR-14`, `TPL-20`):** 1 ảnh 4:5 nền giấy mỹ thuật gân nhám sáng sạch (≥65% khoảng trắng), minh họa đúng 1 ẩn dụ vật lý của bài, không bóng nhựa AI.

---

## 5. Checklist 5 câu hiểu sâu Insight phía sau lớp chữ

1. **Lớp bề mặt nói việc gì, lớp tâm lý bên dưới chạm nỗi sợ/khát khao nào?**
2. **Nếu đổi tên tác giả thành người lạ, bài còn hợp lý không?** (Nếu vẫn hợp lý → thiếu chi tiết sống riêng, viết lại.)
3. **Động cơ chia sẻ (Share) thật của người đọc là gì?** (Nói hộ tiếng lòng, tài liệu cần lưu, hay câu tự nhắc bản thân?)
4. **Độ bất đối xứng đoạn (`bSD`), nhịp câu (`CV`) và khoảng trắng đã khớp khuôn mục tiêu chưa?** (`unslop archetype match <file>`)
5. **Ảnh đi kèm có chứng minh sự thật hoặc làm rõ tư duy không — hay chỉ là ảnh trang trí công nghiệp?**
