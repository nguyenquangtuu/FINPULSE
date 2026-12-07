# FINPULSE Frontend (Web App)
> Nền tảng quản lý thu chi cá nhân & Lập ngân sách thông minh
> Chuẩn UI/UX Modern Fintech SaaS (Linear & Stripe style)

## 1. Khởi chạy cục bộ (Development)

```bash
cd Frontend
npm install
npm run dev
```

Truy cập: `http://localhost:3000`

## 2. Tính Năng & Phân Hệ Đã Hiện Thực
- **Passwordless Auth & Phiên bảo mật**: Đăng nhập/Đăng ký không mật khẩu qua Email OTP 6 số, kết hợp `HttpOnly` Refresh Cookie (`finpulse_rt`) & xoay vòng Refresh Token tự động, tự giữ phiên bền vững khi mạng chập chờn tạm thời (chỉ đăng xuất khi token thực sự hết hạn/bị thu hồi `401/403`).
- **Dashboard**: Chỉ số tài chính tháng, biểu đồ Thu vs Chi, Donut cơ cấu danh mục, thẻ tiến độ các ngân sách đang còn hiệu lực hiển thị đúng tên danh mục thực tế.
- **Giao dịch (Transactions)**: Sổ giao dịch gắn khóa chống gửi trùng **`Idempotency-Key`** (`src/utils/idempotency.js`) cho mọi thao tác tạo thu/chi/chuyển khoản; giữ nguyên tên & màu sắc cho cả giao dịch lịch sử thuộc danh mục đã ẩn; bộ lọc ngày/danh mục/loại, tìm kiếm; đính kèm và xem hóa đơn chứng từ qua URL ký HMAC trên Gateway (hạn mức tải lên động tới `20MB` theo cấu hình Admin, tự động thu dọn tệp tạm nếu đóng/hủy modal trước khi lưu).
- **Ngân sách (Budgets)**: Thiết lập hạn mức tuần/tháng/năm chống trùng kỳ hạn, thanh tiến độ đồng bộ theo 3 mốc cảnh báo (`ngưỡng sớm người dùng cấu hình 50–90%`, mốc `90%` theo UC-07 và trần `100%`), gia hạn 1 chạm khi hết kỳ.
- **Danh mục (Categories)**: Cây phân cấp Cha-Con tối đa 2 cấp (chống chu trình vòng, tự ẩn danh mục con khi ẩn danh mục cha), cá nhân hóa tên/màu riêng, cơ chế Soft Delete an toàn (ẩn khỏi danh sách chọn tạo mới nhưng bảo toàn hiển thị lịch sử).
- **Giao dịch định kỳ (Recurring)**: Lập lịch khoản thu/chi cố định hàng ngày/tuần/tháng gắn ví thanh toán, giữ ngày neo cuối tháng (`anchor_day`), tạm dừng/kích hoạt lại.
- **Báo cáo & Phân tích (Analytics)**: Biểu đồ xu hướng, tỷ trọng cơ cấu chi tiêu theo danh mục cá nhân hóa (loại trừ bút toán điều chỉnh số dư ví & chuyển khoản), insights tài chính, xuất báo cáo PDF, Excel (.xlsx), CSV (giải mã chính xác thông báo lỗi JSON trả về dạng Blob nếu xuất thất bại).
- **Thông báo thời gian thực (Notifications)**: Xin vé ngắn hạn `POST /api/auth/ws-ticket` (30s) trước khi mở kênh WebSocket đẩy tức thì cả 4 nhóm sự kiện (`BUDGET_ALERT`, `DAILY_REMINDER`, `SYSTEM_BROADCAST`, `NEW_NOTIFICATION`) kèm bộ lọc chuyên biệt (`Tất cả`, `Chưa đọc`, `Cảnh báo ngân sách`, `Nhắc nhở`, `Hệ thống`) và **Browser Native Push Notification** (`/favicon.svg`).
- **Cài đặt (Settings)**: Đơn vị tiền tệ chuẩn hóa `VND`, chuyển đổi Theme Sáng/Tối/Hệ thống, nhận diện thiết bị hiện tại và đăng xuất/thu hồi phiên từ xa.
- **Cổng Quản trị viên độc lập (Admin Portal — `/admin/*`)**: Tổng quan mức độ sử dụng Thu chi & Ngân sách, quản lý vòng đời người dùng (tạo tài khoản gửi email bàn giao, đổi email khôi phục, phân quyền, khóa/mở khóa, thu hồi phiên, xóa phân tán có kiểm chứng), quản trị danh mục mặc định (ẩn/khôi phục & xóa sạch danh mục 0 tham chiếu), phát thông báo toàn hệ thống hoặc **đích danh theo danh sách người dùng** & thu hồi thông báo đã phát, cấu hình 4 chính sách mặc định và tra cứu/xuất CSV nhật ký quản trị.

