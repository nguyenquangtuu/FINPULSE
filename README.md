# Đề tài: Xây dựng nền tảng quản lý thu chi cá nhân và hỗ trợ lập ngân sách (FINPULSE)

Môn học: Kiến trúc Hướng dịch vụ (504070) - Đại học Tôn Đức Thắng.

---

## 1. Cấu trúc thư mục

```text
soa/
├── Backend/
│   ├── api-gateway/
│   ├── auth-service/
│   ├── finance-core-service/
│   ├── category-service/
│   ├── analytics-service/
│   ├── attachment-service/
│   ├── notification-service/
│   ├── cron-worker/
│   ├── docker-seed/
│   ├── monitoring/
│   ├── scripts/
│   └── docker-compose.yml
├── Frontend/
├── docs/
│   ├── rubric-finalproject.pdf
│   └── bai_lam/
├── Phân tích yêu cầu SOA CK.txt
└── start.bat
```

---

## 2. Danh sách dịch vụ ứng dụng

| Dịch vụ | Port | Cơ sở dữ liệu (Tài khoản riêng) | Chức năng |
| :--- | :--- | :--- | :--- |
| `frontend` | `3000` | Không | Giao diện web React 18 + Vite + TailwindCSS + Nginx (proxy `/api/*` & `/ws` vào Gateway) |
| `api-gateway` | `8000` | Không | Định tuyến REST API, xác thực JWT (Fail-Closed + Singleflight LRU TTL cache), IP rate-limit OTP (45 req/phút), CORS whitelist, proxy WebSocket (`?ticket=` / `?token=`), chặn `/internal/*` và `/metrics` từ Internet |
| `auth-service` | `8001` | `auth_db` (`auth_svc`) | Đăng ký, đăng nhập qua Email OTP (băm HMAC-SHA256 + Rate-limit 5 mã/5 phút), cấp Access/Refresh JWT kèm HttpOnly Cookie (`finpulse_rt`) & Refresh Rotation, cấp `ws-ticket` ngắn hạn (30s), quản lý hồ sơ (`VND`), phiên và nhật ký kiểm toán |
| `finance-core-service` | `8002` | `finance_db` (`finance_svc`) | Quản lý ví, giao dịch thu chi, chuyển khoản (chống âm ví, chống Deadlock & chống nhân đôi qua `Idempotency-Key`), ngân sách cảnh báo 3 mốc, giao dịch định kỳ (`anchor_day` + sinh bù chu kỳ lỡ) |
| `category-service` | `8003` | `category_db` (`category_svc`) | Quản lý danh mục hệ thống và cá nhân theo cấu trúc Cha - Con tối đa 2 cấp (chống chu trình vòng, cascade archive), xóa mềm |
| `analytics-service` | `8004` | Không | Thống kê dòng tiền (`Decimal` chính xác, loại trừ bút toán điều chỉnh số dư & chuyển khoản), cơ cấu chi tiêu, xuất báo cáo PDF, XLSX, CSV (chống Formula Injection) |
| `attachment-service` | `8005` | `attachment_db` (`attachment_svc`) | Quản lý tệp chứng từ (kiểm tra Magic Bytes & hạn mức động 1–20MB), lưu trữ MinIO S3, phát URL xem chứng từ ký HMAC qua Gateway (`/api/attachments/{id}/view` an toàn qua LAN/ngrok) và dọn tệp mồ côi |
| `notification-service` | `8007` | `notification_db` (`notification_svc`) | Gửi thông báo qua WebSocket, gửi Email SMTP bất đồng bộ, lưu lịch sử thông báo & chiến dịch Broadcast toàn hệ thống hoặc đích danh theo Email (`system_broadcasts`) |
| `cron-worker` | Không | Không | Chạy tác vụ định kỳ sinh giao dịch lặp (2 phút/lần), gửi nhắc nhở hàng ngày (1 phút/lần, cửa sổ bù trễ 30 phút), dọn OTP/session hết hạn & chứng từ mồ côi (6 giờ/lần) và cập nhật heartbeat |

---

## 3. Hạ tầng, Khởi tạo dữ liệu & Giám sát

