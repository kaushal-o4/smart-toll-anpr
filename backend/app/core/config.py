"""Application configuration.

All tunables are read from environment variables (or a `.env` file) through
pydantic-settings, so the same code runs locally (SQLite) and in production
(MySQL / Docker / Render) without edits. Values are validated at startup.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/ directory (…/backend/app/core/config.py -> parents[2])
BACKEND_DIR = Path(__file__).resolve().parents[2]
# repository root, used so `ai_module` (a sibling package) can be imported
REPO_ROOT = BACKEND_DIR.parent


class Settings(BaseSettings):
    """Typed settings object; every field can be overridden by an env var of the same name."""

    model_config = SettingsConfigDict(env_file=str(BACKEND_DIR / ".env"), extra="ignore")

    APP_NAME: str = "TollVision API"
    APP_VERSION: str = "1.0.0"
    ENV: str = "development"
    LOG_LEVEL: str = "INFO"
    APP_TIMEZONE: str = "Asia/Kolkata"   # business day/hour boundaries; storage is UTC

    # Database: MySQL in production, SQLite file fallback for local development.
    DATABASE_URL: str = f"sqlite:///{(BACKEND_DIR / 'tollvision.db').as_posix()}"

    # Security
    SECRET_KEY: str = "change-me-in-production-tollvision-secret-key"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 480          # 8 hours
    REMEMBER_ME_EXPIRE_DAYS: int = 7
    REFRESH_TOKEN_EXPIRE_DAYS: int = 14
    RESET_TOKEN_EXPIRE_MINUTES: int = 30
    AI_API_KEY: str = "tollvision-dev-ai-key"
    LOGIN_RATE_LIMIT_PER_MIN: int = 5
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000,http://localhost"
    STREAM_REQUIRE_AUTH: bool = False

    # Seeding
    SEED_ON_STARTUP: bool = True
    SEED_HISTORY_DAYS: int = 30
    SEED_RANDOM_SEED: int = 42

    # Business defaults (DB `settings` table overrides these at runtime)
    SPEED_LIMIT_KMPH: float = 30.0
    GST_PERCENT: float = 18.0
    PLAZA_NAME: str = "TollVision Smart Plaza - NH48"
    OVERSPEED_BASE_FINE: float = 500.0
    OVERSPEED_PER_KMPH: float = 100.0
    OVERSPEED_FINE_CAP: float = 5000.0
    DUPLICATE_WINDOW_SECONDS: int = 10

    # Storage
    MEDIA_DIR: str = str(BACKEND_DIR / "media")
    REPORTS_DIR: str = str(BACKEND_DIR / "generated_reports")

    @property
    def cors_origins_list(self) -> list[str]:
        """CORS origins come in as a comma-separated string (easy to set in env files)."""
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def is_sqlite(self) -> bool:
        """True when running on the SQLite fallback (needs special connect args)."""
        return self.DATABASE_URL.startswith("sqlite")


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance (env is parsed only once)."""
    return Settings()


settings = get_settings()
