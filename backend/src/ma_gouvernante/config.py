from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_ENV: Literal["dev", "prod"] = "dev"
    DATABASE_URL: str = "sqlite:///./data/ma_gouvernante.db"
    MEDIA_DIR: Path = Path("./data/media")
    PUBLIC_BASE_URL: str = "http://localhost:8000"
    FRONTEND_DIST_DIR: Path = Path("../frontend/dist")
    SESSION_DURATION_DAYS: int = 30
    COOKIE_NAME: str = "mg_session"
    COOKIE_SECURE: bool | None = None
    CORS_ORIGINS: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]

    @property
    def is_cookie_secure(self) -> bool:
        if self.COOKIE_SECURE is not None:
            return self.COOKIE_SECURE
        return self.APP_ENV == "prod"


@lru_cache
def get_settings() -> Settings:
    return Settings()
