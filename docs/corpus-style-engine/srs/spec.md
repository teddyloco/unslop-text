<!-- spec-profile: minimal -->
---
type: srs
feature: "corpus-style-engine"
status: approved
version: 1.0.0
owner: "unslop-maintainers"
updated: 2026-12-20
links: ["docs/decisions/2026-12-15-gate2-corpus-mode.md"]
changelog:
  - "2026-12-15 | /init | Khởi tạo tài liệu đặc tả"
  - "2026-12-15 | v6.3.0 | Điền đặc tả Corpus Style Engine theo mã nguồn và số đo benchmark"
---

# Đặc Tả Yêu Cầu Phần Mềm — Corpus Style Engine (unslop-text v6.3.0)

> **Mục đích tài liệu:** Đặc tả FR, NFR, BR và mã lỗi của bộ học văn phong từ kho bài người thật.
> **Phạm vi:** CLI `unslop corpus …`, cờ `gate --corpus/--humanness`, 4 công cụ MCP. Không có HTTP, không có cơ sở dữ liệu; dữ liệu nằm trong thư mục cục bộ `$UNSLOP_HOME`.

## 1. Tổng quan Hệ thống & Phạm vi Tính năng

| Mã ID | Tham chiếu Nguồn | Nội dung Đặc tả / Quy tắc Nghiệp vụ | Điều kiện / Ràng buộc | Trạng thái / Ưu tiên |
|---|---|---|---|---|
| `FR-corpus-style-engine-001` | `UR-corpus-style-engine-001` | Người vận hành nạp kho bài người thật (JSONL có `text` và tương tác) bằng `unslop corpus ingest`; hệ thống lưu hồ sơ số liệu `profile.json` không chứa văn bản gốc, văn bản gốc chỉ nằm ở `docs.jsonl` quyền 600. | Nhãn sai định dạng hoặc tệp không đọc được trả `E-corpus-style-engine-001`. | `P0` |

## 2. Yêu cầu Chức năng Chi tiết

| Mã ID | Tham chiếu Nguồn | Nội dung Đặc tả / Quy tắc Nghiệp vụ | Điều kiện / Ràng buộc | Trạng thái / Ưu tiên |
|---|---|---|---|---|
| `FR-corpus-style-engine-002` | `UR-corpus-style-engine-001` | `unslop corpus fit` chấm độ khớp văn phong 0–100 của bản nháp với một nhãn, kèm tối đa 5 gợi ý sửa bằng tiếng Việt. | Nhãn chưa nạp trả `E-corpus-style-engine-002`. | `P0` |
| `FR-corpus-style-engine-003` | `UR-corpus-style-engine-001` | `unslop corpus calibrate` huấn luyện bộ phân biệt riêng cho nhãn với bài AI đối chứng và các nhãn khác; khi đã calibrate, điểm fit dùng bộ phân biệt này. | Tệp đối chứng rỗng trả `E-corpus-style-engine-001`. | `P0` |
| `FR-corpus-style-engine-004` | `UR-corpus-style-engine-001` | `unslop corpus train-humanness` và `unslop corpus score-humanness` huấn luyện và chấm xác suất bài do người viết (p_human). | Mô hình thiếu hoặc sai schema trả `E-corpus-style-engine-003`. | `P0` |
| `FR-corpus-style-engine-005` | `UR-corpus-style-engine-001` | `unslop gate --corpus LABEL --humanness` thêm Cổng 6 "Văn phong người thật"; không truyền hai cờ này thì kết quả gate giống hệt 6.2.0. | Cổng 6 trượt khi fit < 60, p_human dưới ngưỡng, chép nguyên văn vượt ngưỡng hoặc còn chỗ giữ chỗ `[cần bổ sung…]`. | `P0` |
| `FR-corpus-style-engine-006` | `UR-corpus-style-engine-001` | `unslop corpus exemplars`, `unslop corpus copy-risk`, `unslop corpus card`, `unslop corpus list`, `unslop corpus remove` lần lượt trả bài mẫu gần chủ đề, tỷ lệ chép 8-gram, thẻ giọng không văn bản gốc, danh sách nhãn và xoá nhãn. | Ở `--public-safe` chỉ nhãn trong allowlist được dùng, nếu không trả `E-corpus-style-engine-004`. | `P1` |

## 3. Quy tắc Nghiệp vụ & Công thức Tính toán

