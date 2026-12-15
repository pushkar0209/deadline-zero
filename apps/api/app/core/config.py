from functools import lru_cache
from typing import Annotated
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from pydantic import BeforeValidator, Field, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

_DEV_SECRET_DEFAULT = "local-dev-only-change-me-at-least-32-bytes-long"


def _parse_cors_origins(value: str | list[str]) -> list[str]:
    if isinstance(value, str):
        stripped = value.strip()
        if stripped.startswith("["):
            import json

            return [str(item).strip() for item in json.loads(stripped)]
        return [origin.strip() for origin in stripped.split(",") if origin.strip()]
    return value


def _normalize_database_url(value: str) -> str:
    """Ensure managed PostgreSQL URLs (postgres:// or postgresql://) use asyncpg and compatible SSL params."""
    url = value.strip()
    if url.startswith("postgres://"):
        url = "postgresql+asyncpg://" + url[len("postgres://") :]
    elif url.startswith("postgresql://"):
        url = "postgresql+asyncpg://" + url[len("postgresql://") :]

    parts = urlsplit(url)
    if parts.query:
        query_items = []
        for k, v in parse_qsl(parts.query, keep_blank_values=True):
            if k == "sslmode":
                query_items.append(("ssl", "require" if v in {"require", "verify-ca", "verify-full"} else v))
            elif k != "channel_binding":
                query_items.append((k, v))
        url = urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(query_items), parts.fragment))
    return url


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "DEADLINE ZERO API"
    environment: str = "development"
    api_v1_prefix: str = "/api/v1"
    database_url: Annotated[str, BeforeValidator(_normalize_database_url)] = (
        "postgresql+asyncpg://deadline_zero:local_dev_only_change_me@localhost:5432/deadline_zero"
    )
    redis_url: str = "redis://localhost:6379/0"
    secret_key: str = _DEV_SECRET_DEFAULT
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    password_reset_expire_minutes: int = 30
    storage_dir: str = "./storage"
    max_tender_pdf_bytes: int = 20 * 1024 * 1024
    enable_api_docs: bool | None = None
    cors_origins: Annotated[list[str], NoDecode, BeforeValidator(_parse_cors_origins)] = Field(
        default_factory=lambda: ["http://localhost:3000"]
    )
    admin_emails: Annotated[list[str], NoDecode, BeforeValidator(_parse_cors_origins)] = Field(
        default_factory=list
    )

    # AI / LLM Integrations
    gemini_api_key: str | None = None
    openai_api_key: str | None = None
    ai_model: str = "gemini-2.5-flash"

    # Transactional Email Integrations
    resend_api_key: str | None = None
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_user: str | None = None
    smtp_pass: str | None = None
    email_from: str = "DEADLINE ZERO <noreply@deadlinezero.in>"

    # Private Object Storage (Cloudflare R2 / S3)
    s3_endpoint_url: str | None = None
    s3_bucket: str | None = None
    s3_access_key_id: str | None = None
    s3_secret_access_key: str | None = None
    s3_region: str = "auto"

    # Background Scheduler & Rate Limiting
    enable_background_scheduler: bool = True
    scheduler_interval_minutes: int = 30
    rate_limit_requests_per_minute: int = 120

    # OAuth 2.0 & Token Encryption (Google Calendar & GitHub)
    google_client_id: str | None = None
    google_client_secret: str | None = None
    google_redirect_uri: str | None = None
    github_client_id: str | None = None
    github_client_secret: str | None = None
    github_redirect_uri: str | None = None
    token_encryption_key: str | None = None
    frontend_base_url: str = "http://localhost:3000"

    @model_validator(mode="after")
    def validate_production_settings(self) -> "Settings":
        if (
            self.environment == "production"
            and (self.secret_key == _DEV_SECRET_DEFAULT or len(self.secret_key) < 32)
        ):
            raise ValueError(
                "SECRET_KEY must be set to a unique >= 32 character secret in production"
            )
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
