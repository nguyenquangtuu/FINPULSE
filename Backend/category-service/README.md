# category-service (FINPULSE Category Management Microservice)

Vi dịch vụ phân cấp và quản trị danh mục thu chi (`category_db`, tài khoản MySQL cô lập `category_svc`):
- Quản lý danh mục mặc định hệ thống chuẩn hóa (`ADMIN`, `user_id IS NULL`) và danh mục riêng tư của từng người dùng (`USER`, cô lập nghiêm ngặt theo chủ sở hữu) (FR-10, FR-11).
- Hỗ trợ mô hình phân tầng Cha - Con (Parent - Child) kèm kiểm tra toàn vẹn đồ thị: chặn tự làm cha chính mình, chặn chu trình vòng (`A → B → A`, mã lỗi `400 CATEGORY_CYCLE`), giới hạn độ sâu tối đa **2 cấp** (`400 MAX_DEPTH_EXCEEDED`) và bắt buộc cùng loại `INCOME`/`EXPENSE`.
- Toàn vẹn dữ liệu: Áp dụng cơ chế lưu trữ ẩn Soft Delete (`is_archived = TRUE`, tự động cascade ẩn các danh mục con trực thuộc khi ẩn danh mục cha) để bảo toàn hiển thị cho mọi giao dịch lịch sử (BR-06); chỉ cho phép xóa vĩnh viễn danh mục hệ thống khi `usage_count == 0` và không có danh mục con.
- Ghi nhật ký kiểm toán quản trị sang `auth-service` có cơ chế retry tự động.

## API Endpoints

- `GET /api/categories`: Danh sách danh mục người dùng (cấu trúc Tree hoặc Flat, hỗ trợ `?include_archived=true`, hợp nhất override cá nhân)
- `GET /api/categories/admin/system`: Cây danh mục mặc định toàn hệ thống kèm số lượng tham chiếu `usage_count` dành cho `ADMIN`
- `DELETE /api/categories/admin/{id}/permanent`: Xóa vĩnh viễn danh mục mặc định khi chưa phát sinh bất kỳ tham chiếu nào (`usage_count == 0`); chặn xóa cứng (`409`) nếu đã có dữ liệu tài chính (`ADMIN`)
- `GET /api/categories/{id}`: Chi tiết danh mục (cô lập quyền sở hữu)
- `POST /api/categories`: Tạo danh mục mới (hỗ trợ `is_system=true` cho `ADMIN`)
- `PUT /api/categories/{id}`: Cập nhật tên, icon, màu sắc, danh mục cha (có kiểm tra chống chu trình & giới hạn 2 cấp)
- `DELETE /api/categories/{id}`: Lưu trữ ẩn danh mục (Soft Delete + cascade danh mục con)
- `POST /api/categories/{id}/restore`: Khôi phục danh mục đã ẩn
- `GET /api/categories/internal/for-user/{user_id}`: Endpoint nội bộ trả danh mục đã hợp nhất tùy biến cá nhân cho `analytics-service`
- `GET /api/categories/internal/stats`: Endpoint nội bộ thống kê danh mục hệ thống
- `GET /api/categories/internal/{id}`: Endpoint nội bộ cho các vi dịch vụ khác tra cứu và xác thực danh mục
- `DELETE /api/categories/internal/users/{user_id}`: Thu dọn danh mục cá nhân & override khi xóa tài khoản phân tán
- `GET /health`: Kiểm tra trạng thái hoạt động của service
