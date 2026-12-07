# api-gateway (FINPULSE Central API Gateway)

Cổng điều phối và truy cập duy nhất của hệ thống Microservices:
- **Định tuyến yêu cầu**: Chuyển tiếp `/api/*` tới 6 microservices nghiệp vụ phía sau.
- **Bảo mật, Xác thực & Phân quyền RBAC tập trung**:
  - Kiểm tra chữ ký JWT Access Token và đối chiếu trạng thái phiên/tài khoản sống theo mô hình **Fail-Closed + Singleflight TTL Cache** (`503` nếu dịch vụ định danh mất kết nối và chưa có cache hợp lệ).
  - Chặn mọi truy cập bên ngoài vào segment `/internal` (`403`) và chặn truy cập `/metrics` khi forward từ mạng công cộng (`403`).
  - Bắt buộc quyền `role == "ADMIN"` cho toàn bộ segment đường dẫn `/admin` (`403`).
  - Truyền `X-User-Id`, `X-User-Role`, `X-User-Email` kèm `X-Internal-Service-Key` xuống downstream.
- **API Composition & Điều phối Job cho Admin Portal**:
  - `GET /api/admin/overview`: Tổng hợp bất đồng bộ chỉ số tăng trưởng người dùng, mức độ sử dụng tính năng ẩn danh, danh mục mặc định và thông báo hệ thống gần đây.
  - `POST /api/admin/jobs/execute-recurring`: Kích hoạt quét giao dịch định kỳ đến hạn toàn hệ thống (kiểm tra mã phản hồi thực tế từ downstream và trả `502`/`503` nếu lỗi).
- **WebSocket Reverse Proxy & Thu hồi phiên thời gian thực**: Chuyển tiếp kết nối hai chiều giữa trình duyệt Web App và `notification-service`; chủ động kiểm tra trạng thái phiên/tài khoản sống và đóng kết nối WebSocket (`code=1008`) ngay khi tài khoản bị khóa hoặc thu hồi phiên.
- **CORS Whitelist**: Kiểm soát Cross-Origin Resource Sharing theo danh sách trắng `CORS_ORIGINS` kèm `Vary: Origin`.

## Danh Mục Định Tuyến

| Tiền Tố Đường Dẫn | Dịch Vụ Đích | Xác Thực Bắt Buộc |
| :--- | :--- | :--- |
| `/api/auth/register-request` | `auth-service` | Không (Công khai) |
| `/api/auth/login-request` | `auth-service` | Không (Công khai) |
| `/api/auth/verify-otp` | `auth-service` | Không (Công khai) |
| `/api/auth/refresh-token` | `auth-service` | Không (Refresh Token) |
| `/api/auth/logout` | `auth-service` | Không (Refresh Token) |
| `/api/admin/overview` | `api-gateway` (Composition) | Có (Bearer JWT + Role `ADMIN`) |
| `/api/admin/jobs/execute-recurring` | `api-gateway` → `finance-core` | Có (Bearer JWT + Role `ADMIN`) |
| `/api/*/admin/*` | Dịch vụ tương ứng | Có (Bearer JWT + Role `ADMIN`) |
| `/api/auth/*` | `auth-service` | Có (Bearer JWT) |
| `/api/finance/*` | `finance-core-service` | Có (Bearer JWT) |
| `/api/categories/*` | `category-service` | Có (Bearer JWT) |
| `/api/analytics/*` | `analytics-service` | Có (Bearer JWT) |
| `/api/attachments/*` | `attachment-service` | Có (Bearer JWT) |
| `/api/notifications/*` | `notification-service` | Có (Bearer JWT) |
| `/ws` | `notification-service` | Có (`?token=JWT_ACCESS_TOKEN`) |
| `/metrics` | `api-gateway` | Nội bộ / Prometheus (Chặn IP forward ngoài) |
| `/health` | `api-gateway` | Không (Công khai) |
