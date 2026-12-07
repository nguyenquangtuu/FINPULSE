# notification-service (FINPULSE Real-time Notification Microservice)

Vi dịch vụ điều phối và đẩy thông báo thời gian thực:
- Quản lý kênh kết nối song công **WebSocket** (`/ws` và `/api/notifications/ws`) đẩy thông báo tức thì lên Notification Center của Web App (FR-26).
- Tiếp nhận REST API cảnh báo vượt hạn mức ngân sách từ `finance-core-service` khi chạm ngưỡng người dùng cấu hình, mặc định 80% (FR-25).
- Gửi Email cảnh báo và nhắc nhở ghi chép chi tiêu tự động qua máy chủ SMTP / Mailpit (FR-24).
- Hỗ trợ xem danh sách thông báo, đánh dấu đã đọc và tùy chỉnh cài đặt nhận thông báo.

## API Endpoints

- `GET /api/notifications`: Danh sách thông báo của người dùng
- `PUT /api/notifications/{id}/read`: Đánh dấu đã đọc thông báo
- `PUT /api/notifications/read-all`: Đánh dấu đã đọc tất cả
- `DELETE /api/notifications/{id}`: Xóa thông báo
- `GET /api/notifications/preferences`: Cài đặt nhận thông báo (email, mốc cảnh báo sớm, giờ nhắc)
- `PUT /api/notifications/preferences`: Cập nhật cài đặt
- `POST /api/notifications/admin/broadcast`: Phát thông báo hệ thống thời gian thực tới toàn bộ người dùng (`ADMIN`)
- `GET /api/notifications/admin/broadcasts`: Lịch sử các đợt phát thông báo hệ thống (`ADMIN`)
- `DELETE /api/notifications/admin/broadcasts/{broadcast_id}`: Thu hồi đợt thông báo hệ thống đã gửi khỏi hộp thư người dùng (`ADMIN`)
- `WS /ws`: Kênh kết nối WebSocket thời gian thực (kèm `?token=JWT_ACCESS_TOKEN`)
- `POST /api/notifications/internal/preferences/{user_id}/init`: Khởi tạo bản ghi cấu hình thông báo mặc định khi mở tài khoản mới
- `POST /api/notifications/internal/notify-user`: Đẩy thông báo trực tiếp (DB + WebSocket) khi hệ thống tự động hạch toán giao dịch định kỳ
- `POST /api/notifications/internal/budget-alert`: Endpoint nội bộ tiếp nhận cảnh báo ngân sách
- `POST /api/notifications/internal/remind-daily/dispatch`: Quét và gửi nhắc nhở cuối ngày thông minh (tự động bỏ qua người dùng đã ghi giao dịch trong ngày và chống gửi trùng trong ngày)
- `GET /health`: Kiểm tra trạng thái hoạt động của service
