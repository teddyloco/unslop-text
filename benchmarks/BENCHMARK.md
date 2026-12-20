# Benchmark Đo Lường Thực Tế — `unslop-text v7.0.0`

> Tự động sinh trực tiếp bởi `python3 scripts/unslop_bench.py` (không hardcode số liệu).  
> **Môi trường đo:** Python `3.11.18` · `Darwin arm64` · **0 external dependencies** · `AgentSea` (Apache-2.0)

## 1. Độ chính xác & Chống phạt nhầm trên 101 ca × 10 thể loại

| Phương pháp | TP | TN | FP | FN | Precision | Recall | **F1 Score** | **False Positive Rate** | Tách biệt (Slop vs Sạch) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| unslop-text v7.0.0 (7-Dim + 10-Genre) | 54 | 46 | 0 | 0 | 100.0% | 100.0% | **100.0%** | **0.0%** | +32.2 (33 vs 0.8) |
| 7-Dim Single-Genre (general) | 31 | 46 | 0 | 23 | 100.0% | 57.4% | **72.9%** | **0.0%** | +19.5 (20.2 vs 0.7) |
| Keyword-Only Baseline | 14 | 42 | 4 | 40 | 77.8% | 25.9% | **38.9%** | **8.7%** | +10.4 (12.7 vs 2.3) |

## 2. Hiệu năng & Tối ưu tốc độ (Compiled Rule Plan + C-Prefilter)

Đo thật trên **2,525 lượt phân tích hỗn hợp** bằng `time.perf_counter()` và `tracemalloc`:

| Chế độ chạy | Thông lượng (`docs/s`) | Độ trễ (`ms/tệp`) | Ghi chú |
|---|---:|---:|---|
| **`unslop-text v7.0.0` (Full 7-Dim + C-Prefilter)** | **2,000.0** | **0.500 ms** | Nhanh hơn **1.56×** (apples-to-apples) · Peak RAM `333.3 KB` |
| Baseline Full 7-Dim (v5.0 chưa tối ưu C-Prefilter) | 1,280.3 | 0.781 ms | Quét đầy đủ 7 chiều chưa tiền lọc chuỗi C |

## 3. Cổng Bảo toàn Dữ kiện (`unslop compare` — Fact-Preservation Guard)

- **Kết quả:** **10/10 (100.0%)** nhận diện chính xác cả 5 cặp sửa sạch bảo toàn số liệu lẫn 5 cặp đánh rơi hoặc tự bịa thêm số liệu/giá/mốc giờ.

## 4. Tốc độ & An toàn Học Corpus 100 bài (`unslop learn`)

- **Đầu vào:** 100 bài mẫu (90 bài sạch + 10 bài AI slop nhiễu + 360 token URL/handle/email/SĐT).
- **Kết quả:** Giữ đúng `90` bài sạch, lọc sạch `10` bài AI slop, ẩn danh `360` PII (`zero_leak=True`) chỉ trong **`65.2 ms`** (`1,533.2 bài/giây`).

## Tái lập kết quả trên máy của bạn

```bash
python3 scripts/unslop_bench.py --export-md benchmarks/BENCHMARK.md --export-svg-dir assets
```
