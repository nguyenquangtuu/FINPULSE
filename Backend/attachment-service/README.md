# attachment-service (FINPULSE Attachment & Object Storage Microservice)

Vi dịch vụ quản lý và lưu trữ hóa đơn chứng từ (`attachment_db`, tài khoản MySQL cô lập `attachment_svc`):
- Tiếp nhận và kiểm tra nghiêm ngặt tính hợp lệ của tệp đính kèm:
  - Đối chiếu **Magic Bytes** thực tế đầu tệp (`\x89PNG\r\n\x1a\n`, `\xff\xd8\xff`, `%PDF-`) khớp với `Content-Type` (`image/jpeg`, `image/png`, `application/pdf`) và chuẩn hóa phần mở rộng cố định (`jpg`, `png`, `pdf`), chặn tuyệt đối tệp giả mạo MIME.
  - Áp dụng dung lượng tối đa động từ chính sách hệ thống (`max_attachment_size_mb` từ `1–20MB`, mặc định `10MB`, có stale-cache dự phòng khi `auth-service` bận, BR-08).
- Tích hợp kho lưu trữ đối tượng tương thích Amazon S3 (MinIO Object Storage) (FR-22).
- Sinh **Presigned URL** có hiệu lực ngắn (15 phút, tôn trọng cấu hình `MINIO_SECURE` HTTP/HTTPS) để tải và xem chứng từ an toàn.

## API Endpoints

- `POST /api/attachments/upload`: Tải lên ảnh hóa đơn / PDF (kiểm tra Magic Bytes & dung lượng động)
- `GET /api/attachments/{id}/url`: Lấy Presigned URL truy cập tệp của chủ sở hữu
- `DELETE /api/attachments/{id}`: Xóa tệp khỏi MinIO và cơ sở dữ liệu
- `GET /api/attachments/internal/{id}`: Endpoint nội bộ truy xuất metadata (phục vụ xác thực quyền sở hữu chứng từ khi gắn giao dịch) và Presigned URL
- `DELETE /api/attachments/internal/{id}`: Endpoint nội bộ dọn tệp chứng từ mồ côi khi xóa hoặc gỡ khỏi giao dịch
- `DELETE /api/attachments/internal/users/{user_id}`: Thu dọn toàn bộ tệp MinIO & metadata khi xóa tài khoản phân tán
- `GET /health`: Kiểm tra trạng thái hoạt động của service
