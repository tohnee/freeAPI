from pydantic_settings import BaseSettings, SettingsConfigDict
from functools import lru_cache


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env")

    database_url: str = "postgresql+asyncpg://freeapi:freeapi@localhost:5432/freeapi"
    redis_url: str = "redis://localhost:6379/0"
    secret_key: str = "change-me-in-production-must-be-at-least-32-bytes!"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60
    default_daily_quota: int = 10000
    rate_limit_rpm: int = 60
    rate_limit_tpm: int = 90000
    rate_limit_global_rps: int = 100
    rate_limit_redis_enabled: bool = True
    content_filter_enabled: bool = True
    health_check_interval_minutes: int = 5

    # Free provider API keys (optional — leave empty to skip seeding)
    nvidia_api_key: str = ""
    groq_api_key: str = ""
    openrouter_api_key: str = ""
    github_token: str = ""
    cerebras_api_key: str = ""
    sambanova_api_key: str = ""
    deepseek_api_key: str = ""
    together_api_key: str = ""
    cloudflare_api_token: str = ""
    cloudflare_account_id: str = ""
    fireworks_api_key: str = ""
    mistral_api_key: str = ""
    cohere_api_key: str = ""


@lru_cache
def get_settings() -> Settings:
    return Settings()
