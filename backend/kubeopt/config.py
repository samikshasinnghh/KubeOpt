from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """All KubeOpt settings. Values come from environment variables
    prefixed with KUBEOPT_ (or from a local .env file)."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_prefix="KUBEOPT_",
        extra="ignore",
    )

    app_name: str = "KubeOpt"
    environment: str = "development"
    log_level: str = "INFO"
    # Local-development default only. Real deployments override it.
    database_url: str = "postgresql+psycopg://kubeopt:kubeopt@localhost:55432/kubeopt"


@lru_cache
def get_settings() -> Settings:
    """Build Settings once and reuse it everywhere."""
    return Settings()
