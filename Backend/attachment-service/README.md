# attachment-service (FINPULSE Attachment & Object Storage Microservice)

Vi dịch vụ quản lý và lưu trữ hóa đơn chứng từ (`attachment_db`, tài khoản MySQL cô lập `attachment_svc`):
- Tiếp nhận và kiểm tra nghiêm ngặt tính hợp lệ của tệp đính kèm:
  - Đọc luồng tải lên theo giới hạn kích thước (`_read_bounded_upload`) và đối chiếu **Magic Bytes** thực tế đầu tệp (`\x89PNG\r\n\x1a\n`, `\xff\xd8\xff`, `%PDF-`) khớp với `Content-Type` (`image/jpeg`, `image/png`, `application/pdf`), chuẩn hóa phần mở rộng cố định (`jpg`, `png`, `pdf`), chặn tuyệt đối tệp giả mạo MIME.
  - Áp dụng dung lượng tối đa động từ chính sách hệ thống (`max_attachment_size_mb` từ `1–20MB`, mặc định `10MB`, có stale-cache dự phòng khi `auth-service` bận, BR-08).
- Tích hợp kho lưu trữ đối tượng tương thích Amazon S3 (**MinIO Object Storage**) (FR-22).
- Cung cấp **URL xem chứng từ ký HMAC-SHA256 có thời hạn ngắn (15 phút)** định tuyến qua API Gateway (`/api/attachments/{id}/view?exp=...&sig=...` kèm `X-Content-Type-Options: nosniff`), giúp trình duyệt xem/tải hóa đơn an toàn cả trên `localhost`, mạng LAN lẫn đường hầm công khai `ngrok` mà không cần mở cổng MinIO ra Internet.

## API Endpoints

- `POST /api/attachments/upload`: Tải lên ảnh hóa đơn / PDF (kiểm tra Magic Bytes & dung lượng động)
- `GET /api/attachments/{id}/url`: Lấy URL xem tệp đã ký ngắn hạn của chủ sở hữu
- `GET /api/attachments/{id}/view`: Stream nội dung chứng từ an toàn sau khi xác thực chữ ký HMAC & hạn `exp`
- `DELETE /api/attachments/{id}`: Xóa tệp khỏi MinIO và cơ sở dữ liệu
- `GET /api/attachments/internal/stats`: Thống kê số lượng và dung lượng chứng từ phục vụ trang tổng quan Admin
- `POST /api/attachments/internal/cleanup-orphans`: Thu dọn các tệp mồ côi chưa gắn giao dịch quá 24 giờ (cho `cron-worker`)
- `POST /api/attachments/internal/{id}/link`: Liên kết `transaction_id` vào chứng từ sau khi lưu giao dịch
- `GET /api/attachments/internal/{id}`: Endpoint nội bộ truy xuất metadata (phục vụ xác thực quyền sở hữu chứng từ khi gắn giao dịch)
- `DELETE /api/attachments/internal/{id}`: Endpoint nội bộ dọn tệp chứng từ khi xóa hoặc gỡ khỏi giao dịch
- `DELETE /api/attachments/internal/users/{user_id}`: Thu dọn toàn bộ tệp MinIO & metadata khi xóa tài khoản phân tán
- `GET /health`: Kiểm tra trạng thái hoạt động của service
