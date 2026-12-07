# notification-service (FINPULSE Real-time Notification Microservice)

Vi dịch vụ điều phối và đẩy thông báo thời gian thực (`notification_db`, tài khoản MySQL cô lập `notification_svc`):
- Quản lý kênh kết nối song công **WebSocket** (`/ws`) đẩy thông báo tức thì lên Notification Center của Web App (FR-26); kiểm tra chặt loại token `expected_type="access"` (từ chối Refresh Token với mã `1008`) và luôn giải phóng kết nối trong khối `finally`.
- Tiếp nhận REST API cảnh báo ngân sách 3 mốc từ `finance-core-service` (`ngưỡng sớm`, `90%`, `100%`) và phát thông báo thời gian thực + gửi Email SMTP chạy nền bất đồng bộ (FR-24, FR-25).
- Lưu trữ chiến dịch thông báo toàn hệ thống trong bảng chuyên biệt **`system_broadcasts`**, ghi thông báo hàng loạt bằng Batch `executemany` và gửi email nền có kiểm soát đồng thời để không bao giờ gây timeout HTTP.
- Nhắc nhở cuối ngày thông minh: sử dụng cột **`notification_preferences.last_reminded_date`** (cập nhật nguyên tử) kết hợp **cửa sổ bù trễ 30 phút** và tự động bỏ qua người dùng đã ghi giao dịch trong ngày.

## API Endpoints

- `GET /api/notifications`: Danh sách thông báo của người dùng
- `PUT /api/notifications/{id}/read`: Đánh dấu đã đọc thông báo
- `PUT /api/notifications/read-all`: Đánh dấu đã đọc tất cả
- `DELETE /api/notifications/{id}`: Xóa thông báo
- `GET /api/notifications/preferences`: Cài đặt nhận thông báo (email, mốc cảnh báo sớm, giờ nhắc)
- `PUT /api/notifications/preferences`: Cập nhật cài đặt
- `POST /api/notifications/admin/broadcast`: Phát thông báo hệ thống hàng loạt thời gian thực tới toàn bộ người dùng (`ADMIN`)
- `GET /api/notifications/admin/broadcasts`: Lịch sử các đợt phát thông báo từ bảng `system_broadcasts` (`ADMIN`)
- `DELETE /api/notifications/admin/broadcasts/{broadcast_id}`: Thu hồi đợt thông báo hệ thống đã gửi khỏi hộp thư người dùng (`ADMIN`)
- `WS /ws`: Kênh kết nối WebSocket thời gian thực (bắt buộc `?token=JWT_ACCESS_TOKEN`)
- `POST /api/notifications/internal/preferences/{user_id}/init`: Khởi tạo bản ghi cấu hình thông báo mặc định khi mở tài khoản mới
- `POST /api/notifications/internal/notify-user`: Đẩy thông báo trực tiếp (`NEW_NOTIFICATION`) khi hạch toán giao dịch định kỳ
- `POST /api/notifications/internal/budget-alert`: Endpoint nội bộ tiếp nhận cảnh báo ngân sách
- `POST /api/notifications/internal/remind-daily/dispatch`: Quét cửa sổ 30 phút và gửi nhắc nhở cuối ngày thông minh (chống trùng nguyên tử qua `last_reminded_date`)
- `GET /api/notifications/internal/broadcasts` & `DELETE /api/notifications/internal/users/{user_id}`: Endpoint nội bộ phục vụ tổng quan Admin và xóa người dùng phân tán
- `GET /health`: Kiểm tra trạng thái hoạt động của service
