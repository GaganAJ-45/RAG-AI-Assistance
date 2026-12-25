"""Centralized environment-backed application configuration."""

from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    """Runtime settings loaded from the project environment file."""

    application_name: str = "Knowledge Assistant"
    application_description: str = (
        "A multi-purpose AI knowledge assistant foundation."
    )
    database_url: str | None = Field(default=None, repr=False)
    jwt_secret_key: str | None = Field(default=None, repr=False)
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    environment: str = "development"

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_prefix="",
        extra="ignore",
    )


settings = Settings()
FRONTEND_ROOT = PROJECT_ROOT / "frontend"
FRONTEND_INDEX = FRONTEND_ROOT / "index.html"
FRONTEND_ASSETS = FRONTEND_ROOT / "assets"


class ConfigurationError(RuntimeError):
    """Raised when a required runtime setting is unavailable."""


def require_database_url() -> str:
    """Return the configured database URL or a safe configuration error."""

    if not settings.database_url:
        raise ConfigurationError(
            "Database is not configured. Set DATABASE_URL before using authentication."
        )
    return settings.database_url


def require_jwt_secret() -> str:
    """Return the JWT signing secret or a safe configuration error."""

    if not settings.jwt_secret_key:
        raise ConfigurationError(
            "Authentication is not configured. Set JWT_SECRET_KEY before logging in."
        )
    return settings.jwt_secret_key
