# Sổ nguồn: dấu hiệu văn AI, và cái nào đúng với tiếng Việt

Đọc tệp này khi muốn thêm luật mới, hoặc khi ai đó hỏi "dấu này có phải AI không".

Các nguồn dưới gần hết đo trên tiếng Anh. Dấu nào cũng phải đếm lại trên bài tiếng Việt rồi mới được thành luật. Không dấu nào đủ để kết luận một bài.

## 1. Nguồn đã đọc (lần đọc: 2026-12-23)

| Nguồn | Ngày của nguồn | Cỡ mẫu | Điều dùng được |
|---|---|---|---|
| [Wikipedia: Signs of AI writing](https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing) | 2026-12-23 | không tự đo | Danh mục đầy đủ nhất, cập nhật theo đời model. Tự ghi rõ các dấu vô hiệu: ngữ pháp chuẩn, văn trang trọng, từ nối đơn lẻ |
| [Mnemosyne: What gives away AI writing](https://mnemosyneresearch.com/findings/what-gives-away-ai-writing) | 2026-11-28, chưa bình duyệt | 7 model, 600 bài người, 4.199 bài AI | 23 dấu: 5 đứng được, 7 đảo chiều. Câu cụt, tự hỏi tự đáp, "note that" là người dùng nhiều hơn |
| [Graphite: AI tells](https://graphite.io/five-percent/research/ai-tells) | 2026-09-16 | 10.000 bài người, 90.000 bài AI | 65% dấu chỉ có ở một họ model |
| [Graphite: bản Opus 5.5](https://graphite.io/five-percent/research/ai-tells-opus-5-5-update) | 2026-10-01 | 9.974 đề | Gạch dài giảm 99% so với đời trước: dấu cũ hết hạn rất nhanh |
| [EMNLP 2026.1375](https://aclanthology.org/2026.findings-emnlp.1375) | 2026-10 | 467.985 văn bản, 11 model | Khác biệt nằm ở ngữ pháp, đổi theo model và thể loại. Bài này không thử đổi prompt, nên không dùng để nói "prompt vô ích" |
| [AACL 2026.10](https://aclanthology.org/2026.findings-aacl.10.pdf) | 2026-11 | 30 model, 10 miền | Độ giàu từ là tín hiệu mạnh nhất nhưng dễ lẫn với độ dài bài |
| [arXiv 2611.08704](https://arxiv.org/html/2611.08704) | 2026-11-05 | 11.882 lần gắn cờ | Người ta viện "từ vựng kiểu LLM" (24%) và "phân tích hời hợt" (16%) nhiều nhất |
| [MDPI BDCC 10(2):55](https://www.mdpi.com/2504-2289/10/2/55) | 2026-02-08 | tổng quan 40 bài | Không tín hiệu nào ổn định ở mọi ngữ cảnh |
| [arXiv 2610.10092](https://arxiv.org/html/2610.10092v1) | 2026-10-07 | 6.565 bài báo NLP | "rather than" tăng khoảng 7 lần |
| [arXiv 2608.27855](https://arxiv.org/html/2608.27855) | 2026-09-22 | 4.998 bài người, 313.336 bài AI | Bài AI viết dễ nhận hơn bài AI sửa (AUC 0,97 và 0,80) |
| [ACL 2026 long 639](https://aclanthology.org/2026.acl-long.639.pdf) | 2026-07 | 9 ngôn ngữ, có tiếng Việt | Tin tiếng Việt: người đọc nhận đúng 80%. Khi prompt nêu rõ chỗ khác nhau thì còn 63% |

## 2. Đếm lại trên tiếng Việt

4.775 bài người (46 đến 600 chữ) và 656 bài AI viết theo đề trần từ Haiku, Sonnet, Opus. Số là lần xuất hiện trên 1.000 chữ.

| Dấu | Người | AI | Kết luận |
|---|---|---|---|
| ", chứ không" | 0,07 | 0,15 | AI nhiều hơn, đã có trong `HV_CONTRAST_TIC` |
| "hơn là" | 0,10 | 0,19 | AI nhiều hơn nhưng chỉ có ở 4% bài: để ý, chưa đủ làm luật |
| Hỏi rồi tự trả lời ngay | 0,86 | 1,29 | AI nhiều hơn một chút |
| "không phải… mà" | 0,23 | 0,28 | Gần như nhau: một lần chưa phải bằng chứng |
| "thay vì" | 0,35 | 0,25 | Người nhiều hơn, ngược với "rather than" của tiếng Anh |
| "việc…", "sự…" | 7,40 | 4,40 | Người nhiều hơn, ngược với tiếng Anh |
| "tuy nhiên" | 0,12 | 0,01 | Người nhiều hơn hẳn |
| Gạch dài | 0,34 | 0,01 | Người nhiều hơn hẳn |
| Dấu "!" | 1,70 | 1,16 | Người nhiều hơn |

Các khuôn còn lại của Wikipedia (thổi ý nghĩa, khoe báo chí nhắc tới, rào đón về nguồn, "dù… vẫn đối mặt thách thức") gần như không gặp ở bài mạng xã hội tiếng Việt của cả hai bên. Đợt này không thêm luật chặn nào.

**Đừng bắt oan:** "tuy nhiên", "thay vì", "việc/sự", gạch dài, dấu chấm than. Thấy các chữ này trong bài người ta gửi thì đừng gạch vì nghĩ là AI.

## 3. Cập nhật định kỳ

Mỗi tháng một lần, hoặc khi có đời model mới:

1. Gom bài mới của người đứng tên thành `.jsonl` (mỗi dòng có `text`, thêm `likes`, `comments`, `shares` nếu có), rồi chạy `unslop corpus refresh ten-giong bai-moi.jsonl`. Bài cũ và phần học từ bản sửa tay giữ nguyên, Voice Pack được dựng lại.
2. Mở lại các nguồn ở mục 1, xem ngày cập nhật. Có dấu mới thì đếm trên bài tiếng Việt của cả hai bên trước. AI nhiều hơn từ 2 lần trở lên và có ở ít nhất 5% bài AI mới thêm vào `rules/human_voice.json`, kèm ca thử trong `evals/human_voice_cases.json`.
3. Đo lại bằng so mù (mục "So mù" trong `nguoi-that-va-ai.md`), dùng bài chưa từng đem ra chỉnh prompt.
4. Sửa ngày đọc và các con số ở tệp này, chạy `python3 scripts/build_full.py`.
