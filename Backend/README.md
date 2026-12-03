# FINPULSE - Hướng Dẫn Vận Hành & Tài Liệu Kỹ Thuật Backend

Hệ thống Backend được xây dựng theo **Kiến trúc Hướng dịch vụ (SOA / Microservices Architecture)**, với phạm vi yêu cầu chức năng FR-01 → FR-26, quy tắc nghiệp vụ BR-01 → BR-09 và các ca sử dụng UC-01 → UC-10 trong tài liệu [Phân tích yêu cầu SOA CK.txt](../Phân%20tích%20yêu%20cầu%20SOA%20CK.txt).

---

## 1. Danh Mục Các Vi Dịch Vụ Độc Lập

Mỗi dịch vụ nằm ở một thư mục riêng biệt với đầy đủ mã nguồn, schema CSDL và Dockerfile:

| Thư Mục Dịch Vụ | Port | CSDL | Trách Nhiệm Cốt Lõi |
| :--- | :--- | :--- | :--- |
| **`api-gateway`** | `8000` | *Stateless* | Cổng API tập trung, xác thực Bearer JWT, phân phối WebSocket, kiểm soát CORS |
| **`auth-service`** | `8001` | `auth_db` | Xác thực không mật khẩu (Email OTP 6 số), cấp phát Access/Refresh JWT, quản lý phiên |
| **`finance-core-service`** | `8002` | `finance_db` | Quản lý giao dịch thu chi, quy tắc lặp, tự động tính ngân sách & cảnh báo ngưỡng 80/90/100% |
| **`category-service`** | `8003` | `category_db` | Danh mục mặc định chuẩn (Admin) và cá nhân (User), phân tầng Cha - Con, Soft Delete |
| **`analytics-service`** | `8004` | *Stateless* | Tổng hợp dòng tiền ròng, trực quan biểu đồ và xuất báo cáo tài chính PDF, XLSX, CSV |
| **`attachment-service`** | `8005` | `attachment_db` | Quản lý chứng từ đính kèm (JPEG, PNG, PDF <= 10MB), tích hợp MinIO S3 Presigned URL |
| **`notification-service`** | `8007` | `notification_db` | Đẩy thông báo thời gian thực WebSocket/SSE, Notification Center, gửi Email qua SMTP |
| **`cron-worker`** | *Daemon* | *Stateless* | Automated Task Worker chạy ngầm kích hoạt sinh giao dịch định kỳ & gửi nhắc nhở |

---

## 2. Dịch Vụ Hạ Tầng Đi Kèm (Infrastructure)

* **MySQL 8.0 Server** (Port `8552`): Cung cấp 5 cơ sở dữ liệu logic riêng biệt theo nguyên tắc Database-per-Service.
* **MinIO Object Storage** (Port `9000` / Console `9001`): Kho lưu trữ tệp hóa đơn tương thích AWS S3.
* **Mailpit SMTP Server & Web Mailbox** (SMTP `1025` / Web UI `8025`): Bắt email OTP và email cảnh báo thời gian thực để kiểm thử.
* **Prometheus & Grafana**: Thu thập HTTP metrics của bảy API service và cung cấp dashboard vận hành; không publish cổng host, Grafana chỉ truy cập qua gateway sau khi xác minh ADMIN.

## 2.1 Sơ đồ thiết kế

Use case, kiến trúc microservices, 5 ERD, 3 sequence diagram, 2 activity diagram
và sơ đồ Docker Compose được lưu tại [docs/diagrams.md](../docs/diagrams.md).
Sơ đồ phản ánh triển khai hiện tại: một MySQL container chứa năm schema logic,
không có Redis; tunnel HTTPS chưa được cấu hình.

---

## 3. Khởi Chạy Toàn Bộ Hệ Thống Với Docker Compose

Sao chép `Backend/.env.example` thành `Backend/.env`. Tạo giá trị ngẫu nhiên
riêng cho `JWT_SECRET`, `INTERNAL_SERVICE_KEY`, `MYSQL_ROOT_PASSWORD`, năm
`*_DB_PASSWORD`, `MINIO_ROOT_PASSWORD` và `GRAFANA_ADMIN_PASSWORD` (tối thiểu
32 ký tự):

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Chạy lệnh riêng cho từng giá trị; không tái sử dụng secret. Đặt `MINIO_ROOT_USER`
thành một tên riêng, không dùng tài khoản mặc định. Không chia sẻ hoặc commit
`Backend/.env`. Compose yêu cầu đủ biến và các service dùng tài khoản MySQL riêng
chỉ có quyền đọc/ghi trên schema của chính service.

Sau đó chạy tại thư mục `Backend/`:

