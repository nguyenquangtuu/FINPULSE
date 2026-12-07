# cron-worker (FINPULSE Automated Task Worker)

Tiến trình tự động chạy ngầm dựa trên APScheduler (Actor #3: Automated Task Worker, đồng bộ múi giờ `Asia/Ho_Chi_Minh` `UTC+7`):
- Khởi động an toàn với cơ chế retry kết nối (tối đa 5 lần backoff), cấu hình chống chạy chồng lấn `max_instances=1, coalesce=True` và cập nhật tệp nhịp tim `/tmp/cron_heartbeat` định kỳ phục vụ Docker `healthcheck`.
- Mỗi 2 phút quét lịch giao dịch lặp qua `POST /api/finance/internal/recurring/execute-due` (hỗ trợ sinh bù chu kỳ bị lỡ và khóa không chặn `FOR UPDATE SKIP LOCKED`).
- Mỗi 1 phút kiểm tra và kích hoạt thông báo nhắc nhở ghi chép chi tiêu cuối ngày qua `POST /api/notifications/internal/remind-daily/dispatch?time_hhmm=HH:MM` (có cửa sổ bù trễ 30 phút và bỏ qua người dùng đã ghi giao dịch trong ngày).
