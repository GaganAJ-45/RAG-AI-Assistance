"""Centralized environment-backed application configuration."""

from pathlib import Path

from pydantic import Field, field_validator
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
    upload_storage_root: str = "storage/uploads"
    processed_storage_root: str = "storage/processed"
    max_upload_size_mb: int = 20
    max_upload_files: int = 10
    chunk_size_tokens: int = 512
    chunk_overlap_tokens: int = 50
    google_api_key: str | None = Field(default=None, repr=False)
    gemini_embedding_model: str = "gemini-embedding-001"
    gemini_embedding_dimensions: int | None = None
    gemini_llm_model: str = "gemini-3.8-flash"
    gemini_temperature: float = 0.2
    gemini_max_output_tokens: int = 2048
    gemini_llm_timeout_seconds: int = 60
    chroma_persist_directory: str = "storage/chroma_db"
    chroma_collection_name: str = "knowledge_chunks_v1"
    embedding_batch_size: int = 32
    default_top_k: int = 5
    max_top_k: int = 10
    retrieval_relevance_threshold: float | None = None
    search_max_query_length: int = 1000
    rag_max_context_chunks: int = 5
    rag_max_context_characters: int = 20000
    rag_no_answer_message: str = (
        "I could not find enough information in your selected documents to answer this question."
    )
    rag_max_history_turns: int = 4
    rag_max_history_characters: int = 8000
    chat_history_max_messages: int = 10
    chat_history_max_characters: int = 12000
    rate_limit_window_seconds: int = 60
    auth_rate_limit_per_window: int = 10
    registration_rate_limit_per_window: int = 5
    expensive_operation_rate_limit_per_window: int = 30
    cors_allowed_origins: str = ""

    @field_validator("gemini_embedding_dimensions", mode="before")
    @classmethod
    def empty_embedding_dimensions_are_unset(cls, value: object) -> object:
        """Treat an empty optional environment value as unset."""

        return None if value is None or str(value).strip() == "" else value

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


def get_upload_root() -> Path:
    """Resolve the configured upload root without exposing it to clients."""

    configured_root = Path(settings.upload_storage_root)
    if not configured_root.is_absolute():
        configured_root = PROJECT_ROOT / configured_root
    return configured_root.resolve()


def get_max_upload_size_bytes() -> int:
    """Return the configured per-document upload limit in bytes."""

    return settings.max_upload_size_mb * 1024 * 1024


def get_processed_root() -> Path:
    """Resolve the private root used for processed chunk artifacts."""

    configured_root = Path(settings.processed_storage_root)
    if not configured_root.is_absolute():
        configured_root = PROJECT_ROOT / configured_root
    return configured_root.resolve()


def get_chroma_persist_directory() -> Path:
    """Resolve the private persistent ChromaDB directory."""

    configured_root = Path(settings.chroma_persist_directory)
    if not configured_root.is_absolute():
        configured_root = PROJECT_ROOT / configured_root
    return configured_root.resolve()
