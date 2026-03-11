from functools import lru_cache
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # API Keys
    gemini_api_key: str = ""
    anthropic_api_key: str = ""
    asoworld_api_key: str = ""
    fortytwo_matters_api_key: str = ""

    # Behaviour
    cache_ttl: int = 86400        # seconds — 24 hours default
    max_store_results: int = 5    # how many competitors to pull per store
    app_env: str = "development"

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"


@lru_cache()
def get_settings() -> Settings:
    """Cached so the .env file is only read once per process."""
    return Settings()


# Convenient module-level alias
settings = get_settings()
