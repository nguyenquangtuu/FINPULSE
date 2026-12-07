# finance-core-service (FINPULSE Financial Core Microservice)

Vi dịch vụ tài chính cốt lõi hợp nhất (`finance_db`, tài khoản MySQL cô lập `finance_svc`):
- Quản lý giao dịch thu/chi/chuyển khoản CRUD với kiểm tra nghiêm ngặt:
  - Số tiền hợp lệ (`> 0`, BR-04), ví nguồn/đích bắt buộc tồn tại, thuộc đúng chủ sở hữu và đang `ACTIVE` (`404 WALLET_NOT_FOUND` nếu ví lạ hoặc đã lưu trữ).
  - Không cho phép chi tiêu, chuyển khoản hoặc xóa/sửa giao dịch Thu khiến số dư ví bị âm (`400 INSUFFICIENT_BALANCE`).
  - Hỗ trợ header **`Idempotency-Key`** (lưu tại `transactions.idempotency_key` với khóa duy nhất `(user_id, idempotency_key)`) giúp chống tạo trùng giao dịch/chuyển khoản khi mạng chập chờn hoặc người dùng bấm đúp.
  - Xác thực toàn vẹn tham chiếu logic liên dịch vụ cho `category_id` (đúng chủ sở hữu, đang hoạt động, khớp chặt loại `INCOME`/`EXPENSE` kể cả khi cập nhật một phần) và `attachment_id` (đúng chủ sở hữu, tự liên kết `transaction_id`).
  - Chuyển đổi giao dịch từ `TRANSFER` sang `INCOME`/`EXPENSE` tự động xóa sạch `to_wallet_id` cũ.
- Bộ lọc đa tiêu chí: thời gian, loại thu/chi/chuyển khoản, ví, danh mục, từ khóa (FR-08).
- Thiết lập hạn mức ngân sách theo danh mục hoặc tổng thể (FR-13, validate `end_date >= start_date`):
  - **In-DB Budget Recalculation (ACID, BR-05)**: Tính toán lại tỷ lệ chi tiêu % (gộp danh mục con vào cha kèm stale-cache dự phòng; loại trừ bút toán đối soát `[Điều chỉnh số dư]`) ngay trong cùng Database Transaction.
  - **Real-time Alert Trigger 3 mốc & Đối soát ngưỡng (UC-07, BR-07)**: Kích hoạt cảnh báo tại **ngưỡng sớm người dùng đặt** (mặc định `80%`), mốc **`90%`** và trần **`100%`** cho các ngân sách đang trong kỳ hiệu lực; tự động mở lại mốc cảnh báo nếu giao dịch bị sửa giảm hoặc xóa.
- Quản lý vòng đời ví tiền đầy đủ: tạo (`initial_balance >= 0`, lưu `account_number` chuẩn hóa 4–25 chữ số), sửa, lưu trữ (`ARCHIVED`), khôi phục (`restore`), chuyển khoản nội bộ (khóa dòng thứ tự `wallet_id ASC` chống Deadlock) và đối soát số dư thực tế (`adjust-balance`).
- Giao dịch định kỳ tự động (`DAILY`, `WEEKLY`, `MONTHLY`): lưu cột `anchor_day` giữ đúng ngày cuối tháng (29/30/31 không bị trôi về 28 sau tháng 2), hỗ trợ **sinh bù tối đa 12 chu kỳ bị lỡ** (giữ nguyên kỳ đến hạn chưa thanh toán & gửi cảnh báo nếu ví không đủ số dư), thực thi an toàn qua `SELECT ... FOR UPDATE SKIP LOCKED` (FR-09).

## API Endpoints

- `POST /api/finance/transactions`: Tạo giao dịch thu/chi/chuyển khoản mới (hỗ trợ `Idempotency-Key`, kiểm tra số dư, cập nhật ví & ngân sách)
- `GET /api/finance/transactions`: Danh sách giao dịch phân trang, bộ lọc đa tiêu chí
- `GET /api/finance/transactions/{id}`: Chi tiết giao dịch
- `PUT /api/finance/transactions/{id}`: Cập nhật giao dịch (+ hoàn & đối soát ví, ngân sách, chứng từ)
- `DELETE /api/finance/transactions/{id}`: Xóa giao dịch (+ kiểm tra chống âm ví khi hoàn, đối soát ngân sách, dọn chứng từ MinIO)
- `POST /api/finance/transfers`: Chuyển tiền nội bộ nguyên tử giữa 2 ví hoạt động khác nhau (hỗ trợ `Idempotency-Key`)
- `GET /api/finance/wallets`: Danh sách ví (`?include_archived=true` để lấy cả ví lưu trữ)
- `GET /api/finance/wallets/{id}`: Chi tiết một ví
- `POST /api/finance/wallets`: Tạo ví mới
- `PUT /api/finance/wallets/{id}`: Cập nhật thông tin ví
- `DELETE /api/finance/wallets/{id}`: Lưu trữ ví (xóa mềm)
- `POST /api/finance/wallets/{id}/restore`: Khôi phục ví đã lưu trữ
- `POST /api/finance/wallets/{id}/adjust-balance`: Đối soát và điều chỉnh số dư thực tế của ví
- `POST /api/finance/budgets`: Thiết lập hạn mức ngân sách (chặn trùng lặp chồng lấn kỳ hạn `409 BUDGET_OVERLAP`)
- `GET /api/finance/budgets`: Danh sách ngân sách kèm tỷ lệ % tiêu dùng thời gian thực
- `PUT /api/finance/budgets/{id}`: Cập nhật hạn mức ngân sách và đối soát lại cảnh báo
- `DELETE /api/finance/budgets/{id}`: Xóa hạn mức ngân sách
- `POST /api/finance/recurring`: Thiết lập lịch lặp tự động (`DAILY`, `WEEKLY`, `MONTHLY`)
- `GET /api/finance/recurring`: Danh sách quy tắc lặp
- `PUT /api/finance/recurring/{id}`: Sửa hoặc tạm dừng/kích hoạt quy tắc lặp
- `DELETE /api/finance/recurring/{id}`: Xóa quy tắc lặp
- `POST /api/finance/recurring/execute-due` & `POST /api/finance/internal/recurring/execute-due`: Sinh giao dịch định kỳ đến hạn an toàn (sinh bù chu kỳ lỡ, tự dự phòng về ví hoạt động mặc định nếu ví cũ đã lưu trữ)
- `POST /api/finance/internal/users/{user_id}/init-default-wallet`: Khởi tạo ví tiền mặt mặc định khi mở tài khoản
- `GET /api/finance/internal/stats`: Thống kê mức độ sử dụng ẩn danh cho trang tổng quan Admin
- `GET /api/finance/internal/categories/usage-map`: Thống kê tham chiếu danh mục phục vụ kiểm tra ràng buộc xóa danh mục
- `GET /api/finance/internal/users/logged-today`: Danh sách người dùng đã ghi giao dịch trong ngày phục vụ nhắc nhở thông minh
- `GET /api/finance/internal/user-transactions`: Endpoint nội bộ có phân trang (`page`, `limit`) cho `analytics-service`
- `DELETE /api/finance/internal/users/{user_id}`: Thu dọn toàn bộ dữ liệu tài chính khi xóa tài khoản phân tán
- `GET /health`: Kiểm tra trạng thái hoạt động của service