```bash
cd Backend
docker compose up -d --build
```

Kiểm tra trạng thái các container đang chạy:
```bash
docker compose ps
```

Với volume MySQL đã tồn tại, sao lưu trước. Giữ `MYSQL_ROOT_PASSWORD` khớp với
thông tin đăng nhập hiện tại của volume, dựng lại riêng container MySQL (không
xóa volume), rồi tạo tài khoản service một lần:

```powershell
docker compose up -d mysql
docker exec finpulse-mysql sh /docker-entrypoint-initdb.d/06-service-users.sh
```

Sau đó mới dựng lại các service. Không chạy `docker compose down -v`. Nếu cần
đổi mật khẩu root của MySQL hiện hữu, thực hiện riêng trong cửa sổ bảo trì sau
khi đã xác nhận backup và cập nhật cùng lúc biến môi trường tương ứng.

Prometheus và Grafana không publish cổng ra host; dashboard chỉ được proxy qua
`/monitoring/` sau khi API Gateway xác minh ADMIN và cấp cookie ngắn hạn. Mặc
định `GRAFANA_ROOT_URL` và `MONITORING_COOKIE_SECURE=false` phục vụ localhost
HTTP. Khi đặt sau reverse proxy HTTPS, cập nhật `GRAFANA_ROOT_URL` theo URL công
khai của gateway và đặt `MONITORING_COOKIE_SECURE=true`.

---

## 4. Dữ Liệu Khởi Tạo & Tài Khoản Mẫu (Seed Accounts)

* **Tài khoản Quản trị viên (Admin)**: `admin@finpulse.local`
* **Tài khoản demo có quyền Admin**: `demo@finpulse.local` (đăng nhập bằng OTP)
* **Hộp thư kiểm thử (Mailpit UI)**: Truy cập trình duyệt tại `http://localhost:8025` để xem mã OTP 6 chữ số và email cảnh báo ngân sách.
* **Giao diện quản lý MinIO Console**: `http://localhost:9001` (dùng thông tin trong `Backend/.env`).

Giao diện Admin nằm tại `/admin`, đăng nhập bằng luồng OTP hiện có; gateway xác minh lại role và trạng thái
tài khoản với Auth Service trước khi cấp quyền. Các cổng host của Docker Compose chỉ bind vào `127.0.0.1`;
nếu cần truy cập từ xa, hãy dùng reverse proxy/tunnel có HTTPS và chỉ công khai cổng gateway, không công khai
các cổng microservice, MySQL, MinIO hoặc Mailpit.
Trong cấu hình hiện tại, attachment-service vẫn dùng thông tin quản trị MinIO; chỉ dùng local/dev và
không công khai MinIO trước khi chuyển service sang tài khoản bucket-scoped.

---

## 5. Danh Mục Tham Chiếu Ngân Hàng / Ví Điện Tử

`finance-core-service` phục vụ danh mục thương hiệu (kèm logo) cho bộ chọn ví tài chính.
Dữ liệu là **reference data** dạng snapshot, đọc từ `app/finance/data/account_catalog.json`
(cache trong bộ nhớ tiến trình), **không** lưu trong database-per-service và **không** gọi dịch vụ ngoài lúc runtime.

| Phương Thức | Endpoint (qua Gateway) | Mô Tả |
| :--- | :--- | :--- |
| `GET` | `/api/finance/catalog/providers` | Toàn bộ danh mục: `{ version, source, banks[], eWallets[] }` |
| `GET` | `/api/finance/catalog/banks` | Chỉ danh sách ngân hàng (72 ngân hàng NAPAS) |
| `GET` | `/api/finance/catalog/e-wallets` | Chỉ danh sách ví điện tử (MoMo, ZaloPay, ShopeePay, VNPAY, ...) |

Mỗi bản ghi gồm: `code`, `bin`, `shortName`, `name`, `logo`, `popular` (với ví điện tử có thêm `color`).

Nguồn dữ liệu chuẩn: VietQR `GET https://api.vietqr.io/v2/banks`. Khi cần cập nhật:

```bash
python Backend/scripts/sync_bank_catalog.py
```

Script ghi lại snapshot cho cả backend và bản dự phòng bundled của frontend, sau đó build lại
`finance-core-service` (và `frontend` nếu muốn cập nhật bản offline).

Phía dữ liệu người dùng, lựa chọn thương hiệu được lưu trong cột `wallets.icon` dưới dạng token
`bank:<CODE>` / `ewallet:<CODE>` — ví dụ `bank:MB`, `ewallet:MOMO` — nên không cần thay đổi schema.

### Số tài khoản ngân hàng / ví điện tử

