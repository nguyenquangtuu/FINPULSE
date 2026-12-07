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
- **Passwordless Auth**: Đăng nhập/Đăng ký không mật khẩu qua Email OTP 6 số.
- **Dashboard**: Chỉ số tài chính, biểu đồ Thu vs Chi, Donut cơ cấu danh mục, tiến độ ngân sách.
- **Giao dịch (Transactions)**: Sổ giao dịch, bộ lọc ngày/danh mục/loại, tìm kiếm, đính kèm và xem hóa đơn chứng từ (MinIO Presigned URL).
- **Ngân sách (Budgets)**: Thiết lập hạn mức tuần/tháng/năm chống trùng kỳ hạn, thanh tiến độ đồng bộ theo đúng mốc cảnh báo người dùng cấu hình (`50–90%` & `100%`), gia hạn 1 chạm khi hết kỳ.
- **Danh mục (Categories)**: Cây phân cấp Cha-Con, cá nhân hóa tên/màu riêng, cơ chế Soft Delete an toàn.
- **Giao dịch định kỳ (Recurring)**: Lập lịch khoản thu/chi cố định gắn ví thanh toán, tạm dừng/kích hoạt lại.
- **Báo cáo & Phân tích (Analytics)**: Biểu đồ xu hướng, tỷ trọng cơ cấu chi tiêu theo danh mục cá nhân hóa, insights tài chính, xuất báo cáo PDF, Excel (.xlsx), CSV.
- **Thông báo thời gian thực (Notifications)**: Kênh WebSocket đẩy cảnh báo ngân sách, hạch toán định kỳ và nhắc nhở cuối ngày thông minh; hỗ trợ **Browser Native Push Notification**.
- **Cài đặt (Settings)**: Đơn vị tiền tệ chuẩn hóa `VND`, chuyển đổi Theme Sáng/Tối/Hệ thống, nhận diện thiết bị hiện tại và đăng xuất/thu hồi phiên từ xa.
- **Cổng Quản trị viên độc lập (Admin Portal — `/admin/*`)**: Tổng quan mức độ sử dụng Thu chi & Ngân sách, quản lý vòng đời người dùng (tạo tài khoản gửi email bàn giao, đổi email khôi phục, phân quyền, khóa/mở khóa, thu hồi phiên, xóa phân tán có kiểm chứng), quản trị danh mục mặc định (ẩn/khôi phục & xóa sạch danh mục 0 tham chiếu), phát & thu hồi thông báo hệ thống, cấu hình 4 chính sách mặc định và tra cứu/xuất CSV nhật ký quản trị.

## 3. Danh Mục Ngân Hàng / Ví Điện Tử (Wallet Provider Catalog)

Khi tạo ví loại **Tài khoản Ngân hàng** hoặc **Ví điện tử**, form hiển thị danh sách thương hiệu
kèm logo và ô tìm kiếm (bỏ dấu tiếng Việt) để chọn thay vì gõ tay tên ngân hàng.

- Nguồn dữ liệu chuẩn: API công khai của **VietQR** — `GET https://api.vietqr.io/v2/banks`
  (72 ngân hàng thành viên NAPAS kèm `code`, `bin`, `logo`) cộng với danh sách ví điện tử phổ biến.
- Dữ liệu được **snapshot về repo** (không gọi API lúc runtime) để app chạy offline và không bị chậm:
  - `Backend/finance-core-service/app/finance/data/account_catalog.json` → phục vụ qua REST API
    `GET /api/finance/catalog/providers` (qua API Gateway như mọi service khác).
  - `Frontend/src/constants/accountCatalog.json` → bản dự phòng đóng gói sẵn, UI không bao giờ trắng danh sách.
- Lựa chọn được lưu vào cột `icon` dưới dạng token `bank:<CODE>` hoặc `ewallet:<CODE>`
  (ví dụ `bank:MB`, `ewallet:MOMO`) nên **không cần migrate database**, dữ liệu cũ dùng icon lucide vẫn hiển thị bình thường.
- Cập nhật lại danh mục khi VietQR thay đổi:

```bash
python Backend/scripts/sync_bank_catalog.py
```

Sau đó build lại frontend (`npm run build`) để cập nhật bản dự phòng bundled.

### 3.1. Số tài khoản: nhập đầy đủ, lưu vào DB, chỉ hiện 4 số cuối

Ô **Số tài khoản** nhận cả số đầy đủ (tối đa 25 chữ số, tự bỏ khoảng trắng và dấu `-` khi dán). Số đầy đủ được
gửi lên API và lưu ở cột `wallets.account_number`; tên ví vẫn chỉ hiển thị 4 số cuối: `MBBank (****3210)`.

- Ngay dưới ô nhập hiện số rút gọn `(3210)` kèm icon con mắt: **rê chuột** (hoặc chạm) để xem đầy đủ số đang
  lưu, rời chuột tự ẩn lại — tránh lộ số tài khoản ở nơi công cộng. Bấm icon con mắt để ghim/ẩn lại.
- Thẻ ví trong trang **Ví** hiển thị ngay sau loại ví, dạng `Tài khoản Ngân hàng (3210)` kèm icon con mắt
  (hover/chạm để xem đầy đủ số).
- Khi sửa ví, form tự nạp lại số tài khoản đầy đủ từ API; xoá trắng ô rồi lưu sẽ gửi `account_number: null`
  để xoá số đã lưu.
- Backend chuẩn hoá lại một lần nữa (chỉ giữ chữ số, 4–25 ký tự) nên dữ liệu bẩn không vào DB.
- Số tài khoản rút gọn dùng chung component `src/components/wallets/AccountNumberBadge.jsx`; helper trong
  `src/services/accountCatalog.js`: `sanitizeAccountNumber`, `maskAccountNumber`, `groupAccountNumber`,
  `buildWalletName`.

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