## 3. Ghi Chú Chi Tiết Thành Phần Giao Diện

Toàn bộ dữ liệu hiển thị trên giao diện được nạp trực tiếp qua API Gateway từ 5 cơ sở dữ liệu MySQL của từng microservice (không nhúng dữ liệu JSON tĩnh hoặc mảng giả lập trong mã nguồn Frontend).

### 3.1. Số tài khoản: nhập đầy đủ, lưu vào DB, chỉ hiện 4 số cuối

Ô **Số tài khoản** nhận cả số đầy đủ (tối đa 25 chữ số, tự bỏ khoảng trắng và dấu `-` khi dán). Số đầy đủ được
gửi lên API và lưu ở cột `wallets.account_number` trong `finance_db`.

- Ngay dưới ô nhập hiện số rút gọn kèm icon con mắt: **rê chuột** (hoặc chạm) để xem đầy đủ số đang
  lưu, rời chuột tự ẩn lại — tránh lộ số tài khoản ở nơi công cộng. Bấm icon con mắt để ghim/ẩn lại.
- Thẻ ví trong trang **Ví** hiển thị ngay sau loại ví kèm icon con mắt (hover/chạm để xem đầy đủ số).
- Khi sửa ví, form tự nạp lại số tài khoản đầy đủ từ API; xoá trắng ô rồi lưu sẽ gửi `account_number: null`
  để xoá số đã lưu.
- Backend chuẩn hoá lại một lần nữa (chỉ giữ chữ số, 4–25 ký tự) nên dữ liệu bẩn không vào DB.
- Số tài khoản rút gọn dùng chung component `src/components/wallets/AccountNumberBadge.jsx`; helper định dạng chuỗi trong
  `src/utils/accountNumber.js`: `sanitizeAccountNumber`, `maskAccountNumber`, `groupAccountNumber`.

### 3.2. Lưu trữ (xoá) ví

Nút thùng rác trên thẻ ví mở **modal xác nhận trong app** (`Modal` + `Button`) thay cho `window.confirm`/`alert`
(hộp thoại native có thể bị chặn ở một số môi trường nhúng và không hiển thị được lỗi):

- Bấm **Lưu trữ ví** → `DELETE /api/finance/wallets/{wallet_id}`; thẻ ví được bỏ khỏi danh sách **ngay lập tức**
  (optimistic update) rồi mới gọi lại `GET /api/finance/wallets` để đồng bộ tổng số dư.
- Trong lúc chờ API, nút hiển thị spinner và bị disable; lỗi hiển thị inline trong modal.
- Backend chỉ ẩn ví (`status = 'ARCHIVED'`), giao dịch cũ và số dư lịch sử vẫn được giữ nguyên (BR-06).

### 3.3. Chuyển tiền nội bộ: cặp "ví nguồn → ví đích"

Form chuyển tiền (modal *Chuyển tiền nội bộ* ở trang **Ví** và chế độ *Chuyển Tiền* trong modal giao dịch) dùng
chung component `src/components/wallets/TransferWalletFields.jsx`:

- Hai ô chọn ví **nằm trên cùng một hàng** (trái `−` ví nguồn, phải `+` ví đích) và được đặt **trên ô số tiền**,
  để đọc theo đúng chiều tiền đi. Nút `⇄` ở giữa đảo chiều nguồn/đích chỉ với một cú bấm.
