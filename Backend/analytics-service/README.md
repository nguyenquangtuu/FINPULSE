# analytics-service (FINPULSE Analytics & Financial Reporting Microservice)

Vi dịch vụ không trạng thái (Stateless) chuyên phân tích dữ liệu tài chính và kết xuất báo cáo:
- Tổng hợp dòng tiền ròng bằng số học **`Decimal` chính xác** (không sai số dấu phẩy động): tổng thu, tổng chi, thặng dư/thâm hụt tài chính (FR-17).
- Loại trừ hoàn toàn các giao dịch đối soát số dư ví (`[Điều chỉnh số dư]`) và chuyển khoản nội bộ (`TRANSFER`) khỏi tổng Thu/Chi và biểu đồ cơ cấu chi tiêu để số liệu báo cáo khớp với thực tế tiêu dùng và ngân sách.
- Đọc dữ liệu phân trang nhiều đợt (`page` / `limit=5000`) từ `finance-core-service`, đảm bảo không bị cắt cụt dữ liệu đối với tài khoản lâu năm có hàng chục nghìn giao dịch.
- Cung cấp dữ liệu biểu đồ tròn cơ cấu danh mục (đồng bộ tên/màu cá nhân hóa) và biểu đồ biến động theo thời gian (FR-18), kèm Insights tài chính (FR-19).
- **Kết xuất báo cáo tài chính đa định dạng an toàn (FR-20)**:
  - `CSV` (`UTF-8 BOM`) & `XLSX`: Tích hợp bộ lọc trung hòa ký tự công thức (`=`, `+`, `-`, `@`, `\t`, `\r`) chống tấn công **CSV / Spreadsheet Formula Injection**.
  - `PDF` (ReportLab): Escape ký tự XML đặc biệt, hiển thị tối đa 500 giao dịch/lần xuất kèm thông báo rõ ràng nếu vượt ngưỡng.

## API Endpoints

- `GET /api/analytics/overview`: Tổng hợp dòng tiền, xu hướng, cơ cấu chi tiêu và điểm nổi bật
- `GET /api/analytics/cashflow`: Dòng tiền ròng tổng quan
- `GET /api/analytics/breakdown`: Cơ cấu chi tiêu theo danh mục cá nhân hóa
- `GET /api/analytics/trends`: Biến động thu chi theo ngày/chu kỳ
- `GET /api/analytics/insights`: Thống kê điểm đột biến và thói quen chi tiêu
- `GET /api/analytics/export`: Xuất bảng kê ra tệp (`?format=csv|xlsx|pdf`)
- `GET /health`: Kiểm tra trạng thái hoạt động của service
