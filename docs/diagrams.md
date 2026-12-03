# FINPULSE design diagrams

These diagrams are based on the current source, especially `Backend/docker-compose.yml`
and the service `db/init.sql` files. They describe the implemented system, not a
proposed Redis or separate transaction/budget services.

The Compose stack has one MySQL container with five logical schemas. Relationships
between schemas/services are logical references unless the schema explicitly
declares a foreign key. Analytics is stateless and reads finance/category data
through internal APIs.

## 1. System use cases

```mermaid
flowchart LR
  user((User))
  admin((System Admin))
  worker[Automated Task Worker]
  external[External Services]
  admin -->|inherits| user

  subgraph system[FINPULSE]
    UC01[UC-01 Register and activate]
    UC02[UC-02 Sign in with email OTP]
    UC03[UC-03 Manage and search transactions]
    UC04[UC-04 Record income and expenses]
    UC05[UC-05 Configure recurring transactions]
    UC06[UC-06 Manage categories]
    UC07[UC-07 Configure and monitor budgets]
    UC08[UC-08 View charts and export reports]
    UC09[UC-09 Upload and manage receipts]
    UC10[UC-10 Receive and manage notifications]
  end

  user --> UC01
  user --> UC02
  user --> UC03
  user --> UC04
  user --> UC05
  user --> UC06
  user --> UC07
  user --> UC08
  user --> UC09
  user --> UC10
  admin --> UC02
  admin --> UC06
  worker --> UC03
  worker --> UC04
  worker --> UC05
  worker --> UC07
  worker --> UC10
  external --> UC09
  external --> UC10
```

## 2. Microservice architecture

```mermaid
flowchart LR
  browser[Web browser]
  frontend[Frontend]
  gateway[API Gateway<br/>JWT validation and routing]
  auth[auth-service]
  finance[finance-core-service<br/>transactions, wallets, budgets]
  category[category-service]
  analytics[analytics-service<br/>stateless]
  attachment[attachment-service]
  notification[notification-service]
  cron[cron-worker]
  mysql[(MySQL 8<br/>auth_db, finance_db, category_db,<br/>attachment_db, notification_db)]
  minio[(MinIO S3)]
  smtp[SMTP relay<br/>Mailpit in local Compose]

  browser -->|HTTP in local Compose| frontend
  frontend -->|REST and WebSocket| gateway
  gateway --> auth
  gateway --> finance
  gateway --> category
  gateway --> analytics
  gateway --> attachment
  gateway --> notification
  auth -->|auth_db| mysql
  finance -->|finance_db| mysql
  category -->|category_db| mysql
  attachment -->|attachment_db| mysql
  notification -->|notification_db| mysql
  attachment --> minio
  auth --> smtp
  notification --> smtp
  finance -->|internal category lookup| category
  finance -->|internal budget alert| notification
  analytics -->|internal transactions| finance
  analytics -->|internal category list| category
  cron -->|execute due recurring rules| finance
  cron -->|check configured reminders| notification
```

## 3. ERD — auth-service

```mermaid
erDiagram
  USERS ||..o{ SESSIONS : user_id logical reference
  USERS {
    char36 user_id PK
    varchar full_name
    varchar email UK
    enum status
    enum role
    enum currency
    varchar avatar_url
    timestamp created_at
    timestamp updated_at
  }
  SESSIONS {
    char36 session_id PK
    char36 user_id
    text refresh_token
    varchar device_info
    varchar ip_address
    enum status
    timestamp expires_at
    timestamp created_at
  }
  EMAIL_OTPS {
    char36 otp_id PK
    varchar email
    varchar otp_code
    enum otp_type
    varchar full_name
    int attempts
    boolean is_used
    timestamp expires_at
    timestamp created_at
  }
```

## 4. ERD — finance-core-service

```mermaid
erDiagram
  WALLETS ||..o{ TRANSACTIONS : wallet_id
  WALLETS ||..o{ TRANSACTIONS : to_wallet_id
  RECURRING_RULES ||..o{ TRANSACTIONS : recurring_id
  BUDGETS ||..o{ BUDGET_CYCLES : budget_id
  WALLETS {
    char36 wallet_id PK
    char36 user_id
    varchar name
    enum wallet_type
    decimal balance
    decimal initial_balance
    varchar currency
    varchar account_number
    boolean is_default
    enum status
  }
  RECURRING_RULES {
    char36 recurring_id PK
    char36 user_id
    char36 category_id
    decimal amount
    enum type
    enum frequency
    date next_run_date
    boolean is_active
  }
  TRANSACTIONS {
    char36 transaction_id PK
    char36 user_id
    char36 category_id
    char36 wallet_id
    char36 to_wallet_id
    char36 attachment_id
    decimal amount
    enum type
    datetime transaction_date
    boolean is_recurring
    char36 recurring_id
    enum status
  }
  BUDGETS {
    char36 budget_id PK
    char36 user_id
    char36 category_id
    decimal amount_limit
    enum period
    boolean is_active
    date start_date
    date end_date
  }
  BUDGET_CYCLES {
    char36 cycle_id PK
    char36 budget_id
    char36 user_id
    char36 category_id
    decimal amount_limit
    enum period
    date start_date
    date end_date
  }
```