- Dưới mỗi ô hiển thị `Số dư` hiện tại; ví đã chọn làm nguồn bị **disable** ở ô đích nên không thể chọn trùng.
- Dải kết quả bên dưới đọc theo chiều: `Ví Tiền mặt 2.790.000 ₫ → 2.110.000 ₫ Tiết Kiệm` (số dư **sau khi chuyển**),
  kèm cảnh báo đỏ nếu số tiền vượt số dư ví nguồn.
- Option `+ Thêm Ví mới...` và nút `+` mở nhanh modal tạo ví; ví vừa tạo được tự chọn vào đúng ô (nguồn/đích).
- Ô chọn chỉ hiện **tên ví** (không kèm số dư) để không bị cắt chữ; số dư nằm ở dòng `Số dư:` ngay dưới mỗi ô.
- Màu theo đúng hệ thống: khung ngoài `bg-bg-surface` + `border-border-subtle` (giống card ví trong trang **Ví**),
  dải kết quả `bg-bg-elevated`, chip `−/+` và nút `⇄` dùng `bg-bg-main` — **không** dùng nền xám đậm hơn cả modal.

*Lưu ý Tailwind*: các class dạng `bg-accent-primary/10`, `border-x/60`... **không sinh CSS** vì màu theme khai báo
bằng `var(--...)` (Tailwind không áp được độ mờ). Dùng màu đặc (`bg-bg-elevated`, `bg-bg-surface`, `bg-bg-main`)
thay vì biến thể `/xx` khi cần nền thật.

### 3.4. Tiêu đề tab trình duyệt & Favicon

- `<title>` trong `index.html` chỉ là **tiêu đề dự phòng**; tiêu đề thực tế được đồng bộ theo route đang mở để
  tab luôn khớp trang người dùng đang xem, dạng `Sổ ghi chép giao dịch · FINPULSE`.
- Nguồn duy nhất: `ROUTE_DOCUMENT_TITLES` + `getDocumentTitle(pathname)` trong
  `src/components/layout/navConfig.js` (cạnh `getRouteTitle` dùng cho nhãn mobile).
- Hook `src/hooks/useDocumentTitle.js` gắn tiêu đề và **khôi phục tiêu đề trước đó khi unmount**
  (đăng xuất quay về tiêu đề gốc); được gọi ở `AppShell` (mọi trang trong app) và `Login`.
- Khi thêm route mới: bổ sung một dòng vào `ROUTE_DOCUMENT_TITLES`, đặt tên **bám sát** tên trang hiển thị
  cho người dùng (H1 / nhãn sidebar) và giữ ngắn (~20–25 ký tự) vì tab trình duyệt sẽ cắt bớt.
- Favicon: `public/favicon.svg` (ô vuông `#247A61` + đường pulse trắng) khai báo qua
  `<link rel="icon" type="image/svg+xml" href="/favicon.svg" />`; kèm `<meta name="description">` và
  `<meta name="theme-color">` để tab/bookmark hiển thị đúng thương hiệu.

### 3.5. Ô nhập tiền `CurrencyInput` — hợp đồng `onChange`

`src/components/common/CurrencyInput.jsx` tự format `50.000` khi người dùng gõ, nên nó **phát ra một
object kiểu event** (`{ ...e, target: { ..., value: '<chữ số thuần>' } }`) chứ không phát ra chuỗi:

```jsx
// ✅ ĐÚNG
<CurrencyInput value={amount} onChange={(e) => setAmount(e.target.value)} />

// ❌ SAI (state giữ cả event object ⇒ value không phải chuỗi số ⇒ ô nhập luôn rỗng, gõ/chip +đều "không chạy")
<CurrencyInput value={amount} onChange={(val) => setAmount(val)} />
```

- `target.value` chỉ gồm chữ số (`'50000'`), nơi nhận tự `Number(...)` khi submit/dùng để tính toán.
- Các chip `+50.000 đ / +100.000 đ / +500.000 đ / +1.000.000 đ` cộng dồn vào giá trị hiện tại và phát event
  theo đúng hợp đồng trên.
- `value` chỉ nhận `string`/`number`; nếu nhận object, component coi như rỗng (guard) để không sinh chuỗi rác.
