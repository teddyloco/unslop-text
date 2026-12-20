# No AI Slop Manifesto (2026) — Tóm Lược Thực Chiến & Ánh Xạ Vào `unslop-text`

> **Bản quyền & Nguồn gốc (Clean-Room Summary · Apache-2.0):**
> Tài liệu này là bản tóm lược thực chiến, viết độc lập bằng tiếng Việt cho bộ công cụ `unslop-text` (AgentSea, giấy phép Apache-2.0), tổng hợp các giá trị và nguyên lý kỹ thuật chống AI slop từ các nguồn mở công khai năm 2026 kèm trích dẫn đầy đủ ở mục 4.

---

## 1. Năm Giá Trị Cốt Lõi (Five Core Values)

Từ *No AI Slop: A Manifesto* (AIE Code Summit 2026), năm cặp ưu tiên xác định ranh giới giữa **dùng AI để nâng chất lượng** và **xả rác AI (slop)**:

1. **Outcomes > output** *(Kết quả thực tế hơn sản lượng)*
   Một bài viết ngắn giúp người đọc giải quyết đúng một nút thắt giá trị hơn mười bài dài nghìn chữ chỉ để đủ KPI đăng bài hay đo số token đã tiêu.
2. **Understanding > speed** *(Hiểu thấu hơn tốc độ)*
   Sinh nháp trong 3 giây là vô nghĩa nếu người gửi không hiểu rõ dữ kiện, lập luận hay hệ quả kỹ thuật của thứ mình vừa phát ra.
3. **Our own thinking > first draft** *(Tư duy tự chủ hơn bản nháp đầu của mô hình)*
   Phải tự đọc ngữ cảnh, đối chiếu thực tế và giữ chính kiến trước khi nhờ mô hình diễn đạt; tuyệt đối không chuyển nguyên bản nháp đầu của AI thành lời của mình.
4. **Better work > easier work** *(Công việc tốt hơn hơn là làm cho nhàn hơn)*
   AI đáng giá khi giúp sản phẩm sắc hơn, chính xác hơn và rõ ràng hơn — không phải để cắt xén sự chăm chút rồi đẩy phần nặng nhọc sang người đọc.
5. **Improving the system > patching output** *(Nâng cấp hệ thống hơn là đi vá từng bản nháp)*
   Sửa tay cùng một lỗi văn AI lặp đi lặp lại ở từng bài là lãng phí; phải biến lỗi lặp thành luật kiểm định tự động, hồ sơ giọng và quy trình chặn ngay từ đầu.

---

## 2. Các Nguyên Lý Kỹ Thuật Trọng Yếu

| Nguyên lý | Tên gọi | Bản chất kỹ thuật cần nắm |
|---|---|---|
| **#2** | **Asymmetry of Effort** *(Bất cân xứng nỗ lực)* | Slop xuất hiện khi người tạo bỏ công sức ít hơn công sức mà người đọc phải bỏ ra để hiểu, kiểm chứng hoặc lọc nhiễu. Dùng AI không tự động thành slop — slop sinh ra khi người gửi thoái thác trách nhiệm về trải nghiệm người đọc. |
| **#5 / #6** | **Subtraction > Addition** *(Cắt bỏ hơn chất thêm)* | Chi phí sinh một bài dài 10 trang hay một PR nghìn dòng đang tiến về 0, trong khi chi phí đọc và rà soát của con người không hề giảm. Công cụ AI vốn thiên nặng về "thêm chữ, chắp vá vòng vo"; chống slop hiệu quả nhất luôn bắt đầu từ **cắt bỏ phần thừa**. |
| **#8** | **Slop Compounds** *(Slop tự tích tụ & nhân bản)* | Slop càng nằm nhiều trong kho tri thức, hộp chat, mã nguồn hoặc kho bài mẫu, lượt chạy sau càng đọc lại và sao chép đúng thứ slop đó — tạo vòng lặp độc hại **"slop nuôi slop"** làm tụt dốc chất lượng toàn đội. |
| **#15** | **Ownership & Verification** *(Chủ sở hữu & Kiểm chứng)* | Dù mô hình hỗ trợ bao nhiêu phần trăm, người phát hành vẫn sở hữu trọn vẹn ý đồ, gu thẩm mỹ và hệ quả. Khi gửi thứ có AI tham gia, phải minh bạch khi cần và tự kiểm kỹ những phần trọng yếu (số liệu, cam kết, lập luận cốt lõi). |
| **#17 / #18** | **Human Review Alpha** *(Lợi thế biên từ rà soát con người)* | Luôn tồn tại lợi thế khác biệt (*alpha*) khi người thật đọc và quyết định ở tầng quan trọng (kế hoạch, góc nhìn, bản chốt). Linter và verifier tự động cực kỳ hữu ích nhưng **không đủ** — bỏ hẳn khâu rà soát của con người sẽ khiến đầu ra giống hệt mọi người khác. |
| **#21** | **Rule of Two** *(Quy tắc 2 lần lặp)* | Khi cùng một sai sót hay khuôn mẫu AI xuất hiện tới lần thứ 2, phải nâng cấp hệ thống và hàng rào tự động ngay. Bất cứ thứ gì linter, bộ kiểm kiểu hay script tự động bắt được, hãy giao hẳn cho máy bắt. |

