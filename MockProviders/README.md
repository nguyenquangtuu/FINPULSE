# MockProviders — Hệ thống Nhà cung cấp bên thứ 3 giả lập (Độc lập với Backend FINPULSE)

Thư mục này đóng vai trò là **4 máy chủ bên ngoài của 4 đối tác khác nhau**, mỗi bên sử dụng **1 giao thức xác thực & định dạng dữ liệu riêng** và lưu trữ bằng **file JSON nguyên tử (`AtomicJsonStore`)**:

| Cổng | Nhà cung cấp ảo | Giao thức bảo mật & Payload | Tài khoản / Khóa đối tác mẫu | Mã tra cứu mẫu có sẵn |
| :--- | :--- | :--- | :--- | :--- |
| `:9101` | **Điện lực EVN** (`evn_service`) | `X-EVN-Agency`, `X-EVN-Timestamp`, `X-EVN-Signature` (`HMAC-SHA256(secret, "agency\|ts\|path")`) | `agency_code`: `EVN_FINPULSE`<br>`api_secret`: `evn_hmac_secret_2026` | `PE010029384`, `PE010088888` |
| `:9102` | **Cấp nước SAWACO** (`sawaco_service`) | Header `X-Water-Api-Key` + trả **XML** (`<WaterLookupResponse>`) hoặc `?format=json` | `api_token`: `sawaco_static_token_2026` | `13092837461`, `13099998888` |
| `:9103` | **Internet FPT / ISP** (`fpt_service`) | **OAuth2 Client Credentials**: `POST /oauth/token` -> `Authorization: Bearer <token>` | `client_id`: `fpt_finpulse_client`<br>`client_secret`: `fpt_oauth_secret_2026` | `SGN829104`, `HN552019` |
| `:9104` | **OpenBank & Ví Ảo** (`bank_ewallet_service`) | `POST /api/v2/accounts/verify-link` (`X-Partner-Key`) -> cấp `X-Account-Token` để đọc sao kê | `partner_key`: `openbank_partner_secret_2026` | `MB:0987654321`, `VCB:0071001234567`, `ACB:16888999`, `MOMO:0901234567`, `ZALOPAY:0912345678` |