| Thành phần | Port (Bind cục bộ `127.0.0.1`) | Vai trò |
| :--- | :--- | :--- |
| `mysql` | `8552` | Chứa 5 cơ sở dữ liệu độc lập (`auth_db`, `finance_db`, `category_db`, `attachment_db`, `notification_db`) với 5 tài khoản MySQL phân quyền cô lập (`*_svc`), múi giờ `+07:00`, tự nạp snapshot demo `07-demo-snapshot.sql` |
| `phpmyadmin` | `8080` | Giao diện web quản trị cơ sở dữ liệu MySQL trực tiếp trên trình duyệt |
| `db-migrate` *(init)* | Không | Container khởi tạo chạy 1 lần (`run_migrations.py`) tự đồng bộ phân quyền `db_grants.sql` và toàn bộ SQL migrations lên volume MySQL hiện hữu |
| `minio` | `9000`, `9001` | Lưu trữ đối tượng tương thích S3 cho tệp chứng từ |
| `minio-init` *(init)* | Không | Container khởi tạo chạy 1 lần (`seed_minio.py`) tạo bucket `finance-attachments` và nạp sẵn 5 ảnh hóa đơn chứng từ mẫu |
| `mailpit` | `1025`, `8025` | Máy chủ SMTP cục bộ và giao diện xem Email OTP, Email cảnh báo |
| `prometheus` | `9090` | Thu thập metrics từ endpoint `/metrics` nội bộ của 7 dịch vụ FastAPI (8/8 targets `UP`) |
| `grafana` | `3001` | Hiển thị bảng điều khiển giám sát hoạt động các dịch vụ (`FINPULSE Microservices Overview`) |
| `ngrok` *(profile `tunnel`)* | `4040` | Container `ngrok/ngrok:3` tạo đường dẫn HTTPS công khai truy cập từ Internet khi kích hoạt profile `tunnel` |

---

## 4. Yêu cầu môi trường

