# Báo Cáo Micro-Content Benchmark — `unslop-text v7.2.1`

> Tự động sinh từ phép đo thật bởi `python3 scripts/unslop_content_bench.py --write-md benchmarks/BENCHMARK-REPORT.md` (không hardcode số liệu).
> **Môi trường đo (`FACT`):** Python `3.11.18` · `Darwin arm64` · `0 external dependencies (Python stdlib)` · Corpus: `benchmarks/content_craft_corpus.json` (`120` ca = `60` Golden Human + `60` Adversarial).
> **Quy tắc phân loại đồng nhất:** `predicted_slop = (slop_score >= 6) or (hard_errors > 0)` (`include_custom_tells=False`).

## 1. Tổng Quan Chỉ Số Toàn Cục (`FACT`)

| Chỉ số | Giá trị đo thật |
|---|---:|
| Tổng số ca kiểm thử | **120** (60 Golden / 60 Adversarial) |
| Ma trận nhầm lẫn (TP / FP / TN / FN) | **60 / 0 / 60 / 0** |
| Accuracy toàn cục | **100.0%** |
| Precision / Recall | 100.0% / 100.0% |
| **F1 Score** | **100.0%** |
| **False Positive Rate (FPR)** | **0.0%** |
| Mean SlopScore (Golden vs Adversarial) | **0.00** vs **33.08** |
| Mean HumanityScore (Golden vs Adversarial) | **100.00** vs **66.92** |
| Mean CraftScore 6 trục (Golden vs Adversarial) | **99.95** vs **69.53** (**+30.42 điểm**) |
| Mean AnchorDensity / 100 từ (Golden vs Adversarial) | **11.22** vs **3.56** |
| **Separation Margin (Adversarial − Golden)** | **+33.08 điểm** |
| Craft Contract Pass Rate (đúng luật/neo/format) | **120/120 (100.0%)** |
| Độ trễ phân tích (Mean / p50 / p95) | **0.696 ms** / **0.669 ms** / **1.035 ms** (1436.6 docs/s trên 600 lượt) |

## 2. Kết Quả Chi Tiết Theo 6 Tầng Kiểm Định Vi Mô

| Tầng kiểm định | Ca (G/A) | TP/FP/TN/FN | Accuracy | Precision | Recall | **F1** | **FPR** | Slop (G vs A) | Humanity (G vs A) | Anchor/100w (G vs A) | **Tách biệt** | Contract |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Tầng 1 — Từng chữ & Từng câu (`word_sentence`) | 24 (11/13) | 13/0/11/0 | 100.0% | 100.0% | 100.0% | **100.0%** | 0.0% | 0.0 vs 45.4 | 100.0 vs 54.6 | 13.37 vs 2.69 | **+45.4** | 24/24 |
| Tầng 2 — Từng Hook (`hook`) | 23 (10/13) | 13/0/10/0 | 100.0% | 100.0% | 100.0% | **100.0%** | 0.0% | 0.0 vs 18.0 | 100.0 vs 82.0 | 10.81 vs 2.05 | **+18.0** | 23/23 |
| Tầng 3 — Từng Bait & CTA (`bait_cta`) | 19 (9/10) | 10/0/9/0 | 100.0% | 100.0% | 100.0% | **100.0%** | 0.0% | 0.0 vs 23.5 | 100.0 vs 76.5 | 9.07 vs 4.61 | **+23.5** | 19/19 |
| Tầng 4 — Từng Bố cục (`layout`) | 16 (8/8) | 8/0/8/0 | 100.0% | 100.0% | 100.0% | **100.0%** | 0.0% | 0.0 vs 17.0 | 100.0 vs 83.0 | 13.20 vs 5.14 | **+17.0** | 16/16 |
| Tầng 5 — Từng Format (10 thể loại) (`format`) | 24 (12/12) | 12/0/12/0 | 100.0% | 100.0% | 100.0% | **100.0%** | 0.0% | 0.0 vs 61.2 | 100.0 vs 38.8 | 10.62 vs 3.13 | **+61.2** | 24/24 |
| Tầng 6 — Edge-case & Chống phạt nhầm (`anti_fp`) | 14 (10/4) | 4/0/10/0 | 100.0% | 100.0% | 100.0% | **100.0%** | 0.0% | 0.0 vs 13.8 | 100.0 vs 86.2 | 10.35 vs 6.76 | **+13.8** | 14/14 |

