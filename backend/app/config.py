import os
import secrets
from functools import lru_cache
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Nexus AI Workspace"
    environment: str = Field(default="development")
    app_secret_key: str = Field(default="")
    database_url: str = Field(default="sqlite:///./data/nexus.db")
    allowed_origins_raw: str = Field(
        default="http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173,http://127.0.0.1:4173"
    )
    access_token_expire_minutes: int = Field(default=60 * 12)
    rate_limit_requests: int = Field(default=120)
    rate_limit_window_seconds: int = Field(default=60)
    max_upload_bytes: int = Field(default=5 * 1024 * 1024)
    ollama_base_url: str = Field(default="http://127.0.0.1:11434")
    ollama_model: str = Field(default="qwen2.5:3b")

    @property
    def allowed_origins(self) -> list[str]:
        return [
            origin.strip()
            for origin in self.allowed_origins_raw.split(",")
            if origin.strip() and origin.strip() != "*"
        ]

    @property
    def jwt_secret(self) -> str:
        if self.app_secret_key:
            return self.app_secret_key
        if self.environment.lower() == "production":
            raise RuntimeError("APP_SECRET_KEY must be set in production")
        return _EPHEMERAL_DEV_SECRET


_EPHEMERAL_DEV_SECRET = os.environ.get("APP_SECRET_KEY") or secrets.token_urlsafe(48)


@lru_cache
def get_settings() -> Settings:
    return Settings()
