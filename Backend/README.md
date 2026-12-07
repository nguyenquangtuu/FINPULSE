# FINPULSE - Hướng Dẫn Vận Hành & Tài Liệu Kỹ Thuật Backend

Hệ thống Backend được xây dựng theo **Kiến trúc Hướng dịch vụ (SOA / Microservices Architecture)**, đáp ứng toàn diện các yêu cầu chức năng (FR-01 → FR-26), quy tắc nghiệp vụ (BR-01 → BR-09), yêu cầu phi chức năng (NFR-01 → NFR-08) và kịch bản ca sử dụng (UC-01 → UC-10) trong tài liệu [Phân tích yêu cầu SOA CK.txt](../Phân%20tích%20yêu%20cầu%20SOA%20CK.txt).

---

## 1. Danh Mục Các Vi Dịch Vụ Độc Lập

Mỗi dịch vụ nằm ở một thư mục riêng biệt với đầy đủ mã nguồn, schema CSDL, tài khoản MySQL phân quyền cô lập và Dockerfile:

| Thư Mục Dịch Vụ | Port | CSDL & User MySQL riêng | Trách Nhiệm Cốt Lõi |
| :--- | :--- | :--- | :--- |
| **`api-gateway`** | `8000` | *Stateless* | Cổng API tập trung, xác thực Bearer JWT (Fail-Closed + Singleflight TTL Cache), phân phối WebSocket, kiểm soát CORS theo whitelist, chặn `/internal/*` và `/metrics` từ bên ngoài |
| **`auth-service`** | `8001` | `auth_db` (`auth_svc`) | Xác thực không mật khẩu (Email OTP 6 số sinh bằng CSPRNG `secrets`, lưu băm HMAC-SHA256, Rate-limit 5 mã/5 phút), cấp phát Access/Refresh JWT, quản lý phiên & nhật ký kiểm toán |
| **`finance-core-service`** | `8002` | `finance_db` (`finance_svc`) | Quản lý đa ví, giao dịch thu/chi/chuyển khoản (bắt buộc ví hoạt động thuộc chủ sở hữu, không cho âm số dư), quy tắc định kỳ (`anchor_day` + sinh bù kỳ lỡ), tự động tính ngân sách & cảnh báo 3 mốc (`ngưỡng sớm`, `90%`, `100%`) |
| **`category-service`** | `8003` | `category_db` (`category_svc`) | Danh mục hệ thống (Admin) và cá nhân (User), phân tầng Cha - Con (chống tự tham chiếu & chu trình vòng), Soft Delete |
| **`analytics-service`** | `8004` | *Stateless* | Tổng hợp dòng tiền ròng bằng `Decimal` chính xác (loại trừ bút toán đối soát `[Điều chỉnh số dư]`), phân trang đọc toàn bộ lịch sử, trực quan biểu đồ và xuất báo cáo PDF, XLSX, CSV (chống Spreadsheet Formula Injection) |
| **`attachment-service`** | `8005` | `attachment_db` (`attachment_svc`) | Quản lý chứng từ đính kèm (kiểm tra **Magic Bytes** thực tế cho JPEG, PNG, PDF; hạn mức động `1–20MB` theo cấu hình Admin, mặc định 10MB), tích hợp MinIO S3 Presigned URL và dọn file mồ côi |
| **`notification-service`** | `8007` | `notification_db` (`notification_svc`) | Đẩy thông báo thời gian thực WebSocket (chỉ chấp nhận `access` token), lưu lịch sử thông báo & bảng chiến dịch `system_broadcasts`, gửi Email qua SMTP bất đồng bộ, nhắc nhở cuối ngày có cửa sổ bù trễ 30 phút |
| **`cron-worker`** | *Daemon* | *Stateless* | Automated Task Worker chạy ngầm (`max_instances=1, coalesce=True`, retry khi khởi động + heartbeat healthcheck) kích hoạt sinh giao dịch định kỳ & gửi nhắc nhở |

