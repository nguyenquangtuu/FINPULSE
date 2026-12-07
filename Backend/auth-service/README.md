# auth-service (FINPULSE Authentication & Identity Microservice)

Vi dịch vụ quản lý danh tính, phiên và nhật ký kiểm toán (`auth_db`, tài khoản MySQL cô lập `auth_svc`):
- Đăng ký và đăng nhập không mật khẩu thông qua Email OTP 6 chữ số (BR-01, BR-02):
  - Sinh mã bằng CSPRNG (`secrets.choice`), **không lưu plain-text** mà lưu mã băm **HMAC-SHA256** (`VARCHAR(64)`) và so khớp hằng thời gian (`hmac.compare_digest`).
  - Giới hạn tốc độ yêu cầu mã: tối đa **5 yêu cầu OTP / 5 phút / email** (`429 OTP_RATE_LIMITED`), tối đa 3 lần thử sai/mã dưới khóa dòng `FOR UPDATE`.
- Cấp phát và làm mới Access Token (60 phút) / Refresh Token (`JWT_REFRESH_EXPIRE_DAYS`, mặc định 7 ngày, đồng bộ hạn `sessions.expires_at` theo `UTC+7`) ký chuẩn JWT `HS256` (NFR-05):
  - Hỗ trợ đính kèm Refresh Token trong **`HttpOnly` Cookie (`finpulse_rt`, `SameSite=Lax`)** song song body JSON và tự động **xoay vòng Refresh Token (Rotation)** mỗi lần làm mới.
  - Cấp vé kết nối WebSocket ngắn hạn một mục đích (`POST /api/auth/ws-ticket`, `type="ws_ticket"`, TTL 30 giây) để không phải truyền Access Token dài hạn trên query string.
- Quản lý phiên làm việc đa thiết bị (lưu băm SHA-256 tại cột `sessions.refresh_token_hash`), nhận diện thiết bị hiện tại và thu hồi phiên chính xác (`404 SESSION_NOT_FOUND` nếu phiên không tồn tại/không thuộc người dùng) (FR-06).
- Chuẩn hóa đơn vị tiền tệ sổ cái thống nhất `VND` (FR-05).
- Chỉ chấp nhận header định danh nội bộ (`X-User-Id`/`X-User-Role`) khi đi kèm `X-Internal-Service-Key` hợp lệ.

## API Endpoints

- `POST /api/auth/register-request`: Yêu cầu mã OTP kích hoạt tài khoản (có Rate-limit)
- `POST /api/auth/login-request`: Yêu cầu mã OTP đăng nhập không mật khẩu (có Rate-limit)
- `POST /api/auth/verify-otp`: Kiểm tra mã OTP nguyên tử, cấp JWT Access/Refresh tokens & thiết lập HttpOnly Cookie `finpulse_rt`
- `POST /api/auth/refresh-token`: Xoay vòng Refresh Token và cấp mới Access Token (từ Cookie hoặc Body)
- `POST /api/auth/logout`: Thu hồi phiên đăng nhập hiện tại và xóa Cookie `finpulse_rt`
- `POST /api/auth/ws-ticket`: Cấp vé ngắn hạn (30 giây) dùng riêng cho kết nối WebSocket
- `GET /api/auth/me`: Thông tin hồ sơ người dùng
- `PUT /api/auth/me`: Cập nhật họ tên, avatar
- `GET /api/auth/sessions`: Danh sách các thiết bị/phiên đang hoạt động (kèm cờ `is_current`)
- `POST /api/auth/sessions/{id}/revoke`: Thu hồi phiên và đăng xuất từ xa (trả `404` nếu phiên không hợp lệ)
- `GET /api/auth/admin/users`: Danh sách người dùng phân trang, tìm kiếm và lọc trạng thái/vai trò kèm `last_login_at` (`ADMIN`)
- `POST /api/auth/admin/users`: Cấp mới tài khoản, tự khởi tạo ví mặc định & cấu hình thông báo và gửi Email bàn giao (`ADMIN`)
- `PUT /api/auth/admin/users/{id}/email`: Cập nhật địa chỉ email khôi phục tài khoản và thu hồi phiên đăng nhập cũ (`ADMIN`)
- `PUT /api/auth/admin/users/{id}/status`: Khóa (`LOCKED` + thu hồi toàn bộ phiên tức thì) hoặc Mở khóa (`ACTIVE`) tài khoản (`ADMIN`)
- `PUT /api/auth/admin/users/{id}/role`: Chuyển đổi vai trò `USER` / `ADMIN` (`ADMIN`)
- `POST /api/auth/admin/users/{id}/revoke-sessions`: Thu hồi cưỡng bức toàn bộ phiên đăng nhập của người dùng (`ADMIN`)
- `DELETE /api/auth/admin/users/{id}`: Xóa tài khoản phân tán có tự động retry và kiểm chứng trạng thái `HTTP 200` trên đủ 4 dịch vụ con trước khi xóa gốc (`ADMIN`)
- `GET /api/auth/admin/settings` & `PUT /api/auth/admin/settings`: Cấu hình 4 chính sách hệ thống (`allow_registration`, `default_alert_threshold`, `default_reminder_time`, `max_attachment_size_mb`) (`ADMIN`)
- `GET /api/auth/admin/audit-logs`: Tra cứu nhật ký quản trị có lọc từ khóa, phân mục, khoảng ngày (`ADMIN`)
- `GET /api/auth/admin/audit-logs/export`: Xuất tệp nhật ký kiểm toán CSV chuẩn `UTF-8-BOM` (có trung hòa ký tự chống CSV Formula Injection) (`ADMIN`)
- `GET /api/auth/internal/settings`: Endpoint nội bộ cung cấp chính sách mặc định cho các vi dịch vụ khác
- `GET /api/auth/internal/access-check`: Endpoint nội bộ cho API Gateway kiểm tra trạng thái phiên/tài khoản tức thời
- `POST /api/auth/internal/audit-logs`: Endpoint nội bộ tiếp nhận nhật ký quản trị từ các dịch vụ khác
- `POST /api/auth/internal/cleanup-expired`: Endpoint nội bộ cho `cron-worker` dọn OTP và phiên đã hết hạn
- `GET /api/auth/internal/stats`: Endpoint nội bộ thống kê người dùng và phiên hoạt động
- `GET /api/auth/internal/users/active` & `GET /api/auth/internal/users/{user_id}`: Endpoint nội bộ tra cứu thông tin người dùng
- `GET /health`: Kiểm tra trạng thái hoạt động của service