The finance schema does not declare foreign keys; these relationships are logical
references, including those between finance tables. `user_id`, `category_id`,
and `attachment_id` also refer to records owned by other services.

## 5. ERD — category-service

```mermaid
erDiagram
  CATEGORIES ||--o{ CATEGORIES : parent_id
  CATEGORIES ||..o{ USER_CATEGORY_OVERRIDES : category_id
  CATEGORIES {
    char36 category_id PK
    char36 user_id
    varchar name
    enum type
    varchar icon
    varchar color
    char36 parent_id FK
    boolean is_archived
    timestamp created_at
    timestamp updated_at
  }
  USER_CATEGORY_OVERRIDES {
    char36 user_id PK
    char36 category_id PK
    varchar name
    varchar icon
    varchar color
    boolean is_archived
    timestamp created_at
    timestamp updated_at
  }
```

`user_id` refers to auth-service; the override's `category_id` is a logical
reference and is not declared as a database foreign key.

## 6. ERD — attachment-service

```mermaid
erDiagram
  ATTACHMENTS {
    char36 attachment_id PK
    char36 user_id
    char36 transaction_id
    varchar file_name
    varchar file_type
    int file_size
    varchar storage_key
    varchar storage_provider
    timestamp created_at
  }
```

`user_id` and `transaction_id` are logical references to auth-service and
finance-core-service. The file bytes live in MinIO; this table stores metadata.

## 7. ERD — notification-service

```mermaid
erDiagram
  AUTH_USER_REF ||..o{ NOTIFICATIONS : user_id
  AUTH_USER_REF ||..o| NOTIFICATION_PREFERENCES : user_id
  AUTH_USER_REF {
    char36 user_id PK
    string logical_reference
  }
  NOTIFICATIONS {
    char36 notification_id PK
    char36 user_id
    enum type
    varchar title
    text content
    json data
    boolean is_read
    varchar dedupe_key UK
    timestamp created_at
  }
  NOTIFICATION_PREFERENCES {
    char36 user_id PK
    boolean email_alerts_enabled
    boolean daily_reminder_enabled
    varchar daily_reminder_time
    varchar timezone
    timestamp updated_at
  }
```

`AUTH_USER_REF` represents the user identifier from auth-service; it is not a
table in `notification_db`.

## 8. SD-01 — Email OTP sign-in and JWT

```mermaid
sequenceDiagram
  actor User
  participant Web as Frontend
  participant GW as API Gateway
  participant Auth as auth-service
  participant DB as auth_db
  participant SMTP as SMTP relay

  User->>Web: Enter email
  Web->>GW: POST /api/auth/login-request
  GW->>Auth: Forward request
  Auth->>DB: Find user and save OTP
  Auth->>SMTP: Send OTP email
  SMTP-->>User: Deliver OTP
  User->>Web: Enter OTP
  Web->>GW: POST /api/auth/verify-otp
  GW->>Auth: Forward request
  Auth->>DB: Validate OTP and create session
  alt OTP valid and not expired
    Auth-->>GW: Access token and refresh token
    GW-->>Web: Authentication response
  else OTP invalid or expired
    Auth-->>GW: Authentication error
    GW-->>Web: Error response
  end
```

## 9. SD-02 — Transaction, budget calculation, and alert

```mermaid
sequenceDiagram
  actor User
  participant Web as Frontend
  participant GW as API Gateway
  participant Finance as finance-core-service
  participant Category as category-service
  participant DB as finance_db
  participant Notify as notification-service
  participant SMTP as SMTP relay

  User->>Web: Submit transaction
  Web->>GW: POST /api/finance/transactions
  GW->>Finance: Forward with authenticated user claims
  opt Category must be checked
    Finance->>Category: GET internal category
    Category-->>Finance: Category state and name
  end
  Finance->>DB: Save transaction and calculate budget thresholds atomically
  DB-->>Finance: Transaction and crossed thresholds
  opt Threshold crossed
    Finance->>Notify: POST internal/budget-alert
    Notify->>Notify: Save in-app notification
    opt Email alerts enabled
      Notify->>SMTP: Send budget alert email
    end
  end
  Finance-->>GW: Transaction result
  GW-->>Web: Success response
  Note over Finance,Notify: Notification dispatch failure is logged and does not roll back the saved transaction.
```

