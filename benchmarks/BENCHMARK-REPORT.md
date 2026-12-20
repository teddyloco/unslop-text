# Báo Cáo Micro-Content Benchmark — `unslop-text v6.4.0`

> Tự động sinh từ phép đo thật bởi `python3 scripts/unslop_content_bench.py --write-md benchmarks/BENCHMARK-REPORT.md` (không hardcode số liệu).
> **Môi trường đo (`FACT`):** Python `3.11.18` · `Darwin arm64` · `0 external dependencies (Python stdlib)` · Corpus: `benchmarks/content_craft_corpus.json` (`92` ca = `46` Golden Human + `46` Adversarial).
> **Quy tắc phân loại đồng nhất:** `predicted_slop = (slop_score >= 6) or (hard_errors > 0)` (`include_custom_tells=False`).

## 1. Tổng Quan Chỉ Số Toàn Cục (`FACT`)

| Chỉ số | Giá trị đo thật |
|---|---:|
| Tổng số ca kiểm thử | **92** (46 Golden / 46 Adversarial) |
| Ma trận nhầm lẫn (TP / FP / TN / FN) | **46 / 0 / 46 / 0** |
| Accuracy toàn cục | **100.0%** |
| Precision / Recall | 100.0% / 100.0% |
| **F1 Score** | **100.0%** |
| **False Positive Rate (FPR)** | **0.0%** |
| Mean SlopScore (Golden vs Adversarial) | **0.00** vs **38.98** |
| Mean HumanityScore (Golden vs Adversarial) | **100.00** vs **61.02** |
| Mean AnchorDensity / 100 từ (Golden vs Adversarial) | **10.97** vs **2.45** |
| **Separation Margin (Adversarial − Golden)** | **+38.98 điểm** |
| Craft Contract Pass Rate (đúng luật/neo/format) | **92/92 (100.0%)** |
| Độ trễ phân tích (Mean / p50 / p95) | **0.709 ms** / **0.695 ms** / **1.065 ms** (1409.3 docs/s trên 460 lượt) |

## 2. Kết Quả Chi Tiết Theo 6 Tầng Kiểm Định Vi Mô

| Tầng kiểm định | Ca (G/A) | TP/FP/TN/FN | Accuracy | Precision | Recall | **F1** | **FPR** | Slop (G vs A) | Humanity (G vs A) | Anchor/100w (G vs A) | **Tách biệt** | Contract |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Tầng 1 — Từng chữ & Từng câu (`word_sentence`) | 20 (9/11) | 11/0/9/0 | 100.0% | 100.0% | 100.0% | **100.0%** | 0.0% | 0.0 vs 50.6 | 100.0 vs 49.4 | 12.64 vs 2.14 | **+50.6** | 20/20 |
| Tầng 2 — Từng Hook (`hook`) | 17 (7/10) | 10/0/7/0 | 100.0% | 100.0% | 100.0% | **100.0%** | 0.0% | 0.0 vs 19.9 | 100.0 vs 80.1 | 10.44 vs 1.15 | **+19.9** | 17/17 |
| Tầng 3 — Từng Bait & CTA (`bait_cta`) | 13 (6/7) | 7/0/6/0 | 100.0% | 100.0% | 100.0% | **100.0%** | 0.0% | 0.0 vs 28.1 | 100.0 vs 71.9 | 8.85 vs 2.44 | **+28.1** | 13/13 |
| Tầng 4 — Từng Bố cục (`layout`) | 12 (6/6) | 6/0/6/0 | 100.0% | 100.0% | 100.0% | **100.0%** | 0.0% | 0.0 vs 16.0 | 100.0 vs 84.0 | 12.23 vs 4.55 | **+16.0** | 12/12 |
| Tầng 5 — Từng Format (10 thể loại) (`format`) | 20 (10/10) | 10/0/10/0 | 100.0% | 100.0% | 100.0% | **100.0%** | 0.0% | 0.0 vs 71.4 | 100.0 vs 28.6 | 10.84 vs 2.09 | **+71.4** | 20/20 |
| Tầng 6 — Edge-case & Chống phạt nhầm (`anti_fp`) | 10 (8/2) | 2/0/8/0 | 100.0% | 100.0% | 100.0% | **100.0%** | 0.0% | 0.0 vs 15.0 | 100.0 vs 85.0 | 10.38 vs 6.13 | **+15.0** | 10/10 |

## 3. Độ Phủ & Hiệu Năng Trên Đủ 10 Thể Loại (`genre`)

