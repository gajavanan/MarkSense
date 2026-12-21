from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BACKEND_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "MarkSense AI Platform API"
    API_V1_PREFIX: str = "/api/v1"
    DATABASE_URL: str = f"sqlite:///{(BACKEND_ROOT / 'marksense.db').as_posix()}"

    # Security & JWT
    JWT_SECRET: str = "marksense-dev-secret-change-in-prod"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 720

    # AI Provider Configuration
    AI_PROVIDER: str = "gemini"  # "gemini" | "openai"
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash"
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4o-mini"

    # Limits & Resilience
    MAX_UPLOAD_MB: int = 10
    AI_MAX_INPUT_CHARS: int = 45000
    AI_REQUEST_TIMEOUT_SECONDS: int = 60
    AI_MAX_RETRIES: int = 3

    # Storage
    UPLOAD_DIR: str = str(BACKEND_ROOT / "uploads")

    # CORS
    ALLOWED_CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.ALLOWED_CORS_ORIGINS.split(",") if o.strip()]

    @property
    def active_ai_configured(self) -> bool:
        if self.AI_PROVIDER.lower() == "openai":
            return bool(self.OPENAI_API_KEY.strip())
        return bool(self.GEMINI_API_KEY.strip())


@lru_cache()
def get_settings() -> Settings:
    return Settings()