---

## 3. Bảng Ánh Xạ 1-1 Sang Đồ Nghề Thực Thi Của `unslop-text`

| Giá trị / Nguyên lý 2026 | Công cụ thực thi trong `unslop-text` | Cơ chế vận hành & Lệnh kiểm chứng |
|---|---|---|
| **Outcomes > output** & **#2 Asymmetry of Effort** | **`anchor_density`** + luật **`G4_NO_ANCHOR`** (`scripts/unslop_core.py`, `rules/rules.json`) | Đo mật độ mốc cụ thể trên 100 từ (số liệu có đơn vị, giá tiền, giờ/ngày, địa điểm, lời thoại thật, hành động quá khứ ngôi thứ nhất). Bài mạng xã hội/bán hàng dài mà `anchor_density < 1.5/100 từ` bị gắn cờ ngay — ép người viết trả dữ kiện thật thay vì bắt người đọc tự suy diễn. |
| **#5 / #6 Subtraction > Addition** | **Họ luật `G3` / `G4` / `Tropes 2026`** (`EN_CLAUDISMS_2026`, `G4_TROPE_CROWNING_LINE`, `G4_TROPE_STAPLED_AFTERTHOUGHT`, `G4_TROPE_ECHO_AND_SWAP_COMMENT`) | Quét và gợi ý cắt gọn các khuôn chữ AI mới năm 2026: cụm Claudisms tiếng Anh (*here's where it gets interesting*, *load-bearing*, *rather than simply*), câu kết tự tôn vinh câu trước (*Crowning Last Line*), đuôi câu dán thêm vô nghĩa sau dấu phẩy (*Stapled Afterthought*), và lớp sáo ngữ Soft-AI Gen-3/Gen-4. |
| **#8 Slop Compounds** | **`Corpus Slop Hygiene`** (`scripts/unslop_corpus.py` → `profile.json["slop_hygiene"]`) | Ngay lúc `ingest()` nạp kho bài mẫu, engine chấm tự động tối đa 200 bài mẫu (đều, tất định) để tính `flagged_docs`, `slop_ratio`, `mean_slop_score` và `compound_risk` (`low` / `medium` / `high`). Phát cảnh báo tiếng Việt rõ ràng khi `slop_ratio >= 0.15` (`medium`) hoặc `>= 0.30` (`high`) nhằm chặn đứng vòng lặp "slop nuôi slop". |
| **#21 Rule of Two** & **Improving the system** | **`Living Tells`** (`scripts/unslop_persona.py` · `unslop tells add`) | Biến bất kỳ cụm từ hay khuôn câu AI nào xuất hiện từ lần thứ 2 thành luật sống dùng lại lâu dài (`tells.json`), có chốt chống ReDoS, tự kích hoạt trong mọi lần `lint` và `gate` tiếp theo. |
| **#15 Ownership / Verification** & **#17 / #18 Human Review Alpha** | **`Edit-Diff`** (`scripts/unslop_core.py` → `compare_revisions` · `unslop compare`) + **5 Cổng Xuất Bản (`unslop gate`)** | Đối chiếu bản trước → bản sau theo từng chiều đo (`SlopScore`, `HumanityScore`, CV nhịp câu) đồng thời chạy bộ kiểm bảo toàn dữ kiện thật (`fact_preservation`) để phát hiện ngay việc rơi số liệu cũ, bịa số mới hoặc tráo ngữ cảnh trước khi người thật duyệt xuất bản. |
| **Our own thinking > first draft** & **Tejas Kumar / tropes.fyi** | **`Swap Test`** + **`G4_TROPE_ECHO_AND_SWAP_COMMENT`** + **`G4_SECTOR_OPENER`** + **`LEX_GENERIC_TRANSITION_BRIDGE`** | Phép thử hoán đổi: nếu thay tên bài viết, ngành hàng hoặc sản phẩm bằng một chủ đề hoàn toàn khác mà câu mở bài hay lời bình luận vẫn lắp vừa khít (*"Great write-up, especially..."*, *"Bài viết rất hay, đặc biệt là phần..."*, *"Với một ... như của bạn,"*), đó là dấu hiệu trượt Swap Test và bị chặn ở chiều `discourse`. |

