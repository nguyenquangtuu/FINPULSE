from pathlib import Path
from pydantic import AliasChoices, Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_ROOT_ENV = Path(__file__).resolve().parents[3] / ".env"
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

    PORT: int = 8007

    MYSQL_HOST: str = "localhost"
    MYSQL_PORT: int = 8552
    MYSQL_USER: str = Field(default="notification_svc", validation_alias=AliasChoices("MYSQL_USER", "NOTIFICATION_DB_USER"))
    MYSQL_PASSWORD: str = Field(default="", validation_alias=AliasChoices("MYSQL_PASSWORD", "NOTIFICATION_DB_PASSWORD"))
    MYSQL_DATABASE: str = "notification_db"

    JWT_SECRET: str = ""
    JWT_ALGORITHM: str = "HS256"
    INTERNAL_SERVICE_KEY: str = ""
    CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"
    APP_ENV: str = "development"

    SMTP_HOST: str = "localhost"
    SMTP_PORT: int = 1025
    SMTP_USERNAME: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_START_TLS: bool = False
    SMTP_USE_TLS: bool = False
    MAIL_FROM: str = "noreply@finpulse.local"

    AUTH_SERVICE_URL: str = "http://auth-service:8001"
    FINANCE_SERVICE_URL: str = "http://finance-core-service:8002"
    FRONTEND_URL: str = "http://localhost:3000"

    @model_validator(mode="after")
    def _validate_required_secrets(self):
        if not self.MYSQL_PASSWORD:
            raise ValueError("MYSQL_PASSWORD / NOTIFICATION_DB_PASSWORD environment variable is required")
        if not self.JWT_SECRET or len(self.JWT_SECRET) < 16:
            raise ValueError("JWT_SECRET environment variable is required (>= 16 chars)")
        if not self.INTERNAL_SERVICE_KEY or len(self.INTERNAL_SERVICE_KEY) < 16:
            raise ValueError("INTERNAL_SERVICE_KEY environment variable is required (>= 16 chars)")
        if self.APP_ENV.lower() == "production":
            if self.JWT_SECRET in _INSECURE_DEFAULTS or self.INTERNAL_SERVICE_KEY in _INSECURE_DEFAULTS:
                raise ValueError("Production mode forbids sample default JWT_SECRET / INTERNAL_SERVICE_KEY")
        return self


settings = Settings()
