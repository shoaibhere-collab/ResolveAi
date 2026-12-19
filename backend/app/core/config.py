"""Application configuration.

All environment-driven settings live here so that API code never reads
environment variables directly. Values come from the process environment,
optionally seeded by a `.env` file. No credentials are stored in code.
"""

import json
from functools import lru_cache
from typing import Annotated, Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings, loaded from environment variables."""

    model_config = SettingsConfigDict(
        # Read from the process environment first; a `.env` file is optional.
        # Paths are resolved relative to the working directory (backend/).
        env_file=("../.env", ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "ResolveAI API"
    version: str = "0.1.0"
    app_env: Literal["development", "production", "test"] = "development"
    debug: bool = False

    # Network binding. Railway (and other PaaS) set PORT; default to 8000
    # for local development so existing workflows keep working.
    port: int = Field(default=8000, ge=1, le=65535)

    api_v1_prefix: str = "/api/v1"

    # ---- Authentication ----
    # Secrets come from the environment only. The default below exists so the
    # app can start in development; production refuses to start with it.
    jwt_secret: str = "development-only-secret-change-me-before-production"
    jwt_algorithm: Literal["HS256"] = "HS256"
    jwt_issuer: str = "resolveai"
    jwt_access_token_expire_minutes: int = Field(default=30, ge=1, le=1440)

    @field_validator("jwt_secret")
    @classmethod
    def _validate_jwt_secret(cls, value: str) -> str:
        """Require a secret that is long enough for HMAC signing."""
        secret = value.strip()
        if len(secret) < 32:
            raise ValueError("JWT_SECRET must be at least 32 characters long")
        return secret

    @model_validator(mode="after")
    def _reject_placeholder_secret(self):
        """Refuse to run production with the development secret."""
        markers = ("development-only", "replace-with", "change-me")
        if self.app_env == "production" and any(
            marker in self.jwt_secret.lower() for marker in markers
        ):
            raise ValueError(
                "JWT_SECRET must be set to a real secret when APP_ENV=production"
            )
        return self

    # ---- Database ----
    # PostgreSQL is the only supported database. Credentials come from the
    # environment only; the default below carries no user or password and is
    # meant for a locally trusted server.
    database_url: str = "postgresql+psycopg://localhost:5432/resolveai"
    db_echo: bool = False
    db_pool_size: int = 5
    db_max_overflow: int = 10
    db_pool_pre_ping: bool = True
    db_pool_recycle_seconds: int = 1800
    db_connect_timeout_seconds: int = 5

    # ---- Embeddings ----
    # Local CPU embedding model (Bekko, ONNX via OpenVINO). Loaded lazily on
    # the first embedding call, so API startup stays fast.
    embedding_model: str = "hotchpotch/bekko-embedding-v1-a8m"
    embedding_cache_dir: str | None = None
    embedding_dim: int = Field(default=384, ge=1)
    embedding_max_length: int = Field(default=512, ge=32, le=8192)
    embedding_batch_size: int = Field(default=16, ge=1, le=256)

    # ---- Knowledge base ----
    # Uploaded files live on disk, never as large values in the database.
    # The path is relative to the backend working directory.
    knowledge_storage_dir: str = "storage/knowledge"
    knowledge_max_file_size_bytes: int = Field(
        default=10 * 1024 * 1024, ge=1, le=100 * 1024 * 1024
    )
    knowledge_chunk_size: int = Field(default=1000, ge=100, le=8000)
    knowledge_chunk_overlap: int = Field(default=150, ge=0)
    knowledge_search_limit: int = Field(default=5, ge=1, le=50)
    knowledge_search_min_score: float = Field(default=0.2, ge=-1.0, le=1.0)

    # ---- Conversation context ----
    conversation_context_message_limit: int = Field(default=10, ge=1, le=100)
    conversation_context_chunk_limit: int = Field(default=5, ge=1, le=50)

    # ---- AI response generation ----
    ai_provider: str = "openai-compatible"
    ai_api_base: str = "https://api.openai.com/v1"
    ai_api_key: str | None = None
    ai_model: str = "gpt-3.5-turbo"
    ai_timeout_seconds: int = Field(default=30, ge=1, le=300)
    ai_max_tokens: int = Field(default=512, ge=1, le=4096)
    ai_temperature: float = Field(default=0.2, ge=0.0, le=2.0)
    ai_min_grounded_score: float = Field(default=0.2, ge=-1.0, le=1.0)

    @model_validator(mode="after")
    def _validate_chunk_overlap(self):
        """Reject an overlap that would prevent chunks from advancing."""
        if self.knowledge_chunk_overlap >= self.knowledge_chunk_size:
            raise ValueError(
                "KNOWLEDGE_CHUNK_OVERLAP must be smaller than "
                "KNOWLEDGE_CHUNK_SIZE"
            )
        return self

    @field_validator("database_url", mode="after")
    @classmethod
    def _normalize_database_url(cls, value: str) -> str:
        """Use the psycopg 3 driver for bare PostgreSQL URLs."""
        text = value.strip()
        if not text:
            raise ValueError("DATABASE_URL must not be empty")
        if text.startswith("postgres://"):
            return "postgresql+psycopg://" + text[len("postgres://") :]
        if text.startswith("postgresql://"):
            return "postgresql+psycopg://" + text[len("postgresql://") :]
        if not text.startswith("postgresql+psycopg://"):
            raise ValueError(
                "DATABASE_URL must be a PostgreSQL URL, e.g. "
                "postgresql+psycopg://user:password@host:5432/dbname"
            )
        return text

    # Browser origins allowed to call this API. Override with a comma-separated
    # list, e.g. CORS_ORIGINS="http://localhost:3000,https://app.example.com".
    # NoDecode disables pydantic-settings' JSON pre-parsing so the validator
    # below receives the raw string; otherwise a plain comma-separated value
    # raises SettingsError at import time.
    cors_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["http://localhost:3000"]
    )

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_cors_origins(cls, value: object) -> object:
        """Accept a JSON array or a comma-separated string.

        ``NoDecode`` disables pydantic-settings' automatic JSON pre-parsing, so
        both accepted forms are handled here.
        """
        if isinstance(value, str):
            text = value.strip()
            if not text:
                return []
            if text.startswith("["):
                try:
                    return json.loads(text)
                except json.JSONDecodeError:
                    return text
            return [origin.strip() for origin in text.split(",") if origin.strip()]
        return value

    @model_validator(mode="after")
    def _validate_production_cors(self):
        """Prevent insecure CORS defaults in production."""
        if self.app_env == "production":
            if not self.cors_origins:
                raise ValueError("CORS_ORIGINS must be set in production")
            for origin in self.cors_origins:
                lowered = origin.lower()
                if lowered == "*" or "localhost" in lowered or "127.0.0.1" in lowered:
                    raise ValueError(
                        "CORS_ORIGINS must not include localhost, 127.0.0.1, or "
                        "wildcard origins in production"
                    )
        return self

    @property
    def knowledge_storage_path(self):
        """Absolute path of the knowledge base file storage."""
        from pathlib import Path

        return Path(self.knowledge_storage_dir).resolve()

    @property
    def is_development(self) -> bool:
        return self.app_env == "development"

    @property
    def database_name(self) -> str:
        """Database name from ``DATABASE_URL``, for diagnostics."""
        from sqlalchemy.engine import make_url

        return make_url(self.database_url).database or ""


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance.

    Caching keeps environment parsing to a single pass; tests can clear it with
    ``get_settings.cache_clear()``.
    """
    return Settings()


settings = get_settings()