## 3. Độ Phủ & Hiệu Năng Trên Đủ 10 Thể Loại (`genre`)

| Thể loại (`genre`) | Ca (G/A) | TP/FP/TN/FN | Accuracy | **F1** | **FPR** | Slop (G vs A) | Humanity (G vs A) | Anchor/100w (G vs A) | **Tách biệt** | Contract |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `micro_social` | 5 (3/2) | 2/0/3/0 | 100.0% | **100.0%** | 0.0% | 0.0 vs 39.0 | 100.0 vs 61.0 | 5.04 vs 4.76 | **+39.0** | 5/5 |
| `social` | 65 (31/34) | 34/0/31/0 | 100.0% | **100.0%** | 0.0% | 0.0 vs 21.5 | 100.0 vs 78.5 | 11.08 vs 3.46 | **+21.5** | 65/65 |
| `visual_text` | 7 (4/3) | 3/0/4/0 | 100.0% | **100.0%** | 0.0% | 0.0 vs 19.3 | 100.0 vs 80.7 | 12.65 vs 2.70 | **+19.3** | 7/7 |
| `script` | 7 (4/3) | 3/0/4/0 | 100.0% | **100.0%** | 0.0% | 0.0 vs 49.0 | 100.0 vs 51.0 | 9.17 vs 3.84 | **+49.0** | 7/7 |
| `sales` | 14 (7/7) | 7/0/7/0 | 100.0% | **100.0%** | 0.0% | 0.0 vs 34.1 | 100.0 vs 65.9 | 9.46 vs 4.07 | **+34.1** | 14/14 |
| `technical` | 4 (2/2) | 2/0/2/0 | 100.0% | **100.0%** | 0.0% | 0.0 vs 64.5 | 100.0 vs 35.5 | 13.18 vs 9.22 | **+64.5** | 4/4 |
| `academic` | 2 (1/1) | 1/0/1/0 | 100.0% | **100.0%** | 0.0% | 0.0 vs 74.0 | 100.0 vs 26.0 | 8.25 vs 0.00 | **+74.0** | 2/2 |
| `administrative` | 2 (1/1) | 1/0/1/0 | 100.0% | **100.0%** | 0.0% | 0.0 vs 39.0 | 100.0 vs 61.0 | 14.02 vs 9.62 | **+39.0** | 2/2 |
| `english` | 10 (5/5) | 5/0/5/0 | 100.0% | **100.0%** | 0.0% | 0.0 vs 70.8 | 100.0 vs 29.2 | 15.25 vs 1.69 | **+70.8** | 10/10 |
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
| `t6-golden-09-anti-fp-99-phan-tram-so-lieu-that` | golden | `social` | 0 | 100 | 8 (15.4/100w) | `short` | **ĐẠT** (TN) | — |
| `t6-golden-10-anti-fp-tu-cham-cong-va-binh-luan-hop-le` | golden | `social` | 0 | 100 | 3 (5.0/100w) | `short` | **ĐẠT** (TN) | — |
| `t6-adv-03-boundary-g4-not-x-but-y-dau-bai` | adversarial | `social` | 6 | 94 | 4 (10.5/100w) | `micro` | **ĐẠT** (TP) | G4_NOT_X_BUT_Y |
| `t6-adv-04-boundary-fictional-third-person-shop` | adversarial | `social` | 19 | 81 | 2 (4.3/100w) | `short` | **ĐẠT** (TP) | G4_FICTIONAL_THIRD_PERSON_SHOP |

## 5. Nhật Ký Sai Lệch (False Positive / False Negative / Lệch Contract)

- **0 ca sai lệch**: toàn bộ phân loại nhị phân (TP/TN) và hợp đồng luật vi mô (rule/anchor/voice_format/spoken_seconds) đều đạt 100%.

## 6. Tái Lập Phép Đo Trên Mọi Máy

```bash
python3 scripts/unslop_content_bench.py --write-md benchmarks/BENCHMARK-REPORT.md
python3 scripts/unslop_content_bench.py --json
python3 -m unittest tests/test_content_benchmark.py -v
```