| Mã ID | Tham chiếu Nguồn | Nội dung Đặc tả / Quy tắc Nghiệp vụ | Điều kiện / Ràng buộc | Trạng thái / Ưu tiên |
|---|---|---|---|---|
| `BR-corpus-style-engine-001` | `UR-corpus-style-engine-001` | Ngưỡng p_human chọn trên tập validation sao cho bài người bị gắn nhầm là AI ≤ 5%; AUC/FPR/TPR báo trên tập test riêng; bài trùng (sha256 văn bản NFC) bị loại trước khi chia. | Đo thật v2: AUC test 0,9544, FPR test 4,9%. | `P0` |
| `BR-corpus-style-engine-002` | `UR-corpus-style-engine-001` | Ở chế độ corpus, tiêu chí "≥ 5 cảnh báo" của Cổng 2 không làm trượt; lỗi cứng và SlopScore > 25 vẫn làm trượt. | Lý do: Cổng 2 trượt 46,5% bài người thật so với 28,6% bài AI. | `P0` |
| `BR-corpus-style-engine-003` | `UR-corpus-style-engine-001` | Ở `--public-safe`: `UNSLOP_PUBLIC_CORPORA` mở fit/list/card (chỉ số liệu); bài mẫu nguyên văn và `copy_risk` trong kết quả fit (dò được văn bản gốc theo từng 8-gram) cần thêm nhãn trong `UNSLOP_PUBLIC_EXEMPLARS` (mặc định rỗng = tắt); persona slug cần `UNSLOP_PUBLIC_PERSONAS`; không lộ đường dẫn máy chủ. | Vi phạm trả `E-corpus-style-engine-004`. | `P0` |

## 4. Yêu cầu Phi Chức năng

> **Quy mô:** công cụ cục bộ, 1 người vận hành, vài trăm lượt chấm mỗi ngày, kho ~3.000 bài (~50 MB). Không có backend dùng chung.

| Mã ID | Tham chiếu Nguồn | Nội dung Đặc tả / Quy tắc Nghiệp vụ | Điều kiện / Ràng buộc | Trạng thái / Ưu tiên |
|---|---|---|---|---|
| `NFR-corpus-style-engine-001` | `UR-corpus-style-engine-001` | Chỉ dùng thư viện chuẩn Python; với kho 3.000 bài: ingest ≤ 10 s, fit/copy-risk/gate ≤ 1 s mỗi bài, calibrate ≤ 3 phút. | Đo thật: ingest 6,7 s, fit 0,2 s, gate 0,26 s, calibrate 1 phút 42 s. | `P1` |
| `NFR-corpus-style-engine-002` | `UR-corpus-style-engine-001` | Thư mục nhãn quyền 700, `docs.jsonl`/`profile.json`/`shingles.bin` quyền 600; repo không chứa văn bản hay tên kênh của kho riêng. | Kiểm bằng test quyền tệp và `grep` tên kênh. | `P0` |

## 5. Ma trận Mã lỗi & Thông báo Hiển thị

| Mã ID | Tham chiếu Nguồn | Nội dung Đặc tả / Quy tắc Nghiệp vụ | Điều kiện / Ràng buộc | Trạng thái / Ưu tiên |
|---|---|---|---|---|
| `E-corpus-style-engine-001` | `UR-corpus-style-engine-001` | Dữ liệu vào không hợp lệ (nhãn sai định dạng, tệp thiếu, không có bài hợp lệ): CLI in lỗi tiếng Việt, mã thoát 2, không traceback. | Áp dụng cho ingest, calibrate, train-humanness. | `P0` |
| `E-corpus-style-engine-002` | `UR-corpus-style-engine-001` | Nhãn chưa được nạp: báo "chưa có corpus", mã thoát 2. | fit, exemplars, copy-risk, card, gate --corpus. | `P0` |
| `E-corpus-style-engine-003` | `UR-corpus-style-engine-001` | Mô hình humanness hoặc classifier thiếu hay sai schema: `ValueError` có thông báo, CLI mã thoát 2. | score-humanness, gate --humanness. | `P0` |
| `E-corpus-style-engine-004` | `UR-corpus-style-engine-001` | Ở `--public-safe`, nhãn/persona/đường dẫn mô hình ngoài allowlist bị từ chối, thông báo nêu biến môi trường cần đặt, không lộ đường dẫn. | Công cụ MCP. | `P0` |

## 6. Giả định & Phụ thuộc

| Mã ID | Tham chiếu Nguồn | Nội dung Đặc tả / Quy tắc Nghiệp vụ | Điều kiện / Ràng buộc | Trạng thái / Ưu tiên |
|---|---|---|---|---|
| `FR-corpus-style-engine-007` | `UR-corpus-style-engine-001` | Kho bài người thật và bài AI đối chứng do người vận hành tự chuẩn bị, lưu ngoài repo; bot công khai chỉ nhận số liệu và thẻ giọng. | Đổi kho thì phải chạy lại `unslop corpus calibrate`. | `P1` |

## 7. Danh sách Câu hỏi Mở (Open Questions — OQ)

- [x] **OQ-001** *(Owner: `@po`, Hạn: `2026-12-15`, Mức độ: `Resolved`)*: Bot công khai có được xem bài mẫu nguyên văn? Đã chốt: không, mặc định tắt qua `UNSLOP_PUBLIC_EXEMPLARS`.

## 8. Checklist Tự Kiểm Tra Trước Khi Chuyển `in-review`

- [x] 100% các mục yêu cầu đã gắn mã định danh chuẩn (`FR-corpus-style-engine-NNN`) và liên kết ngược về tài liệu thượng nguồn.
- [x] Không còn từ ngữ định tính mơ hồ; mọi trường hợp lỗi đều đã gắn mã `E-corpus-style-engine-NNN`.
- [x] Đã giải quyết hoặc gắn người phụ trách cho toàn bộ các câu hỏi mở `OQ-NNN`.
