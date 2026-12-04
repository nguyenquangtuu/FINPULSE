# BÁO CÁO PHÂN TÍCH, THIẾT KẾ & KIẾN TRÚC HỆ THỐNG FINPULSE
> **Môn học:** Kiến Trúc Hướng Dịch Vụ (504070) – Đại học Tôn Đức Thắng (TDTU)  
> **Đề tài:** FINPULSE – Nền tảng Quản lý Thu Chi Cá nhân Thông minh & Hỗ trợ Lập Ngân sách (Microservices Architecture)

---

## 1. Phân tích yêu cầu & Biểu đồ Use Case

### 1.1. Danh sách tác nhân (Actors)
- **Người dùng (User):** Đăng ký/đăng nhập không mật khẩu qua Email OTP, quản lý giao dịch thu/chi, danh mục cá nhân, ngân sách, hóa đơn đính kèm, xem thống kê & xuất báo cáo, nhận thông báo.
- **Hệ thống lập lịch (`cron-worker`):** Tự động quét và sinh giao dịch định kỳ, gửi nhắc nhở hàng ngày.
- **Dịch vụ bên ngoài (External Services):** MinIO (S3 Object Storage), Mailpit/SMTP (Email Server).

### 1.2. Biểu đồ Use Case tổng quát

```mermaid
flowchart LR
    User(["Người dùng"])
    Cron(["Cron Worker"])

    subgraph FINPULSE["Hệ thống FINPULSE"]
        UC1["Đăng ký / Đăng nhập Email OTP"]
        UC2["Quản lý giao dịch Thu / Chi"]
        UC3["Quản lý Danh mục Cha - Con"]
        UC4["Thiết lập Ngân sách & Cảnh báo 80/90/100%"]
        UC5["Đính kèm hóa đơn (MinIO S3)"]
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
    UC8 -.-> UC2
    UC4 -.-> UC7
```

---

## 2. Kiến trúc Microservices & Luồng giao tiếp

Hệ thống áp dụng kiến trúc **Microservices** kết hợp **API Gateway** và mô hình **Database-per-Service** (5 cơ sở dữ liệu độc lập trên MySQL 8.0, không truy cập chéo DB).

### 2.1. Sơ đồ Kiến trúc tổng thể

```mermaid
flowchart TB
    Internet["Người dùng (Internet)"] --> Tunnel["Cloudflare Tunnel / ngrok"]
    Tunnel --> FE["Frontend (React + Nginx :3000)"]
    FE -->|REST / WebSocket| GW["API Gateway (:8000)\nJWT Auth + Routing + CORS"]

    GW --> AUTH["auth-service (:8001)"]
    GW --> FIN["finance-core-service (:8002)"]
    GW --> CAT["category-service (:8003)"]
    GW --> ANA["analytics-service (:8004)"]
    GW --> ATT["attachment-service (:8005)"]
    GW --> NOTI["notification-service (:8007)"]

    CRON["cron-worker (Daemon)"] -->|Internal Key| FIN
    CRON -->|Internal Key| NOTI
    FIN -->|Internal Key| CAT
    FIN -->|Internal Key| NOTI
    ANA -->|Internal Key| FIN
    ANA -->|Internal Key| CAT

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
| `api-gateway` | `8000` | Stateless | Điểm vào duy nhất, xác thực JWT, chặn `/internal/*` từ ngoài, proxy REST & WebSocket. |
| `auth-service` | `8001` | `auth_db` | Đăng ký/đăng nhập OTP qua email, cấp Access/Refresh JWT, quản lý phiên. |
| `finance-core-service` | `8002` | `finance_db` | Giao dịch thu/chi, ngân sách, cảnh báo ngưỡng 80/90/100%, quy tắc định kỳ. |
| `category-service` | `8003` | `category_db` | Danh mục chuẩn/cá nhân phân cấp Cha–Con, cơ chế Soft Delete. |
| `analytics-service` | `8004` | Stateless | Tổng hợp dòng tiền, biến động chi tiêu, xuất báo cáo PDF/XLSX/CSV. |
| `attachment-service` | `8005` | `attachment_db` | Lưu metadata chứng từ, sinh Presigned URL an toàn với MinIO S3. |
| `notification-service` | `8007` | `notification_db` | Thông báo realtime (WebSocket/SSE), lưu lịch sử thông báo, gửi Email SMTP. |
| `cron-worker` | Daemon | Stateless | Quét và kích hoạt giao dịch định kỳ, nhắc nhở tự động. |

---

## 3. Thiết kế Cơ sở dữ liệu (Database-per-Service ERD)

Mỗi service sở hữu schema riêng biệt trên MySQL 8.0 (`port 8552`), giao tiếp dữ liệu qua REST API kèm `X-Internal-Service-Key` thay vì JOIN trực tiếp giữa các DB.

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
    users ||--o{ sessions : has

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

## 4. Đóng gói, Triển khai & Truy cập từ Internet

### 4.1. Khởi chạy toàn bộ hệ thống bằng Docker Compose
```bash
cd Backend
docker compose up -d --build
```

### 4.2. Truy cập từ Internet (Cloudflare Tunnel / ngrok)
- **Cách 1 (Tích hợp sẵn trong Docker Compose – không cần đăng ký):** Container `finpulse-tunnel` (`cloudflare/cloudflared`) tự động tạo đường dẫn HTTPS công khai trỏ tới Frontend. Lấy URL công khai bằng lệnh:
  ```bash
  docker logs finpulse-tunnel 2>&1 | Select-String "trycloudflare.com"
  ```
- **Cách 2 (Dùng ngrok):**
  ```bash
  ngrok http 3000
  ```

---

## 5. Giám sát hệ thống (Prometheus & Grafana)

- **Thu thập Metrics:** Toàn bộ 7 FastAPI microservices đều tích hợp `prometheus-fastapi-instrumentator` xuất endpoint `/metrics`.
- **Prometheus UI:** http://localhost:9090 (Cấu hình tại `Backend/monitoring/prometheus.yml`, scrape chu kỳ 15s).
- **Grafana Dashboard:** http://localhost:3001 (Tài khoản: `admin` / `admin`).
  - Datasource Prometheus và Dashboard **FINPULSE Microservices Overview** được nạp tự động (Auto-provisioning) gồm các biểu đồ:
    1. Trạng thái sống/chết của từng Microservice (`UP / DOWN`).
    2. Lưu lượng truy cập theo giây (`HTTP Request Rate`).
    3. Độ trễ P95 (`HTTP P95 Latency`).
    4. Tỷ lệ lỗi `4xx / 5xx` theo từng service.
    5. Mức tiêu thụ RAM (`Process Resident Memory`).

---

## 6. Kiểm thử hệ thống (API & Functional Testing)

Hệ thống cung cấp kịch bản kiểm thử tự động trong thư mục `Backend/scripts/`:
- `Backend/scripts/verify_backend.py`: Kiểm thử luồng End-to-End qua API Gateway (Auth OTP, Category, Transaction, Budget, Analytics, Notification).
- `Backend/scripts/test_fixes.py`: Kiểm thử các trường hợp biên và xử lý lỗi.