| Thể loại (`genre`) | Ca (G/A) | TP/FP/TN/FN | Accuracy | **F1** | **FPR** | Slop (G vs A) | Humanity (G vs A) | Anchor/100w (G vs A) | **Tách biệt** | Contract |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `micro_social` | 3 (2/1) | 1/0/2/0 | 100.0% | **100.0%** | 0.0% | 0.0 vs 56.0 | 100.0 vs 44.0 | 5.28 vs 0.00 | **+56.0** | 3/3 |
| `social` | 46 (22/24) | 24/0/22/0 | 100.0% | **100.0%** | 0.0% | 0.0 vs 24.3 | 100.0 vs 75.7 | 10.67 vs 1.86 | **+24.3** | 46/46 |
| `visual_text` | 5 (3/2) | 2/0/3/0 | 100.0% | **100.0%** | 0.0% | 0.0 vs 29.5 | 100.0 vs 70.5 | 12.01 vs 0.47 | **+29.5** | 5/5 |
| `script` | 6 (3/3) | 3/0/3/0 | 100.0% | **100.0%** | 0.0% | 0.0 vs 49.0 | 100.0 vs 51.0 | 7.65 vs 3.84 | **+49.0** | 6/6 |
| `sales` | 11 (6/5) | 5/0/6/0 | 100.0% | **100.0%** | 0.0% | 0.0 vs 43.0 | 100.0 vs 57.0 | 9.63 vs 3.47 | **+43.0** | 11/11 |
| `technical` | 4 (2/2) | 2/0/2/0 | 100.0% | **100.0%** | 0.0% | 0.0 vs 64.5 | 100.0 vs 35.5 | 13.18 vs 9.22 | **+64.5** | 4/4 |
| `academic` | 2 (1/1) | 1/0/1/0 | 100.0% | **100.0%** | 0.0% | 0.0 vs 74.0 | 100.0 vs 26.0 | 8.25 vs 0.00 | **+74.0** | 2/2 |
| `administrative` | 2 (1/1) | 1/0/1/0 | 100.0% | **100.0%** | 0.0% | 0.0 vs 39.0 | 100.0 vs 61.0 | 14.02 vs 9.62 | **+39.0** | 2/2 |
| `english` | 9 (4/5) | 5/0/4/0 | 100.0% | **100.0%** | 0.0% | 0.0 vs 70.8 | 100.0 vs 29.2 | 14.41 vs 1.69 | **+70.8** | 9/9 |
| `general` | 4 (2/2) | 2/0/2/0 | 100.0% | **100.0%** | 0.0% | 0.0 vs 68.5 | 100.0 vs 31.5 | 18.27 vs 0.83 | **+68.5** | 4/4 |

## 4. Kiểm Chứng Edge-Case & Chống Phạt Nhầm (`anti_fp`)

| Mã ca | Nhãn | Genre | Slop | Humanity | Anchor | Voice Format | Kết quả | Luật kích hoạt |
|---|---|---|---:|---:|---:|---|---|---|
| `t6-golden-01-tien-grouped-1250000d-single-anchor` | golden | `social` | 0 | 100 | 2 (9.1/100w) | `sales` | **ĐẠT** (TN) | — |
| `t6-golden-02-disclaimer-phu-dinh-red1` | golden | `sales` | 0 | 100 | 4 (10.8/100w) | `sales` | **ĐẠT** (TN) | — |
| `t6-golden-03-chuyen-mua-banh-mi-khong-nham-sales` | golden | `micro_social` | 0 | 100 | 1 (5.6/100w) | `micro` | **ĐẠT** (TN) | — |
| `t6-golden-04-mot-lan-khong-phai-x-ma-y-cuoi-bai` | golden | `social` | 0 | 100 | 6 (15.4/100w) | `micro` | **ĐẠT** (TN) | — |
| `t6-golden-05-hinh-anh-quen-giua-bai-va-1-triad` | golden | `social` | 0 | 100 | 3 (6.5/100w) | `short` | **ĐẠT** (TN) | — |
| `t6-golden-06-quote-khac-mien-khong-phat-clash` | golden | `social` | 0 | 100 | 7 (11.9/100w) | `short` | **ĐẠT** (TN) | — |
| `t6-adv-01-tien-grouped-bai-dai-van-thieu-neo` | adversarial | `social` | 16 | 84 | 1 (1.1/100w) | `sales` | **ĐẠT** (TP) | G4_NO_ANCHOR, CAD_MOBILE_LONG_PARA |
| `t6-adv-02-cam-ket-khang-dinh-sat-bien-red1` | adversarial | `sales` | 14 | 86 | 3 (11.1/100w) | `sales` | **ĐẠT** (TP) | RED1_UNVERIFIED_MONEY_CLAIM |
| `t6-golden-07-anti-fp-vi-khen-cu-the-co-so-lieu` | golden | `social` | 0 | 100 | 8 (10.4/100w) | `short` | **ĐẠT** (TN) | — |
| `t6-golden-08-anti-fp-en-specific-peer-comment` | golden | `english` | 0 | 100 | 7 (13.5/100w) | `short` | **ĐẠT** (TN) | — |

## 5. Nhật Ký Sai Lệch (False Positive / False Negative / Lệch Contract)

- **0 ca sai lệch**: toàn bộ phân loại nhị phân (TP/TN) và hợp đồng luật vi mô (rule/anchor/voice_format/spoken_seconds) đều đạt 100%.

## 6. Tái Lập Phép Đo Trên Mọi Máy

```bash
python3 scripts/unslop_content_bench.py --write-md benchmarks/BENCHMARK-REPORT.md
python3 scripts/unslop_content_bench.py --json
python3 -m unittest tests/test_content_benchmark.py -v
```
