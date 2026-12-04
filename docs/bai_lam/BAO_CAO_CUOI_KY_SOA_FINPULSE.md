# BÁO CÁO ĐỒ ÁN CUỐI KỲ
## MÔN HỌC: KIẾN TRÚC HƯỚNG DỊCH VỤ (504070) – HK1/2026–2027
### TRƯỜNG ĐẠI HỌC TÔN ĐỨC THẮNG – KHOA CÔNG NGHỆ THÔNG TIN

---

> **Đề tài:** **FINPULSE** – Nền tảng Quản lý Thu Chi Cá nhân Thông minh & Hỗ trợ Lập Ngân sách  
> **Kiến trúc:** Microservices Architecture (Database-per-Service + API Gateway + Observability)  
> **Sinh viên thực hiện:** *(Điền Họ tên & MSSV các thành viên nhóm)*  
> **Mã nhóm BC:** *(Điền Mã nhóm)*  

---

## MỤC LỤC
1. [Chương 1: Tổng quan đề tài & Phân tích yêu cầu](#chương-1-tổng-quan-đề-tài--phân-tích-yêu-cầu)
2. [Chương 2: Kiến trúc Microservices & Giao tiếp dịch vụ](#chương-2-kiến-trúc-microservices--giao-tiếp-dịch-vụ)
3. [Chương 3: Thiết kế Cơ sở dữ liệu (Database-per-Service)](#chương-3-thiết-kế-cơ-sở-dữ-liệu-database-per-service)
4. [Chương 4: Thiết kế REST API & Bảo mật hệ thống](#chương-4-thiết-kế-rest-api--bảo-mật-hệ-thống)
5. [Chương 5: Đóng gói, Triển khai & Truy cập từ Internet](#chương-5-đóng-gói-triển-khai--truy-cập-từ-internet)
6. [Chương 6: Giám sát hệ thống (Prometheus & Grafana)](#chương-6-giám-sát-hệ-thống-prometheus--grafana)
7. [Chương 7: Kiểm thử hệ thống & Hướng dẫn Demo](#chương-7-kiểm-thử-hệ-thống--hướng-dẫn-demo)

---

## Chương 1: Tổng quan đề tài & Phân tích yêu cầu

### 1.1. Mục tiêu hệ thống
**FINPULSE** là nền tảng quản lý tài chính cá nhân cho phép người dùng ghi nhận giao dịch thu/chi, quản lý nhiều ví/tài khoản, tổ chức danh mục phân cấp, thiết lập hạn mức ngân sách kèm cảnh báo tự động theo ngưỡng (`80%`, `90%`, `100%`), lưu trữ hóa đơn chứng từ trên Object Storage (MinIO S3), lập lịch giao dịch định kỳ, xem phân tích dòng tiền và xuất báo cáo (`PDF`, `XLSX`, `CSV`).

### 1.2. Yêu cầu chức năng (Functional Requirements)
- **FR-01 – Xác thực không mật khẩu (Passwordless Auth):** Đăng ký và đăng nhập bằng Email OTP 6 chữ số, cấp phát JWT Access Token (60 phút) và Refresh Token (7 ngày), hỗ trợ đăng xuất và thu hồi phiên.
- **FR-02 – Quản lý Ví & Giao dịch Thu/Chi:** Tạo/sửa/xóa ví (tiền mặt, ngân hàng, ví điện tử), ghi nhận giao dịch thu, chi, chuyển khoản giữa các ví; tự động cập nhật số dư nhất quán.
- **FR-03 – Quản lý Danh mục phân cấp:** Cung cấp danh mục hệ thống mặc định và cho phép người dùng tạo danh mục cá nhân theo cấu trúc Cha–Con, hỗ trợ Soft Delete để không làm hỏng lịch sử giao dịch.
- **FR-04 – Quản lý Ngân sách & Cảnh báo ngưỡng:** Thiết lập hạn mức chi tiêu theo tháng và danh mục; tự động tính toán tỷ lệ sử dụng và kích hoạt cảnh báo realtime + Email khi vượt ngưỡng `80%`, `90%`, `100%`.
- **FR-05 – Giao dịch định kỳ (Recurring Transactions):** Thiết lập quy tắc lặp (hàng ngày/tuần/tháng/năm); tiến trình `cron-worker` tự động quét và sinh giao dịch khi đến hạn.
- **FR-06 – Lưu trữ hóa đơn chứng từ:** Upload ảnh/PDF hóa đơn gắn với giao dịch lên MinIO S3 thông qua cơ chế Presigned URL an toàn.
- **FR-07 – Thống kê & Xuất báo cáo:** Tổng hợp dòng tiền theo thời gian, cơ cấu chi tiêu theo danh mục, so sánh biến động và xuất file `PDF`, `XLSX`, `CSV`.
- **FR-08 – Trung tâm thông báo (Notification Center):** Đẩy thông báo thời gian thực qua WebSocket/SSE, lưu lịch sử đã đọc/chưa đọc và gửi Email SMTP.

### 1.3. Yêu cầu phi chức năng (Non-Functional Requirements)
- **Tính độc lập dịch vụ (Loose Coupling):** Mỗi microservice có codebase, Dockerfile và cơ sở dữ liệu riêng (Database-per-Service).
- **Bảo mật:** Mọi request từ bên ngoài đi qua `api-gateway`; chặn tuyệt đối các endpoint `/internal/*` từ Internet; giao tiếp nội bộ xác thực bằng `X-Internal-Service-Key`.
- **Khả năng quan sát (Observability):** Toàn bộ 7 FastAPI services xuất metrics chuẩn Prometheus (`/metrics`) và hiển thị tập trung trên Grafana Dashboard.
- **Khả năng triển khai:** Đóng gói hoàn toàn bằng Docker & Docker Compose, hỗ trợ truy cập từ Internet qua Cloudflare Tunnel (`finpulse-tunnel`) hoặc `ngrok`.

### 1.4. Biểu đồ Use Case tổng quát

```mermaid
flowchart LR
    User(["Người dùng"])
    Cron(["Cron Worker"])

    subgraph FINPULSE["Hệ thống FINPULSE"]
        UC1["Đăng ký / Đăng nhập Email OTP"]
        UC2["Quản lý Ví & Giao dịch Thu/Chi"]
        UC3["Quản lý Danh mục Cha - Con"]
        UC4["Thiết lập Ngân sách & Cảnh báo 80/90/100%"]
        UC5["Đính kèm hóa đơn chứng từ (MinIO S3)"]
        UC6["Thống kê dòng tiền & Xuất PDF/XLSX/CSV"]
        UC7["Nhận thông báo Realtime (WS/SSE) & Email"]
        UC8["Sinh giao dịch định kỳ tự động"]
    end

    User --> UC1
    User --> UC2
    User --> UC3
    User --> UC4
    User --> UC5
    User --> UC6
    User --> UC7
    Cron --> UC8
    UC8 -.->|include| UC2
    UC4 -.->|extend| UC7
```

---

## Chương 2: Kiến trúc Microservices & Giao tiếp dịch vụ

### 2.1. Sơ đồ Kiến trúc tổng thể

```mermaid
flowchart TB
    Internet["Người dùng (Internet)"] --> Tunnel["Cloudflare Tunnel / ngrok"]
    Tunnel --> FE["Frontend (React + Vite + Nginx :3000)"]
    FE -->|REST / WebSocket| GW["API Gateway (:8000)\nJWT Auth + Routing + CORS + Block /internal"]

    GW --> AUTH["auth-service (:8001)"]
    GW --> FIN["finance-core-service (:8002)"]
    GW --> CAT["category-service (:8003)"]
    GW --> ANA["analytics-service (:8004)"]
    GW --> ATT["attachment-service (:8005)"]
    GW --> NOTI["notification-service (:8007)"]

    CRON["cron-worker (APScheduler)"] -->|X-Internal-Service-Key| FIN
    CRON -->|X-Internal-Service-Key| NOTI
    FIN -->|X-Internal-Service-Key| CAT
    FIN -->|X-Internal-Service-Key| NOTI
    ANA -->|X-Internal-Service-Key| FIN
    ANA -->|X-Internal-Service-Key| CAT

    AUTH --> DB1[("auth_db")]
    FIN --> DB2[("finance_db")]
    CAT --> DB3[("category_db")]
    ATT --> DB4[("attachment_db")]
    NOTI --> DB5[("notification_db")]

    ATT --> MINIO[("MinIO S3 (:9000)")]
    AUTH --> SMTP["Mailpit SMTP (:1025)"]
    NOTI --> SMTP

    PROM["Prometheus (:9090)"] -.->|/metrics| GW
    PROM -.->|/metrics| AUTH
    PROM -.->|/metrics| FIN
    PROM -.->|/metrics| CAT
    PROM -.->|/metrics| ANA
    PROM -.->|/metrics| ATT
    PROM -.->|/metrics| NOTI
    GRAF["Grafana Dashboard (:3001)"] --> PROM
```

### 2.2. Phân định trách nhiệm các Service

| Service | Port | Cơ sở dữ liệu | Trách nhiệm chính |
| :--- | :---: | :--- | :--- |
| `api-gateway` | `8000` | Stateless | Cổng truy cập duy nhất, xác thực JWT, inject `X-User-Id` & `X-Internal-Service-Key`, chặn `/internal/*`, proxy REST & WebSocket. |
| `auth-service` | `8001` | `auth_db` | Đăng ký/đăng nhập OTP qua email, cấp Access/Refresh JWT, quản lý phiên & profile người dùng. |
| `finance-core-service` | `8002` | `finance_db` | Quản lý ví, giao dịch thu/chi/chuyển khoản, ngân sách, tính toán ngưỡng cảnh báo 80/90/100%, quy tắc định kỳ. |
| `category-service` | `8003` | `category_db` | Quản lý danh mục chuẩn/cá nhân phân cấp Cha–Con, cơ chế Soft Delete. |
| `analytics-service` | `8004` | Stateless | Tổng hợp dữ liệu từ `finance-core-service` và `category-service`, phân tích dòng tiền, xuất báo cáo PDF/XLSX/CSV. |
| `attachment-service` | `8005` | `attachment_db` | Lưu metadata chứng từ, tích hợp MinIO S3 sinh Presigned URL upload/download an toàn. |
| `notification-service` | `8007` | `notification_db` | Thông báo realtime (WebSocket/SSE), lưu lịch sử thông báo, gửi Email SMTP qua Mailpit. |
| `cron-worker` | Daemon | Stateless | Tiến trình chạy ngầm quét và kích hoạt giao dịch định kỳ, nhắc nhở tự động. |

### 2.3. Biểu đồ tuần tự (Sequence Diagrams)

#### Luồng 1: Đăng nhập không mật khẩu bằng Email OTP
```mermaid
sequenceDiagram
    actor User
    participant FE as Frontend
    participant GW as API Gateway
    participant AUTH as auth-service
    participant DB as auth_db
    participant SMTP as Mailpit SMTP

    User->>FE: Nhập Email đăng nhập
    FE->>GW: POST /api/auth/login-request
    GW->>AUTH: Forward request
    AUTH->>DB: Lưu mã OTP (hết hạn 5 phút)
    AUTH->>SMTP: Gửi email chứa mã OTP 6 số
    AUTH-->>FE: 200 OK (OTP đã gửi)
    User->>FE: Nhập mã OTP
    FE->>GW: POST /api/auth/verify-otp
    GW->>AUTH: Forward request
    AUTH->>DB: Kiểm tra & đánh dấu OTP đã dùng
    AUTH-->>FE: 200 OK (access_token + refresh_token)
```

#### Luồng 2: Tạo giao dịch chi tiêu & Kích hoạt cảnh báo Ngân sách
```mermaid
sequenceDiagram
    actor User
    participant GW as API Gateway
    participant FIN as finance-core-service
    participant CAT as category-service
    participant NOTI as notification-service

    User->>GW: POST /api/finance/transactions (Bearer JWT)
    GW->>GW: Xác thực JWT -> giải mã user_id
    GW->>FIN: Forward + X-User-Id + X-Internal-Service-Key
    FIN->>CAT: GET /internal/categories/{id} (xác thực danh mục)
    CAT-->>FIN: 200 OK (Category info)
    FIN->>FIN: Lưu giao dịch, cập nhật số dư ví, kiểm tra ngưỡng ngân sách (>=80%)
    FIN->>NOTI: POST /internal/notifications/send (Cảnh báo ngân sách)
    NOTI-->>User: Đẩy thông báo Realtime (WebSocket) + Gửi Email
    FIN-->>GW: 201 Created (Transaction)
    GW-->>User: 201 Created
```

---

## Chương 3: Thiết kế Cơ sở dữ liệu (Database-per-Service)

Hệ thống sử dụng **MySQL 8.0** (cổng `8552`, bộ mã `utf8mb4_unicode_ci`) với **5 database logic độc lập** (`auth_db`, `finance_db`, `category_db`, `attachment_db`, `notification_db`). Các service không JOIN trực tiếp qua database của nhau mà giao tiếp thông qua REST API nội bộ.

```mermaid
erDiagram
    %% 1. auth_db
    users {
        varchar user_id PK
        varchar email UK
        varchar full_name
        enum role
        enum status
        varchar currency
        datetime created_at
    }
    email_otps {
        varchar otp_id PK
        varchar email
        varchar otp_code
        varchar purpose
        datetime expires_at
        boolean is_used
    }
    sessions {
        varchar session_id PK
        varchar user_id FK
        char refresh_token_hash UK
        varchar device_info
        varchar status
        datetime expires_at
    }
    users ||--o{ sessions : owns

    %% 2. category_db
    categories {
        varchar category_id PK
        varchar user_id
        varchar parent_id FK
        varchar name
        enum type
        boolean is_archived
    }
    user_category_overrides {
        varchar override_id PK
        varchar user_id
        varchar category_id FK
        varchar custom_name
        boolean is_archived
    }
    categories ||--o{ categories : parent_of
    categories ||--o{ user_category_overrides : overridden_by

    %% 3. finance_db
    wallets {
        varchar wallet_id PK
        varchar user_id
        varchar name
        varchar type
        decimal balance
        varchar currency
    }
    transactions {
        varchar transaction_id PK
        varchar user_id
        varchar wallet_id FK
        varchar category_id
        decimal amount
        enum type
        datetime transaction_date
        text note
    }
    budgets {
        varchar budget_id PK
        varchar user_id
        varchar category_id
        decimal amount_limit
        varchar period
        date start_date
        date end_date
    }
    budget_alerts {
        varchar budget_id PK,FK
        tinyint threshold_percent PK
        timestamp triggered_at
    }
    recurring_rules {
        varchar recurring_id PK
        varchar user_id
        varchar wallet_id FK
        varchar category_id
        decimal amount
        varchar frequency
        date next_run_date
    }
    wallets ||--o{ transactions : contains
    wallets ||--o{ recurring_rules : uses
    budgets ||--o{ budget_alerts : triggers

    %% 4. attachment_db
    attachments {
        varchar attachment_id PK
        varchar user_id
        varchar transaction_id
        varchar storage_key
        varchar file_name
        bigint file_size
    }

    %% 5. notification_db
    notifications {
        varchar notification_id PK
        varchar user_id
        varchar type
        varchar title
        text content
        boolean is_read
        datetime created_at
    }
    notification_preferences {
        varchar user_id PK
        boolean email_enabled
        boolean push_enabled
        boolean daily_reminder_enabled
        varchar reminder_time
    }
```

---

## Chương 4: Thiết kế REST API & Bảo mật hệ thống

### 4.1. Danh sách nhóm REST API chính (qua API Gateway `:8000`)

| Nhóm API | Prefix | Service xử lý | Xác thực |
| :--- | :--- | :--- | :--- |
| Xác thực & Phiên | `/api/auth/*` | `auth-service` | Public (OTP/Login) / JWT (Me, Logout) |
| Ví, Giao dịch, Ngân sách, Định kỳ | `/api/finance/*` | `finance-core-service` | Bearer JWT |
| Danh mục thu/chi | `/api/categories/*` | `category-service` | Bearer JWT |
| Thống kê & Xuất báo cáo | `/api/analytics/*` | `analytics-service` | Bearer JWT |
| Đính kèm hóa đơn (MinIO) | `/api/attachments/*` | `attachment-service` | Bearer JWT |
| Thông báo & WebSocket | `/api/notifications/*`, `/ws/*` | `notification-service` | Bearer JWT |
| Giám sát Metrics | `/metrics`, `/health` | Tất cả 7 FastAPI services | Nội bộ / Prometheus |

### 4.2. Cơ chế bảo mật nhiều lớp
1. **Xác thực tại biên (Edge Authentication):** `api-gateway` kiểm tra chữ ký `HS256` của JWT Access Token trước khi chuyển tiếp request, sau đó gắn header `X-User-Id` cho downstream service.
2. **Bảo vệ giao tiếp nội bộ:** Mọi request từ bên ngoài chứa `/internal/` đều bị `api-gateway` từ chối với mã `403 Forbidden`. Các microservice chỉ chấp nhận internal call có header `X-Internal-Service-Key` hợp lệ.
3. **Lưu trữ tệp an toàn:** `attachment-service` không phơi bày trực tiếp bucket MinIO mà sinh **Presigned URL** có thời hạn ngắn.

---

## Chương 5: Đóng gói, Triển khai & Truy cập từ Internet

### 5.1. Đóng gói bằng Docker & Docker Compose
Toàn bộ hệ thống gồm **15 container** (6 microservices nghiệp vụ, 1 API Gateway, 1 Cron Worker, 1 Frontend Nginx, MySQL 8.0, MinIO, Mailpit, Prometheus, Grafana, Cloudflare Tunnel) được đóng gói trong `Backend/docker-compose.yml` và kết nối chung trên mạng ảo `finpulse-net`.

### 5.2. Hướng dẫn khởi chạy nhanh
```bash
cd Backend
docker compose up -d --build
```

### 5.3. Truy cập hệ thống từ Internet
- **Cách 1 – Cloudflare Tunnel (Tích hợp sẵn trong Docker Compose):**
  Container `finpulse-tunnel` (`cloudflare/cloudflared:latest`) tự động khởi tạo đường hầm HTTPS công khai tới `http://frontend:3000` mà không cần đăng ký tài khoản. Lấy đường dẫn công khai bằng lệnh:
  ```powershell
  docker logs finpulse-tunnel 2>&1 | Select-String "trycloudflare.com"
  ```
- **Cách 2 – Sử dụng ngrok:**
  ```bash
  ngrok http 3000
  ```

---

## Chương 6: Giám sát hệ thống (Prometheus & Grafana)

### 6.1. Kiến trúc thu thập Metrics
- Toàn bộ 7 FastAPI services (`api-gateway`, `auth-service`, `finance-core-service`, `category-service`, `analytics-service`, `attachment-service`, `notification-service`) tích hợp thư viện `prometheus-fastapi-instrumentator==7.0.0`, tự động xuất các chỉ số HTTP & tài nguyên tiến trình tại `/metrics`.
- **Prometheus (`http://localhost:9090`):** Cấu hình tại `Backend/monitoring/prometheus.yml`, thu thập dữ liệu định kỳ `15s/lần`. Kiểm tra tại **Status → Targets**: toàn bộ **8/8 targets** (7 microservices + prometheus) đều đạt trạng thái `UP`.

### 6.2. Grafana Dashboard (`http://localhost:3001`)
- Tài khoản mặc định: `admin` / `admin`.
- Tự động nạp sẵn Datasource Prometheus (`Backend/monitoring/grafana/provisioning/datasources/datasource.yml`) và Dashboard **FINPULSE Microservices Overview** (`Backend/monitoring/grafana/dashboards/finpulse-overview.json`) gồm 5 biểu đồ trực quan:
  1. **Microservices Health Status (UP / DOWN):** Theo dõi trạng thái sống/chết của từng service theo thời gian thực (`up`).
  2. **HTTP Request Rate (req/s) by Service:** Lưu lượng truy cập theo giây trên từng service.
  3. **HTTP P95 Latency (seconds) by Service:** Độ trễ phân vị thứ 95 phát hiện nghẽn cổ chai.
  4. **HTTP 4xx / 5xx Error Rate by Service:** Tỷ lệ lỗi client/server theo từng service.
  5. **Service Memory Usage (RSS):** Mức tiêu thụ bộ nhớ RAM của từng container.

---

## Chương 7: Kiểm thử hệ thống & Hướng dẫn Demo

### 7.1. Kiểm thử tự động (API & End-to-End Testing)
Hệ thống đi kèm 2 bộ script kiểm thử trong `Backend/scripts/`:
- `Backend/scripts/verify_backend.py`: Kiểm thử toàn trình từ đăng nhập, lấy danh mục, tạo ví, tạo giao dịch, kiểm tra ngân sách, thống kê analytics, đến kiểm tra thông báo qua API Gateway.
- `Backend/scripts/test_fixes.py`: Kiểm thử các tình huống biên và xử lý lỗi.

### 7.2. Kịch bản Demo bảo vệ đồ án (5–7 phút)
1. **Chứng minh Docker & Microservices:** Chạy `docker compose ps` cho thấy 15 container đang `Up`.
2. **Truy cập từ Internet:** Mở link `https://*.trycloudflare.com` từ điện thoại hoặc trình duyệt để chứng minh truy cập được từ Internet.
3. **Demo nghiệp vụ chính:** Đăng nhập qua Email OTP (mở Mailpit `:8025` lấy mã) → Tạo giao dịch chi tiêu vượt 80% ngân sách → Xem thông báo realtime nhảy lên → Đính kèm hóa đơn (kiểm tra file trên MinIO `:9001`) → Xuất báo cáo PDF/Excel.
4. **Demo Giám sát (Prometheus & Grafana):** Mở Prometheus `:9090/targets` (8/8 `UP`) → Mở Grafana `:3001` xem Dashboard **FINPULSE Microservices Overview** cập nhật trực tiếp Request Rate & Latency ngay sau các thao tác vừa demo.
