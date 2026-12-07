# finance-core-service (FINPULSE Financial Core Microservice)

Vi dịch vụ tài chính cốt lõi hợp nhất:
- Quản lý giao dịch thu chi CRUD với kiểm tra số tiền hợp lệ (> 0, BR-04).
- Bộ lọc đa tiêu chí: thời gian, loại thu/chi, danh mục, từ khóa (FR-08).
- Thiết lập hạn mức ngân sách theo danh mục hoặc tổng thể (FR-13).
- **In-DB Budget Recalculation (ACID, BR-05)**: Tự động tính toán lại tỷ lệ chi tiêu % và hạn mức còn lại ngay trong cùng Database Transaction.
- **Real-time Alert Trigger 2 tầng & Đối soát ngưỡng (BR-07)**: Kích hoạt cảnh báo sớm tại mốc người dùng cấu hình (`50/70/80/90%`) và cảnh báo vượt hạn mức cứng tại `100%` (lưu trong bảng `budget_alerts`); tự động xóa mốc cảnh báo cũ nếu giao dịch bị sửa giảm hoặc xóa làm tỷ lệ tiêu dùng lùi xuống dưới ngưỡng.
- Quản lý vòng đời ví tiền đầy đủ: tạo, sửa, lưu trữ (`ARCHIVED`), khôi phục (`restore`), chuyển khoản nội bộ (cho phép sửa/xóa hoàn số dư 2 chiều) và đối soát số dư thực tế (`adjust-balance`).
- Tự động dọn chứng từ mồ côi sang `attachment-service` khi gỡ/thay chứng từ hoặc xóa giao dịch.
- Giao dịch định kỳ tự động (Recurring rules) hỗ trợ tạo, sửa, tạm dừng/kích hoạt lại và thực thi qua Automated Task Worker (FR-09).

## API Endpoints

- `POST /api/finance/transactions`: Tạo giao dịch thu/chi mới (+ cập nhật ví & ngân sách)
- `GET /api/finance/transactions`: Danh sách giao dịch phân trang, bộ lọc đa tiêu chí
- `GET /api/finance/transactions/{id}`: Chi tiết giao dịch
- `PUT /api/finance/transactions/{id}`: Cập nhật giao dịch thu/chi/chuyển khoản (+ hoàn & đối soát ví, ngân sách, chứng từ)
- `DELETE /api/finance/transactions/{id}`: Xóa giao dịch (+ hoàn số dư ví, đối soát ngân sách, dọn chứng từ MinIO)
- `POST /api/finance/transfers`: Chuyển tiền nội bộ nguyên tử giữa 2 ví
- `GET /api/finance/wallets`: Danh sách ví (`?include_archived=true` để lấy cả ví lưu trữ)
- `POST /api/finance/wallets`: Tạo ví mới
- `PUT /api/finance/wallets/{id}`: Cập nhật thông tin ví
- `DELETE /api/finance/wallets/{id}`: Lưu trữ ví (xóa mềm)
- `POST /api/finance/wallets/{id}/restore`: Khôi phục ví đã lưu trữ
- `POST /api/finance/wallets/{id}/adjust-balance`: Đối soát và điều chỉnh số dư thực tế của ví
- `POST /api/finance/budgets`: Thiết lập hạn mức ngân sách (chặn trùng lặp chồng lấn kỳ hạn `409 BUDGET_OVERLAP` và kiểm tra cảnh báo tức thì nếu chi tiêu trong kỳ đã vượt ngưỡng)
- `GET /api/finance/budgets`: Danh sách ngân sách kèm tỷ lệ % tiêu dùng thời gian thực
- `PUT /api/finance/budgets/{id}`: Cập nhật hạn mức ngân sách và đối soát lại cảnh báo
- `DELETE /api/finance/budgets/{id}`: Xóa hạn mức ngân sách
- `POST /api/finance/recurring`: Thiết lập lịch lặp tự động (ngày, tuần, tháng)
- `GET /api/finance/recurring`: Danh sách quy tắc lặp
- `PUT /api/finance/recurring/{id}`: Sửa hoặc tạm dừng/kích hoạt quy tắc lặp
- `DELETE /api/finance/recurring/{id}`: Xóa quy tắc lặp
- `POST /api/finance/internal/recurring/execute-due`: Endpoint nội bộ sinh giao dịch đến hạn an toàn (tự dự phòng về ví hoạt động mặc định nếu ví cũ đã lưu trữ và gửi thông báo hạch toán cho chủ ví)
- `POST /api/finance/internal/users/{user_id}/init-default-wallet`: Khởi tạo ví tiền mặt mặc định khi mở tài khoản
- `GET /api/finance/internal/categories/usage-map`: Thống kê tham chiếu danh mục phục vụ kiểm tra ràng buộc xóa danh mục
- `GET /api/finance/internal/users/logged-today`: Danh sách người dùng đã ghi giao dịch trong ngày phục vụ nhắc nhở thông minh
- `GET /api/finance/internal/user-transactions`: Endpoint nội bộ cho analytics-service
- `GET /health`: Kiểm tra trạng thái hoạt động của service