## 10. SD-03 — Scheduled recurring transaction

```mermaid
sequenceDiagram
  participant Cron as cron-worker
  participant Finance as finance-core-service
  participant DB as finance_db
  participant Category as category-service
  participant Notify as notification-service

  loop Every 2 minutes
    Cron->>Finance: POST internal/recurring/execute-due
    Finance->>DB: Select due active recurring rules
    loop Each due rule
      Finance->>DB: Create transaction and update budget atomically
      opt A budget threshold is crossed
        Finance->>Category: Resolve category name
        Finance->>Notify: POST internal/budget-alert
      end
      Finance->>DB: Advance next_run_date
    end
    Finance-->>Cron: Executed count
  end
```

## 11. AD-01 — Passwordless email OTP

```mermaid
flowchart TD
  start([Start]) --> email[Enter email]
  email --> request[Request OTP]
  request --> exists{Account exists and is active?}
  exists -->|No| reject[Show account error]
  exists -->|Yes| generate[Generate and store expiring OTP]
  generate --> delivered{Email sent?}
  delivered -->|No| sendError[Show delivery failure]
  delivered -->|Yes| enter[Enter OTP]
  enter --> valid{OTP correct, unused, and unexpired?}
  valid -->|No| retry[Reject; allow retry within policy]
  retry --> enter
  valid -->|Yes| session[Create session and issue JWT pair]
  session --> done([Authenticated])
  reject --> stop([End])
  sendError --> stop
```

## 12. AD-02 — Budget thresholds and notifications

```mermaid
flowchart TD
  start([Transaction create or update]) --> validate{Valid owner, amount, and category?}
  validate -->|No| reject[Reject request]
  validate -->|Yes| tx[Persist transaction]
  tx --> compute[Recalculate applicable budget spend]
  compute --> crossed{New configured threshold crossed?}
  crossed -->|No| done[Return transaction]
  crossed -->|Yes| dispatch[Dispatch alert to notification-service]
  dispatch --> sent{Notification service accepted?}
  sent -->|Yes| done
  sent -->|No| log[Log dispatch failure; keep transaction]
  log --> done
  reject --> stop([End])
  done --> stop
```

## 13. Docker Compose deployment

```mermaid
flowchart TB
  subgraph host[Developer host]
    browser[Browser]
    subgraph compose[Docker Compose: finpulse-net bridge]
      frontend[frontend :3000]
      gateway[api-gateway :8000]
      auth[auth-service :8001]
      finance[finance-core-service :8002]
      category[category-service :8003]
      analytics[analytics-service :8004]
      attachment[attachment-service :8005]
      notification[notification-service :8007]
      cron[cron-worker]
      mysql[MySQL :8552<br/>five logical schemas]
      minio[MinIO :9000 / console :9001]
      mailpit[Mailpit SMTP :1025 / UI :8025]
    end
    subgraph monitoring[Docker Compose: internal monitoring-net]
      prometheus[Prometheus :9090<br/>not published]
      grafana[Grafana :3000<br/>not published]
    end
    browser -->|localhost| frontend
    browser -->|API and WebSocket| gateway
    browser -. signed object URL .-> minio
    frontend --> gateway
    gateway --> auth
    gateway --> finance
    gateway --> category
    gateway --> analytics
    gateway --> attachment
    gateway --> notification
    gateway -->|ADMIN session /monitoring proxy| grafana
    prometheus -->|Bearer-protected /metrics| gateway
    prometheus -->|/metrics| auth
    prometheus -->|/metrics| finance
    prometheus -->|/metrics| category
    prometheus -->|/metrics| analytics
    prometheus -->|/metrics| attachment
    prometheus -->|/metrics| notification
    grafana --> prometheus
    auth --> mysql
    finance --> mysql
    category --> mysql
    attachment --> mysql
    notification --> mysql
    attachment --> minio
    auth --> mailpit
    notification --> mailpit
    cron --> finance
    cron --> notification
  end
  tunnel[HTTPS tunnel / reverse proxy<br/>not configured in this Compose stack]
  tunnel -. only the gateway should be exposed .-> gateway
```

Compose publishes development ports on loopback. The HTTPS tunnel is not
configured or running; do not expose service, database, MinIO, or Mailpit ports
directly. Prometheus and Grafana have no published host ports; Grafana is only
reachable through the gateway's short-lived ADMIN session. Attachment presigned
URLs currently target MinIO and need an intentional public-access design before
remote demonstrations.
