# Báo Cáo Bộ Đánh Giá Sinh Bài Cố Định (Fixed Generation & Pairwise Eval) — `unslop-text v7.0.0`

> Tự động sinh từ phép đo thật bởi `python3 scripts/unslop_gen_eval.py --write-md benchmarks/GEN-EVAL-REPORT.md`.
> **Môi trường đo (`FACT`):** Python `3.11.18` · `Darwin arm64` · `0 external dependencies (Python stdlib)` · Tập đề: `benchmarks/gen_eval_prompts.json` (`18` cặp Trước/Sau).

## 1. Tổng Quan Pairwise Trước → Sau (`FACT`)

| Chỉ số | Giá trị đo thật |
|---|---:|
| Tổng số cặp đề cố định | **18** (6 kênh: social, micro_social, visual_text, script, sales, english) |
| Tỷ lệ bản sạch thắng mù 2 chiều (`win_rate`) | **18/18 (100.0%)** |
| Nhất quán đảo chiều A↔B (0% Position Bias) | **18/18 (100.0%)** |
| Bảo toàn số liệu & dữ kiện bắt buộc | **18/18 (100.0%)** |
| Mean JudgeScore (AI thô → Bản sạch) | **49.47** → **99.83** (**+50.37 điểm**) |
| Mean SlopScore (AI thô → Bản sạch) | **39.00** → **0.00** (**−39.00 điểm**) |
| Cổng nghiệm thu toàn diện (`cases_passed`) | **18/18 (100.0%)** |

## 2. Mức Tăng Điểm Trung Bình Theo 6 Trục Nghề Viết

| Trục Craft | Tăng điểm TB (Bản sạch − AI thô) |
|---|---:|
| Từng chữ & Từng câu (`word_sentence`) | **+63.35** |
| Hook & Cửa sổ 3 giây đầu (`hook`) | **+24.50** |
| Bait, Kết bài & CTA (`bait_cta`) | **+17.89** |
| Bố cục & Nhịp đọc (`layout_cadence`) | **+10.84** |
| Mốc cụ thể & Dẫn chứng (`anchor_specificity`) | **+0.00** |
| Chuẩn Format & Kênh (`format_fit`) | **+17.02** |

## 3. Phân Rã Theo 6 Kênh Nội Dung

| Kênh (`genre`) | Số cặp | Thắng | Judge (AI → Sạch) | Tăng Judge | Giảm Slop | Đạt cổng |
|---|---:|---:|---:|---:|---:|---:|
| `social` | 6 | 6/6 | 54.9 → 99.5 | **+44.6** | **−43.3** | 6/6 |
| `micro_social` | 3 | 3/3 | 58.4 → 100.0 | **+41.6** | **−26.3** | 3/3 |
| `visual_text` | 2 | 2/2 | 59.6 → 100.0 | **+40.4** | **−37.0** | 2/2 |
| `script` | 2 | 2/2 | 41.2 → 100.0 | **+58.8** | **−45.5** | 2/2 |
| `sales` | 2 | 2/2 | 22.0 → 100.0 | **+78.0** | **−48.0** | 2/2 |
| `english` | 3 | 3/3 | 46.6 → 100.0 | **+53.4** | **−34.0** | 3/3 |

## 4. Chi Tiết Từng Cặp Đề

| Mã đề | Kênh | Thắng | Đảo chiều | Judge (AI → Sạch) | Slop (AI → Sạch) | Giữ số liệu | Kết quả |
|---|---|---:|---:|---:|---:|---:|---|
| `gen-01-social-so-quy-18p` | `social` | B | OK | 27.1 → 99.0 | 95 → 0 | ĐẠT | **ĐẠT** |
| `gen-02-social-hoan-don-14tr6` | `social` | B | OK | 51.1 → 100.0 | 39 → 0 | ĐẠT | **ĐẠT** |
| `gen-03-social-ton-kho-18tr` | `social` | B | OK | 77.8 → 100.0 | 22 → 0 | ĐẠT | **ĐẠT** |
| `gen-04-social-may-in-tem-ket-giay` | `social` | B | OK | 61.3 → 100.0 | 32 → 0 | ĐẠT | **ĐẠT** |
| `gen-05-social-ca-phe-sang-39k` | `social` | B | OK | 52.1 → 99.0 | 42 → 0 | ĐẠT | **ĐẠT** |
| `gen-06-social-chot-don-15h30` | `social` | B | OK | 60.1 → 99.0 | 30 → 0 | ĐẠT | **ĐẠT** |
| `gen-07-micro-social-120-don` | `micro_social` | B | OK | 54.8 → 100.0 | 41 → 0 | ĐẠT | **ĐẠT** |
| `gen-08-micro-social-giam-loi-12-3` | `micro_social` | B | OK | 46.0 → 100.0 | 18 → 0 | ĐẠT | **ĐẠT** |
| `gen-09-micro-social-gia-von-ship` | `micro_social` | B | OK | 74.5 → 100.0 | 20 → 0 | ĐẠT | **ĐẠT** |
| `gen-10-visual-carousel-phi-san` | `visual_text` | B | OK | 46.0 → 100.0 | 48 → 0 | ĐẠT | **ĐẠT** |
| `gen-11-visual-card-kiem-kho-14p` | `visual_text` | B | OK | 73.2 → 100.0 | 26 → 0 | ĐẠT | **ĐẠT** |
| `gen-12-script-reels-kiem-kho-14p` | `script` | B | OK | 36.5 → 100.0 | 67 → 0 | ĐẠT | **ĐẠT** |
| `gen-13-script-reels-bill-nham-gia` | `script` | B | OK | 46.0 → 100.0 | 24 → 0 | ĐẠT | **ĐẠT** |
| `gen-14-sales-bang-dong-tien-fb` | `sales` | B | OK | 22.0 → 100.0 | 56 → 0 | ĐẠT | **ĐẠT** |
| `gen-15-sales-email-bao-gia-ke-toan` | `sales` | B | OK | 22.0 → 100.0 | 40 → 0 | ĐẠT | **ĐẠT** |
| `gen-16-english-sqlite-wal-latency` | `english` | B | OK | 34.0 → 100.0 | 54 → 0 | ĐẠT | **ĐẠT** |
| `gen-17-english-worker-oom-fix` | `english` | B | OK | 71.9 → 100.0 | 22 → 0 | ĐẠT | **ĐẠT** |
| `gen-18-english-release-note-cli` | `english` | B | OK | 34.0 → 100.0 | 26 → 0 | ĐẠT | **ĐẠT** |

## 5. Tái Lập Phép Đo

```bash
python3 scripts/unslop_gen_eval.py --write-md benchmarks/GEN-EVAL-REPORT.md --fail-on-miss
python3 scripts/unslop_cli.py eval-gen --json
```