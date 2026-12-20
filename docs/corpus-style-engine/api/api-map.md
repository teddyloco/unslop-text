---
type: api-map
feature: "corpus-style-engine"
status: approved
version: 1.0.0
owner: "unslop-maintainers"
updated: 2026-12-20
links: ["docs/corpus-style-engine/srs/spec.md"]
changelog:
  - "2026-12-15 | /init | Khởi tạo tài liệu đặc tả"
  - "2026-12-15 | v6.3.0 | Hợp đồng CLI/MCP cục bộ của Corpus Style Engine"
---

# Hợp Đồng Interface CLI/MCP Cục Bộ — Corpus Style Engine

> **Mục đích tài liệu:** Liệt kê mọi bề mặt CLI/MCP, dữ liệu vào/ra, tệp lưu và mã lỗi. Sản phẩm chạy cục bộ, không có HTTP và không có cơ sở dữ liệu.

<!-- interface-type: local-cli-mcp -->

| Surface | CLI | MCP | Input | Output | Persistence | Errors |
|---|---|---|---|---|---|---|
| corpus-ingest | `unslop corpus ingest` | none | label, sources (.jsonl: text, likes, comments, shares) | doc_count, top_count, shingle_count | $UNSLOP_HOME/corpora/LABEL/profile.json, docs.jsonl, tệp băm 8-gram (shingles, nhị phân) | E-corpus-style-engine-001 |
| corpus-calibrate | `unslop corpus calibrate` | none | label, negatives (.jsonl), others (labels) | auc, p_ref, per-source metrics | $UNSLOP_HOME/corpora/LABEL/profile.json (classifier) | E-corpus-style-engine-001 |
| corpus-fit | `unslop corpus fit` | unslop_corpus_fit | label, text | fit_score, method, p_style, suggestions, copy_risk (MCP public-safe: chỉ khi nhãn có trong UNSLOP_PUBLIC_EXEMPLARS) | none (read-only) | E-corpus-style-engine-002, E-corpus-style-engine-004 |
| corpus-exemplars | `unslop corpus exemplars` | unslop_corpus_exemplars | label, query, k | exemplars[text, score, engagement] | none (read-only) | E-corpus-style-engine-004 |
| corpus-copy-risk | `unslop corpus copy-risk` | none | label, text | share, matched_shingles, longest_copied_words, flagged | none (read-only) | E-corpus-style-engine-002 |
| corpus-card | `unslop corpus card` | unslop_corpus_list | label | style_card (không văn bản gốc) | none (read-only) | E-corpus-style-engine-002 |
| corpus-list | `unslop corpus list` | unslop_corpus_list | UNSLOP_HOME (thư mục corpora) | label, doc_count, top_count, style_card, stale | none (read-only) | E-corpus-style-engine-004 |
| corpus-remove | `unslop corpus remove` | none | label | removed | xoá $UNSLOP_HOME/corpora/LABEL/ gồm profile.json, docs.jsonl | E-corpus-style-engine-001 |
| humanness-train | `unslop corpus train-humanness` | none | human (.jsonl), ai (.jsonl), out | threshold, auc, fpr, tpr, val_fpr | $UNSLOP_HOME/models/humanness.json | E-corpus-style-engine-001 |
| humanness-score | `unslop corpus score-humanness` | unslop_humanness_score | text, model | p_human, threshold, passed | none (read-only) | E-corpus-style-engine-003 |
| gate-corpus | `unslop gate --corpus LABEL --humanness` | none | target, genre, corpus label, humanness-model | gates[1..6], passed, verdict | none (read-only) | E-corpus-style-engine-002 |

## 1. Quy tắc biến đổi dữ liệu

| Mã ID | Tham chiếu Nguồn | Nội dung Đặc tả / Quy tắc Nghiệp vụ | Điều kiện / Ràng buộc | Trạng thái / Ưu tiên |
|---|---|---|---|---|
| `AMP-corpus-style-engine-001` | `FR-corpus-style-engine-001` | Văn bản chuẩn hoá NFC trước khi tách từ; tương tác = likes + 2·comments + 4·shares (đúng `core._extract_engagement`; nếu bản ghi có sẵn `engagement`/`score` thì dùng giá trị đó), NaN/Infinity/âm đưa về 0. | Bài trùng sha256 bị bỏ khi ingest/huấn luyện. | `P0` |
| `AMP-corpus-style-engine-002` | `BR-corpus-style-engine-003` | Ở `--public-safe`, kết quả MCP không chứa đường dẫn mô hình hay thư mục máy chủ; bài mẫu và `copy_risk` chỉ trả cho nhãn có trong cả hai allowlist; corpus hồ sơ cũ được liệt kê với `style_card: null`, `stale: true`. | Vi phạm trả `E-corpus-style-engine-004`. | `P0` |

## 2. Danh sách Câu hỏi Mở (Open Questions — OQ)

- [x] **OQ-001** *(Owner: `@po`, Hạn: `2026-12-15`, Mức độ: `Resolved`)*: MCP có nhận `corpus_label` cho `unslop_gate`? Đã chốt: chưa, bot gọi `unslop_corpus_fit` và `unslop_humanness_score` riêng.

## 3. Checklist Tự Kiểm Tra Trước Khi Chuyển `in-review`

- [x] 100% các mục yêu cầu đã gắn mã định danh chuẩn (`AMP-corpus-style-engine-NNN`) và liên kết ngược về tài liệu thượng nguồn.
- [x] Không còn từ ngữ định tính mơ hồ; mọi trường hợp lỗi đều đã gắn mã `E-corpus-style-engine-NNN`.
- [x] Đã giải quyết hoặc gắn người phụ trách cho toàn bộ các câu hỏi mở `OQ-NNN`.