Cột `wallets.account_number` (`VARCHAR(32) NULL`) lưu **số tài khoản đầy đủ** người dùng nhập, phục vụ
VietQR/chuyển khoản về sau. Tên ví vẫn chỉ chứa 4 số cuối (`MBBank (****6789)`) để hiển thị an toàn.

- API `POST/PUT /api/finance/wallets` nhận `account_number` (chuỗi); backend tự bỏ khoảng trắng/dấu `-`,
  chỉ giữ chữ số, yêu cầu 4–25 ký tự (sai → `400`). Gửi `null` khi `PUT` để xoá số đã lưu.
- `GET /api/finance/wallets` trả kèm `account_number` để client hiển thị dạng ẩn (`****6789`) và bật
  hover để xem đầy đủ.
- CSDL đang chạy (volume cũ) cần áp migration một lần:

```bash
docker cp Backend/finance-core-service/db/migrations/001_wallet_account_number.sql finpulse-mysql:/tmp/
docker exec -it finpulse-mysql mysql -uroot -p
```

Trong MySQL client, chạy `SOURCE /tmp/001_wallet_account_number.sql;`.

Script migration là **idempotent** (bỏ qua nếu cột đã tồn tại). Cài mới từ đầu chỉ cần `db/init.sql`
đã chứa sẵn cột này.

### Ngân sách định kỳ

Ngân sách hiện là mẫu lặp theo tuần (thứ Hai–Chủ nhật), tháng hoặc năm. Kỳ hiện tại được tạo tự động;
các kỳ đã kết thúc được lưu để xem lịch sử. Với CSDL đang chạy trên volume cũ, sao lưu CSDL trước,
sau đó chạy migration từ thư mục `Backend/`:

```powershell
docker cp .\finance-core-service\db\migrations\002_recurring_budgets.sql finpulse-mysql:/tmp/002_recurring_budgets.sql
docker exec -it finpulse-mysql mysql -uroot -p
```

Trong MySQL client, chạy `SOURCE /tmp/002_recurring_budgets.sql;`.

Migration bảo toàn các khoảng ngày và trạng thái cảnh báo hiện có thành lịch sử; ngân sách mới nhất
theo từng người dùng, danh mục và chu kỳ được giữ làm mẫu định kỳ. Script có thể chạy lại an toàn.
Volume mới đã có schema tương ứng trong `finance-core-service/db/init.sql`, không cần chạy migration này.
Trong giao diện, mục **Lịch sử** cho phép chọn tháng; API
`GET /api/finance/budgets/history?year=2026&month=11` trả các kỳ đã kết thúc trong tháng đó.

### Lưu trữ ví (xoá mềm)

`DELETE /api/finance/wallets/{wallet_id}` **không xoá cứng** mà chuyển ví sang `status = 'ARCHIVED'`
và bỏ cờ `is_default` (theo BR-06: bảo toàn lịch sử giao dịch).

- `GET /api/finance/wallets` chỉ trả các ví `ACTIVE`, nên ví vừa lưu trữ biến mất khỏi UI ngay sau khi gọi API.
- Repository khoá dòng ví bằng `SELECT ... FOR UPDATE` trước khi cập nhật (tránh tranh chấp khi 2 request đồng thời).
- `wallet_id` không tồn tại hoặc không thuộc user → `404 WALLET_NOT_FOUND`; gọi lưu trữ lại lần 2 vẫn `200` (idempotent).

### Connection pool: `autocommit=True` (bắt buộc)

`finance-core-service` tạo pool `aiomysql` với `autocommit=True`. **Không bật lại `autocommit=False`**
trừ khi mọi hàm chỉ đọc đều `commit()/rollback()` sau khi `SELECT`. Với `autocommit=False`, mỗi câu `SELECT`
mở một transaction `REPEATABLE READ` và transaction đó bị giữ lại khi connection trả về pool. Hậu quả đã gặp thực tế:

- Request sau dùng lại connection đó đọc phải **snapshot cũ**: ví vừa lưu trữ vẫn hiện trong danh sách
  ("bấm xoá không được", tải lại trang vẫn còn), giao dịch/hạn mức vừa xoá vẫn hiện, `POST /wallets` trả `data: null`.
- Transaction idle giữ metadata lock → câu `ALTER TABLE` (migration) chờ vô hạn.
- Kiểm tra nhanh khi hệ thống nhàn rỗi: `SELECT COUNT(*) FROM information_schema.innodb_trx;` phải trả `0`.

Các luồng ghi vẫn đảm bảo ACID vì đều dùng tường minh `conn.begin()` → `commit()`/`rollback()`
(tạo/sửa/lưu trữ ví, tạo–sửa–xoá giao dịch, chuyển tiền nội bộ, ngân sách).
