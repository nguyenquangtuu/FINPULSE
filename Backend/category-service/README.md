# category-service (FINPULSE Category Management Microservice)

Vi dịch vụ phân cấp và quản trị danh mục thu chi:
- Quản lý danh mục mặc định hệ thống chuẩn hóa (Admin) và danh mục cá nhân (User) (FR-10, FR-11).
- Hỗ trợ mô hình phân tầng Cha - Con (Parent - Child).
- Toàn vẹn dữ liệu: Áp dụng cơ chế lưu trữ ẩn Soft Delete (`is_archived = TRUE`) thay vì xóa cứng (BR-06).

## API Endpoints

- `GET /api/categories`: Danh sách danh mục người dùng (cấu trúc Tree hoặc Flat, hợp nhất override cá nhân)
- `GET /api/categories/admin/system`: Cây danh mục mặc định toàn hệ thống kèm số lượng tham chiếu `usage_count` dành cho `ADMIN`
- `DELETE /api/categories/admin/{id}/permanent`: Xóa vĩnh viễn danh mục mặc định khi chưa phát sinh bất kỳ tham chiếu nào (`usage_count == 0`, không có danh mục con); chặn xóa cứng (`409`) nếu đã có dữ liệu tài chính (`ADMIN`)
- `GET /api/categories/{id}`: Chi tiết danh mục
- `POST /api/categories`: Tạo danh mục mới (hỗ trợ `is_system=true` cho `ADMIN`)
- `PUT /api/categories/{id}`: Cập nhật tên, icon, màu sắc, danh mục cha
- `DELETE /api/categories/{id}`: Lưu trữ ẩn danh mục (Soft Delete)
- `POST /api/categories/{id}/restore`: Khôi phục danh mục đã ẩn
- `GET /api/categories/internal/for-user/{user_id}`: Endpoint nội bộ trả danh mục đã hợp nhất tùy biến cá nhân cho `analytics-service`
- `GET /api/categories/internal/stats`: Endpoint nội bộ thống kê danh mục hệ thống
- `GET /api/categories/internal/{id}`: Endpoint nội bộ cho các vi dịch vụ khác tra cứu thông tin danh mục
- `GET /health`: Kiểm tra trạng thái hoạt động của service
