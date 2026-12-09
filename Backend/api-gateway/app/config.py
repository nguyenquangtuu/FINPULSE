import os
from pathlib import Path
from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_ROOT_ENV = Path(__file__).resolve().parents[2] / ".env"
_INSECURE_DEFAULTS = {
    "",
    "changeme",
    "finpulse_jwt_super_secret_key_2026",
    "finpulse_internal_service_secret_token_2026",
}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", str(_ROOT_ENV)),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    PORT: int = 8000
    JWT_SECRET: str = ""
    JWT_ALGORITHM: str = "HS256"
    INTERNAL_SERVICE_KEY: str = ""
    CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"
    APP_ENV: str = "development"
    TRUSTED_PROXIES: str = "127.0.0.1,::1,10.0.0.0/8,172.16.0.0/12,192.168.0.0/16"

    AUTH_SERVICE_URL: str = "http://auth-service:8001"
    FINANCE_SERVICE_URL: str = "http://finance-core-service:8002"
    CATEGORY_SERVICE_URL: str = "http://category-service:8003"
    ANALYTICS_SERVICE_URL: str = "http://analytics-service:8004"
    ATTACHMENT_SERVICE_URL: str = "http://attachment-service:8005"
    NOTIFICATION_SERVICE_URL: str = "http://notification-service:8007"
    INTEGRATION_SERVICE_URL: str = "http://integration-service:8008"

    @model_validator(mode="after")
    def _validate_required_secrets(self):
        if not self.JWT_SECRET or len(self.JWT_SECRET) < 16:
            raise ValueError("JWT_SECRET environment variable is required (>= 16 chars)")
        if not self.INTERNAL_SERVICE_KEY or len(self.INTERNAL_SERVICE_KEY) < 16:
            raise ValueError("INTERNAL_SERVICE_KEY environment variable is required (>= 16 chars)")
        if self.APP_ENV.lower() == "production":
            if self.JWT_SECRET in _INSECURE_DEFAULTS or self.INTERNAL_SERVICE_KEY in _INSECURE_DEFAULTS:
                raise ValueError("Production mode forbids sample default JWT_SECRET / INTERNAL_SERVICE_KEY")
        return self


settings = Settings()
