from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


def normalize_postgres_url(url: str) -> str:
    """Ensure SQLAlchemy uses the psycopg3 driver for PostgreSQL URLs."""
    if url.startswith("postgres://"):
        return url.replace("postgres://", "postgresql+psycopg://", 1)
    if url.startswith("postgresql://"):
        return url.replace("postgresql://", "postgresql+psycopg://", 1)
    return url


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    APP_NAME: str = "Twiggy Genie"
    APP_ENV: str = "development"
    DEBUG: bool = False

    DATABASE_URL: str = "postgresql+psycopg://user:password@ep-example-pooler.us-east-2.aws.neon.tech/twiggy_genie?sslmode=require"
    DIRECT_URL: str | None = None

    JWT_SECRET: str = "dev-secret-change-in-production"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_TTL_MINUTES: int = 60 * 24
    CONFIRMATION_TTL_MINUTES: int = 10

    ORDER_SIMULATOR_ENABLED: bool = False
    ORDER_SIMULATOR_INTERVAL: int = 5

    LLM_PROVIDER: str = "openai"
    LLM_MODEL: str = "gpt-4o-mini"
    LLM_API_KEY: str | None = None

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def sqlalchemy_database_url(self) -> str:
        """Pooled database URL for application runtime."""
        return normalize_postgres_url(self.DATABASE_URL)

    @property
    def sqlalchemy_direct_url(self) -> str:
        """Direct database URL for Alembic migrations (falls back to DATABASE_URL)."""
        return normalize_postgres_url(self.DIRECT_URL or self.DATABASE_URL)


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
