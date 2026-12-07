# Đề tài: Xây dựng nền tảng quản lý thu chi cá nhân và hỗ trợ lập ngân sách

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
└── stop.bat
```

---

## 2. Danh sách dịch vụ

| Dịch vụ | Port | Cơ sở dữ liệu | Chức năng |
| :--- | :--- | :--- | :--- |
| `frontend` | `3000` | Không | Giao diện web React + Vite + Nginx |
| `api-gateway` | `8000` | Không | Định tuyến REST API, xác thực JWT, proxy WebSocket, chặn truy cập `/internal/*` |
| `auth-service` | `8001` | `auth_db` | Đăng ký, đăng nhập qua Email OTP, cấp JWT, quản lý hồ sơ và phiên |
| `finance-core-service` | `8002` | `finance_db` | Quản lý ví, giao dịch thu chi, chuyển khoản, ngân sách, giao dịch định kỳ |
| `category-service` | `8003` | `category_db` | Quản lý danh mục hệ thống và cá nhân theo cấu trúc Cha - Con, xóa mềm |
| `analytics-service` | `8004` | Không | Thống kê dòng tiền, cơ cấu chi tiêu, xuất báo cáo PDF, XLSX, CSV |
| `attachment-service` | `8005` | `attachment_db` | Quản lý tệp chứng từ, tạo Presigned URL kết nối MinIO |
| `notification-service` | `8007` | `notification_db` | Gửi thông báo qua WebSocket, gửi Email SMTP, lưu lịch sử thông báo |
| `cron-worker` | Không | Không | Chạy tác vụ định kỳ sinh giao dịch lặp và gửi nhắc nhở hàng ngày |

---

## 3. Hạ tầng và công cụ hỗ trợ

| Thành phần | Port | Vai trò |
| :--- | :--- | :--- |
| `mysql` | `8552` | Chứa 5 cơ sở dữ liệu độc lập: `auth_db`, `finance_db`, `category_db`, `attachment_db`, `notification_db` |
| `minio` | `9000`, `9001` | Lưu trữ đối tượng tương thích S3 cho tệp chứng từ |
| `mailpit` | `1025`, `8025` | Máy chủ SMTP cục bộ và giao diện xem Email OTP, Email cảnh báo |
| `prometheus` | `9090` | Thu thập metrics từ endpoint `/metrics` của các dịch vụ FastAPI |
| `grafana` | `3001` | Hiển thị bảng điều khiển giám sát hoạt động các dịch vụ |
| `ngrok` | `4040` | Tạo đường dẫn HTTPS công khai truy cập từ Internet qua ngrok chính chủ |

---

## 4. Yêu cầu môi trường

- Docker Desktop hoặc Docker Engine kèm Docker Compose v2
- Tài khoản [ngrok](https://dashboard.ngrok.com/get-started/your-authtoken) để lấy mã `NGROK_AUTHTOKEN`
- Python 3.11 trở lên để chạy script kiểm thử cục bộ

---

## 5. Hướng dẫn khởi chạy

### Cách 1: Khởi chạy tự động 1-click trên Windows (Khuyên dùng)

1. Điền sẵn `NGROK_AUTHTOKEN=<mã_token_của_bạn>` vào tệp `Backend/.env` *(hoặc bỏ trống, script sẽ tự hỏi trong lần chạy đầu tiên và lưu lại cho các lần sau)*.
2. Nhấp đúp chuột chạy tệp **`start.bat`** ở thư mục gốc để dựng toàn bộ 15 container và tự động hiển thị đường dẫn Internet công khai của `ngrok`.
3. Khi cần tắt toàn bộ hệ thống và giải phóng port, nhấp đúp chuột chạy tệp **`stop.bat`**.

### Cách 2: Khởi chạy bằng dòng lệnh Docker Compose

```bash
cd Backend
cp .env.example .env
# Điền NGROK_AUTHTOKEN vào Backend/.env
docker compose up -d --build
```

Kiểm tra trạng thái các container:

```bash
docker compose ps
```

Dừng toàn bộ hệ thống và giải phóng port:

```bash
docker compose down
```

---

## 6. Địa chỉ truy cập

- Web App: `http://localhost:3000`
- API Gateway: `http://localhost:8000`
- ngrok Web Inspector: `http://localhost:4040`
- Prometheus: `http://localhost:9090`
- Grafana: `http://localhost:3001` — Tài khoản `admin`, mật khẩu `admin`
- Mailpit Web UI: `http://localhost:8025`
- MinIO Console: `http://localhost:9001` — Tài khoản `minioadmin`, mật khẩu `miniopassword`

---

## 7. Truy cập từ Internet (ngrok)

Container `finpulse-ngrok` (`ngrok/ngrok:latest`) tự động mở đường hầm HTTPS công khai trỏ tới `http://frontend:3000`. Bạn có thể xem đường dẫn `https://*.ngrok-free.app` bằng một trong ba cách:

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

## 9. Kiểm thử

Chạy kiểm thử sức khỏe dịch vụ và kiểm thử E2E toàn trình 2 vai trò `USER` + `ADMIN` (98 bước kiểm chứng qua API Gateway, RBAC, thu hồi JWT 0 giây, xóa dữ liệu phân tán 5 DB + MinIO, Audit Log, Mailpit):

```bash
python Backend/scripts/verify_backend.py
python Backend/scripts/e2e_lifecycle.py
python Backend/scripts/test_concurrency.py
```

---

## 10. Tài liệu dự án

- Tiêu chí chấm điểm: `docs/rubric-finalproject.pdf`
- Báo cáo cuối kỳ: `docs/bai_lam/BAO_CAO_CUOI_KY_SOA_FINPULSE.md`
- Tài liệu kiến trúc và thiết kế: `docs/bai_lam/BAO_CAO_KIEN_TRUC_VA_THIET_KE.md`