---

## 2. Dịch Vụ Hạ Tầng & Bảo Mật Nội Bộ

* **MySQL 8.0 Server** (Port cục bộ `127.0.0.1:8552`, múi giờ `+07:00`): Cung cấp 5 cơ sở dữ liệu độc lập theo nguyên tắc **Database-per-Service**, kèm script `Backend/scripts/db_grants.sql` (mount vào `/docker-entrypoint-initdb.d/06-grants.sql`) khởi tạo 5 tài khoản MySQL least-privilege (`auth_svc`, `finance_svc`, `category_svc`, `attachment_svc`, `notification_svc`) — mỗi tài khoản chỉ được phép đọc/ghi trên đúng schema của mình.
* **Xác thực liên dịch vụ 2 lớp (Zero-Trust Internal Headers)**: Các microservice chỉ chấp nhận header định danh `X-User-Id` / `X-User-Role` từ Gateway khi đi kèm `X-Internal-Service-Key` hợp lệ (đối chiếu hằng thời gian `hmac.compare_digest`); mọi truy cập trực tiếp vào cổng nội bộ không có khóa nội bộ hoặc Bearer JWT hợp lệ đều bị chặn (`401`).
* **MinIO Object Storage** (Port `127.0.0.1:9000` / Console `127.0.0.1:9001`): Kho lưu trữ tệp hóa đơn tương thích AWS S3.
* **Mailpit SMTP Server & Web Mailbox** (SMTP `127.0.0.1:1025` / Web UI `127.0.0.1:8025`): Bắt email OTP và email cảnh báo thời gian thực.

---

## 3. Khởi Chạy Hệ Thống Với Docker Compose (Tự Động Nạp Dữ Liệu Demo)

Tại thư mục `Backend/`, chỉ cần chạy **một lệnh duy nhất** — hệ thống tự khởi tạo schema 5 CSDL, tự nạp bản chụp dữ liệu demo chuẩn (`docker-seed/07-demo-snapshot.sql`) vào MySQL và tự đồng bộ 5 tệp hóa đơn chứng từ vào MinIO (`minio-init`):

```bash
cd Backend
cp .env.example .env

# Chạy toàn bộ cụm dịch vụ cục bộ:
docker compose up -d --build

# Hoặc bật kèm container ngrok để mở HTTPS công khai ra Internet:
docker compose --profile tunnel up -d --build
```

Kiểm tra trạng thái sức khỏe (`healthy`) của các container:
```bash
docker compose ps
```

> **Lưu ý cho thành viên nhóm đã từng dựng Docker volume cũ trên máy:**  
> MySQL chỉ tự chạy `/docker-entrypoint-initdb.d/` khi volume `mysql_data` chưa tồn tại. Nếu máy đã có volume cũ, chạy `docker compose down -v && docker compose up -d --build` (hoặc chạy `python Backend/scripts/restore_snapshot.py`) để đồng bộ đúng bộ dữ liệu demo mới nhất.

---

## 4. Tài Khoản Demo & Kiểm Thử Hộp Thư OTP

* **Tài khoản Quản trị viên (`ADMIN`)**: `admin@gmail.com` *(Quản lý 24 người dùng phân trang, 16 danh mục hệ thống 2 cấp, 4 chính sách vận hành, phát thông báo hệ thống & 61 bản ghi nhật ký quản trị)*.
* **Tài khoản Người dùng (`USER`)**: `public@gmail.com` *(Nguyễn Minh Quân — 4 ví đối soát số dư, 61 giao dịch trong 4 tháng, 5 ảnh hóa đơn chứng từ thật trên MinIO, 4 ngân sách tháng đủ 3 mức An toàn / Cảnh báo 80% / Vượt 100%, 3 lịch thu chi định kỳ)*.
* **Hộp thư kiểm thử (Mailpit UI)**: Truy cập `http://localhost:8025` để nhận mã OTP 6 chữ số và email cảnh báo.
* **Giao diện quản lý MinIO Console**: `http://localhost:9001` (`minioadmin` / `miniopassword`).

