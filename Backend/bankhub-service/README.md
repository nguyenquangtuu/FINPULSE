# FINPULSE BankHub Service (`bankhub-service`)

Microservice tích hợp **SePay Bank Hub** giúp người dùng liên kết tài khoản ngân hàng qua Hosted Link và tự động đồng bộ biến động số dư / giao dịch vào `finance-core-service`, song song với phương pháp ví ngân hàng thủ công truyền thống.

## Chế độ vận hành
- **Sandbox Simulator (`SEPAY_MOCK_MODE=true` hoặc chưa điền `SEPAY_CLIENT_ID`)**: Cung cấp giao diện Hosted Link giả lập ngay trên local và nút giả lập biến động số dư để test toàn bộ luồng đầu-cuối mà không cần key thật.
- **SePay Bank Hub Sandbox / Production (`SEPAY_MOCK_MODE=false` + cấu hình `SEPAY_CLIENT_ID`, `SEPAY_CLIENT_SECRET`)**: Kết nối trực tiếp tới `https://bankhub-api-sandbox.sepay.vn/v1` hoặc `https://bankhub-api.sepay.vn/v1`.
