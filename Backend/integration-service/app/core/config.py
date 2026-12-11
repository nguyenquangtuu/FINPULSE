import os

try:
    from pydantic_settings import BaseSettings, SettingsConfigDict  # type: ignore

    class _BaseConfig(BaseSettings):
        model_config = SettingsConfigDict(env_file=".env", extra="ignore")
except ImportError:  # Graceful fallback when running lightweight host scripts outside Docker
    class _BaseConfig:  # type: ignore[no-redef]
        pass


class Settings(_BaseConfig):
    PORT: int = int(os.getenv("PORT", 8008))

    MYSQL_HOST: str = os.getenv("MYSQL_HOST", "localhost")
    MYSQL_PORT: int = int(os.getenv("MYSQL_PORT", 8552))
    MYSQL_USER: str = os.getenv("MYSQL_USER", "integration_svc")
    MYSQL_PASSWORD: str = os.getenv("MYSQL_PASSWORD", "finpulse_integration_db_pass_2026")
    MYSQL_DATABASE: str = os.getenv("MYSQL_DATABASE", "integration_db")

    JWT_SECRET: str = os.getenv("JWT_SECRET", "finpulse_jwt_super_secret_key_2026")
    JWT_ALGORITHM: str = "HS256"
    INTERNAL_SERVICE_KEY: str = os.getenv("INTERNAL_SERVICE_KEY", "finpulse_internal_service_secret_token_2026")
    APP_SECRET_ENCRYPTION_KEY: str = os.getenv("APP_SECRET_ENCRYPTION_KEY", "finpulse_app_vault_master_secret_2026")
    CORS_ORIGINS: str = os.getenv("CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000")

    FINANCE_SERVICE_URL: str = os.getenv("FINANCE_SERVICE_URL", "http://finance-core-service:8002")
    CATEGORY_SERVICE_URL: str = os.getenv("CATEGORY_SERVICE_URL", "http://category-service:8003")
    AUTH_SERVICE_URL: str = os.getenv("AUTH_SERVICE_URL", "http://auth-service:8001")
    NOTIFICATION_SERVICE_URL: str = os.getenv("NOTIFICATION_SERVICE_URL", "http://notification-service:8007")
    INTEGRATION_BANK_SYNC_MINUTES: int = int(os.getenv("INTEGRATION_BANK_SYNC_MINUTES", 30))
    INTEGRATION_BILL_SYNC_MINUTES: int = int(os.getenv("INTEGRATION_BILL_SYNC_MINUTES", 360))

    MINIO_ENDPOINT: str = os.getenv("MINIO_ENDPOINT", "minio:9000")
    MINIO_ACCESS_KEY: str = os.getenv("MINIO_ACCESS_KEY", "minioadmin")
    MINIO_SECRET_KEY: str = os.getenv("MINIO_SECRET_KEY", "miniopassword")
    MINIO_BUCKET: str = os.getenv("MINIO_BUCKET", "finance-attachments")
    MINIO_SECURE: bool = os.getenv("MINIO_SECURE", "false").lower() == "true"

    # Optional initial bootstrap secrets for SePay if present in env
    SEPAY_ENV: str = os.getenv("SEPAY_ENV", "sandbox")
    SEPAY_BASE_URL: str = os.getenv("SEPAY_BASE_URL", "https://bankhub-api-sandbox.sepay.vn/v1")
    SEPAY_CLIENT_ID: str = os.getenv("SEPAY_CLIENT_ID", "")
    SEPAY_CLIENT_SECRET: str = os.getenv("SEPAY_CLIENT_SECRET", "")
    SEPAY_WEBHOOK_SECRET: str = os.getenv("SEPAY_WEBHOOK_SECRET", "")
    SEPAY_IPN_API_KEY: str = os.getenv("SEPAY_IPN_API_KEY", "")


settings = Settings()
