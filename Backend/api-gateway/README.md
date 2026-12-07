# api-gateway (FINPULSE Central API Gateway)

Cổng điều phối và truy cập duy nhất của hệ thống Microservices:
- **Định tuyến yêu cầu**: Chuyển tiếp `/api/*` tới 6 microservices nghiệp vụ phía sau.
- **Bảo mật, Xác thực & Phân quyền RBAC tập trung**:
  - Kiểm tra chữ ký JWT Access Token và đối chiếu trạng thái phiên/tài khoản sống theo mô hình **Fail-Closed + Singleflight LRU TTL Cache** (trả `503` an toàn cho mọi thao tác ghi khi dịch vụ định danh mất kết nối; cho phép cửa sổ stale ngắn cho thao tác chỉ đọc).
  - Giới hạn tốc độ theo địa chỉ IP thực (Sliding-Window **45 req / 60 giây / IP**, có lọc `TRUSTED_PROXIES`) trên các endpoint OTP công khai chống brute-force / flood (`429 RATE_LIMITED`).
  - Chặn mọi truy cập bên ngoài vào segment `/internal` (`403`) và chặn truy cập `/metrics` khi forward từ mạng công cộng (`403`).
  - Bắt buộc quyền `role == "ADMIN"` cho toàn bộ segment đường dẫn `/admin` (`403`).
  - Truyền `X-User-Id`, `X-User-Role`, `X-User-Email` kèm `X-Internal-Service-Key` xuống downstream và xóa cache phiên tức thì ngay khi phát hiện thao tác logout/thu hồi/khóa user.
- **API Composition & Điều phối Job cho Admin Portal**:
  - `GET /api/admin/overview`: Tổng hợp bất đồng bộ chỉ số tăng trưởng người dùng, mức độ sử dụng tính năng ẩn danh, danh mục mặc định, dung lượng lưu trữ chứng từ và thông báo hệ thống gần đây.
  - `POST /api/admin/jobs/execute-recurring`: Kích hoạt quét giao dịch định kỳ đến hạn toàn hệ thống và ghi nhật ký kiểm toán.
- **WebSocket Reverse Proxy & Thu hồi phiên thời gian thực**: Hỗ trợ xác thực bằng vé một mục đích ngắn hạn (`?ticket=WS_TICKET`, TTL 30s) hoặc Access Token (`?token=JWT_ACCESS_TOKEN`) tại `/ws` và `/api/notifications/ws`; chạy tác vụ ngầm kiểm tra trạng thái phiên sống mỗi `2.5s` và đóng kết nối WebSocket (`code=1008`) ngay khi tài khoản bị khóa hoặc thu hồi phiên.
- **CORS Whitelist**: Kiểm soát Cross-Origin Resource Sharing theo danh sách trắng `CORS_ORIGINS` (hỗ trợ header `Idempotency-Key`, `X-Refresh-Token`, `Credentials`) kèm `Vary: Origin`.

## Danh Mục Định Tuyến

| Tiền Tố Đường Dẫn | Dịch Vụ Đích | Xác Thực Bắt Buộc |
| :--- | :--- | :--- |
| `/api/auth/register-request` | `auth-service` | Không (Công khai + IP Rate-limit) |
| `/api/auth/login-request` | `auth-service` | Không (Công khai + IP Rate-limit) |
| `/api/auth/verify-otp` | `auth-service` | Không (Công khai + IP Rate-limit) |
| `/api/auth/refresh-token` | `auth-service` | Không (HttpOnly Cookie `finpulse_rt` / Refresh Token) |
| `/api/auth/logout` | `auth-service` | Không (HttpOnly Cookie `finpulse_rt` / Refresh Token) |
| `/api/attachments/{id}/view` | `attachment-service` | Chữ ký HMAC-SHA256 ngắn hạn (`?exp=&sig=`) |
| `/api/admin/overview` | `api-gateway` (Composition) | Có (Bearer JWT + Role `ADMIN`) |
| `/api/admin/jobs/execute-recurring` | `api-gateway` → `finance-core` | Có (Bearer JWT + Role `ADMIN`) |
| `/api/*/admin/*` | Dịch vụ tương ứng | Có (Bearer JWT + Role `ADMIN`) |
| `/api/auth/*` | `auth-service` | Có (Bearer JWT) |
| `/api/finance/*` | `finance-core-service` | Có (Bearer JWT) |
| `/api/categories/*` | `category-service` | Có (Bearer JWT) |
| `/api/analytics/*` | `analytics-service` | Có (Bearer JWT) |
| `/api/attachments/*` | `attachment-service` | Có (Bearer JWT) |
| `/api/notifications/*` | `notification-service` | Có (Bearer JWT) |
| `/ws`, `/api/notifications/ws` | `notification-service` | Có (`?ticket=WS_TICKET` hoặc `?token=JWT_ACCESS_TOKEN`) |
| `/metrics` | `api-gateway` | Nội bộ / Prometheus (Chặn IP forward ngoài) |
| `/health` | `api-gateway` | Không (Công khai) |
