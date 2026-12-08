"""Environment configuration (server-side only)."""

from __future__ import annotations

import os

from pydantic_settings import BaseSettings, SettingsConfigDict

# Resolve api/.env relative to this file so it works from any working directory.
_ENV_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=_ENV_FILE, env_prefix="SEFASTACK_", extra="ignore")

    supabase_url: str = ""
    supabase_service_key: str = ""
    supabase_jwt_secret: str = ""
    database_url: str = ""  # direct Postgres URL for scripts/migrate.py

    redis_url: str = "redis://localhost:6379/0"
    datasets_bucket: str = "datasets"
    models_bucket: str = "models"

    max_upload_bytes: int = 20 * 1024 * 1024
    download_link_ttl: int = 900  # seconds
    upload_rate_per_minute: int = 5
    run_rate_per_minute: int = 5

    # sefaAI: optional server-side DeepSeek fallback. Users normally supply their
    # own provider + API key in Settings (DeepSeek / OpenAI / Anthropic).
    deepseek_api_key: str = ""
    deepseek_base_url: str = "https://api.deepseek.com"
    deepseek_model: str = "deepseek-chat"
    modify_rate_per_hour: int = 10


settings = Settings()
