# notification-service (FINPULSE Real-time Notification Microservice)

Vi dịch vụ điều phối và đẩy thông báo thời gian thực:
- Quản lý kênh kết nối song công **WebSocket** (`/ws` và `/api/notifications/ws`) đẩy thông báo tức thì lên Notification Center của Web App (FR-26).
- Tiếp nhận REST API cảnh báo vượt hạn mức ngân sách từ `finance-core-service` khi chạm ngưỡng 80%, 90%, 100% (FR-25).
- Gửi Email cảnh báo và nhắc nhở ghi chép chi tiêu tự động qua máy chủ SMTP / Mailpit (FR-24).
- Hỗ trợ xem danh sách thông báo, đánh dấu đã đọc và tùy chỉnh cài đặt nhận thông báo.

## API Endpoints

- `GET /api/notifications`: Danh sách thông báo của người dùng
- `PUT /api/notifications/{id}/read`: Đánh dấu đã đọc thông báo
- `PUT /api/notifications/read-all`: Đánh dấu đã đọc tất cả
- `DELETE /api/notifications/{id}`: Xóa thông báo
- `GET /api/notifications/preferences`: Cài đặt nhận thông báo (email, giờ nhắc)
- `PUT /api/notifications/preferences`: Cập nhật cài đặt
- `WS /ws`: Kênh kết nối WebSocket thời gian thực (kèm `?token=JWT_ACCESS_TOKEN`)
- `POST /api/notifications/internal/budget-alert`: Endpoint nội bộ tiếp nhận cảnh báo ngân sách
- `POST /api/notifications/internal/remind-daily`: Endpoint nội bộ gửi nhắc nhở định kỳ
- `GET /health`: Kiểm tra trạng thái hoạt động của service

## Daily reminder schedule

The cron worker checks once per minute. The notification service sends a reminder
to each active user only after their configured local time, using the saved
IANA timezone (default: `Asia/Ho_Chi_Minh`). A unique notification key per user
and local date prevents duplicate sends if the worker retries, a per-user
internal reminder is retried, or multiple workers run concurrently.

For an existing database, apply
`db/migrations/001_daily_reminder_delivery.sql` to `notification_db` before
restarting the notification service. Fresh databases receive the same columns
from `db/init.sql`.
