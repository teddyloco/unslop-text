# Hợp đồng CLI JSON cho content-factory

Áp dụng cho `plugins/unslop-text` gọi `python3 scripts/unslop_cli.py` (hoặc `bin/unslop`) với `--format json` trên 4 thể loại: `social`, `sales`, `script`, `visual_text`. Chế độ JSON không ghi dòng nhắc thả sao (`stderr` rỗng khi chạy hợp lệ).

## Lệnh chuẩn

```bash
python3 scripts/unslop_cli.py lint <file|-> --genre <genre> --format json [--strict]
python3 scripts/unslop_cli.py gate <file|-> --genre <genre> --format json
```

## Trường JSON top-level bắt buộc

| Trường | Kiểu | Ý nghĩa |
|---|---|---|
| `verdict` | `string` | `lint`: `"PASS"` / `"FAIL"` (có xét `--strict`). `gate`: `"XUẤT BẢN (PASS 5/5)"` / `"XUẤT BẢN (PASS 6/6)"`, `"SỬA TIẾP (...)"`, `"EMPTY_CONTENT (...)"`. |
| `slop_score` | `int` (`0..100`) | Điểm slop tổng hợp 7 chiều (càng thấp càng tự nhiên). |
| `violations` | `array<object>` | Danh sách vi phạm (`rule_id`, `code`, `dimension`, `severity`, `weight`, `label`, `snippet`, `line`, `col`, `suggestion`), bằng `findings` (`lint`) hoặc `report.findings` (`gate`). |
| `red_zones` | `array<object>` | Tập con `violations` thuộc Vùng Đỏ, kèm `zone` (`RED-1` cho `RED1_UNVERIFIED_MONEY_CLAIM`, `RED-3` cho `RED3_SECRET_LEAK`). Không gồm luật lặp `redundancy` (như `RED2`). |

Trường cộng thêm, đọc hay không tùy ý:
- `violations[].blocks_publish` = `true`: chỗ này "nghe là biết AI". `gate` và `judge` trượt dù `slop_score` thấp; `severity` vẫn `"warn"`, `weight` cộng vào `slop_score` như luật thường nên `lint` chỉ trượt khi quá ngưỡng. `violations[].relaxed` = `true`: cả bài rõ giọng người nên lỗi trình bày hạ xuống `"info"`.
- `ai_likeness` (`lint`; `report` của `gate`): `verdict` (`"ai"`/`"human"`/`"unclear"`/`"skipped"`), `percent` (từ 50 là trượt, `null` khi `skipped`), `reasons`, `note`. `needs_human_read` (`gate`): điều máy không kết luận được, phải có người đọc.

Các trường cũ (`passed`, `findings`, `gates`, `report`, `metrics`, ...) giữ nguyên để tương thích ngược. Khi `lint` nhận nhiều tệp, 4 trường trên nằm trên từng mục trong `reports[]`. `RED-2` trong `rules/rules.json` là quy tắc vận hành, chưa có luật regex văn bản.

## Mã thoát (exit code)

- `0`: Đạt (`lint` không vượt ngưỡng & 0 lỗi cứng; `gate` đạt đủ cổng).
- `1`: Trượt (`lint` vượt ngưỡng/có lỗi cứng/có finding khi `--strict`; `gate` trượt cổng hoặc đầu vào rỗng `EMPTY_CONTENT`).
- `2`: Lỗi đầu vào/tham số (thiếu tệp, `--genre` không hợp lệ, thư mục rỗng ở `lint` hoặc truyền thư mục cho `gate`).

## Ví dụ JSON thật (trích 6 trường từ stdout)

`gate` đạt (`social`, exit `0`):
```bash
printf 'Tuần trước mình rút thời gian đối chiếu sổ quỹ từ 4 tiếng xuống 18 phút.\n' \
  | python3 scripts/unslop_cli.py gate - --genre social --format json \
  | python3 -c "import json,sys; d=json.load(sys.stdin); print(json.dumps({k:d[k] for k in ('genre','passed','verdict','slop_score','violations','red_zones')}, ensure_ascii=False, indent=2))"
```
```json
{
  "genre": "social",
  "passed": true,
  "verdict": "XUẤT BẢN (PASS 5/5)",
  "slop_score": 0,
  "violations": [],
  "red_zones": []
}
```

`lint` trượt Vùng Đỏ 1 (`sales`, exit `1`, bỏ `indent=2` để gọn):
```bash
printf 'Gói học cam kết ra đơn 100%% trong 7 ngày.\n' \
  | python3 scripts/unslop_cli.py lint - --genre sales --format json \
  | python3 -c "import json,sys; d=json.load(sys.stdin); print(json.dumps({k:d[k] for k in ('genre','passed','verdict','slop_score','violations','red_zones')}, ensure_ascii=False))"
```
```json
{"genre": "sales", "passed": false, "verdict": "FAIL", "slop_score": 14, "violations": [{"rule_id": "RED1_UNVERIFIED_MONEY_CLAIM", "code": "RED1", "dimension": "artifacts", "severity": "error", "weight": 12, "label": "Vùng Đỏ 1 — Cam kết doanh thu/thu nhập tuyệt đối cần kiểm chứng", "snippet": "cam kết ra đơn 100%", "line": 1, "col": 9, "suggestion": "Kiểm chứng lại theo Vùng Đỏ 1 (Tiền & Cam kết): chỉ ghi điều kiện bảo hành/hoàn tiền thật có căn cứ, cấm hứa doanh thu tuyệt đối."}], "red_zones": [{"zone": "RED-1", "rule_id": "RED1_UNVERIFIED_MONEY_CLAIM", "code": "RED1", "dimension": "artifacts", "severity": "error", "weight": 12, "label": "Vùng Đỏ 1 — Cam kết doanh thu/thu nhập tuyệt đối cần kiểm chứng", "snippet": "cam kết ra đơn 100%", "line": 1, "col": 9, "suggestion": "Kiểm chứng lại theo Vùng Đỏ 1 (Tiền & Cam kết): chỉ ghi điều kiện bảo hành/hoàn tiền thật có căn cứ, cấm hứa doanh thu tuyệt đối."}]}
```
