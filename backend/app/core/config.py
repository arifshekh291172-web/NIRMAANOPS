from functools import lru_cache
import secrets
from typing import List

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Environment-driven application configuration (no hardcoded secrets)."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "NIRMAANOPS"
    APP_VERSION: str = "1.0.0"
    ENVIRONMENT: str = "development"
    LOG_LEVEL: str = "INFO"

    DATABASE_URL: str = "sqlite:///./nirmaanops.db"

    # Ephemeral secret generated if JWT_SECRET is omitted in development only.
    JWT_SECRET: str = ""
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"
    RATE_LIMIT_REQUESTS_PER_MINUTE: int = 60

    OPENAI_API_KEY: str = ""
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash"

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def _normalize_postgres_url(cls, value: str) -> str:
        """Render and Heroku emit postgres:// or postgresql://; SQLAlchemy + psycopg3 expects postgresql+psycopg://."""
        if not isinstance(value, str):
            return value
        url = value.strip()
        if url.startswith("postgres://"):
            return "postgresql+psycopg://" + url[len("postgres://"):]
        if url.startswith("postgresql://"):
            return "postgresql+psycopg://" + url[len("postgresql://"):]
        return url

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip().rstrip("/") for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def is_sqlite(self) -> bool:
        return self.DATABASE_URL.startswith("sqlite")

    @property
    def db_dialect_label(self) -> str:
        if self.is_sqlite:
            return "sqlite (local zero-docker mode; PostgreSQL-compatible SQLAlchemy ORM + Alembic)"
        if "postgres" in self.DATABASE_URL:
            return "postgresql"
        return self.DATABASE_URL.split(":", 1)[0]

    def resolved_jwt_secret(self) -> str:
        if self.JWT_SECRET:
            return self.JWT_SECRET
        if self.ENVIRONMENT.lower() == "production":
            raise RuntimeError("JWT_SECRET environment variable must be set in production.")
        # Stable-per-process random secret when unset in local dev
        return _EPHEMERAL_DEV_SECRET


_EPHEMERAL_DEV_SECRET = secrets.token_urlsafe(48)


@lru_cache()
def get_settings() -> Settings:
    return Settings()
