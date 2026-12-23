# Benchmark Đo Lường Thực Tế — `unslop-text v7.2.1`

> Tự động sinh trực tiếp bởi `python3 scripts/unslop_bench.py` (không hardcode số liệu).  
> **Môi trường đo:** Python `3.11.18` · `Darwin arm64` · **0 external dependencies** · `AgentSea` (Apache-2.0)

## 1. Độ chính xác & Chống phạt nhầm trên 105 ca × 10 thể loại

| Phương pháp | TP | TN | FP | FN | Precision | Recall | **F1 Score** | **False Positive Rate** | Tách biệt (Slop vs Sạch) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| unslop-text v7.2.1 (7-Dim + 10-Genre) | 59 | 46 | 0 | 0 | 100.0% | 100.0% | **100.0%** | **0.0%** | +30.3 (30.6 vs 0.3) |
| 7-Dim Single-Genre (general) | 34 | 46 | 0 | 25 | 100.0% | 57.6% | **73.1%** | **0.0%** | +18.6 (19.1 vs 0.5) |
| Keyword-Only Baseline | 14 | 42 | 4 | 45 | 77.8% | 23.7% | **36.4%** | **8.7%** | +9.3 (11.6 vs 2.3) |

## 2. Hiệu năng & Tối ưu tốc độ (Compiled Rule Plan + C-Prefilter)

Đo thật trên **2,625 lượt phân tích hỗn hợp** bằng `time.perf_counter()` và `tracemalloc`:

| Chế độ chạy | Thông lượng (`docs/s`) | Độ trễ (`ms/tệp`) | Ghi chú |
|---|---:|---:|---|
| **`unslop-text v7.2.1` (Full 7-Dim + C-Prefilter)** | **2,024.9** | **0.494 ms** | Nhanh hơn **1.66×** (apples-to-apples) · Peak RAM `332.9 KB` |
| Baseline Full 7-Dim (v5.0 chưa tối ưu C-Prefilter) | 1,218.8 | 0.820 ms | Quét đầy đủ 7 chiều chưa tiền lọc chuỗi C |

## 3. Cổng Bảo toàn Dữ kiện (`unslop compare` — Fact-Preservation Guard)

- **Kết quả:** **10/10 (100.0%)** nhận diện chính xác cả 5 cặp sửa sạch bảo toàn số liệu lẫn 5 cặp đánh rơi hoặc tự bịa thêm số liệu/giá/mốc giờ.

## 4. Tốc độ & An toàn Học Corpus 100 bài (`unslop learn`)

- **Đầu vào:** 100 bài mẫu (90 bài sạch + 10 bài AI slop nhiễu + 360 token URL/handle/email/SĐT).
- **Kết quả:** Giữ đúng `90` bài sạch, lọc sạch `10` bài AI slop, ẩn danh `360` PII (`zero_leak=True`) chỉ trong **`68.0 ms`** (`1,469.7 bài/giây`).

## Tái lập kết quả trên máy của bạn

```bash
python3 scripts/unslop_bench.py --export-md benchmarks/BENCHMARK.md --export-svg-dir assets
```
