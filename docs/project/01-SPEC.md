# Spec: nối unslop-text với content-factory

Trạng thái: bản 1, 22/12/2026. Hợp đồng chi tiết cho bên gọi: `docs/factory-contract.md`, mục "Đường viết".

## Mục tiêu

Đường chạy thử: ICP/insight → bài viết qua unslop-text → content-factory → reels-studio → gói đăng nháp.
unslop-text chỉ lo hai đầu của mình: nhận nguyên liệu và trả bài kèm gói bàn giao. Không gọi model, không mạng, không ghi tệp, không đăng bài.

## Vì sao cần

`write-prompt` nay dừng khi phiếu thiếu một trong 6 ô. Bộ viết kịch bản của content-factory mới gửi `topic`, `facts`, `audience`, và khi lệnh thoát khác 0 thì bỏ qua lặng lẽ. Kết quả: bài vẫn ra nhưng không hề qua đường viết của unslop-text, và không ai biết. Phần nối phải nói rõ thiếu gì, bằng JSON trên stdout.

## Hai lệnh

1. `unslop factory brief <request.json|->`: phiếu đủ thì trả prompt viết bài; thiếu thì trả danh sách ô thiếu kèm câu cần hỏi.
2. `unslop factory pack <draft|-> --request <request.json>`: chấm bản nháp, đạt thì trả gói bàn giao (`handoff`), không đạt thì `handoff` là `null`.

Người hoặc model viết bài đứng giữa hai lệnh.

## Quyết định

- `mix` là nguyên tệp `mix.json` của content-factory, không bắt bên kia đổi. 6 ô nằm riêng ở `brief`.
- Chỉ hai thứ được lấy từ `mix` khi `brief` chưa có: `topic` từ `title`, `facts` cộng thêm `allowed_facts[].value` có `public_allowed: true`. Đây là chép, không phải suy ra.
- Không suy `audience` từ `icp_id`, không suy `insight` từ `hook_angle` hay `pain_label`. Bốn ô `audience`, `reader_mind`, `own_view`, `insight` phải do người trả lời.
- `scope_note` đi vào prompt nhưng không vào phiếu. Ghi chú kiểu "cấm dùng con số X" mà nằm trong phiếu thì máy chấm sẽ tưởng X là số được phép.
- Chấm thêm thể loại `social` ngoài thể loại của kênh, vì content-factory chấm caption theo `social`. Tránh cảnh đạt bên này, trượt bên kia.
- Gói bàn giao luôn là nháp và luôn cần người duyệt. Không có tuỳ chọn tắt.
- Chỉ nhận kênh `post`, `caption`, `script`. `message` là tin gửi khách, ngoài phạm vi. `visual_text` do content-factory tự dựng từ caption.
- Dữ kiện không công khai luôn thắng. Cùng một dữ kiện vừa riêng vừa nằm trong phiếu hay `scope_note` được dùng là lỗi request; không có ngoại lệ "người viết tự ghi".
- Tiêu đề trong gói bàn giao là `topic`. `mix.title` chỉ dùng khi `brief.topic` trống.
- Số trong bài phải truy được về phiếu, kể cả đơn vị ghép (`2 trăm triệu`, `3 chục`, `triệu rưỡi`) và phần trăm; phiếu và bài đọc bằng cùng một bộ đọc. Trong bài, vế trái của khoảng (`2-3 triệu`) chỉ được đọc theo đơn vị của vế phải, không còn là số 2 trần. Số viết bằng chữ trong phiếu phải khớp cả từ đi sau, số ghép bằng chữ không cho phép từng phần. Miễn số thứ tự danh sách và 1, 2, 3 không kèm đơn vị (trừ phân số, tỷ lệ, ngoại tệ). Đường này tự soi số nên tắt `HV20` của cổng, các lệnh khác giữ nguyên.
- Còn hở: số viết bằng chữ trong bài không bị soi; số ghép và khoảng bằng chữ trong phiếu phải ghi bằng chữ số; dữ kiện riêng được viết lại bằng lời khác không bị phát hiện; số và đơn vị nằm ở hai dòng khác nhau; 1, 2, 3 không kèm đơn vị tiền hay phần trăm vẫn lọt (`gấp 3 lần`, `3m`, `3 đồng`), kể cả tiếng lóng (`3 lít`) hay khoảng nối bằng từ lạ; số trần viết bằng chữ số không so từ đi sau (phiếu `4 đơn` thì `4 khách` lọt); `mỗi năm khách` trong phiếu bị đọc là `5 khách`. Ngược lại có lúc chặn oan (`Tháng 2, 3 triệu` đọc thành khoảng), khi đó viết lại câu. Soi số là lưới đỡ, không thay người duyệt.

## Đã khớp với bên kia tới đâu

Đọc mã content-factory qua bản sao trên Mac ngày 22/12/2026, chỉ đọc. Gói bàn giao đã qua khuôn `bundle.v2` chép từ bản sao đó, bằng dữ liệu giả. Chưa chạy chung với mã thật của content-factory hay reels-studio. Bản sao có thể cũ hơn nhánh đang làm bên đó.

## Việc của bên giữ content-factory

- Gọi `factory brief` trước khi viết, đọc `status` thay vì chỉ nhìn mã thoát.
- Có chỗ cho người điền 4 ô mà `mix.json` không có.
- Nhận `handoff` vào bước script và package.

## Tiêu chí nghiệm thu

1. Thiếu từng ô trong 6 ô: `status` là `needs_input`, `missing` nêu đúng ô, mã thoát 1, stderr rỗng, không có prompt.
2. Đủ 6 ô: có prompt, mã thoát 0.
3. Dữ kiện `public_allowed` khác `true` không xuất hiện ở bất cứ đâu trong prompt hay handoff.
4. Bài có số không nằm trong phiếu, kể cả số chỉ nằm trong `scope_note`: `needs_revision`, `handoff` null.
5. Bài đạt: `handoff` có đủ khoá, `mode` là `draft`, `requires_human_approval` là `true`.
6. JSON hỏng, sai kiểu, sai `schema`, kênh không nhận: `invalid_request`, mã thoát 2, lỗi nằm trên stdout.
7. Chạy trọn brief → bài mẫu tự đặt → pack bằng dòng lệnh trong test.
8. Cảnh báo của cổng chấm (như họ tên kèm chuyện nợ) nằm trong `advisories` của pack, không đổi `status`; bài chép dữ kiện riêng thì `advisories` rỗng.