- Docker Desktop hoặc Docker Engine kèm Docker Compose v2
- Tài khoản [ngrok](https://dashboard.ngrok.com/get-started/your-authtoken) để lấy mã `NGROK_AUTHTOKEN` (nếu muốn mở đường dẫn truy cập từ Internet)
- Python 3.11+ (nếu chạy các script kiểm thử tự động trong `Backend/scripts/`)

---

## 5. Hướng dẫn khởi chạy

### Cách 1: Khởi chạy tự động 1-click kèm ngrok trên Windows (Khuyên dùng khi Demo)

1. Điền sẵn `NGROK_AUTHTOKEN=<mã_token_của_bạn>` vào tệp `Backend/.env` *(hoặc bỏ trống, script sẽ tự hỏi trong lần chạy đầu tiên và lưu lại cho các lần sau)*.
2. Nhấp đúp chuột chạy tệp **`start.bat`** ở thư mục gốc để dựng cụm **14 container thường trực + 1 container `ngrok`** (cùng 2 init-containers `db-migrate`, `minio-init` chạy hoàn tất `Exited (0)`) và tự động hiển thị đường dẫn Internet công khai của `ngrok`.
3. Các lệnh tiện ích đi kèm trong cùng tệp `start.bat`:
   - `start.bat` — Khởi chạy nhanh từ Docker image cache (tự build nếu lần đầu chưa có image, tự phục hồi nếu volume MySQL lỗi redo log).
   - `start.bat build` — Ép build lại toàn bộ Docker image khi có thay đổi mã nguồn rồi khởi chạy.
   - `start.bat stop` — Dừng toàn bộ container, dọn tiến trình và giải phóng port.

### Cách 2: Khởi chạy bằng dòng lệnh Docker Compose

```bash
cd Backend
cp .env.example .env
# Chạy cụm chuẩn cục bộ (14 container chạy nền + 2 init-containers, không mở tunnel ra Internet):
docker compose up -d --build

# Hoặc chạy đầy đủ kèm đường hầm ngrok ra Internet (15 container chạy nền + 2 init-containers):
docker compose --profile tunnel up -d --build
```

Kiểm tra trạng thái các container:

```bash
docker compose ps
```

Dừng toàn bộ hệ thống và giải phóng port:

```bash
docker compose --profile tunnel down
```

---

## 6. Địa chỉ truy cập & Tài khoản Demo có sẵn

- Web App: `http://localhost:3000`
  - Tài khoản `ADMIN`: `admin@gmail.com` (nhận mã OTP tại Mailpit `:8025`)
  - Tài khoản `USER` mẫu: `public@gmail.com` (Nguyễn Minh Quân — đã có sẵn 4 ví, 61 giao dịch, 5 hóa đơn MinIO, 4 ngân sách, 3 lịch định kỳ)
- API Gateway: `http://localhost:8000`
- ngrok Web Inspector *(khi bật `--profile tunnel` / `start.bat`)*: `http://localhost:4040`
- Prometheus: `http://localhost:9090`
- Grafana: `http://localhost:3001` — Tài khoản `admin`, mật khẩu `admin`
- phpMyAdmin (MySQL Web UI): `http://localhost:8080` — Tài khoản `root`, mật khẩu `rootpassword`
- Mailpit Web UI: `http://localhost:8025`
- MinIO Console: `http://localhost:9001` — Tài khoản `minioadmin`, mật khẩu `miniopassword`

---

## 7. Truy cập từ Internet (ngrok)

Container `ngrok` (`ngrok/ngrok:3`, thuộc profile `tunnel`) mở đường hầm HTTPS công khai trỏ tới `http://frontend:3000`. Bạn có thể xem đường dẫn `https://*.ngrok-free.app` bằng một trong ba cách:

1. Xem trực tiếp trên cửa sổ màn hình khi chạy `start.bat`.
2. Mở giao diện quản trị cục bộ của ngrok tại `http://localhost:4040`.
3. Hoặc chạy lệnh PowerShell:

```powershell
(Invoke-RestMethod http://localhost:4040/api/tunnels).tunnels.public_url
```

---

## 8. Giám sát hệ thống

- Cấu hình thu thập metrics đặt tại `Backend/monitoring/prometheus.yml`.
- Cấu hình Datasource và Dashboard Grafana đặt tại `Backend/monitoring/grafana/`.
- Dashboard mặc định: `FINPULSE Microservices Overview` (5 panels: Health Status, Request Rate, P95 Latency, 4xx/5xx Error Rate, Memory RSS).

---

## 9. Kiểm thử tự động (149 assertions chuyên sâu + 9 bước kiểm tra sức khỏe/biên)

Chạy kiểm thử sức khỏe dịch vụ, kiểm thử bảo mật & hồi quy, kiểm thử vòng đời E2E toàn trình 2 vai trò `USER` + `ADMIN` và kiểm thử chịu tải đồng thời MVCC:

```bash
python Backend/scripts/verify_backend.py
python Backend/scripts/test_audit_fixes.py
python Backend/scripts/e2e_lifecycle.py
python Backend/scripts/test_concurrency.py
```

- `verify_backend.py` (**9 bước kiểm tra nhanh**): Kiểm tra `/health` của 7 dịch vụ HTTP và 2 chốt chặn `401`/`403` trên API Gateway.
- `test_audit_fixes.py` (**29 bài kiểm chứng**): Kiểm chứng chống giả mạo header `X-User-Id`/`ADMIN` trực tiếp vào cổng 6 microservices, cô lập user MySQL `*_svc`, băm OTP HMAC-SHA256 + Rate-limit `429`, CORS whitelist, chặn `/metrics` công khai, chống âm ví (kể cả khi xóa khoản Thu đã tiêu), chống lệch loại danh mục, giữ chu kỳ định kỳ khi thiếu số dư, giới hạn cây danh mục 2 cấp & cascade archive, kiểm tra Magic Bytes tệp tải lên, vé WebSocket ngắn hạn `ws-ticket`, stream chứng từ ký HMAC qua Gateway và chống CSV Formula Injection.
- `e2e_lifecycle.py` (**107 bài kiểm chứng**): Kiểm chứng toàn trình vòng đời `USER` & `ADMIN` qua API Gateway, sổ cái chuẩn hóa `VND`, RBAC, thu hồi JWT & đóng WebSocket tức thì khi khóa tài khoản, xóa dữ liệu phân tán 5 DB + MinIO, Audit Log, Mailpit, đối soát ví, ngân sách 3 mốc và xuất báo cáo `CSV/XLSX/PDF`.
- `test_concurrency.py` (**13 bài kiểm chứng**): Kiểm chứng chịu tải đồng thời MVCC, 12 luồng chuyển khoản song hướng không Deadlock, cảnh báo ngân sách 3 mốc (`80%/90%/100%`) idempotent dưới 10 luồng chi tiêu đồng thời, chống nhân đôi định kỳ (`FOR UPDATE SKIP LOCKED`) và chống TOCTOU OTP.

---

## 10. Tài liệu dự án

- Đặc tả yêu cầu hệ thống: `Phân tích yêu cầu SOA CK.txt`
- Tiêu chí chấm điểm: `docs/rubric-finalproject.pdf`
- Báo cáo cuối kỳ: `docs/bai_lam/BAO_CAO_CUOI_KY_SOA_FINPULSE.md`
- Tài liệu kiến trúc và thiết kế: `docs/bai_lam/BAO_CAO_KIEN_TRUC_VA_THIET_KE.md`
