from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Reglages(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    APP_ENV: Literal["dev", "prod"] = "dev"
    DATABASE_URL: str = "sqlite:///./data/ma_gouvernante.db"
    MEDIA_DIR: Path = Path("./data/media")
    OPENAPI_PATH: Path = Path("../api/openapi.yaml")
    FRONTEND_DIST_DIR: Path = Path("../frontend/dist")
    # Adresse publique, écrite sur les pastilles : <PUBLIC_BASE_URL>/t/<jeton>
    PUBLIC_BASE_URL: str = "http://localhost:5173"
    SESSION_DURATION_DAYS: int = 30
    COOKIE_SECURE: bool | None = None
    # Utile seulement à un client servi depuis une autre origine (application native).
    CORS_ORIGINS: list[str] = []

    @property
    def cookie_securise(self) -> bool:
        return self.APP_ENV == "prod" if self.COOKIE_SECURE is None else self.COOKIE_SECURE


@lru_cache
def lire_reglages() -> Reglages:
    return Reglages()