---

## 5. Quản Lý Ví, Toàn Vẹn Giao Dịch & Migrations

### Danh sách SQL Migrations (cho volume MySQL cũ đang chạy)

Khi khởi tạo mới từ đầu (volume trống), các tệp `db/init.sql` và `scripts/db_grants.sql` đã bao gồm đầy đủ schema và phân quyền mới nhất. Nếu nâng cấp trên volume MySQL cũ đã tồn tại từ trước, áp dụng lần lượt các tệp migration idempotent sau:

1. `Backend/scripts/db_grants.sql` — Cấp 5 tài khoản MySQL phân quyền cô lập theo từng DB (`*_svc`).
2. `Backend/auth-service/db/migrations/001_otp_hash.sql` — Mở rộng `email_otps.otp_code` lên `VARCHAR(64)` lưu mã băm HMAC-SHA256.
3. `Backend/finance-core-service/db/migrations/001_wallet_account_number.sql` — Bổ sung cột `wallets.account_number`.
4. `Backend/finance-core-service/db/migrations/002_recurring_anchor_day.sql` — Bổ sung cột `recurring_rules.anchor_day` giữ ngày neo cuối tháng (29/30/31).
5. `Backend/notification-service/db/migrations/001_broadcasts_and_reminder_date.sql` — Tạo bảng `system_broadcasts` và cột `notification_preferences.last_reminded_date`.

### Số tài khoản ngân hàng / ví điện tử (`wallets.account_number`)

- API `POST/PUT /api/finance/wallets` nhận `account_number` (chuỗi); backend tự bỏ khoảng trắng/dấu `-`, chỉ giữ chữ số, yêu cầu 4–25 ký tự (sai → `400`). Gửi `null` khi `PUT` để xoá số đã lưu.
- `GET /api/finance/wallets` trả kèm `account_number` để client hiển thị dạng ẩn (`****6789`) và bật hover/click để xem đầy đủ.

### Lưu trữ, khôi phục & đối soát số dư ví

- `DELETE /api/finance/wallets/{wallet_id}` chuyển ví sang `status = 'ARCHIVED'` và bỏ cờ `is_default` (bảo toàn lịch sử giao dịch theo BR-06; mọi giao dịch mới trỏ vào ví đã lưu trữ sẽ bị từ chối `404 WALLET_NOT_FOUND`).
- `POST /api/finance/wallets/{wallet_id}/restore` khôi phục ví về trạng thái `ACTIVE`.
- `POST /api/finance/wallets/{wallet_id}/adjust-balance` đối soát số dư thực tế (`actual_balance >= 0`): tự động sinh bút toán cân bằng `[Điều chỉnh số dư]` trên sổ giao dịch nhưng **không** cộng lẫn vào chi tiêu Ngân sách hay báo cáo Thu/Chi của `analytics-service`.

### Connection pool: `autocommit=True` & Đồng bộ múi giờ `+07:00`

Toàn bộ 5 DB pools (`aiomysql`) đều khởi tạo với `autocommit=True` và `init_command="SET NAMES utf8mb4 COLLATE utf8mb4_unicode_ci, time_zone = '+07:00'"`:
- Tránh giữ ngầm transaction `REPEATABLE READ` (stale MVCC snapshot / metadata lock) trên các truy vấn `SELECT`.
- Đảm bảo `CURDATE()` / `NOW()` của MySQL luôn khớp tuyệt đối với múi giờ `Asia/Ho_Chi_Minh` (`UTC+7`) của các container Python và `cron-worker`.
- Các luồng ghi nhiều bước đều mở tường minh `await conn.begin()` → `commit()` / `rollback()` kèm khóa dòng `SELECT ... FOR UPDATE` theo thứ tự khóa chính tăng dần để bảo toàn ACID và triệt tiêu Deadlock.
