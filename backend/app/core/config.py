from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=("../.env", ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str
    storage_root: str = "../storage"
    max_upload_mb: int = Field(default=10, ge=1, le=100)
    secret_key: str | None = None
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = Field(default=60, ge=1, le=1440)
    environment: Literal["development", "production"] = "development"

    @property
    def storage_path(self) -> Path:
        configured_path = Path(self.storage_root)
        if configured_path.is_absolute():
            return configured_path.resolve()
        backend_root = Path(__file__).resolve().parents[2]
        return (backend_root / configured_path).resolve()


settings = Settings()