# Đề tài: Xây dựng nền tảng quản lý thu chi cá nhân và hỗ trợ lập ngân sách (FINPULSE)

Môn học: Kiến trúc Hướng dịch vụ - Đại học Tôn Đức Thắng.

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
│   ├── monitoring/
│   ├── scripts/
│   └── docker-compose.yml
├── Frontend/
├── docs/
│   ├── rubric-finalproject.pdf
│   └── bai_lam/
├── start.bat
├── stop.bat
├── start-dev.bat
└── stop-dev.bat
```

---

## 2. Danh sách dịch vụ

| Dịch vụ | Port | Cơ sở dữ liệu (Tài khoản riêng) | Chức năng |
| :--- | :--- | :--- | :--- |
| `frontend` | `3000` | Không | Giao diện web React + Vite + Nginx |
| `api-gateway` | `8000` | Không | Định tuyến REST API, xác thực JWT (Fail-Closed + TTL cache), CORS whitelist, proxy WebSocket, chặn `/internal/*` và `/metrics` từ Internet |
| `auth-service` | `8001` | `auth_db` (`auth_svc`) | Đăng ký, đăng nhập qua Email OTP (băm HMAC-SHA256 + Rate-limit), cấp JWT, quản lý hồ sơ, phiên và nhật ký kiểm toán |
| `finance-core-service` | `8002` | `finance_db` (`finance_svc`) | Quản lý ví, giao dịch thu chi, chuyển khoản (chống âm ví & chống Deadlock), ngân sách cảnh báo 3 mốc, giao dịch định kỳ (`anchor_day` + sinh bù chu kỳ lỡ) |
| `category-service` | `8003` | `category_db` (`category_svc`) | Quản lý danh mục hệ thống và cá nhân theo cấu trúc Cha - Con (chống chu trình vòng), xóa mềm |
| `analytics-service` | `8004` | Không | Thống kê dòng tiền (`Decimal` chính xác, loại trừ bút toán điều chỉnh số dư), cơ cấu chi tiêu, xuất báo cáo PDF, XLSX, CSV (chống Formula Injection) |
| `attachment-service` | `8005` | `attachment_db` (`attachment_svc`) | Quản lý tệp chứng từ (kiểm tra Magic Bytes & hạn mức động 1–20MB), tạo Presigned URL kết nối MinIO |
| `notification-service` | `8007` | `notification_db` (`notification_svc`) | Gửi thông báo qua WebSocket, gửi Email SMTP bất đồng bộ, lưu lịch sử thông báo & chiến dịch Broadcast (`system_broadcasts`) |
| `cron-worker` | Không | Không | Chạy tác vụ định kỳ sinh giao dịch lặp, gửi nhắc nhở hàng ngày (cửa sổ bù trễ 30 phút) và cập nhật heartbeat |

---

## 3. Hạ tầng và công cụ hỗ trợ

| Thành phần | Port (Bind cục bộ `127.0.0.1`) | Vai trò |
| :--- | :--- | :--- |
| `mysql` | `8552` | Chứa 5 cơ sở dữ liệu độc lập (`auth_db`, `finance_db`, `category_db`, `attachment_db`, `notification_db`) với 5 tài khoản MySQL phân quyền cô lập (`*_svc`), múi giờ `+07:00` |
| `minio` | `9000`, `9001` | Lưu trữ đối tượng tương thích S3 cho tệp chứng từ |
| `mailpit` | `1025`, `8025` | Máy chủ SMTP cục bộ và giao diện xem Email OTP, Email cảnh báo |
| `prometheus` | `9090` | Thu thập metrics từ endpoint `/metrics` nội bộ của 7 dịch vụ FastAPI |
| `grafana` | `3001` | Hiển thị bảng điều khiển giám sát hoạt động các dịch vụ |
| `ngrok` *(profile `tunnel`)* | `4040` | Tạo đường dẫn HTTPS công khai truy cập từ Internet qua ngrok chính chủ khi kích hoạt profile `tunnel` |

---

## 4. Yêu cầu môi trường

- Docker Desktop hoặc Docker Engine kèm Docker Compose v2
- Tài khoản [ngrok](https://dashboard.ngrok.com/get-started/your-authtoken) để lấy mã `NGROK_AUTHTOKEN` (nếu muốn mở đường dẫn truy cập từ Internet)
- Python 3.11+ và Node.js 18+ (nếu chạy chế độ phát triển cục bộ `start-dev.bat` hoặc script kiểm thử)

---

## 5. Hướng dẫn khởi chạy

### Cách 1: Khởi chạy tự động 1-click kèm ngrok trên Windows (Khuyên dùng khi Demo)

1. Điền sẵn `NGROK_AUTHTOKEN=<mã_token_của_bạn>` vào tệp `Backend/.env` *(hoặc bỏ trống, script sẽ tự hỏi trong lần chạy đầu tiên và lưu lại cho các lần sau)*.
2. Nhấp đúp chuột chạy tệp **`start.bat`** ở thư mục gốc để dựng toàn bộ **15 container** (`--profile tunnel`) và tự động hiển thị đường dẫn Internet công khai của `ngrok`.
3. Khi cần tắt toàn bộ hệ thống và giải phóng port, nhấp đúp chuột chạy tệp **`stop.bat`**.

*(Nếu phát triển nhanh trên máy cục bộ chỉ dùng Docker cho MySQL/MinIO/Mailpit và chạy trực tiếp Python/Vite trên host, sử dụng **`start-dev.bat`** và **`stop-dev.bat`**).*

### Cách 2: Khởi chạy bằng dòng lệnh Docker Compose

```bash
cd Backend
cp .env.example .env
# Chạy cụm chuẩn cục bộ (14 container, không mở tunnel ra Internet):
docker compose up -d --build

# Hoặc chạy đầy đủ 15 container kèm đường hầm ngrok ra Internet:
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

## 6. Địa chỉ truy cập

- Web App: `http://localhost:3000`
- API Gateway: `http://localhost:8000`
- ngrok Web Inspector *(khi bật `--profile tunnel` / `start.bat`)*: `http://localhost:4040`
- Prometheus: `http://localhost:9090`
- Grafana: `http://localhost:3001` — Tài khoản `admin`, mật khẩu `admin`
- Mailpit Web UI: `http://localhost:8025`
- MinIO Console: `http://localhost:9001` — Tài khoản `minioadmin`, mật khẩu `miniopassword`

---

## 7. Truy cập từ Internet (ngrok)

Container `finpulse-ngrok` (`ngrok/ngrok:latest`, thuộc profile `tunnel`) mở đường hầm HTTPS công khai trỏ tới `http://frontend:3000`. Bạn có thể xem đường dẫn `https://*.ngrok-free.app` bằng một trong ba cách:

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
- Dashboard mặc định: `FINPULSE Microservices Overview`.

---

## 9. Kiểm thử tự động (155 bài kiểm chứng)

Chạy kiểm thử sức khỏe dịch vụ, kiểm thử bảo mật & hồi quy, kiểm thử vòng đời E2E toàn trình 2 vai trò `USER` + `ADMIN` và kiểm thử chịu tải đồng thời MVCC:

```bash
python Backend/scripts/verify_backend.py
python Backend/scripts/test_audit_fixes.py
python Backend/scripts/e2e_lifecycle.py
python Backend/scripts/test_concurrency.py
```

- `verify_backend.py`: Kiểm tra `/health` của 7 dịch vụ HTTP và chốt chặn `401`/`403` trên API Gateway.
- `test_audit_fixes.py` (**27 bước**): Kiểm chứng chống giả mạo header `X-User-Id`/`ADMIN` trực tiếp vào cổng microservice, cô lập user MySQL `*_svc`, băm OTP HMAC-SHA256 + Rate-limit `429`, CORS whitelist, chặn `/metrics` công khai, chống âm ví, chống chu trình danh mục, kiểm tra magic bytes tệp tải lên, chống CSV Formula Injection.
- `e2e_lifecycle.py` (**115 bước**): Kiểm chứng toàn trình vòng đời `USER` & `ADMIN` qua API Gateway, RBAC, thu hồi JWT & đóng WebSocket tức thì khi khóa tài khoản, xóa dữ liệu phân tán 5 DB + MinIO, Audit Log, Mailpit.
- `test_concurrency.py` (**13 bước**): Kiểm chứng chịu tải đồng thời MVCC, 12 luồng chuyển khoản song hướng không Deadlock, cảnh báo ngân sách 3 mốc (`80%/90%/100%`) idempotent dưới 10 luồng chi tiêu đồng thời, chống nhân đôi định kỳ (`FOR UPDATE SKIP LOCKED`) và chống TOCTOU OTP.

---

## 10. Tài liệu dự án

- Đặc tả yêu cầu hệ thống: `Phân tích yêu cầu SOA CK.txt`
- Tiêu chí chấm điểm: `docs/rubric-finalproject.pdf`
- Báo cáo cuối kỳ: `docs/bai_lam/BAO_CAO_CUOI_KY_SOA_FINPULSE.md`
- Tài liệu kiến trúc và thiết kế: `docs/bai_lam/BAO_CAO_KIEN_TRUC_VA_THIET_KE.md`
