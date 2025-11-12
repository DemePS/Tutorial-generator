"""Application configuration management."""

from functools import lru_cache
from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # API Keys
    anthropic_api_key: str
    github_token: str

    # Database
    database_url: str = "postgresql://postgres:postgres@localhost:5432/tutorial_db"

    # Redis
    redis_url: str = "redis://localhost:6379/0"

    # Celery
    celery_broker_url: str = "redis://localhost:6379/0"
    celery_result_backend: str = "redis://localhost:6379/0"

    # Application
    app_name: str = "Tutorial Generator"
    app_version: str = "1.0.0"
    debug: bool = False
    log_level: str = "INFO"
    port: int = 8000

    # Rate Limiting
    rate_limit_per_hour: int = 10
    max_concurrent_jobs: int = 3

    # Job Configuration
    job_timeout_seconds: int = 600  # 10 minutes
    max_repos: int = 3

    # Cache Configuration
    cache_ttl_seconds: int = 86400  # 24 hours

    # Render.com
    render: bool = False

    @property
    def database_url_async(self) -> str:
        """Get async database URL."""
        return self.database_url.replace("postgresql://", "postgresql+asyncpg://")
    
    @property
    def database_url_sync(self) -> str:
        """Get sync database URL (for psycopg3)."""
        # psycopg3 uses postgresql:// or postgresql+psycopg://
        # SQLAlchemy 2.0+ will use psycopg if available
        return self.database_url.replace("postgresql://", "postgresql+psycopg://")

    @property
    def is_production(self) -> bool:
        """Check if running in production."""
        return self.render or not self.debug


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()


