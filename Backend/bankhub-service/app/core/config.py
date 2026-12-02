import os
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    PORT: int = int(os.getenv("PORT", 8008))

    MYSQL_HOST: str = os.getenv("MYSQL_HOST", "localhost")
    MYSQL_PORT: int = int(os.getenv("MYSQL_PORT", 8552))
    MYSQL_USER: str = os.getenv("MYSQL_USER", "root")
    MYSQL_PASSWORD: str = os.getenv("MYSQL_PASSWORD", "rootpassword")
    MYSQL_DATABASE: str = os.getenv("MYSQL_DATABASE", "bankhub_db")

    JWT_SECRET: str = os.getenv("JWT_SECRET", "finpulse_jwt_super_secret_key_2026")
    JWT_ALGORITHM: str = "HS256"
    INTERNAL_SERVICE_KEY: str = os.getenv("INTERNAL_SERVICE_KEY", "finpulse_internal_service_secret_token_2026")

    FINANCE_SERVICE_URL: str = os.getenv("FINANCE_SERVICE_URL", "http://finance-core-service:8002")
    NOTIFICATION_SERVICE_URL: str = os.getenv("NOTIFICATION_SERVICE_URL", "http://notification-service:8007")
    CATEGORY_SERVICE_URL: str = os.getenv("CATEGORY_SERVICE_URL", "http://category-service:8003")

    # SePay Bank Hub Configuration
    SEPAY_ENV: str = os.getenv("SEPAY_ENV", "sandbox")
    SEPAY_BASE_URL: str = os.getenv("SEPAY_BASE_URL", "https://bankhub-api-sandbox.sepay.vn/v1")
    SEPAY_CLIENT_ID: str = os.getenv("SEPAY_CLIENT_ID", "")
    SEPAY_CLIENT_SECRET: str = os.getenv("SEPAY_CLIENT_SECRET", "")
    SEPAY_WEBHOOK_SECRET: str = os.getenv("SEPAY_WEBHOOK_SECRET", "finpulse_sepay_webhook_secret_2026")
    SEPAY_IPN_API_KEY: str = os.getenv("SEPAY_IPN_API_KEY", "finpulse_sepay_ipn_apikey_2026")
    SEPAY_REDIRECT_URI: str = os.getenv("SEPAY_REDIRECT_URI", "http://localhost:3000/wallets?sepay=callback")
    PUBLIC_GATEWAY_URL: str = os.getenv("PUBLIC_GATEWAY_URL", "http://localhost:8000")


settings = Settings()
