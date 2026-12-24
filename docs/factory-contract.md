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

## Đường viết: factory brief / factory pack

```bash
python3 scripts/unslop_cli.py factory brief <request.json|-> [--voice LABEL]
python3 scripts/unslop_cli.py factory pack <nháp|-> --request <request.json|->
```

Gọi `brief` để lấy prompt, người hoặc model viết bài, rồi gọi `pack`. Không gọi model, không ghi tệp, không đăng. Đọc `status`, đừng chỉ nhìn mã thoát.

| Trường trong request | Ý nghĩa |
|---|---|
| `schema` | Bắt buộc, đúng `unslop.factory_request.v1`. |
| `dialect` | `south` (mặc định), `north`, `central`, `neutral`. |
| `mix` | Tệp `mix.json` của content-factory, không bắt buộc. Chỉ dùng `title`, `allowed_facts`, `fact_ids`, `post_key`, `icp_id`, `pain_id`, `matrix_combo.archetype` (mã `AR-01`..`AR-14`). Khóa khác bị bỏ qua. |
| `brief` | `channel` (`post` mặc định, `caption`, `script`), `topic`, `facts`, `audience`, `reader_mind`, `own_view`, `insight`, `doubt`, `knowledge`, `vision`, `goal`, `cta`, `length_words`. Khóa lạ là lỗi. |

`topic` thiếu thì lấy `mix.title`; tiêu đề trong `handoff` luôn là `topic`. `facts` là `brief.facts` cộng `allowed_facts[].value` có `public_allowed: true`. `scope_note` chỉ vào cuối prompt, không vào phiếu.

Dữ kiện không công khai luôn thắng: so theo chuỗi từ (bỏ dấu câu, hoa thường, ký tự vô hình). Nằm trong `topic`, ô chữ, dữ kiện hay `scope_note` được dùng thì là `invalid_request` (chỉ nêu tên khóa); kể cả các mã trong `mix`; nằm trong bản nháp thì `FAC1`. Chữ trong request giống khóa bí mật cũng là `invalid_request`.

Số trong bài (`HV20`): đọc cả đơn vị (`2 trăm triệu`, `3 chục`, `vạn`, `củ`, `3M` hoa viết liền; `3m` là mét) và phải có trong phiếu (`50 nghìn` = `50.000` = `50k`; `1 triệu rưỡi` = `1,5 triệu`; `%` là loại riêng), hoặc là tổng/hiệu hai số trần viết bằng chữ số trong cùng một dữ kiện (dữ kiện quá 20 số thì không cộng trừ). `1 triệu 2` chỉ là 1,2 triệu khi sau đó là dấu câu hoặc hết dòng. `1 triệu 500 nghìn` là một số, không cho phép riêng `500 nghìn`. Khoảng `2-3 triệu` (cả `2 đến 3`, `2 hoặc 3`, `2, 3`) là 2 triệu và 3 triệu, cả hai phải có trong phiếu. Ngoại tệ (`$`, `usd`, `đô`, `tỏi`) là loại riêng. Số viết bằng chữ trong phiếu chỉ cho phép đúng cặp số và từ đi sau (`sáu bánh` cho `6 bánh`) hoặc kèm đơn vị (`hai triệu`); số ghép, `thứ sáu`, `tháng mười` không cho phép gì. Được miễn: số thứ tự của danh sách 1., 2., 3. và 1, 2, 3 không kèm đơn vị, trừ phân số (`2/3`), tỷ lệ (`1:3`), `3 rưỡi` và số đứng ngay sau một số có đơn vị (`5 triệu 2 tháng`).

Đầu ra `brief` (`unslop.factory_brief.v1`): `ok`, `status`, `missing` (`field`, `label`, `why`, `question`), `brief`, `prompt`, `excluded_fact_ids`.
Đầu ra `pack` (`unslop.factory_output.v1`): `ok`, `status`, `missing`, `gates`, `violations`, `red_zones`, `needs_human_read`, `advisories`, `content_sha256`, `handoff`. `advisories` (mặc định `[]`, rỗng cả khi `needs_input` hay `FAC1`) là cảnh báo của cổng chấm, mỗi mục có `rule_id`, `line`, `snippet`, `label`, `suggestion`; không đổi `status`. Bài `ready` vẫn có thể kèm cảnh báo danh tính (`PII_*`), bên gọi phải đưa cho người duyệt xem. Bài được chấm theo thể loại của kênh và thêm `social`. `handoff` chỉ có khi `ready`, luôn là `mode: draft` và `requires_human_approval: true`. Vẫn cần người đọc: số viết bằng chữ trong bài không bị soi; số ghép và khoảng bằng chữ trong phiếu (`mười lăm`, `hai đến ba triệu`) phải ghi bằng chữ số; chỉ so nguyên văn dữ kiện riêng, viết lại theo lời khác thì lọt.

| Mã thoát | `status` |
|---|---|
| `0` | `ready` |
| `1` | `needs_input` (thiếu ô) hoặc `needs_revision` (bài không đạt) |
| `2` | `invalid_request`, stdout là `unslop.factory_error.v1` |

Ở cả ba mã, stdout là JSON và stderr rỗng. Ví dụ request (dữ liệu bịa):

```json
{
  "schema": "unslop.factory_request.v1",
  "mix": {
    "title": "Sổ đơn bánh của tiệm nhỏ",
    "allowed_facts": [
      {"fact_id": "F1", "value": "Tối thứ Sáu chị chủ tiệm ghi sót 4 đơn bánh trong sổ", "public_allowed": true, "scope_note": "chỉ nói cho một tối"}
    ]
  },
  "brief": {
    "facts": ["Khách nhắn nguyên văn: \"chị ơi bánh của em đâu\""],
    "audience": "chị chủ tiệm bánh nhỏ tự ghi đơn bằng sổ",
    "reader_mind": "mình nhớ được hết, ghi thêm chỉ tốn công",
    "own_view": "sổ tay vẫn dùng được nếu tối nào cũng đọc lại",
    "insight": "đơn sót phần lớn nằm ở tin nhắn đến lúc đang đứng lò"
  }
}
```

Phía content-factory mới được đọc từ một bản sao mã, chưa chạy chung với nhau.
