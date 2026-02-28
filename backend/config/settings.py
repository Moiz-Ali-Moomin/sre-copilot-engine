"""
AI DevOps Incident Copilot — Configuration Settings.

Loads environment variables via pydantic-settings.
"""



from functools import lru_cache
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application-wide settings loaded from environment / .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── OpenAI ──────────────────────────────────────────────────────────
    openai_api_key: str = ""
    openai_model: str = "gpt-4o"
    openai_embedding_model: str = "text-embedding-3-small"

    # ── Server ──────────────────────────────────────────────────────────
    backend_host: str = "0.0.0.0"
    backend_port: int = 8000
    log_level: str = "INFO"

    # ── ChromaDB ────────────────────────────────────────────────────────
    chroma_persist_dir: str = "./chroma_data"
    chroma_collection_name: str = "runbooks"

    # ── CORS ────────────────────────────────────────────────────────────
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    # ── Rate Limiting ───────────────────────────────────────────────────
    rate_limit_per_minute: int = 30

    # ── Authentication (C7) ─────────────────────────────────────────────
    api_key: str = ""  # Set API_KEY env var to enable auth; empty = disabled

    # ── Redis (P3) ──────────────────────────────────────────────────────
    redis_url: str = ""  # Set REDIS_URL env var; empty = in-memory fallback

    # ── Runbooks ────────────────────────────────────────────────────────
    runbooks_dir: str = "./runbooks"

    # ── Uploads ─────────────────────────────────────────────────────────
    uploads_dir: str = "./uploads"
    max_upload_size_mb: int = 10

    @property
    def cors_origin_list(self) -> List[str]:
        """Parse comma-separated CORS origins into a list."""
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache()
def get_settings() -> Settings:
    """Cached singleton accessor for application settings."""
    return Settings()
