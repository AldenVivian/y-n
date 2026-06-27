"""Central configuration. Values come from environment variables (see backend/.env.example).

Field names map to UPPER_SNAKE env vars case-insensitively via pydantic-settings.
"""

from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore", case_sensitive=False
    )

    # --- Database / Supabase ---
    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/postgres"
    supabase_url: str = ""
    supabase_service_role_key: str = ""
    supabase_jwks_url: str = ""
    supabase_jwt_audience: str = "authenticated"

    # --- Redis / Celery ---
    redis_url: str = "redis://localhost:6379/0"

    # --- Inference (self-hosted vLLM) ---
    inference_base_url: str = "http://localhost:8000/v1"
    inference_api_key: str = ""
    inference_model: str = "Qwen/Qwen3-14B"
    inference_max_tokens: int = 700
    inference_timeout_s: float = 120.0

    # --- Sampling defaults (narrative quality / anti-slop) ---
    sampling_temperature: float = 0.9
    sampling_top_p: float = 0.95
    sampling_frequency_penalty: float = 0.1
    sampling_presence_penalty: float = 0.1

    # --- Context window strategy (truncate-oldest; State Header always survives) ---
    context_max_tokens: int = 12000
    context_keep_last_messages: int = 24

    # --- Notifications ---
    resend_api_key: str = ""
    from_email: str = "stories@example.com"
    vapid_public_key: str = ""
    vapid_private_key: str = ""
    vapid_subject: str = "mailto:you@example.com"

    # --- Proactive engine ---
    proactive_idle_hours: float = 12.0
    proactive_cooldown_hours: float = 24.0
    proactive_max_streak: int = 2
    proactive_scan_interval_minutes: int = 10
    proactive_backoff_factor: float = 2.0

    # --- App ---
    app_env: str = "dev"
    cors_allow_origins: str = "http://localhost:3000"
    frontend_url: str = "http://localhost:3000"  # used to build notification deep links
    # Local dev convenience: when set AND app_env is dev, requests without a valid JWT
    # are treated as this user. NEVER set this in production.
    dev_user_id: str = ""

    @property
    def is_dev(self) -> bool:
        return self.app_env.lower() in {"dev", "development", "local"}

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.cors_allow_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
