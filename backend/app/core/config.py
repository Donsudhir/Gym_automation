"""
Core configuration — loads all settings from environment variables.

💡 LEARNING: We use pydantic-settings to:
   - Auto-load from .env files
   - Validate types at startup (crash early if misconfigured)
   - Provide autocomplete in your IDE
"""

from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # ── App ──
    APP_NAME: str = "AI Gym Growth System"
    APP_ENV: str = "development"
    DEBUG: bool = True
    SECRET_KEY: str
    API_V1_PREFIX: str = "/api/v1"

    # ── Database ──
    DATABASE_URL: str
    DATABASE_ECHO: bool = False

    # ── Redis ──
    REDIS_URL: str = "redis://localhost:6379/0"

    # ── Auth ──
    JWT_SECRET_KEY: str
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440  # 24 hours

    # ── OpenAI / Groq / any OpenAI-compatible provider ──
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4o-mini"
    OPENAI_BASE_URL: str = ""  # Leave empty for OpenAI, set for Groq/others

    # ── WhatsApp ──
    WHATSAPP_API_URL: str = ""
    WHATSAPP_API_TOKEN: str = ""
    WHATSAPP_VERIFY_TOKEN: str = ""

    # ── Instagram / ManyChat ──
    INSTAGRAM_VERIFY_TOKEN: str = ""
    MANYCHAT_API_KEY: str = ""

    # ── Voice AI ──
    VAPI_API_KEY: str = ""
    VAPI_PHONE_NUMBER: str = ""

    # ── File Storage ──
    S3_ENDPOINT_URL: str = ""
    S3_ACCESS_KEY: str = ""
    S3_SECRET_KEY: str = ""
    S3_BUCKET_NAME: str = "gym-platform"

    # ── Sentry ──
    SENTRY_DSN: str = ""

    # ── CORS ──
    CORS_ORIGINS: List[str] = ["http://localhost:3000", "http://localhost:8000"]

    @property
    def is_production(self) -> bool:
        return self.APP_ENV == "production"


# Singleton — import this everywhere
settings = Settings()
