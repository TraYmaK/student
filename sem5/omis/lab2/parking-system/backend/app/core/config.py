from functools import lru_cache
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings (12-factor style, override with env vars)."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "ParkFlow — система управления и бронирования парковочных мест"
    api_prefix: str = "/api"

    secret_key: str = "change-me-in-production"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 60 * 24

    # PostgreSQL in production, SQLite by default so the demo runs out of the box.
    database_url: str = "sqlite:///./parking.db"

    # 15-minute slot hold described in the design document.
    hold_minutes: int = 15
    # Grace period before the booked interval when entry is still allowed.
    entry_grace_minutes: int = 30

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    seed_demo: bool = True

    @property
    def cors_origin_list(self) -> List[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
