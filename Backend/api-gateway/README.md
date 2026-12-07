# api-gateway (FINPULSE Central API Gateway)

Cổng điều phối và truy cập duy nhất của hệ thống Microservices:
- **Định tuyến yêu cầu**: Chuyển tiếp `/api/*` tới 6 microservices nghiệp vụ phía sau.
- **Bảo mật, Xác thực & Phân quyền RBAC tập trung**: Kiểm tra chữ ký JWT, chặn mọi truy cập bên ngoài vào `/internal/*` (`403`), bắt buộc quyền `role == "ADMIN"` cho toàn bộ đường dẫn `/admin*` (`403`), và tự động truyền `X-User-Id`, `X-User-Role`, `X-User-Email`, `X-Internal-Service-Key` xuống downstream.
- **API Composition cho Admin Portal**: Endpoint `GET /api/admin/overview` tổng hợp bất đồng bộ chỉ số tăng trưởng người dùng, mức độ sử dụng tính năng ẩn danh (ví, giao dịch, ngân sách, định kỳ), danh mục mặc định và thông báo hệ thống gần đây mà không xâm phạm quyền riêng tư dữ liệu tài chính cá nhân.
- **WebSocket Reverse Proxy & Thu hồi phiên thời gian thực**: Chuyển tiếp kết nối hai chiều giữa trình duyệt Web App và `notification-service`; chủ động kiểm tra trạng thái phiên/tài khoản sống và đóng kết nối WebSocket (`code=1008`) ngay khi tài khoản bị khóa hoặc thu hồi phiên.
- **CORS & Bảo vệ**: Xử lý Cross-Origin Resource Sharing tập trung.

## Danh Mục Định Tuyến

| Tiền Tố Đường Dẫn | Dịch Vụ Đích | Xác Thực Bắt Buộc |
| :--- | :--- | :--- |
| `/api/auth/register-request` | `auth-service` | Không (Công khai) |
| `/api/auth/login-request` | `auth-service` | Không (Công khai) |
| `/api/auth/verify-otp` | `auth-service` | Không (Công khai) |
| `/api/auth/refresh-token` | `auth-service` | Không (Refresh Token) |
| `/api/auth/logout` | `auth-service` | Không (Refresh Token) |
| `/api/admin/overview` | `api-gateway` (Composition) | Có (Bearer JWT + Role `ADMIN`) |
| `/api/*/admin/*` | Dịch vụ tương ứng | Có (Bearer JWT + Role `ADMIN`) |
| `/api/auth/*` | `auth-service` | Có (Bearer JWT) |
| `/api/finance/*` | `finance-core-service` | Có (Bearer JWT) |
| `/api/categories/*` | `category-service` | Có (Bearer JWT) |
| `/api/analytics/*` | `analytics-service` | Có (Bearer JWT) |
| `/api/attachments/*` | `attachment-service` | Có (Bearer JWT) |
| `/api/notifications/*` | `notification-service` | Có (Bearer JWT) |
| `/ws` | `notification-service` | Có (`?token=JWT`) |
| `/health` | `api-gateway` | Không (Công khai) |
