from functools import lru_cache
from typing import Literal

from pydantic import EmailStr, Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Placeholder only; Settings rejects it in production.
_DEV_SECRET = "dev-only-change-me-never-use-in-production"  # noqa: S105


class Settings(BaseSettings):
    """All runtime configuration. Every field is an env var (see .env.example)."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: Literal["development", "test", "production"] = "development"
    app_name: str = "Petshop API"
    app_url: str = "http://localhost:3000"
    """Public storefront URL, used in emails."""

    database_url: str = "postgresql+asyncpg://petshop:petshop@localhost:5432/petshop"
    db_echo: bool = False

    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:3000"])

    # First user (D22). Required in production.
    superadmin_email: EmailStr | None = None

    # Auth (D17, D21)
    jwt_secret: str = _DEV_SECRET
    auth_code_secret: str = _DEV_SECRET
    access_token_minutes: int = 15
    refresh_token_days: int = 30
    login_code_minutes: int = 10
    login_code_max_attempts: int = 5
    login_code_resend_seconds: int = 60
    login_code_per_email_per_hour: int = 5
    login_code_per_ip_per_hour: int = 20

    # Email (SMTP works with Mailpit in dev and Brevo/any provider in prod, D11)
    smtp_host: str = "localhost"
    smtp_port: int = 1025
    smtp_user: str | None = None
    smtp_password: str | None = None
    smtp_starttls: bool = False
    mail_from: str = "Petshop <no-reply@localhost>"

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @model_validator(mode="after")
    def _production_requirements(self) -> Settings:
        if not self.is_production:
            return self
        missing = [
            name
            for name, bad in (
                ("SUPERADMIN_EMAIL", self.superadmin_email is None),
                ("JWT_SECRET", self.jwt_secret == _DEV_SECRET or len(self.jwt_secret) < 32),
                (
                    "AUTH_CODE_SECRET",
                    self.auth_code_secret == _DEV_SECRET or len(self.auth_code_secret) < 32,
                ),
            )
            if bad
        ]
        if missing:
            raise ValueError(
                "production needs these set (secrets: 32+ random chars): " + ", ".join(missing)
            )
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