### Lệnh thực hành nhanh trong `unslop-text`

```bash
# 1. Quét bản nháp với bộ luật 2026 (gồm EN_CLAUDISMS_2026 & G4_TROPE_*)
python3 scripts/unslop_cli.py lint draft.md --genre social

# 2. Kiểm tra đối chiếu trước -> sau & bảo toàn dữ kiện thật (Edit-Diff)
python3 scripts/unslop_cli.py compare before.md after.md --genre social

# 3. Nạp kho mẫu kèm kiểm vệ sinh chống tích tụ slop (Corpus Slop Hygiene)
python3 scripts/unslop_cli.py corpus ingest my-voice posts.jsonl --json

# 4. Áp dụng Rule of Two: biến dấu AI lặp lần 2 thành Living Tell vĩnh viễn
python3 scripts/unslop_cli.py tells add --pattern "cụm lặp mới" --label "Dấu AI mới" --dimension discourse
```

---

## 4. Tài Nguyên & Trích Dẫn Nguồn Gốc (2026)

1. **Dex Horthy & Cộng đồng AIE Code Summit 2026** — *No AI Slop: A Manifesto*
   Nguồn: `https://gist.github.com/dexhorthy/4cc96f01be5b1208519e75dad250a948`
   (5 giá trị cốt lõi, 22 nguyên lý nền tảng về bất cân xứng nỗ lực, tích tụ slop, trách nhiệm sở hữu và quy tắc nâng cấp hệ thống.)
2. **Tejas Kumar** — *Please stop the slop*
   Nguồn: `https://tej.as/blog/please-stop-the-slop`
   (Kinh nghiệm thực tế loại bỏ khuôn chữ máy khỏi bài viết cá nhân, tư duy biên tập cắt bỏ và giữ tiếng nói thật.)
3. **Graphite (Oct 2026)** — Phân tích thực nghiệm các dấu hiệu ngôn ngữ mô hình trong văn bản kỹ thuật và truyền thông năm 2026.
4. **Claudisms** — Tập hợp các cụm chuyển ý, tự chấm điểm và nhấn nhá đặc trưng của thế hệ mô hình hội thoại 2025–2026 (*here's where it gets interesting*, *load-bearing*, *the one that surprised me most*, *rather than simply*).
5. **tropes.fyi** — Danh mục các mẫu diễn ngôn lặp khuôn (crowning last line, stapled afterthought, echo-back opener, swap-test comment) dùng làm cơ sở thiết kế nhóm luật `G4_TROPE_*` chiều `discourse`.
