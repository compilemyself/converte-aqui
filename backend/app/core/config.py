from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


# reúne as configurações carregadas do ambiente; limites e valores padrão ficam centralizados para evitar divergências entre componentes.
class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=("../.env", ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str
    max_upload_mb: int = Field(default=10, ge=1, le=100)
    secret_key: str | None = None
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = Field(default=60, ge=1, le=1440)
    environment: Literal["development", "production"] = "development"
    supabase_url: str | None = None
    supabase_service_role_key: str | None = None
    supabase_storage_bucket: str = "converte-aqui"


settings = Settings()