# auth-service (FINPULSE Authentication & Identity Microservice)

Vi dịch vụ quản lý danh tính và bảo mật:
- Đăng ký và đăng nhập không mật khẩu thông qua Email OTP 6 chữ số (BR-01, BR-02).
- Cấp phát và làm mới Access Token (1 giờ) / Refresh Token (7 ngày) ký chuẩn JWT (NFR-05).
- Quản lý phiên làm việc đa thiết bị (lưu SHA-256 hash của Refresh Token), nhận diện thiết bị hiện tại và thu hồi phiên khi đăng xuất (`POST /api/auth/logout`) hoặc đăng xuất từ xa (FR-06).
- Chuẩn hóa đơn vị tiền tệ sổ cái thống nhất `VND` (FR-05).

## API Endpoints

- `POST /api/auth/register-request`: Yêu cầu mã OTP kích hoạt tài khoản
- `POST /api/auth/login-request`: Yêu cầu mã OTP đăng nhập không mật khẩu
- `POST /api/auth/verify-otp`: Kiểm tra mã OTP và trả về JWT Access/Refresh tokens
- `POST /api/auth/refresh-token`: Cấp mới Access Token từ Refresh Token
- `POST /api/auth/logout`: Thu hồi phiên đăng nhập hiện tại trên máy chủ
- `GET /api/auth/me`: Thông tin hồ sơ người dùng
- `PUT /api/auth/me`: Cập nhật họ tên, avatar
- `GET /api/auth/sessions`: Danh sách các thiết bị/phiên đang hoạt động (kèm cờ `is_current`)
- `POST /api/auth/sessions/{id}/revoke`: Thu hồi phiên và đăng xuất từ xa
- `GET /api/auth/admin/users`: Danh sách người dùng phân trang, tìm kiếm và lọc trạng thái/vai trò kèm `last_login_at` (`ADMIN`)
- `POST /api/auth/admin/users`: Cấp mới tài khoản, tự khởi tạo ví mặc định & cấu hình thông báo và gửi Email bàn giao (`ADMIN`)
- `PUT /api/auth/admin/users/{id}/email`: Cập nhật địa chỉ email khôi phục tài khoản và thu hồi phiên đăng nhập cũ (`ADMIN`)
- `PUT /api/auth/admin/users/{id}/status`: Khóa (`LOCKED` + thu hồi toàn bộ phiên tức thì) hoặc Mở khóa (`ACTIVE`) tài khoản (`ADMIN`)
- `PUT /api/auth/admin/users/{id}/role`: Chuyển đổi vai trò `USER` / `ADMIN` (`ADMIN`)
- `POST /api/auth/admin/users/{id}/revoke-sessions`: Thu hồi cưỡng bức toàn bộ phiên đăng nhập của người dùng (`ADMIN`)
- `DELETE /api/auth/admin/users/{id}`: Xóa tài khoản có kiểm chứng trạng thái `HTTP 200` trên đủ 4 dịch vụ con trước khi xóa gốc, chống sinh dữ liệu mồ côi (`ADMIN`)
- `GET /api/auth/admin/settings` & `PUT /api/auth/admin/settings`: Cấu hình 4 chính sách hệ thống (`allow_registration`, `default_alert_threshold`, `default_reminder_time`, `max_attachment_size_mb`) (`ADMIN`)
- `GET /api/auth/admin/audit-logs`: Tra cứu nhật ký quản trị có lọc từ khóa, phân mục, khoảng ngày (`ADMIN`)
- `GET /api/auth/admin/audit-logs/export`: Xuất tệp nhật ký kiểm toán định dạng CSV chuẩn `UTF-8-BOM` (`ADMIN`)
- `GET /api/auth/internal/settings`: Endpoint nội bộ cung cấp chính sách mặc định cho các vi dịch vụ khác
- `GET /api/auth/internal/access-check`: Endpoint nội bộ cho API Gateway kiểm tra trạng thái phiên/tài khoản tức thời (cả HTTP & WebSocket)
- `POST /api/auth/internal/audit-logs`: Endpoint nội bộ tiếp nhận nhật ký quản trị từ các dịch vụ khác
- `GET /api/auth/internal/stats`: Endpoint nội bộ thống kê người dùng và phiên hoạt động
- `GET /health`: Kiểm tra trạng thái hoạt động của service
